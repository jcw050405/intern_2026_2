"""Original three-action grasp/transport/vertical insertion, unchanged physics."""
import argparse,json,math,sys,time,platform,traceback
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import mujoco
from build_piper_scene import ROOT,DEFAULT_ROBOT,load_config
from insertion_scene import build_insertion_scene
from episode_log import EpisodeLog,sha256
from grasp_insertion_geometry import validate_action,action_gap,grasp_target,nominal_path,pose_segment,axis_rotation,collision_gate,clear_above_mouth,tilt_target
from grasp_insertion_observation import GraspInsertionObserver

DEFAULT_CONFIG=ROOT/'config/grasp_insertion_development.json'


def apply_contact_diagnostic(scene,time_constant):
    if time_constant!=.005:raise ValueError('Only explicitly logged .005s comparison supported')
    tree=ET.parse(scene)
    for geom in tree.getroot().findall('.//geom'):
        if (geom.get('name') or '').startswith(('link7_collision_','link8_collision_')):geom.set('solref',f'{time_constant} 1')
    tree.write(scene,encoding='unicode',xml_declaration=True)


def apply_slot_diagnostic(scene,time_constant):
    if time_constant!=.005:raise ValueError('Only isolated .005s comparison supported')
    tree=ET.parse(scene)
    for geom in tree.getroot().findall('.//geom'):
        if (geom.get('name') or '').startswith('insertion_'):geom.set('solref',f'{time_constant} 1')
    tree.write(scene,encoding='unicode',xml_declaration=True)


class PhysicalStop(Exception):pass


class GraspEvents:
    def __init__(self,target):self.target=target;self.target_time=None;self.target_phase=None;self.previous=None;self.events=[]
    def observe(self,t,phase,depth,tool,interference,finger_counts=None,table=0):
        state=(bool(tool),bool(interference))
        if state!=self.previous:self.events.append({'type':'contact_state','time_s':t,'phase':phase,'tool':bool(tool),'robot_fixture':bool(interference)});self.previous=state
        if phase in ['insert','terminal_hold'] and depth is not None and depth>=self.target and self.target_time is None:
            self.target_time=t;self.target_phase=phase;self.events.append({'type':'inside_leading_depth_target_raw','time_s':t,'phase':phase,'depth_m':depth})
        if interference:return 'robot_fixture_interference_raw'
        if table:return 'robot_table_interference_raw'
        if phase in ['lift','transport','tilt','align','insert','terminal_hold','transport_hold'] and not tool:return 'tool_contact_absent_raw'
        if phase in ['lift','transport','tilt','align','insert','terminal_hold','transport_hold'] and finger_counts is not None and not all(finger_counts):return 'bilateral_contact_absent_raw'
        return None
    def finish(self):return {'inside_leading_target_crossing_s':self.target_time,'target_crossing_phase':self.target_phase,'research_success':None,'J_Insertion':None,'physical_validity':'pending penetration/convergence/real-world calibration; raw target crossing is not research success'}


def finite_time(d):return float(d.time) if d is not None and math.isfinite(d.time) else None


def validate_config(c):
    validate_action(c)
    if c['timestep_s'] not in [.0005,.00025]:raise ValueError('Approved comparison dt')
    for k,value in [('target_depth_m',.015),('insertion_speed_m_s',.01),('closing_gap_speed_m_s',.01)]:
        if not math.isfinite(c[k]) or abs(c[k]-value)>1e-12:raise ValueError(k)
    for k in ['transport_speed_m_s','lift_command_m','settle_s','grasp_settle_s','terminal_hold_s','detail_period_s']:
        if not math.isfinite(c[k]) or c[k]<=0:raise ValueError(k)
    if not .0<c['fixture']['gap_m'] or c['fixture']['cavity_depth_m']<=c['target_depth_m']:raise ValueError('fixture')


