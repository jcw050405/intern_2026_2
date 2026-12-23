"""Bounded causal interventions. All output paths are new and local to this run-ID."""
import argparse
import contextlib
import csv
import inspect
import json
from pathlib import Path
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import numpy as np
import mujoco
from cause_tools import force_on_side,weld_xml,map_state,integration_state,restore

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'physics_20261017T222101'
PROJECT=HERE.parent.parent
sys.path.insert(0,str(OLD/'working/minimal_scene'))
from physics_measurements import current_observation,rigid_fit


class Recorder:
    def __init__(self,m,d,reference=None):
        self.m=m;self.s=mujoco.MjData(m);obs=current_observation(m,d,self.s)
        self.reference=obs.flexvert_xpos.copy() if reference is None else reference.copy();self.rows=[];self.contacts=[];self.arrays=[]
        self.pads=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_0') for i in [7,8]]
        self.wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
        self.mass=m.body_mass[m.flex_vertbodyid];self.totalmass=float(self.mass.sum())
        self.tet=m.flex_elem.reshape(-1,4);a=self.reference[self.tet];self.vol0=np.linalg.det(a[:,1:]-a[:,:1])
        self.initial=None;self.maxpen=0;self.steps=0

    def observe(self,d,phase,before_v=None):
        m=self.m;state_time=float(d.time);dt=m.opt.timestep
        force_time=state_time-dt
        support=np.zeros(3);nf=np.zeros(3);tf=np.zeros(3);capacity=0.;friction_power=0.;weighted_v=0.;weight=0.;satweight=0.
        group_n={'finger7':0.,'finger8':0.,'table':0.,'other':0.};group_c={k:0 for k in group_n};group_z={k:0. for k in group_n}
        force_check=np.zeros(3);jointload=np.zeros(m.nv)
        for ci,c in enumerate(d.contact):
            sides=np.flatnonzero(c.flex>=0)
            if not len(sides):continue
            side=int(sides[0]);gid=int(c.geom[1-side]);name=(mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,gid) or 'unnamed') if gid>=0 else 'flex'
            group=('finger7' if name.startswith('link7_collision') else 'finger8' if name.startswith('link8_collision') else 'table' if name=='research_table' else 'other')
            local=np.zeros(6);mujoco.mj_contactForce(m,d,ci,local)
            fw=force_on_side(c,local[:3],side);normal=force_on_side(c,np.array([local[0],0.,0.]),side);tangent=fw-normal
            force_check+=fw;group_n[group]+=local[0];group_c[group]+=1;group_z[group]+=fw[2]
            address=c.efc_address
            vt=d.efc_vel[address+1:address+3].copy() if address>=0 and c.dim==3 else np.zeros(2)
            speed=float(np.linalg.norm(vt));mu=float(c.friction[0]);util=float(np.linalg.norm(local[1:3])/(mu*local[0])) if local[0]>1e-12 else 0.
            if group.startswith('finger'):
                support+=fw;nf+=normal;tf+=tangent
                nz=float(normal[2]/local[0]) if local[0]>1e-12 else 0.
                capacity+=local[0]*(nz+mu*np.sqrt(max(0.,1-nz*nz)))
                friction_power+=float(local[1:3]@vt);weighted_v+=local[0]*speed;weight+=local[0];satweight+=local[0]*(util>=.99)
                mujoco.mj_applyFT(m,d,-fw,np.zeros(3),c.pos,int(m.geom_bodyid[gid]),jointload)
            rg=d.geom_xmat[gid].reshape(3,3) if gid>=0 else np.eye(3)
            loc=rg.T@(c.pos-d.geom_xpos[gid]) if gid>=0 else c.pos
            if gid>=0:
                delta=np.abs(loc)-m.geom_size[gid];face=int(np.argmin(np.abs(delta)))
                surface=float(np.linalg.norm(np.maximum(delta,0))+min(0.,float(np.max(delta))))
            else:face=-1;surface=0.
            self.contacts.append({'time_force_s':force_time,'phase':phase,'geom':name,'group':group,'side':side,
                'vert':int(c.vert[side]),'elem':int(c.elem[side]),'dist_m':float(c.dist),'normal_N':float(local[0]),
                'tangent1_N':float(local[1]),'tangent2_N':float(local[2]),'mu':mu,'utilization':util,
                'tangent_speed_m_s':speed,'friction_power_W':float(local[1:3]@vt),
                'object_fx':float(fw[0]),'object_fy':float(fw[1]),'object_fz':float(fw[2]),
                'normal_fz':float(normal[2]),'tangent_fz':float(tangent[2]),
                'contact_x':float(c.pos[0]),'contact_y':float(c.pos[1]),'contact_z':float(c.pos[2]),
                'padlocal_x':float(loc[0]),'padlocal_y':float(loc[1]),'padlocal_z':float(loc[2]),
                'nearest_box_face_axis':face,'contact_to_box_surface_m':surface,
                'solref0':float(c.solref[0]),'solref1':float(c.solref[1]),'solimp0':float(c.solimp[0]),'solimp1':float(c.solimp[1]),'solimp2':float(c.solimp[2])})
        constraint_check=d.qfrc_constraint[-m.nflexvert*3:].reshape(-1,3).sum(axis=0)
        applied=np.average(d.qfrc_applied[-m.nflexvert*3:].reshape(-1,3),axis=0)*m.nflexvert
        momentum_force=(self.mass[:,None]*(d.qvel[-m.nflexvert*3:].reshape(-1,3)-before_v)).sum(axis=0)/dt if before_v is not None else np.zeros(3)
        balance=momentum_force-force_check-self.totalmass*m.opt.gravity-applied
        obs=current_observation(m,d,self.s);verts=obs.flexvert_xpos.copy();center=np.average(verts,axis=0,weights=self.mass)
        pp=obs.geom_xpos[self.pads].copy();pr=obs.geom_xmat[self.pads].reshape(2,3,3).copy();wr=obs.xmat[self.wrist].reshape(3,3).copy()
        localnodes=np.stack([(verts-pp[i])@pr[i] for i in range(2)])
        if self.initial is None:self.initial={'center':center.copy(),'pad':pp.copy(),'wrist_R':wr.copy(),'localnodes':localnodes.copy()}
        rel=(center-pp.mean(axis=0))@wr
        _,rms=rigid_fit(self.reference,verts);a=verts[self.tet];vol=np.linalg.det(a[:,1:]-a[:,:1])/self.vol0
        axis=pr[0][:,0]  # Save exact closing axis separately from pad box axes below.
        j=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')
        if j>=0:axis=obs.xaxis[j]
        else:
            axis=(pp[1]-pp[0])/np.linalg.norm(pp[1]-pp[0])
        gap=abs(float((pp[1]-pp[0])@axis))-sum(float(np.abs(pr[i].T@axis)@m.geom_size[self.pads[i]]) for i in range(2))
        row={'time_state_s':state_time,'time_force_s':force_time,'phase':phase,'center_x':float(center[0]),'center_y':float(center[1]),'center_z':float(center[2]),
             'bottom_m':float(verts[:,2].min()-.35),'pad_mid_z':float(pp[:,2].mean()),'wrist_z':float(obs.xpos[self.wrist,2]),
             'rel_x':float(rel[0]),'rel_y':float(rel[1]),'rel_z':float(rel[2]),'inner_pad_gap_m':gap,'deformation_rms_m':rms,
             'volume_ratio_min':float(vol.min()),'inverted':int(np.count_nonzero(vol<=0)),
             'finger_support_z_N':float(support[2]),'normal_support_z_N':float(nf[2]),'tangent_support_z_N':float(tf[2]),
             'vertical_capacity_upper_N':float(capacity),'normal_weighted_tangent_speed_m_s':weighted_v/max(weight,1e-30),
             'normal_weight_saturated_fraction':satweight/max(weight,1e-30),'friction_power_W':friction_power,
             'contact_force_projection_error_N':float(np.linalg.norm(force_check-constraint_check)),
             'momentum_balance_error_N':float(np.linalg.norm(balance)),'momentum_balance_z_N':float(balance[2]),
             'solver_iterations':int(d.solver_niter.max()),'warnings':int(d.warning.number.sum()),
             'max_penetration_m':float(max(0.,-np.min(d.contact.dist))) if d.ncon else 0.}
        for g in group_n:row[g+'_normal_N']=group_n[g];row[g+'_contacts']=group_c[g];row[g+'_support_z_N']=group_z[g]
        for i in range(m.nu):
            name=mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_ACTUATOR,i)
            row[name+'_ctrl']=float(d.ctrl[i]);row[name+'_actuator_force']=float(d.actuator_force[i])
            row[name+'_length_error_m_or_rad']=float(d.actuator_length[i]-d.ctrl[i]);row[name+'_velocity']=float(d.actuator_velocity[i])
            jid=int(m.actuator_trnid[i,0]);row[name+'_qpos_end']=float(d.qpos[m.jnt_qposadr[jid]])
            row[name+'_contact_joint_load']=float(jointload[m.jnt_dofadr[jid]])
        self.rows.append(row)
        self.arrays.append({'time':state_time,'phase':phase,'qpos':d.qpos.copy(),'qvel':d.qvel.copy(),'ctrl':d.ctrl.copy(),
            'actuator_force':d.actuator_force.copy(),'vertices':verts,'pad_pos':pp,'pad_R':pr,'wrist_R':wr,'wrist_pos':obs.xpos[self.wrist].copy(),
            'localnodes':localnodes,'joint_contact_load':jointload.copy()})

    def after_step(self,d,phase,before_v,last=False):
        self.steps+=1
        if d.ncon:self.maxpen=max(self.maxpen,float(-np.min(d.contact.dist)))
        if self.steps%max(1,round(.01/self.m.opt.timestep))==0 or last:self.observe(d,phase,before_v)

    def save(self,out):
        for name,rows in [('metrics',self.rows),('contacts',self.contacts)]:
            if not rows:continue
            with (out/(name+'.csv')).open('x',newline='') as f:
                w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
        if self.arrays:
            np.savez_compressed(out/'trajectory.npz',**{k:np.array([x[k] for x in self.arrays]) for k in self.arrays[0]},reference=self.reference)
        return {'steps':self.steps,'max_applied_penetration_m':self.maxpen,'phase_end':{phase:next(x for x in reversed(self.rows) if x['phase']==phase) for phase in dict.fromkeys(x['phase'] for x in self.rows)}}


