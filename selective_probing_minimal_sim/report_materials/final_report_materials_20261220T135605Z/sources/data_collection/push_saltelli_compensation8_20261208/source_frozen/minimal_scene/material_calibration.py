"""Virtual y-compression calibration, measured actual displacement and pad normals.

Not a real-object calibration. Protocol/config and raw points are persisted.
"""
import argparse,csv,hashlib,json,time,traceback
from pathlib import Path
import xml.etree.ElementTree as ET
import mujoco
import numpy as np
from research_spec import object_profile,validate_calibration_target
from execution_failures import CalibrationFailure


def compression_trial(profile,young,output,dt=.0005,speed=.002):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);last={};writer=None
    with (output/'curve.csv').open('x',newline='') as stream:
        def persist(row):
            nonlocal writer,last
            if writer is None:writer=csv.DictWriter(stream,list(row));writer.writeheader()
            writer.writerow(row);stream.flush();last=row
        try:return _compression_trial(profile,young,output,dt,speed,persist)
        except Exception as exc:
            failure=dict(status='numerical_invalid' if isinstance(exc,(FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError)) else 'calibration_failed',
                         error=repr(exc),traceback=traceback.format_exc(),young_pa=young,profile=profile,last_sample=last)
            (output/'failure.json').write_text(json.dumps(failure,indent=2));raise


def _compression_trial(profile,young,output,dt,speed,persist):
    x,w,h=profile['dimensions_xyz_m'];padx,padz=.015,.012
    root=ET.Element('mujoco',model='virtual_effective_stiffness')
    ET.SubElement(root,'option',integrator='discrete',timestep=str(dt),gravity='0 0 0',cone='elliptic',impratio='10')
    ET.SubElement(root,'size',memory='20M');world=ET.SubElement(root,'worldbody')
    block=ET.SubElement(world,'flexcomp',name='block',type='grid',dim='3',count='4 4 4',spacing=f'{x/3} {w/3} {h/3}',mass=str(profile['mass_kg']),radius='.0003')
    ET.SubElement(block,'contact',condim='3',friction='.5 .005 .0001',selfcollide='none',solref='.01 1',solimp='.95 .99 .0001')
    ET.SubElement(block,'elasticity',young=str(young),poisson='.2',damping='.01')
    for name,sign in [('left',-1),('right',1)]:
        body=ET.SubElement(world,'body',name=name,mocap='true',pos=f'0 {sign*(w/2+.003)} 0')
        ET.SubElement(body,'geom',name=name,type='box',size=f'{padx} .0025 {padz}',friction='.5 .005 .0001',priority='1',solref='.004 1')
    xml=ET.tostring(root,encoding='unicode')
    (output/'scene.xml').write_text(xml)
    m=mujoco.MjModel.from_xml_string(xml);d=mujoco.MjData(m);s=mujoco.MjData(m);mujoco.mj_forward(m,d)
    padids=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,n) for n in ('left','right')]
    reference=d.flexvert_xpos.copy()
    band=(np.abs(reference[:,0])<padx)&(np.abs(reference[:,2])<padz)
    rows=[];initial_gap=w+.001;final_gap=.75*w;duration=(initial_gap-final_gap)/speed
    for step in range(round(duration/dt)):
        gap=max(final_gap,initial_gap-speed*(step+1)*dt)
        d.mocap_pos[0,1]=-(gap/2+.0025);d.mocap_pos[1,1]=gap/2+.0025
        mujoco.mj_step(m,d)
        if not np.isfinite(d.qpos).all() or d.warning.number.sum():raise FloatingPointError('Invalid calibration integration')
        if step%20:continue
        normals=[0.,0.]
        for i,c in enumerate(d.contact):
            f=np.zeros(6);mujoco.mj_contactForce(m,d,i,f)
            for j,gid in enumerate(padids):
                if gid in c.geom:normals[j]+=max(0.,float(f[0]))
        mujoco.mj_copyData(s,m,d);mujoco.mj_fwdPosition(m,s)
        vertices=s.flexvert_xpos;actual_width=float(np.ptp(vertices[band,1]));a=vertices[m.flex_elem.reshape(-1,4)]
        det=np.linalg.det(a[:,1:]-a[:,:1])
        # Reference tetra orientation is recorded at first frame below.
        if not rows:reference_det=det.copy()
        ratios=det/reference_det
        if ratios.min()<=0:raise FloatingPointError('Calibration tetra inversion')
        rows.append(dict(time_state_s=float(d.time),time_force_s=float(d.time-dt),young_pa=young,
                         command_gap_m=gap,actual_width_m=actual_width,full_envelope_width_m=float(np.ptp(vertices[:,1])),compression_m=w-actual_width,
                         normal_left_N=normals[0],normal_right_N=normals[1],per_finger_normal_N=float(np.mean(normals)),
                         min_volume_ratio=float(ratios.min()),penetration_m=max(0.,-float(d.contact.dist.min())) if d.ncon else 0.))
        persist(rows[-1])
        if w-actual_width>=.105*w:break
    points=[r for r in rows if .02*w<=r['compression_m']<=.10*w and min(r['normal_left_N'],r['normal_right_N'])>0]
    if len(points)<8:raise CalibrationFailure('Insufficient actual 2–10% compression; no calibration fabricated')
    displacement=np.array([r['compression_m'] for r in points])*1000
    force=np.array([r['per_finger_normal_N'] for r in points]);slope,intercept=np.polyfit(displacement,force,1)
    pred=slope*displacement+intercept;r2=1-float(np.sum((force-pred)**2))/max(float(np.sum((force-force.mean())**2)),1e-30)
    result=dict(young_pa=young,keff_N_mm=float(slope),intercept_N=float(intercept),r2=r2,fit_points=len(points),
                actual_compression_mm=[float(displacement.min()),float(displacement.max())],max_penetration_m=max(r['penetration_m'] for r in rows),
                min_volume_ratio=min(r['min_volume_ratio'] for r in rows),simulated_seconds=float(d.time))
    (output/'fit.json').write_text(json.dumps(result,indent=2));return result


