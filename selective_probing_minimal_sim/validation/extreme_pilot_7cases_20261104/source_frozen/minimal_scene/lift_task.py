"""Bounded CPU Lift development task; records failure without tuning physics.

Run: python -B minimal_scene/lift_task.py --output NEW_UNIQUE_DIRECTORY
Final research success, tolerance, force calibration and score remain unspecified.
"""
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
from build_piper_scene import ROOT, DEFAULT_ROBOT, build_scene, load_config
from grasp_development import solve_vertical_pose
from sim_observation import FlexObserver
from episode_log import EpisodeLog, sha256

DEFAULT_CONFIG=ROOT/'config/lift_development.json'


def validate_config(c):
    if c.get('timestep_s') not in (.0005,.00025):raise ValueError('Only approved 0.5/0.25 ms comparison supported')
    for name in ['closing_gap_speed_m_s','approach_speed_m_s','lift_speed_m_s','max_lift_command_m','target_bottom_m','hold_s','initial_settle_s','grasp_settle_s','detail_period_s']:
        value=c.get(name)
        if not isinstance(value,(float,int)) or not math.isfinite(value) or value<=0:raise ValueError(f'Invalid {name}')
    if not .8<=c.get('final_gap_ratio_W0',0)<=1 or not .3<=c.get('grasp_height_ratio_H0',0)<=.7:raise ValueError('Outside legacy development motion envelope')


class LiftEvents:
    """Raw observations, not approved research classification thresholds."""
    def __init__(self,target):
        self.target=target;self.target_in_rise_s=None;self.late=None;self.hold_below=0;self.hold_samples=0
        self.absences=[];self.absence_start=None;self.previous_contact=None;self.last_time=0.;self.events=[]

    def observe(self,t,height,phase,bilateral):
        self.last_time=t
        if phase=='rise' and height>=self.target and self.target_in_rise_s is None:
            self.target_in_rise_s=t;self.events.append({'type':'target_crossed_in_rise_raw','time_s':t,'height_m':height})
        if phase=='observe_failure' and height>=self.target and self.late is None:
            self.late=t;self.events.append({'type':'late_target_crossing_raw','time_s':t,'height_m':height})
        if phase=='hold':
            self.hold_samples+=1
            if height<self.target:
                self.hold_below+=1
                if self.hold_below==1:self.events.append({'type':'height_below_target_raw','time_s':t,'height_m':height})
        if bilateral!=self.previous_contact:
            self.events.append({'type':'bilateral_contact_state','time_s':t,'present':bool(bilateral),'phase':phase});self.previous_contact=bilateral
        if phase in ['grasp_settle','rise','hold','observe_failure']:
            if not bilateral and self.absence_start is None:self.absence_start=t
            if bilateral and self.absence_start is not None:
                self.absences.append([self.absence_start,t]);self.absence_start=None

    def finish(self):
        result=('target_not_reached' if self.target_in_rise_s is None else
                'incomplete' if not self.hold_samples else 'height_not_maintained_raw' if self.hold_below else 'target_held_raw')
        return {'engineering_result':result,'target_in_rise_s':self.target_in_rise_s,'late_target_crossing_s':self.late,
                'hold_samples':self.hold_samples,'hold_samples_below_target_raw':self.hold_below,
                'bilateral_contact_absence_intervals':self.absences+([[self.absence_start,None]] if self.absence_start is not None else []),
                'research_success':None,'grasp_loss_confirmed':None,'J_Lift':None,
                'pending_criteria':['height tolerance/hysteresis','sustained contact-loss and slip criteria','research success and score']}