def alter_pads(m,variant):
    ids=[i for i in range(m.ngeom) if (mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,i) or '').startswith(('link7_collision','link8_collision'))]
    for i in ids:
        if variant in ['ref','both']:m.geom_solref[i]=[.01,1]
        if variant in ['imp','both']:m.geom_solimp[i]=[.95,.99,.0001,.5,2]
        if variant=='stiffness4':m.geom_solref[i]=[-10000,-100]
        if variant=='damping2':m.geom_solref[i]=[-2500,-200]
    if variant=='noslip':m.opt.noslip_iterations=10
    if variant=='impratio100':m.opt.impratio=100
    if variant=='coupling_ref':m.eq_solref[:]=[.005,1]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--label',required=True);parser.add_argument('--prepare',action='store_true')
    parser.add_argument('--weld',choices=['none','arm','gripper','all'],default='none');parser.add_argument('--variant',choices=['base','ref','imp','both','stiffness4','damping2','noslip','impratio100','coupling_ref'],default='base')
    args=parser.parse_args();out=HERE/'runs'/args.label;out.mkdir(parents=True,exist_ok=False);t0=time.perf_counter();result={'args':vars(args),'version':mujoco.__version__,'status':'started','diagnostic_only':True}
    assert mujoco.__version__=='3.13.0'
    rec=None
    try:
        if args.prepare:
            import grasp_development as g
            import build_piper_scene as b
            config=b.load_config(OLD/'working/minimal_scene/config/piper_visual_demo.json');config['timestep_s']=.0005
            (out/'scene_config.json').write_text(json.dumps(config,indent=2))
            scene=b.build_scene(PROJECT/'robot_models/mujoco_menagerie/agilex_piper',out/'scene_config.json',out/'scene.xml')
            if args.variant!='base':
                root=ET.parse(scene)
                for geom in root.getroot().find('worldbody').iter('geom'):
                    if (geom.get('name') or '').startswith(('link7_collision','link8_collision')):
                        if args.variant=='both':geom.set('solref','.01 1');geom.set('solimp','.95 .99 .0001 .5 2')
                root.write(scene,encoding='unicode')
            g.build_scene=lambda *a:scene
            step=mujoco.mj_step
            def hook(m,d):
                nonlocal rec
                caller=inspect.currentframe().f_back;phase=caller.f_locals.get('phase','unknown');last=caller.f_locals.get('last',False)
                if rec is None:rec=Recorder(m,d)
                before=d.qvel[-m.nflexvert*3:].reshape(-1,3).copy();step(m,d)
                rec.after_step(d,phase,before,last)
                if last and phase in ['close','lift','hold']:
                    np.savez_compressed(out/(phase+'_state.npz'),integration=integration_state(m,d),qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
            mujoco.mj_step=hook
            try:
                with (out/'episode.log').open('x') as f,contextlib.redirect_stdout(f):
                    result['controller_summary']=g.run_grasp(PROJECT/'robot_models/mujoco_menagerie/agilex_piper',OLD/'working/minimal_scene/config/grasp_development.json',out/'legacy.csv')
            finally:mujoco.mj_step=step
            m=rec.m
        else:
            source=HERE/'runs/reference_full';src=mujoco.MjModel.from_xml_path(str(source/'scene.xml'))
            saved=np.load(source/'lift_state.npz');d=restore(src,saved['integration']);scratch=mujoco.MjData(src);obs=current_observation(src,d,scratch)
            if args.weld!='none':
                xml=weld_xml(source/'scene.xml',src,obs,args.weld);(out/'scene.xml').write_text(xml)
                m=mujoco.MjModel.from_xml_path(str(out/'scene.xml'));d=map_state(src,d,m)
            else:
                (out/'scene.xml').write_text((source/'scene.xml').read_text());m=src
            alter_pads(m,args.variant)
            # Save effective model parameters as well as the structural XML.
            mujoco.mj_saveModel(m,str(out/'effective.mjb'),None)
            np.savez_compressed(out/'initial_state.npz',integration=integration_state(m,d),qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
            rec=Recorder(m,d,np.load(source/'trajectory.npz')['reference'])
            # Initial geometry is recorded in the state NPZ without invented force values.
            for i in range(round(4/m.opt.timestep)):
                before=d.qvel[-m.nflexvert*3:].reshape(-1,3).copy();mujoco.mj_step(m,d)
                rec.after_step(d,'hold',before,i==round(4/m.opt.timestep)-1)
            np.savez_compressed(out/'final_state.npz',integration=integration_state(m,d),qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
        result.update(status='completed',**rec.save(out))
        result['model']={'nq':m.nq,'nv':m.nv,'dt':m.opt.timestep,'solver':int(m.opt.solver),'iterations':m.opt.iterations,'tolerance':m.opt.tolerance,
            'noslip_iterations':m.opt.noslip_iterations,'impratio':m.opt.impratio,'eq_solref':m.eq_solref.tolist(),'eq_solimp':m.eq_solimp.tolist(),'mass_kg':rec.totalmass,'actuator_names':[mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_ACTUATOR,i) for i in range(m.nu)],
            'ctrlrange':m.actuator_ctrlrange.tolist(),'forcerange':m.actuator_forcerange.tolist(),'gainprm':m.actuator_gainprm.tolist(),'biasprm':m.actuator_biasprm.tolist(),
            'pad_solref':m.geom_solref[rec.pads].tolist(),'pad_solimp':m.geom_solimp[rec.pads].tolist(),'pad_friction':m.geom_friction[rec.pads].tolist()}
        result['warnings']=mujoco.MjData(m).warning.number.tolist() if rec is None else [max(x['warnings'] for x in rec.rows)]
    except Exception as e:
        result.update(status='failed',error=repr(e),traceback=traceback.format_exc());print(result['traceback'],flush=True)
    result['wall_s']=time.perf_counter()-t0;(out/'report.json').write_text(json.dumps(result,indent=2))
    print(args.label,result['status'],'wall',result['wall_s'],flush=True)
    return int(result['status']!='completed')


if __name__=='__main__':raise SystemExit(main())
