"""Reproducible bounded Push using legacy trajectories and common Lift recording."""
import argparse
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback
import mujoco
import numpy as np
from build_piper_scene import ROOT, DEFAULT_ROBOT, load_config, build_scene
from push_development import solve_offset
from push_observation import PushObserver
from episode_log import EpisodeLog, sha256

DEFAULT_CONFIG=ROOT/'config/push_task_development.json'


def validate_config(c):
    if c.get('timestep_s') not in (.0005,.00025):raise ValueError('Only approved .5/.25 ms supported')
    for k in ['push_command_distance_m','target_translation_m','push_speed_m_s','approach_speed_m_s','approach_limit_m',
              'release_retract_m','release_speed_m_s','post_release_observation_s','settle_s','detail_period_s']:
        x=c.get(k)
        if not isinstance(x,(int,float)) or not math.isfinite(x) or x<=0:raise ValueError(f'Invalid {k}')
    x=c.get('approach_start_wrist_x_offset_m')
    if not isinstance(x,(int,float)) or not math.isfinite(x):raise ValueError('Invalid approach start')
    if not .2<=c.get('contact_height_ratio_H0',0)<=.6:raise ValueError('Invalid contact height')
    if not .05<=c['push_command_distance_m']<=.09 or not .01<=c['push_speed_m_s']<=.05:raise ValueError('Outside legacy development motion')
    if abs(c['target_translation_m']-.07)>1e-12 or abs(c['post_release_observation_s']-.3)>1e-12:
        raise ValueError('This development protocol requires 70 mm goal and 0.3 s post-release observation')


class PushEvents:
    def __init__(self):
        self.first_contact_s=None;self.release_s=None;self.premature=False;self.recontact=False;self.unexpected=False
        self.events=[];self.previous=None

    def observe(self,t,phase,tool,other):
        counts=(int(tool),int(other))
        if counts!=self.previous:
            self.events.append({'type':'robot_object_contact_state','time_s':t,'phase':phase,'tool_count':counts[0],'other_robot_count':counts[1]});self.previous=counts
        if other:self.unexpected=True
        if phase=='approach' and tool and self.first_contact_s is None:
            self.first_contact_s=t;self.events.append({'type':'first_tool_contact_raw','time_s':t})
        if self.first_contact_s is not None and self.release_s is None and phase in ['push','release'] and tool+other==0:
            self.release_s=t;self.premature=phase=='push';self.events.append({'type':'robot_object_release_raw','time_s':t,'premature':self.premature})
        if self.release_s is not None and phase=='post_release' and tool+other>0 and not self.recontact:
            self.recontact=True;self.events.append({'type':'post_release_recontact','time_s':t})

    def finish(self):
        result=('contact_not_found' if self.first_contact_s is None else 'release_not_observed' if self.release_s is None else
                'release_recontacted' if self.recontact else 'unexpected_robot_contact' if self.unexpected else
                'push_contact_lost' if self.premature else 'observation_completed')
        return {'engineering_result':result,'first_contact_s':self.first_contact_s,'release_s':self.release_s,
            'premature_contact_loss':self.premature,'post_release_recontact':self.recontact,'unexpected_robot_contact':self.unexpected,
            'post_release_valid':self.release_s is not None and not self.recontact and not self.unexpected,
            'research_success':None,'Q_pos':None,'J_Push':None,
            'pending_criteria':['position tolerance and r_pos/s_pos','off-table/tipping research judgement','real-world calibration']}


