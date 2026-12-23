"""Bounded position-servo Insertion engineering baseline. No research score."""
import argparse,json,math,platform,sys,time,traceback
from pathlib import Path
import mujoco
import numpy as np
from build_piper_scene import ROOT,DEFAULT_ROBOT,load_config
from insertion_scene import build_insertion_scene
from insertion_preflight import make_path,geometry_gate
from insertion_observation import InsertionObserver
from episode_log import EpisodeLog,sha256

DEFAULT_CONFIG=ROOT/'config/insertion_development.json'


def validate_config(c):
    if c.get('timestep_s') not in [.0005,.00025]:raise ValueError('Approved dt .5/.25ms only')
    for key,value in [('target_depth_m',.015),('insertion_speed_m_s',.01),('closing_gap_speed_m_s',.01)]:
        if not math.isfinite(c.get(key,float('nan'))) or abs(c[key]-value)>1e-12:raise ValueError('Fixed protocol: '+key)
    for key in ['final_gap_m','transfer_speed_m_s','entry_clearance_m','settle_s','grasp_settle_s','terminal_observe_s','detail_period_s']:
        if not isinstance(c.get(key),(int,float)) or not math.isfinite(c[key]) or c[key]<=0:raise ValueError(key)
    if not .7<=c.get('grasp_height_ratio_H0',0)<=.85:raise ValueError('Provisional grasp height')
    f=c['fixture']
    for key in ['gap_m','length_m','wall_thickness_m','cavity_depth_m']:
        if not math.isfinite(f[key]) or f[key]<=0:raise ValueError(key)
    if not np.isfinite(f['mouth_world_m']).all():raise ValueError('mouth')
    if f['cavity_depth_m']<=c['target_depth_m']:raise ValueError('Floor would determine target depth')


class InsertionEvents:
    def __init__(self,target):self.target=target;self.target_s=None;self.contact_absent=None;self.events=[];self.previous=None
    def observe(self,t,phase,leading,inside,tool,interference):
        key=(bool(tool),bool(interference))
        if key!=self.previous:self.events.append({'type':'contact_state','time_s':t,'phase':phase,'tool_contact_present':bool(tool),'robot_fixture_present':bool(interference)});self.previous=key
        if phase=='insert' and inside is not None and inside>=self.target and self.target_s is None:
            self.target_s=t;self.events.append({'type':'inside_leading_target_crossing_raw','time_s':t})
        if interference:return 'robot_fixture_interference_raw'
        if phase in ['transfer_up','transfer_over','insert','terminal_observe'] and not tool:
            if self.contact_absent is None:self.contact_absent=t
            return 'tool_contact_absent_raw'
        return None
    def finish(self):
        return {'inside_leading_target_crossing_s':self.target_s,'contact_absent_first_s':self.contact_absent,
                'research_success':None,'J_Insertion':None,'pending_criteria':['depth/pose/deformation tolerance','grasp-loss classification','effort control and real calibration']}


class PhysicalStop(Exception):pass


def finite_time(d):
    if d is None:return None
    return float(d.time) if math.isfinite(d.time) else None