def run_lift(output,config=DEFAULT_CONFIG,robot=DEFAULT_ROBOT,dt_override=None):
    config=Path(config).resolve();c=json.loads(config.read_text())
    if dt_override is not None:c['timestep_s']=dt_override
    validate_config(c)
    if mujoco.__version__!='3.13.0':raise RuntimeError('Requires unchanged MuJoCo 3.13.0 environment')
    scene_config=config.parent/c['scene_config'];material=load_config(scene_config);material['timestep_s']=c['timestep_s']
    log=EpisodeLog(output);start=time.perf_counter();events=LiftEvents(c['target_bottom_m']);steps=0;phase='setup';phase_end={};allstep_max_pen=0.;min_height=None;max_height=None;m=None;d=None;observer=None;emitted=0
    summary={'task':'Lift','status':'started','scope':'single engineering condition, no final research assessment'}
    try:
        log.write_json('action.json',c);log.write_json('scene_config.json',material)
        log.write_json('provenance.json',{'python':sys.version,'executable':sys.executable,'host':platform.node(),'mujoco':mujoco.__version__,
            'randomness':'none','action_source':str(config),'action_source_sha256':sha256(config),
            'sources':{f.name:sha256(f) for f in [Path(__file__),ROOT/'sim_observation.py',ROOT/'episode_log.py',ROOT/'grasp_development.py',ROOT/'build_piper_scene.py']},
            'robot_source_sha256':sha256(Path(robot)/'piper.xml'),'coordinate_conventions':{'state':'current post-step geometry','forces':'applied pre-step geometry','object_orientation':'material-correspondence rigid fit, with residual'}})
        scene=build_scene(robot,log.path/'scene_config.json',log.path/'scene.xml');m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(m,d)
        observer=FlexObserver(m,d);dt=m.opt.timestep;stride=max(1,round(c['detail_period_s']/dt))
        log.write_json('model.json',{'scene_sha256':sha256(scene),'nq':m.nq,'nflexvert':m.nflexvert,'dt':dt,'integrator':int(m.opt.integrator),'solver':int(m.opt.solver),
            'impratio':m.opt.impratio,'iterations':m.opt.iterations,'tolerance':m.opt.tolerance,'noslip_iterations':m.opt.noslip_iterations,
            'mass_kg':float(observer.mass.sum()),'flex_radius_m':m.flex_radius.tolist(),'flex_damping':m.flex_damping.tolist(),
            'pad_solref':m.geom_solref[observer.pads].tolist(),'pad_solimp':m.geom_solimp[observer.pads].tolist(),'pad_friction':m.geom_friction[observer.pads].tolist(),
            'eq_solref':m.eq_solref.tolist(),'eq_solimp':m.eq_solimp.tolist(),'actuator_gainprm':m.actuator_gainprm.tolist(),
            'actuator_biasprm':m.actuator_biasprm.tolist(),'actuator_forcerange':m.actuator_forcerange.tolist(),'actuator_ctrlrange':m.actuator_ctrlrange.tolist()})
        mask=mujoco.mjtState.mjSTATE_INTEGRATION;initial=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,initial,mask)
        np.savez_compressed(log.path/'initial_state.npz',integration=initial,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time,reference_vertices=observer.reference)
        home=d.qpos[:6].copy();origin=d.xpos[observer.wrist].copy();orientation=d.xmat[observer.wrist].reshape(3,3).copy()
        table=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'research_table');top=d.geom_xpos[table,2]+m.geom_size[table,2]
        offset=top+c['grasp_height_ratio_H0']*material['block_height_m']-d.geom_xpos[observer.pads[0],2]
        prepose=solve_vertical_pose(m,home,origin,orientation,offset)
        samples=np.linspace(0,c['max_lift_command_m'],101)
        poses=np.array([solve_vertical_pose(m,prepose,origin+np.array([0,0,offset]),orientation,float(z)) for z in samples])
        opening=float(d.qpos[observer.j7]-d.qpos[observer.j8]);gap=c['final_gap_ratio_W0']*material['block_depth_m']
        if gap>=opening:raise ValueError('Final gap must be below opening')
        def transition(name):
            nonlocal phase
            phase=name;log.event({'type':'phase_enter','phase':phase,'time_s':float(d.time)})
        def record(state,before=None,valid=True):
            row,arrays,contacts=observer.detailed(d,state,phase,before,valid);log.frame(row,arrays,contacts);phase_end[phase]=row
            if row['inverted_tetrahedra']:raise FloatingPointError('Observed inverted tetrahedra')
        def advance(q,g,last=False):
            nonlocal steps,emitted,allstep_max_pen,min_height,max_height
            d.ctrl[:6]=q;d.ctrl[observer.grip]=g/2
            before=d.qvel[-m.nflexvert*3:].reshape(-1,3).copy();previous_time=d.time;mujoco.mj_step(m,d);steps+=1
            if not np.isfinite(d.qpos).all() or not np.isfinite(d.qvel).all():raise FloatingPointError('Nonfinite integration state')
            if d.time<=previous_time:raise FloatingPointError('Simulation time reset/nonmonotonic')
            if d.ncon:allstep_max_pen=max(allstep_max_pen,float(-d.contact.dist.min()))
            state=observer.state(d)
            if not np.isfinite(state['height_m']):raise FloatingPointError('Nonfinite geometry')
            min_height=state['height_m'] if min_height is None else min(min_height,state['height_m'])
            max_height=state['height_m'] if max_height is None else max(max_height,state['height_m'])
            events.observe(float(d.time),state['height_m'],phase,all(state['counts']))
            changed=len(events.events)!=emitted
            for event in events.events[emitted:]:log.event(event)
            emitted=len(events.events)
            if steps%stride==0 or last or changed:record(state,before)
            if state['warning_total']:raise FloatingPointError('MuJoCo solver/integration warning; see warning counters')
            return state
        transition('initial');record(observer.state(d),valid=False)
        transition('initial_settle')
        n=round(c['initial_settle_s']/dt)
        for i in range(n):advance(home,opening,i==n-1)
        transition('approach');n=max(1,round(abs(offset)/c['approach_speed_m_s']/dt))
        for i in range(n):advance(home+(prepose-home)*(i+1)/n,opening,i==n-1)
        transition('close');n=round((opening-gap)/c['closing_gap_speed_m_s']/dt)
        for i in range(n):advance(prepose,opening+(gap-opening)*(i+1)/n,i==n-1)
        transition('grasp_settle');n=round(c['grasp_settle_s']/dt)
        for i in range(n):advance(prepose,gap,i==n-1)
        transition('rise');n=round(c['max_lift_command_m']/c['lift_speed_m_s']/dt);last_q=prepose
        for i in range(n):
            alpha=(i+1)/n*100;k=min(int(alpha),99);last_q=poses[k]*(1-(alpha-k))+poses[k+1]*(alpha-k)
            advance(last_q,gap,i==n-1)
            if events.target_in_rise_s is not None:break
        if phase not in phase_end or phase_end[phase]['time_state_s']!=d.time:record(observer.state(d))
        transition('hold' if events.target_in_rise_s is not None else 'observe_failure');n=round(c['hold_s']/dt)
        for i in range(n):advance(last_q,gap,i==n-1)
        transition('done');record(observer.state(d))
        summary['status']='completed'
    except Exception as exc:
        summary.update(status='numerical_invalid' if isinstance(exc,FloatingPointError) else 'execution_error',error=repr(exc),traceback=traceback.format_exc())
        log.event({'type':summary['status'],'phase':phase,'time_s':float(d.time) if d is not None else None,'error':repr(exc)})
    finally:
        summary.update(events.finish());summary.update(steps=steps,phase_end=phase_end,wall_seconds=time.perf_counter()-start,
            simulated_seconds=float(d.time) if d is not None else 0.,max_applied_penetration_m=allstep_max_pen,
            minimum_bottom_m=min_height,maximum_bottom_m=max_height,research_success=None,J_Lift=None)
        if summary['status']!='completed':summary['engineering_result']=summary['status']
        if d is not None:
            summary['warning_counters']=d.warning.number.tolist()
            mask=mujoco.mjtState.mjSTATE_INTEGRATION;state=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,state,mask)
            np.savez_compressed(log.path/'final_state.npz',integration=state,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
        log.close(summary)
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--config',type=Path,default=DEFAULT_CONFIG);p.add_argument('--dt',type=float,choices=[.0005,.00025])
    args=p.parse_args();r=run_lift(args.output,args.config,dt_override=args.dt)
    print(json.dumps({k:r[k] for k in ['status','engineering_result','simulated_seconds','maximum_bottom_m','wall_seconds']}))
    return int(r['status']!='completed')


if __name__=='__main__':
    # Public CLI now executes the approved B3–B5 research path. Above helpers
    # remain for archived diagnostic contracts, not the active research CLI.
    from research_tasks import main as research_main
    raise SystemExit(research_main('lift'))