def run_grasp_insertion(output,config=DEFAULT_CONFIG,dt_override=None,stop_after_transport=False):
    config=Path(config).resolve();c=json.loads(config.read_text())
    if dt_override is not None:c['timestep_s']=dt_override
    validate_config(c)
    if mujoco.__version__!='3.13.0':raise RuntimeError('Existing MuJoCo3.13.0 required')
    log=EpisodeLog(output);start=time.perf_counter();m=d=observer=None;phase='setup';steps=0;maxpen=0.;phase_end={};emitted=0;command=np.zeros(3)
    events=GraspEvents(c['target_depth_m']);summary={'task':'grasp-based Insertion','status':'started','engineering_result':'not_started','control_mode':'unchanged position servo; precompression is jaw-gap command'}
    try:
        material=load_config(ROOT/'config/push_scene_development.json');material['timestep_s']=c['timestep_s']
        if [material[k] for k in ['block_width_m','block_depth_m','block_height_m']]!=[.03,.03,.03]:raise ValueError('This baseline requires original30mm cube')
        log.write_json('action.json',c);log.write_json('scene_config.json',material)
        sources=['grasp_insertion_task.py','grasp_insertion_geometry.py','grasp_insertion_observation.py','insertion_observation.py','insertion_scene.py','sim_observation.py','push_observation.py','episode_log.py','build_piper_scene.py']
        log.write_json('provenance.json',{'run_id':log.path.name,'mujoco':mujoco.__version__,'python':sys.version,'executable':sys.executable,'host':platform.node(),'started_unix':time.time(),'randomness':'none','config_source_sha256':sha256(config),'sources':{f:sha256(ROOT/f) for f in sources},'robot_source_sha256':sha256(DEFAULT_ROBOT/'piper.xml'),'coordinate_definitions':{'slot':'world aligned x length/y gap/z up; mouth origin','depth':'mouth_z minus minimum flex-node z within finite aperture with radius margin; raw measure, not full-volume success','tilt':'right-handed about measured joint7 axis with positive world-y sign, applied about measured object center; nominal geometry uses world y','grasp_height':'command .03*ratio above settled object node bottom','precompression':'command .03*(1-fraction) gap, actual material compression logged separately','state':'t','applied_force':'t-dt','contact_height':'applied contact t-dt relative to pre-step node bottom','units':'m,s,N,rad/explicit deg'}})
        scene=build_insertion_scene(DEFAULT_ROBOT,log.path/'scene_config.json',c['fixture'],log.path/'scene.xml')
        if 'diagnostic_pad_time_constant_s' in c:
            apply_contact_diagnostic(scene,c['diagnostic_pad_time_constant_s'])
            log.event({'type':'diagnostic_contact_only','pad_solref_s':c['diagnostic_pad_time_constant_s'],'permanent_adoption':False,'note':'changes normal compliance and tangential regularization; not material elasticity or calibrated real-pad physics'})
        if 'diagnostic_slot_time_constant_s' in c:
            apply_slot_diagnostic(scene,c['diagnostic_slot_time_constant_s'])
            log.event({'type':'diagnostic_slot_contact_only','slot_solref_s':c['diagnostic_slot_time_constant_s'],'permanent_adoption':False})
        m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_fwdPosition(m,d)
        nominal=nominal_path(m,d,c);gate=collision_gate(m,d,nominal);log.write_json('nominal_path.json',nominal);log.write_json('geometry_gate.json',gate)
        if not gate['pass']:
            summary.update(status='geometry_blocked',engineering_result='nominal_kinematic_path_blocked')
        else:
            observer=GraspInsertionObserver(m,d,c);dt=m.opt.timestep;stride=max(1,round(c['detail_period_s']/dt));gap=action_gap(.03,c['precompression_fraction']);initialgap=float(d.qpos[6]-d.qpos[7]);qhold=d.qpos[:6].copy();bid=observer.wrist
            command=d.xpos[bid].copy()
            log.write_json('model.json',{'scene_sha256':sha256(scene),'dt':dt,'nflexvert':m.nflexvert,'mass_kg':float(observer.mass.sum()),'integrator':int(m.opt.integrator),'solver':int(m.opt.solver),'impratio':m.opt.impratio,'iterations':m.opt.iterations,'tolerance':m.opt.tolerance,'flex_radius_m':m.flex_radius.tolist(),'actuator_gainprm':m.actuator_gainprm.tolist(),'actuator_biasprm':m.actuator_biasprm.tolist(),'actuator_forcerange':m.actuator_forcerange.tolist(),'eq_solref':m.eq_solref.tolist(),'eq_solimp':m.eq_solimp.tolist(),'geom_friction':m.geom_friction.tolist(),'geom_solref':m.geom_solref.tolist(),'geom_solimp':m.geom_solimp.tolist()})
            def archive(name):
                mask=mujoco.mjtState.mjSTATE_INTEGRATION;a=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,a,mask);np.savez_compressed(log.path/name,integration=a,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time,reference_vertices=observer.reference)
            archive('initial_state.npz')
            def transition(name):
                nonlocal phase
                phase=name;log.event({'type':'phase_enter','phase':name,'time_s':finite_time(d)})
            def record(state,before=None,valid=True):
                row,arrays,contacts=observer.detailed(d,state,phase,before,valid)
                for k,axis in enumerate('xyz'):row['command_wrist_'+axis+'_m']=float(command[k]);row['actual_wrist_'+axis+'_m']=float(observer.s.xpos[bid,k])
                log.frame(row,arrays,contacts);phase_end[phase]=row
                if row['inverted_tetrahedra']:raise FloatingPointError('Observed inverted tetrahedron')
            def step(q,g,target,last=False):
                nonlocal command,steps,emitted,maxpen
                command=np.asarray(target);d.ctrl[:6]=q;d.ctrl[observer.grip]=g/2
                before=d.qvel[-m.nflexvert*3:].reshape(-1,3).copy();old=d.time;mujoco.mj_step(m,d);steps+=1
                if not math.isfinite(d.time) or d.time<=old or not np.isfinite(d.qpos).all() or not np.isfinite(d.qvel).all():raise FloatingPointError('Nonfinite or nonmonotonic integration state')
                if d.warning.number.sum():raise FloatingPointError('MuJoCo warning')
                if d.ncon:maxpen=max(maxpen,float(-d.contact.dist.min()))
                state=observer.state(d)
                if not np.isfinite(state['center']).all():raise FloatingPointError('Invalid current geometry')
                reason=events.observe(float(d.time),phase,state['inside_leading_depth_m'],state['tool_contacts'],state['robot_fixture_contacts'],state['counts'],state['robot_table_contacts'])
                changed=len(events.events)!=emitted
                for event in events.events[emitted:]:log.event(event)
                emitted=len(events.events)
                if steps%stride==0 or changed or last or reason:record(state,before)
                if reason:raise PhysicalStop(reason)
                return state
            def hold(q,g,seconds,name):
                transition(name);n=max(1,round(seconds/dt))
                for i in range(n):step(q,g,command,i==n-1)
            def move(target,Rtarget,name,g,can_stop_target=False):
                state=observer.state(d);p=observer.s.xpos[bid].copy();R=observer.s.xmat[bid].reshape(3,3).copy()
                seg=pose_segment(m,d.qpos[:6],p,R,np.asarray(target),np.asarray(Rtarget),g,name)
                gate=collision_gate(m,d,[seg]);log.event({'type':'actual_start_path_gate','phase':name,'time_s':float(d.time),'gate':gate})
                log.write_json('path_'+name+'.json',seg)
                if not gate['pass']:raise PhysicalStop('actual_path_geometry_blocked_'+name)
                transition(name);n=max(1,round(max(seg['distance_m']/(c['insertion_speed_m_s'] if name=='insert' else c['transport_speed_m_s']),seg['angle_rad']/math.radians(10))/dt));items=seg['items']
                for i in range(n):
                    alpha=(i+1)/n*(len(items)-1);j=min(int(alpha),len(items)-2);w=alpha-j;a=items[j];b=items[j+1]
                    step(np.array(a['q'])*(1-w)+np.array(b['q'])*w,g,np.array(a['p'])*(1-w)+np.array(b['p'])*w,i==n-1)
                    if can_stop_target and events.target_time is not None:break
                record(observer.state(d));return np.asarray(d.ctrl[:6]).copy()
            transition('initial');record(observer.state(d),valid=False)
            hold(qhold,initialgap,c['settle_s'],'settle');state=observer.state(d);bottom=state['height_m']+.35
            p=observer.s.xpos[bid].copy();R=observer.s.xmat[bid].reshape(3,3).copy()
            qhold=move(p+[0,0,c.get('preapproach_clearance_m',.02)],R,'preapproach_raise',initialgap)
            state=observer.state(d);bottom=state['height_m']+.35
            target,Rgrasp=grasp_target(m,d,state['center'],bottom,c['grasp_height_ratio_H0'],gap)
            qhold=move(target,Rgrasp,'approach',initialgap)
            transition('close');n=max(1,round((initialgap-gap)/c['closing_gap_speed_m_s']/dt))
            for i in range(n):step(qhold,initialgap+(gap-initialgap)*(i+1)/n,command,i==n-1)
            hold(qhold,gap,c['grasp_settle_s'],'grasp_settle');state=observer.state(d)
            if not all(state['counts']):raise PhysicalStop('bilateral_contact_not_established_raw')
            p=observer.s.xpos[bid].copy();qhold=move(p+[0,0,c['lift_command_m']],Rgrasp,'lift',gap)
            state=observer.state(d)
            if state['envelope_height_m']<=0:raise PhysicalStop('object_not_clear_of_table_after_lift')
            if not clear_above_mouth(observer.s.flexvert_xpos,c['fixture']['mouth_world_m'][2],m.flex_radius[0]):raise PhysicalStop('object_not_clear_of_mouth_before_transport')
            p=observer.s.xpos[bid].copy();mouth=np.array(c['fixture']['mouth_world_m']);shift=mouth[:2]-state['center'][:2]
            qhold=move(p+[shift[0],shift[1],0],Rgrasp,'transport',gap)
            state=observer.state(d)
            if not clear_above_mouth(observer.s.flexvert_xpos,mouth[2],m.flex_radius[0]):raise PhysicalStop('object_not_clear_of_mouth_after_transport')
            if stop_after_transport:
                hold(qhold,gap,c['terminal_hold_s'],'transport_hold');summary.update(status='completed',engineering_result='transport_only_completed')
            else:
                state=observer.state(d);p=observer.s.xpos[bid].copy();R=observer.s.xmat[bid].reshape(3,3).copy()
                axis=observer.s.xaxis[observer.joint7].copy();axis*=1 if axis[1]>=0 else -1
                observer.tilt_axis=axis/np.linalg.norm(axis)
                log.event({'type':'tilt_axis_world','time_s':float(d.time),'axis':observer.tilt_axis.tolist(),'pivot_object_center_m':state['center'].tolist()})
                target,Rtilt=tilt_target(Rgrasp,R,observer.tilt_axis,c['insertion_tilt_deg'],p,state['center'])
                qhold=move(target,Rtilt,'tilt',gap)
                state=observer.state(d);p=observer.s.xpos[bid].copy();R=observer.s.xmat[bid].reshape(3,3).copy();shift=mouth[:2]-state['center'][:2]
                qhold=move(p+[shift[0],shift[1],0],Rtilt,'align',gap)
                state=observer.state(d)
                if state['inside_leading_depth_m'] is None:raise PhysicalStop('object_outside_aperture_after_alignment')
                delta=-c['target_depth_m']+state['inside_leading_depth_m'];p=observer.s.xpos[bid].copy();R=observer.s.xmat[bid].reshape(3,3).copy()
                if delta>=0:raise PhysicalStop('object_already_below_target_before_insert')
                qhold=move(p+[0,0,delta],Rtilt,'insert',gap,True);hold(qhold,gap,c['terminal_hold_s'],'terminal_hold')
                summary.update(status='completed',engineering_result='depth_target_crossed_raw' if events.target_time is not None else 'insertion_command_completed_target_not_reached')
            transition('done');record(observer.state(d))
    except PhysicalStop as exc:
        summary.update(status='physical_stop',engineering_result=str(exc));log.event({'type':'physical_stop','phase':phase,'time_s':finite_time(d),'reason':str(exc)})
    except Exception as exc:
        summary.update(status='numerical_invalid' if isinstance(exc,(FloatingPointError,mujoco.FatalError)) else 'execution_error',engineering_result='error',error=repr(exc),traceback=traceback.format_exc());log.event({'type':summary['status'],'phase':phase,'time_s':finite_time(d),'error':repr(exc)})
    finally:
        summary.update(events.finish());summary.update(steps=steps,termination_phase=phase,phase_end=phase_end,simulated_seconds=finite_time(d),max_applied_penetration_m=maxpen,wall_seconds_excluding_archive=time.perf_counter()-start)
        if d is not None:
            summary['warning_counters']=d.warning.number.tolist()
            try:
                mask=mujoco.mjtState.mjSTATE_INTEGRATION;a=np.empty(mujoco.mj_stateSize(m,mask));mujoco.mj_getState(m,d,a,mask);np.savez_compressed(log.path/'final_state.npz',integration=a,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
            except Exception as exc:summary['state_archive_error']=repr(exc)
        log.close(summary)
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--config',type=Path,default=DEFAULT_CONFIG);p.add_argument('--dt',type=float,choices=[.0005,.00025]);p.add_argument('--stop-after-transport',action='store_true');a=p.parse_args();r=run_grasp_insertion(a.output,a.config,a.dt,a.stop_after_transport)
    print(json.dumps({k:r.get(k) for k in ['status','engineering_result','steps','termination_phase','inside_leading_target_crossing_s']}));return int(r['status'] in ['execution_error','numerical_invalid'])

if __name__=='__main__':
    from research_tasks import main as research_main
    raise SystemExit(research_main('insertion'))