def run_insertion(output,config=DEFAULT_CONFIG,dt_override=None,gap_override=None):
    config=Path(config).resolve();c=json.loads(config.read_text())
    if dt_override is not None:c['timestep_s']=dt_override
    if gap_override is not None:c['fixture']['gap_m']=gap_override
    validate_config(c)
    if mujoco.__version__!='3.13.0':raise RuntimeError('Keep existing MuJoCo3.13.0')
    log=EpisodeLog(output);start=time.perf_counter();m=d=observer=None;steps=0;phase='setup';phase_end={};maxpen=0.;emitted=0;command=np.zeros(3)
    events=InsertionEvents(c['target_depth_m']);summary={'task':'Insertion','status':'started','control_mode':'unchanged position servo engineering baseline','engineering_result':'not_started'}
    try:
        material=load_config(ROOT/'config/push_scene_development.json');material['timestep_s']=c['timestep_s']
        log.write_json('action.json',c);log.write_json('scene_config.json',material)
        sources=[Path(__file__),ROOT/'insertion_scene.py',ROOT/'insertion_preflight.py',ROOT/'insertion_geometry.py',ROOT/'insertion_observation.py',ROOT/'push_observation.py',ROOT/'sim_observation.py',ROOT/'episode_log.py',ROOT/'push_development.py',ROOT/'build_piper_scene.py']
        log.write_json('provenance.json',{'run_id':log.path.name,'python':sys.version,'executable':sys.executable,'mujoco':mujoco.__version__,'host':platform.node(),'started_unix':time.time(),'randomness':'none','config_source_sha256':sha256(config),'sources':{x.name:sha256(x) for x in sources},'robot_source_sha256':sha256(DEFAULT_ROBOT/'piper.xml'),'coordinates':{'slot':'world-aligned x length, y gap, z upward; origin at mouth','depth':'mouth_z - lowest flex NODE z, only inside-aperture node variant can trigger raw crossing; collision envelope variant adds flex radius','state':'current t','applied_forces':'previous step t-dt','units':'m,s,N,rad; actuator outputs are simulator units'}})
        scene=build_insertion_scene(DEFAULT_ROBOT,log.path/'scene_config.json',c['fixture'],log.path/'scene.xml');m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(m,d)
        path,origin,orientation=make_path(m,d,c)
        scratch=mujoco.MjData(m);mujoco.mj_copyData(scratch,m,d);gate=geometry_gate(m,scratch,c,path);log.write_json('geometry_gate.json',gate);log.write_json('command_path.json',path)
        if not gate['pass']:
            summary.update(status='geometry_blocked',engineering_result='planned_robot_fixture_interference' if gate['first_collision'] else 'ik_path_invalid')
            log.event({'type':'geometry_blocked','physics_steps':0,'evidence':gate})
        else:
            observer=InsertionObserver(m,d,c['fixture']);dt=m.opt.timestep;stride=max(1,round(c['detail_period_s']/dt));gap=float(d.qpos[observer.j7]-d.qpos[observer.j8]);home=d.qpos[:6].copy();command=origin.copy()
            log.write_json('model.json',{'dt':dt,'integrator':int(m.opt.integrator),'solver':int(m.opt.solver),'impratio':m.opt.impratio,'iterations':m.opt.iterations,'tolerance':m.opt.tolerance,'nflexvert':m.nflexvert,'mass_kg':float(observer.mass.sum()),'flex_radius_m':m.flex_radius.tolist(),'scene_sha256':sha256(scene),'friction':m.geom_friction.tolist(),'solref':m.geom_solref.tolist(),'solimp':m.geom_solimp.tolist(),'actuator_gainprm':m.actuator_gainprm.tolist(),'actuator_biasprm':m.actuator_biasprm.tolist(),'actuator_forcerange':m.actuator_forcerange.tolist(),'eq_solref':m.eq_solref.tolist(),'eq_solimp':m.eq_solimp.tolist()})
            def save_state(name):
                mask=mujoco.mjtState.mjSTATE_INTEGRATION;a=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,a,mask)
                np.savez_compressed(log.path/name,integration=a,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
            save_state('initial_state.npz')
            def transition(name):
                nonlocal phase
                phase=name;log.event({'type':'phase_enter','phase':phase,'time_s':float(d.time)})
            def record(state,before=None,valid=True):
                row,arrays,contacts=observer.detailed(d,state,phase,before,valid)
                for i,axis in enumerate('xyz'):row['command_wrist_'+axis+'_m']=float(command[i]);row['actual_wrist_'+axis+'_m']=float(observer.s.xpos[observer.wrist,i])
                log.frame(row,arrays,contacts);phase_end[phase]=row
                if row['inverted_tetrahedra']:raise FloatingPointError('Observed inverted tetrahedron')
            def step(q,g,target,last=False):
                nonlocal command,steps,maxpen,emitted
                command=np.asarray(target);d.ctrl[:6]=q;d.ctrl[observer.grip]=g/2
                before=d.qvel[-m.nflexvert*3:].reshape(-1,3).copy();prev=d.time;mujoco.mj_step(m,d);steps+=1
                if not np.isfinite(d.qpos).all() or not np.isfinite(d.qvel).all() or not math.isfinite(d.time) or d.time<=prev:raise FloatingPointError('Invalid integration state/clock')
                if d.warning.number.sum():raise FloatingPointError('MuJoCo warning')
                if d.ncon:maxpen=max(maxpen,float(-d.contact.dist.min()))
                state=observer.state(d)
                if not np.isfinite(state['center']).all():raise FloatingPointError('Nonfinite geometry')
                stop=events.observe(float(d.time),phase,state['leading_depth_m'],state['inside_leading_depth_m'],state['tool_contacts'],state['robot_fixture_contacts'])
                changed=len(events.events)!=emitted
                for event in events.events[emitted:]:log.event(event)
                emitted=len(events.events)
                if steps%stride==0 or last or changed or stop:record(state,before)
                if stop:raise PhysicalStop(stop)
                return state
            def hold(q,g,seconds,name):
                transition(name);n=max(1,round(seconds/dt))
                for i in range(n):step(q,g,command,i==n-1)
            def segment(seg):
                transition(seg['phase']);samples=seg['samples'];speed=c['insertion_speed_m_s'] if phase=='insert' else c['transfer_speed_m_s'];n=max(1,round(seg['distance_m']/speed/dt))
                for i in range(n):
                    f=(i+1)/n*(len(samples)-1);j=min(int(f),len(samples)-2) if len(samples)>1 else 0;w=f-j
                    a=samples[j];b=samples[min(j+1,len(samples)-1)]
                    step(np.array(a['q'])*(1-w)+np.array(b['q'])*w,c['final_gap_m'] if phase!='approach' else gap,np.array(a['target'])*(1-w)+np.array(b['target'])*w,i==n-1)
            transition('initial');record(observer.state(d),valid=False)
            hold(home,gap,c['settle_s'],'initial_settle');segment(path[0]);grasp_q=np.array(path[0]['samples'][-1]['q'])
            transition('close');n=max(1,round((gap-c['final_gap_m'])/c['closing_gap_speed_m_s']/dt))
            for i in range(n):step(grasp_q,gap+(c['final_gap_m']-gap)*(i+1)/n,command,i==n-1)
            hold(grasp_q,c['final_gap_m'],c['grasp_settle_s'],'grasp_settle')
            state=observer.state(d)
            if not all(state['counts']):raise PhysicalStop('bilateral_contact_not_established_raw')
            for seg in path[1:]:segment(seg)
            hold(np.array(path[-1]['samples'][-1]['q']),c['final_gap_m'],c['terminal_observe_s'],'terminal_observe')
            transition('done');record(observer.state(d));save_state('final_state.npz')
            summary.update(status='completed',engineering_result='inside_leading_depth_reached_raw' if events.target_s is not None else 'command_path_completed_depth_not_reached')
    except PhysicalStop as exc:
        summary.update(status='physical_stop',engineering_result=str(exc));log.event({'type':'physical_stop','phase':phase,'time_s':float(d.time),'reason':str(exc)})
    except Exception as exc:
        summary.update(status='numerical_invalid' if isinstance(exc,(FloatingPointError,mujoco.FatalError)) else 'execution_error',engineering_result='error',error=repr(exc),traceback=traceback.format_exc())
        log.event({'type':summary['status'],'phase':phase,'time_s':finite_time(d),'error':repr(exc)})
    finally:
        summary.update(events.finish());summary.update(steps=steps,phase_end=phase_end,simulated_seconds=finite_time(d),max_applied_penetration_m=maxpen,wall_seconds_excluding_archive=time.perf_counter()-start)
        if d is not None:
            summary['warning_counters']=d.warning.number.tolist()
            # Always preserve even physical/numerical stop integration state.
            if not (log.path/'final_state.npz').exists():
                try:
                    mask=mujoco.mjtState.mjSTATE_INTEGRATION;a=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,a,mask);np.savez_compressed(log.path/'final_state.npz',integration=a,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
                except Exception as archive_error:summary['state_archive_error']=repr(archive_error)
        log.close(summary)
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--config',type=Path,default=DEFAULT_CONFIG);p.add_argument('--dt',type=float,choices=[.0005,.00025]);p.add_argument('--gap',type=float);a=p.parse_args()
    s=run_insertion(a.output,a.config,a.dt,a.gap);print(json.dumps({k:s.get(k) for k in ['status','engineering_result','steps','simulated_seconds']}))
    return int(s['status'] in ['execution_error','numerical_invalid'])

if __name__=='__main__':raise SystemExit(main())