def calibrate(profile_name,target,output,max_trials=3,mass_kg=None,*,exploratory=False):
    if mujoco.__version__!='3.13.0':raise RuntimeError('Requires original MuJoCo 3.13.0')
    validate_calibration_target(target,exploratory=exploratory)
    probe_fields={'fixed_stiffness_probe':True} if exploratory else {}
    profile=object_profile(profile_name)
    if mass_kg is not None:
        if not .01<=mass_kg<=.2:raise ValueError('Approved mass .01–.2 kg')
        profile['mass_kg']=mass_kg
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    w=profile['dimensions_xyz_m'][1]
    # EA/L is only an initial guess. Actual fit, not this estimate, maps E to k.
    young=target*1000*w/(.03*.024);trials=[];start=time.monotonic()
    for i in range(max_trials):
        try:
            fit=compression_trial(profile,young,out/f'trial_{i:02d}')
            if fit['keff_N_mm']<=0:raise CalibrationFailure('Non-positive measured stiffness')
        except Exception as exc:
            (out/'calibration.json').write_text(json.dumps(dict(status='calibration_failed',profile=profile,
                target_keff_N_mm=target,trials=trials,failed_trial=i,error=repr(exc),**probe_fields,
                traceback=traceback.format_exc(),ended_at_unix=time.time(),
                error_kind='numerical' if isinstance(exc,(FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError))
                else 'calibration' if isinstance(exc,CalibrationFailure) else 'unexpected_error',
                wall_seconds=time.monotonic()-start),indent=2));raise
        trials.append(fit)
        if abs(fit['keff_N_mm']/target-1)<.05:break
        young*=target/fit['keff_N_mm']
    best=min(trials,key=lambda p:abs(p['keff_N_mm']-target))
    report=dict(status='virtual_calibrated' if abs(best['keff_N_mm']/target-1)<.05 else 'target_not_matched',
                profile=profile,target_keff_N_mm=target,**best,trials=trials,mujoco=mujoco.__version__,
                protocol=dict(axis='world y closing direction',force='normal force per finger (mean of two)',
                              displacement='actual y width reduction of material nodes initially inside pad x/z face; not actuator travel or whole-object bulged envelope',gravity_m_s2=[0,0,0],
                              speed_m_s=.002,fit_strain=[.02,.10],pad_face_xz_m=[.030,.024],
                              contact_solref_s=.004,mu_pad=.5,poisson=.2,damping_s=.01,
                              meaning='virtual standard compression; not real specimen calibration; not invariant to grasp height/contact'),
                wall_seconds=time.monotonic()-start,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),**probe_fields)
    report['ended_at_unix']=time.time()
    if report['status']!='virtual_calibrated':
        report.update(error='Target stiffness tolerance not met after allowed trials',
                      error_kind='calibration',traceback=None)  # A measured rejection, not a raised exception.
    (out/'calibration.json').write_text(json.dumps(report,indent=2));return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--object',choices=['squishy','silicone_doll','wood'],required=True);p.add_argument('--keff',type=float,required=True);p.add_argument('--mass-kg',type=float);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();r=calibrate(a.object,a.keff,a.output,mass_kg=a.mass_kg);print(json.dumps({k:r[k] for k in ['status','young_pa','keff_N_mm','r2','wall_seconds']}));return int(r['status']!='virtual_calibrated')
if __name__=='__main__':raise SystemExit(main())
