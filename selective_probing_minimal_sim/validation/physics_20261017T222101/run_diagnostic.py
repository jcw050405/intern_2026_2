"""Bounded CPU-only diagnosis around reused development controllers."""
import argparse
import contextlib
import csv
import hashlib
import inspect
import json
from pathlib import Path
import sys
import time
import traceback

import mujoco
import numpy as np
from physics_measurements import current_observation,table_clearances,rigid_fit

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent.parent


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--label',required=True)
    p.add_argument('--task',choices=['compression','grasp','push','settle','arm_hold'],required=True)
    p.add_argument('--dt',type=float,default=.001)
    p.add_argument('--iterations',type=int,default=100)
    p.add_argument('--tolerance',type=float,default=1e-8)
    p.add_argument('--source',choices=['baseline','working'],default='baseline')
    p.add_argument('--arm-state',choices=['target','loaded_final'],default='target')
    args=p.parse_args();out=HERE/'runs'/args.label;out.mkdir(exist_ok=False)
    source=HERE/args.source/'minimal_scene';sys.path.insert(0,str(source))
    import build_piper_scene as builder
    import grasp_development as grasp
    import piper_integration_probe as compression
    import push_development as push
    report={'args':vars(args),'status':'started','version':mujoco.__version__,'start_unix':time.time(),
            'scope':'engineering validation, not current final task evaluation','config_changes':'dt/solver accuracy only'}
    assert mujoco.__version__=='3.13.0'
    config_name={'compression':'piper_visual_demo.json','settle':'piper_visual_demo.json','arm_hold':'piper_visual_demo.json',
                 'grasp':'piper_visual_demo.json','push':'push_scene_development.json'}[args.task]
    settings=builder.load_config(source/'config'/config_name);settings['timestep_s']=args.dt
    (out/'scene_config.json').write_text(json.dumps(settings,indent=2))
    build=builder.build_scene
    def build_isolated(robot,config,output):
        result=build(robot,out/'scene_config.json',out/'scene.xml')
        import xml.etree.ElementTree as ET
        tree=ET.parse(result);option=tree.getroot().find('option')
        option.set('iterations',str(args.iterations));option.set('tolerance',str(args.tolerance))
        tree.write(result,encoding='unicode')
        return result
    for module in [grasp,compression,push]:module.build_scene=build_isolated
    records=[];contact_records=[];arrays={k:[] for k in ['qpos','qvel','ctrl','vertices','wrist_R','pad_R','rigid_R']}
    original_step=mujoco.mj_step;scratch=None;reference=None;volumes0=None;step=0
    max_pen=0.;max_lag=0.;stage_force={};last_model=None
    ids={}
    def instrumented(model,data):
        nonlocal scratch,reference,volumes0,step,max_pen,max_lag,last_model
        frame=inspect.currentframe().f_back;loc=frame.f_locals
        phase=loc.get('phase',args.task);last=bool(loc.get('last',False))
        if 'index' in loc and 'steps' in loc:last=last or loc['index']==loc['steps']-1
        if scratch is None:
            scratch=mujoco.MjData(model);reference=data.flexvert_xpos.copy();last_model=model
            ids['table']=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,'research_table')
            ids['wrist']=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_BODY,'link6')
            ids['pads']=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_0') for i in [7,8]]
            ids['fingers']={mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_{j}') for i in [7,8] for j in [0,1]}
            ids['closing_joint']=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_JOINT,'joint7')
            ids['bodies']=model.flex_vertbodyid.copy()
            tet=model.flex_elem.reshape(-1,4);ids['tet']=tet
            a=reference[tet];volumes0=np.linalg.det(a[:,1:]-a[:,:1])/6
            report['model']={'nv':model.nv,'nflexvert':model.nflexvert,'nflexelem':model.nflexelem,
                 'dt':model.opt.timestep,'integrator':int(model.opt.integrator),'solver':int(model.opt.solver),
                 'iterations':model.opt.iterations,'ls_iterations':model.opt.ls_iterations,'tolerance':model.opt.tolerance,
                 'mass_kg':float(model.body_mass[ids['bodies']].sum()),'flex_radius_m':float(model.flex_radius[0]),
                 'actuator_gainprm':model.actuator_gainprm.tolist(),'actuator_forcerange':model.actuator_forcerange.tolist()}
            report['initial_qpos']=data.qpos.tolist()
        original_step(model,data);step+=1
        if data.ncon:max_pen=max(max_pen,float(-np.min(data.contact.dist)))
        stride=max(1,round(.01/args.dt))
        if step%stride and not last:return
        # Applied contact forces belong to the pre-integration geometry/time.
        sums={key:np.zeros(3) for key in ['table','finger7','finger8','other']};counts={key:0 for key in sums}
        group_pen={key:0. for key in sums};normal_sums={key:0. for key in sums};friction_max={key:0. for key in sums}
        for ci,c in enumerate(data.contact):
            flex_sides=[i for i in [0,1] if c.flex[i]>=0]
            if not flex_sides:continue
            side=flex_sides[0];geom=int(c.geom[1-side]);name=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,geom) if geom>=0 else 'flex'
            group='table' if geom==ids['table'] else ('finger7' if name and name.startswith('link7_collision') else ('finger8' if name and name.startswith('link8_collision') else 'other'))
            force=np.zeros(6);mujoco.mj_contactForce(model,data,ci,force)
            world=c.frame.reshape(3,3).T@force[:3]*(1 if side==1 else -1)
            sums[group]+=world;counts[group]+=1;normal_sums[group]+=force[0]
            group_pen[group]=max(group_pen[group],float(-c.dist))
            if force[0]>1e-8:friction_max[group]=max(friction_max[group],float(np.linalg.norm(force[1:3])/(force[0]*c.friction[0])))
            contact_records.append({'time_force_s':float(data.time-args.dt),'phase':phase,'group':group,'geom':name,
                'dist_m':float(c.dist),'normal_N':float(force[0]),'tangent_norm_N':float(np.linalg.norm(force[1:3])),
                'mu':float(c.friction[0]),'pos_x':float(c.pos[0]),'pos_y':float(c.pos[1]),'pos_z':float(c.pos[2]),
                'object_fx':float(world[0]),'object_fy':float(world[1]),'object_fz':float(world[2])})
        stale_verts=data.flexvert_xpos.copy();stale_pad=data.geom_xpos[ids['pads']].copy()
        obs=current_observation(model,data,scratch)
        verts=obs.flexvert_xpos;center=verts.mean(axis=0);wrist=obs.xpos[ids['wrist']];wr=obs.xmat[ids['wrist']].reshape(3,3)
        pp=obs.geom_xpos[ids['pads']];pr=obs.geom_xmat[ids['pads']].reshape(2,3,3);mid=pp.mean(axis=0)
        rel=(center-mid)@wr;local=(verts-mid)@wr
        table=ids['table'];tr=obs.geom_xmat[table].reshape(3,3);tp=obs.geom_xpos[table];sz=model.geom_size[table]
        node,surface=table_clearances(verts,tp,tr,sz,float(model.flex_radius[0]));table_local=(verts-tp)@tr
        rr,residual=rigid_fit(reference,verts);aligned=(verts-center)@rr
        a=verts[ids['tet']];ratios=np.linalg.det(a[:,1:]-a[:,:1])/6/volumes0
        lag=float(np.max(np.linalg.norm(verts-stale_verts,axis=1)));max_lag=max(max_lag,lag)
        closing=obs.xaxis[ids['closing_joint']]
        extent=[float(np.dot(np.abs(pr[i].T@closing),model.geom_size[ids['pads'][i]])) for i in [0,1]]
        gap=abs(float((pp[1]-pp[0])@closing))-sum(extent)
        record={'time_state_s':float(data.time),'time_force_s':float(data.time-args.dt),'phase':phase,
           'node_bottom_m':float(node.min()),'collision_bottom_m':float(surface.min()),
           'legacy_node_bottom_m':float(stale_verts[:,2].min()-(tp[2]+sz[2])),
           'center_x':float(center[0]),'center_y':float(center[1]),'center_z':float(center[2]),
           'mass_center_z':float(np.average(verts[:,2],weights=model.body_mass[ids['bodies']])),
           'wrist_z':float(wrist[2]),'pad7_z':float(pp[0,2]),'pad8_z':float(pp[1,2]),'pad_mid_z':float(mid[2]),
           'rel_x':float(rel[0]),'rel_y':float(rel[1]),'rel_z':float(rel[2]),
           'width_world_y_m':float(np.ptp(verts[:,1])),'width_gripper_y_m':float(np.ptp(local[:,1])),
           'width_closing_axis_m':float(np.ptp(verts@closing)),'projected_inner_pad_gap_m':gap,
           'rigid_fit_rms_m':residual,'intrinsic_width_x':float(np.ptp(aligned[:,0])),
           'intrinsic_width_y':float(np.ptp(aligned[:,1])),'intrinsic_width_z':float(np.ptp(aligned[:,2])),
           'volume_ratio_min':float(ratios.min()),'volume_ratio_max':float(ratios.max()),
           'inverted_tetrahedra':int(np.count_nonzero(ratios<=0)),
           'vertex_observation_lag_m':lag,'pad_observation_lag_m':float(np.max(np.linalg.norm(pp-stale_pad,axis=1))),
           'outside_table_footprint_vertices':int(np.count_nonzero(np.any(np.abs(table_local[:,:2])>sz[:2],axis=1))),
           'gripper_actuator_output':float(data.actuator_force[6]),'arm_error_max_rad':float(np.max(np.abs(data.qpos[:6]-data.ctrl[:6]))),
           'solver_iterations':int(np.max(data.solver_niter)),
           'solver_gradient_last':float(data.solver.gradient[max(0,int(data.solver_niter[0])-1)]),
           'solver_improvement_last':float(data.solver.improvement[max(0,int(data.solver_niter[0])-1)]),
           'qvel_norm':float(np.linalg.norm(data.qvel)),
           'warning_total':int(data.warning.number.sum())}
        for group in sums:
            for j,axis in enumerate('xyz'):record[f'{group}_force_{axis}_N']=float(sums[group][j])
            record[f'{group}_contacts']=counts[group];record[f'{group}_normal_sum_N']=float(normal_sums[group])
            record[f'{group}_penetration_m']=group_pen[group];record[f'{group}_friction_util_max']=friction_max[group]
        records.append(record)
        for key,value in [('qpos',data.qpos),('qvel',data.qvel),('ctrl',data.ctrl),('vertices',verts),('wrist_R',wr),('pad_R',pr),('rigid_R',rr)]:arrays[key].append(value.copy())
    mujoco.mj_step=instrumented
    start=time.perf_counter()
    try:
        with (out/'episode.log').open('x') as log,contextlib.redirect_stdout(log):
            robot=PROJECT/'robot_models/mujoco_menagerie/agilex_piper'
            if args.task=='compression':summary=compression.run(robot,source/'config/piper_visual_demo.json',out/'legacy.csv')
            elif args.task=='grasp':summary=grasp.run_grasp(robot,source/'config/grasp_development.json',out/'legacy.csv')
            elif args.task=='push':summary=push.run_push(robot,source/'config/push_development.json',out/'legacy.csv')
            else:
                path=build_isolated(robot,None,None);m=mujoco.MjModel.from_xml_path(str(path));d=mujoco.MjData(m)
                mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'))
                if args.task=='arm_hold':
                    saved=np.load(HERE/'runs/grasp_dt1/trajectory.npz')
                    d.qpos[:6]=saved['ctrl'][-1,:6];d.ctrl[:6]=saved['ctrl'][-1,:6]
                    if args.arm_state=='loaded_final':
                        d.qpos[:8]=saved['qpos'][-1,:8]
                        d.qvel[:8]=saved['qvel'][-1,:8]
                        d.ctrl[:]=saved['ctrl'][-1]
                mujoco.mj_forward(m,d)
                for _ in range(round((4 if args.task=='arm_hold' else 2)/args.dt)):mujoco.mj_step(m,d)
                summary={'simulated_seconds':d.time,'warning_number':d.warning.number.tolist()}
        report.update(status='completed',summary=summary,wall_s=time.perf_counter()-start,steps=step,
            applied_global_max_penetration_m=max_pen,max_vertex_observation_lag_m=max_lag,
            model_sha256=hashlib.sha256((out/'scene.xml').read_bytes()).hexdigest())
    except Exception as e:report.update(status='failed',error=repr(e),traceback=traceback.format_exc());print(report['traceback'])
    if records:
        with (out/'diagnostics.csv').open('x',newline='') as f:w=csv.DictWriter(f,list(records[0]));w.writeheader();w.writerows(records)
        with (out/'contacts.csv').open('x',newline='') as f:w=csv.DictWriter(f,list(contact_records[0]) if contact_records else ['time_force_s']);w.writeheader();w.writerows(contact_records)
        np.savez_compressed(out/'trajectory.npz',**{k:np.asarray(v) for k,v in arrays.items()},reference_vertices=reference,time=np.array([x['time_state_s'] for x in records]),phase=np.array([x['phase'] for x in records]))
        report['phase_end']={phase:next(x for x in reversed(records) if x['phase']==phase) for phase in dict.fromkeys(x['phase'] for x in records)}
        report['diagnostic_extrema']={key:{'min':min(x[key] for x in records),'max':max(x[key] for x in records)} for key in ['node_bottom_m','collision_bottom_m','volume_ratio_min','inverted_tetrahedra','solver_iterations','warning_total']}
        report['final_qpos']=arrays['qpos'][-1].tolist()
    (out/'report.json').write_text(json.dumps(report,indent=2))
    print(args.label,report['status'],'wall',report.get('wall_s'),'steps',step,flush=True)
    return int(report['status']!='completed')


if __name__=='__main__':raise SystemExit(main())