def run_push_task(output,config=DEFAULT_CONFIG,robot=DEFAULT_ROBOT,dt_override=None):
    config=Path(config).resolve();c=json.loads(config.read_text())
    if dt_override is not None:c['timestep_s']=dt_override
    validate_config(c)
    if mujoco.__version__!='3.13.0':raise RuntimeError('Requires existing MuJoCo 3.13.0')
    material=load_config(config.parent/c['scene_config']);material['timestep_s']=c['timestep_s']
    log=EpisodeLog(output);start=time.perf_counter();e=PushEvents();m=d=observer=None;steps=0;phase='setup';phase_end={};emitted=0
    maximum_pen=0.;max_outside=0;baseline_center=goal=contact_center=release_center=None;contact_command=contact_wrist=push_end_wrist=None;executed=0.
    summary={'task':'Push','status':'started','scope':'single engineering condition, research evaluation pending'}
    try:
        log.write_json('action.json',c);log.write_json('scene_config.json',material)
        log.write_json('provenance.json',{'run_id':log.path.name,'started_unix':time.time(),'python':sys.version,'executable':sys.executable,
            'host':platform.node(),'mujoco':mujoco.__version__,'randomness':'none','config_source':str(config),'config_source_sha256':sha256(config),
            'sources':{f.name:sha256(f) for f in [Path(__file__),ROOT/'push_observation.py',ROOT/'sim_observation.py',ROOT/'episode_log.py',ROOT/'push_development.py',ROOT/'build_piper_scene.py']},
            'robot_source_sha256':sha256(Path(robot)/'piper.xml')})
        scene=build_scene(robot,log.path/'scene_config.json',log.path/'scene.xml');m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(m,d)
        bid=lambda name:mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,name)
        gid=lambda name:mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name)
        wrist=bid('link6');pad=gid('link7_collision_0');table=gid('research_table')
        j7=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')];j8=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint8')]
        grip=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_ACTUATOR,'gripper');origin=d.xpos[wrist].copy();orientation=d.xmat[wrist].reshape(3,3).copy();home=d.qpos[:6].copy()
        dz=d.geom_xpos[table,2]+m.geom_size[table,2]+c['contact_height_ratio_H0']*material['block_height_m']-d.geom_xpos[pad,2]
        start_x=c['approach_start_wrist_x_offset_m'];furthest=start_x+c['approach_limit_m']+c['push_command_distance_m']
        start_q=solve_offset(m,home,origin,orientation,start_x,dz)
        offsets=np.linspace(start_x,furthest,math.ceil((furthest-start_x)/.001)+1)
        poses=np.array([solve_offset(m,home,origin,orientation,float(x),dz) for x in offsets])
        # Same legacy initial preparation, before any physics stepping.
        d.qpos[:6]=start_q;d.qpos[j7]=0;d.qpos[j8]=0;d.ctrl[:6]=start_q;d.ctrl[grip]=0;mujoco.mj_forward(m,d)
        observer=PushObserver(m,d);dt=m.opt.timestep;stride=max(1,round(c['detail_period_s']/dt));command_x=start_x
        mask=mujoco.mjtState.mjSTATE_INTEGRATION
        def save_state(name):
            state=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,state,mask)
            np.savez_compressed(log.path/name,integration=state,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
        save_state('initial_state.npz')
        log.write_json('model.json',{'scene_sha256':sha256(scene),'nq':m.nq,'nflexvert':m.nflexvert,'dt':dt,
            'integrator':int(m.opt.integrator),'solver':int(m.opt.solver),'impratio':m.opt.impratio,'iterations':m.opt.iterations,
            'tolerance':m.opt.tolerance,'noslip_iterations':m.opt.noslip_iterations,'mass_kg':float(observer.mass.sum()),
            'flex_damping':m.flex_damping.tolist(),'pad_friction':m.geom_friction[observer.pads].tolist(),
            'pad_solref':m.geom_solref[observer.pads].tolist(),'pad_solimp':m.geom_solimp[observer.pads].tolist(),
            'eq_solref':m.eq_solref.tolist(),'eq_solimp':m.eq_solimp.tolist(),'actuator_gainprm':m.actuator_gainprm.tolist(),
            'actuator_biasprm':m.actuator_biasprm.tolist(),'actuator_forcerange':m.actuator_forcerange.tolist(),'actuator_ctrlrange':m.actuator_ctrlrange.tolist()})
        def transition(name):
            nonlocal phase
            phase=name;log.event({'type':'phase_enter','phase':name,'time_s':float(d.time)})
        def record(state,before=None,valid=True):
            row,arrays,contacts=observer.detailed(d,state,phase,before,valid)
            row.update(command_wrist_x_m=float(origin[0]+command_x),command_contact_distance_m=float(command_x-contact_command) if contact_command is not None else None,
                actual_wrist_x_m=float(observer.s.xpos[wrist,0]),target_x_m=float(goal[0]) if goal is not None else None,target_y_m=float(goal[1]) if goal is not None else None)
            log.frame(row,arrays,contacts);phase_end[phase]=row
            if row['inverted_tetrahedra']:raise FloatingPointError('Observed inverted tetrahedra')
        def step(dx,last=False):
            nonlocal command_x,steps,emitted,maximum_pen,max_outside,release_center
            command_x=dx;alpha=(dx-start_x)/(furthest-start_x)*(len(poses)-1);index=min(max(int(alpha),0),len(poses)-2);blend=min(max(alpha-index,0.),1.)
            d.ctrl[:6]=poses[index]*(1-blend)+poses[index+1]*blend
            before=d.qvel[-m.nflexvert*3:].reshape(-1,3).copy();previous_time=d.time;mujoco.mj_step(m,d);steps+=1
            if not np.isfinite(d.qpos).all() or not np.isfinite(d.qvel).all():raise FloatingPointError('Nonfinite integration state')
            if d.time<=previous_time:raise FloatingPointError('Simulation clock reset/nonmonotonic')
            if d.ncon:maximum_pen=max(maximum_pen,float(-d.contact.dist.min()))
            state=observer.state(d)
            if not np.isfinite(state['center']).all() or not math.isfinite(state['height_m']):raise FloatingPointError('Nonfinite observation')
            if state['warning_total']:raise FloatingPointError('MuJoCo solver/integration warning')
            max_outside=max(max_outside,state['outside_vertices'])
            previous_release=e.release_s;e.observe(float(d.time),phase,state['tool_contacts'],state['other_robot_contacts'])
            if previous_release is None and e.release_s is not None:release_center=state['center'].copy()
            changed=len(e.events)!=emitted
            for event in e.events[emitted:]:log.event(event)
            emitted=len(e.events)
            if steps%stride==0 or last or changed:record(state,before)
            return state
        def capture_end():record(observer.state(d))
        transition('initial');record(observer.state(d),valid=False)
        transition('settle');n=round(c['settle_s']/dt)
        for i in range(n):step(start_x,i==n-1)
        baseline_center=observer.state(d)['center'].copy();goal=baseline_center[:2]+[c['target_translation_m'],0.]
        transition('approach');n=max(1,round(c['approach_limit_m']/c['approach_speed_m_s']/dt))
        for i in range(n):
            state=step(start_x+c['approach_limit_m']*(i+1)/n,i==n-1)
            if e.first_contact_s is not None:
                contact_command=command_x;contact_wrist=float(observer.s.xpos[wrist,0]);contact_center=state['center'].copy();capture_end();break
        if e.first_contact_s is not None:
            transition('push');n=max(1,round(c['push_command_distance_m']/c['push_speed_m_s']/dt))
            for i in range(n):
                executed=c['push_command_distance_m']*(i+1)/n;step(contact_command+executed,i==n-1)
                if e.premature:break
            push_end_wrist=float(observer.s.xpos[wrist,0]);capture_end()
            if e.release_s is None:
                transition('release');n=max(1,round(c['release_retract_m']/c['release_speed_m_s']/dt))
                for i in range(n):
                    step(contact_command+executed-c['release_retract_m']*(i+1)/n,i==n-1)
                    if e.release_s is not None:break
                capture_end()
            if e.release_s is not None:
                transition('post_release');fixed=command_x;n=round(c['post_release_observation_s']/dt)
                for i in range(n):step(fixed,i==n-1)
        transition('done');final=observer.state(d);record(final)
        summary.update(status='completed',settled_center_m=baseline_center.tolist(),fixed_goal_xy_m=goal.tolist(),
            first_contact_center_m=contact_center.tolist() if contact_center is not None else None,
            release_center_m=release_center.tolist() if release_center is not None else None,final_center_m=final['center'].tolist(),
            planned_push_command_m=c['push_command_distance_m'],executed_push_command_m=executed,
            actual_wrist_push_travel_m=push_end_wrist-contact_wrist if push_end_wrist is not None else None,
            object_displacement_m=(final['center']-baseline_center).tolist(),
            target_planar_error_raw_m=float(np.linalg.norm(final['center'][:2]-goal)),
            post_release_displacement_m=(final['center']-release_center).tolist() if release_center is not None else None,
            post_release_elapsed_s=float(d.time-e.release_s) if e.release_s is not None else None)
    except Exception as exc:
        status='numerical_invalid' if isinstance(exc,(FloatingPointError,mujoco.FatalError)) else 'execution_error'
        summary.update(status=status,error=repr(exc),traceback=traceback.format_exc());log.event({'type':status,'phase':phase,'time_s':float(d.time) if d is not None else None,'error':repr(exc)})
    finally:
        summary.update(e.finish());summary.update(steps=steps,phase_end=phase_end,wall_seconds_excluding_archive=time.perf_counter()-start,
            simulated_seconds=float(d.time) if d is not None else 0.,max_applied_penetration_m=maximum_pen,max_outside_table_vertices=max_outside)
        if summary['status']!='completed':summary.update(engineering_result=summary['status'],post_release_valid=False)
        summary['qualified_target_error_m']=summary.get('target_planar_error_raw_m') if summary['post_release_valid'] and summary['status']=='completed' else None
        if d is not None:
            summary['warning_counters']=d.warning.number.tolist()
            state=np.empty(mujoco.mj_stateSize(m,mujoco.mjtState.mjSTATE_INTEGRATION));mujoco.mj_getState(m,d,state,mujoco.mjtState.mjSTATE_INTEGRATION)
            np.savez_compressed(log.path/'final_state.npz',integration=state,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
        log.close(summary)
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--config',type=Path,default=DEFAULT_CONFIG);p.add_argument('--dt',type=float,choices=[.0005,.00025]);a=p.parse_args()
    r=run_push_task(a.output,a.config,dt_override=a.dt)
    print(json.dumps({k:r.get(k) for k in ['status','engineering_result','object_displacement_m','target_planar_error_raw_m','release_s','post_release_elapsed_s']}))
    return int(r['status']!='completed')


if __name__=='__main__':
    from research_tasks import main as research_main
    raise SystemExit(research_main('push'))
