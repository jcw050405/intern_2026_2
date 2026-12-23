"""B3–B5 CPU research runner. Existing IK, PiPER model and observers are reused.

CLI: --task lift|push|insertion --calibration FILE --output NEW_DIRECTORY
Force convention must be explicit; actuator output is never substituted for contact force.
"""
import argparse,csv,hashlib,json,math,platform,sys,time,traceback,threading
import xml.etree.ElementTree as ET
from pathlib import Path
import mujoco
import numpy as np
from build_piper_scene import ROOT,DEFAULT_ROBOT,load_config,build_scene
from episode_log import EpisodeLog,sha256
from push_observation import PushObserver
from insertion_observation import InsertionObserver
from insertion_scene import build_insertion_scene
from grasp_insertion_geometry import grasp_target,pose_segment,tilt_target,collision_gate,solve_pose,joint_tilt_segment,pose_segment
from grasp_development import solve_vertical_pose
from push_development import solve_offset
from research_spec import object_profile,validate_action,NormalForceServo,force_measure,grip_target_reached,vertical_profile,shape_score,lift_shape_score,lift_score,push_score,insertion_score,LiftHeightTracker,ContactReleaseTracker,validate_fixed_stiffness_probe
from viewer_lifecycle import finish_passive_viewer
from execution_failures import ExpectedTaskError, IKError, TaskInitializationError
from research_spec import mass_matches, mass_verification
from initial_layout import apply_home_gripper_layout,apply_home_contact_layout
from research_spec import insertion_slot_width,INSERTION_SLOT_WIDTH_RATIO,validate_insertion_path_search,insertion_descent_plan
from grasp_insertion_geometry import task_pose_segment,clear_proximal_grasp_target
from insertion_joint_ik import InsertionJointPlanner
from push_horizontal_reference import horizontal_rotation, wrist_at_pad_height
from upward_reference import push_offset
from push_observation import contact_group

DEFAULT_CONFIG=ROOT/'config/research_b3_b5.json'

class PhysicalStop(Exception):pass

def stop_outcome(reason):
    """A stopped/unmeasured episode is not an invented zero task score."""
    status='aborted' if reason=='viewer_closed' else 'geometry_blocked' if reason.startswith('geometry_blocked_') else 'physical_stop'
    return dict(status=status,engineering_result=reason,raw_score=None,J=None,evaluation_complete=False)

def can_observe_failure(reason):
    """Cancel task motion, but retain safe observation after physical failures."""
    return reason.startswith('bilateral_contact_lost_') or reason in {
        'bilateral_force_not_established','grip_force_target_not_settled',
        'contact_not_found','object_below_mouth_before_transport',
        'outside_aperture_before_insert','height_tracking_travel_limit'}

def observed_failure_score(task,measurements):
    """Use approved scores, never map a failure label directly to zero."""
    if not measurements['numerically_valid'] or not measurements['evaluation_complete']:return None
    if task=='lift':return lift_score(measurements['hold_fraction'],measurements['compression'])
    if task=='push':return push_score(measurements['position_error_m'],measurements['fallen'])
    if task=='insertion':return insertion_score(measurements['depth_m'],measurements['compression'],measurements['fully_out'])
    raise ValueError(task)

def scene_settings(profile,calibration,properties,dt,task=None):
    if calibration['status']!='virtual_calibrated':raise TaskInitializationError('A completed virtual stiffness calibration is required')
    if calibration['profile']['dimensions_xyz_m']!=profile['dimensions_xyz_m']:raise ValueError('Calibration geometry mismatch')
    if not mass_matches(calibration['profile']['mass_kg'],properties['mass_kg']):raise ValueError('Calibration loading mass mismatch; use --mass-kg in calibration')
    if abs(calibration['target_keff_N_mm']-properties['keff_N_mm'])>1e-12:raise ValueError('Calibrate requested k_eff; no direct k-to-E assignment')
    if not .01<=properties['mass_kg']<=.2 or not .1<=properties['mu_table']<=1:raise ValueError('Outside approved property bounds')
    material=load_config(ROOT/'config/push_scene_development.json');x,w,h=profile['dimensions_xyz_m']
    material.update(block_width_m=x,block_depth_m=w,block_height_m=h,block_mass_kg=properties['mass_kg'],
                    young_pa=calibration['young_pa'],mu_table=properties['mu_table'],timestep_s=dt,
                    geometry_profile=profile,virtual_keff_N_mm=calibration['keff_N_mm'])
    dev=material['piper_scene_development_only'];top=dev['table_center_m'][2]+dev['table_halfsize_m'][2]
    if task=='push':dev['initial_gripper_joint7_m']=0.
    dev['block_center_m']=[.47,.0014,top+h/2+.0005]
    return material


def _run(task,output,config=DEFAULT_CONFIG,calibration=None,dt_override=None,view=False,force_definition=None,*,push_step_observer=None,push_state_observer=None,push_z_rise_m=0.):
    if task != 'push' and (push_step_observer is not None or push_state_observer is not None or push_z_rise_m):
        raise ValueError('Step telemetry is only available for Push')
    if mujoco.__version__!='3.13.0':raise RuntimeError('Use the existing MuJoCo 3.13.0 environment')
    c=json.loads(Path(config).read_text());a=c['actions'][task]
    descent_scale,path_search_enabled=validate_insertion_path_search(task,a,c.get('insertion_path_search'))
    if task=='insertion' and not path_search_enabled and c['execution'].get('insertion_descent_scale',descent_scale)!=descent_scale:
        raise ValueError('Insertion execution descent scale differs from the approved common setting')
    dt=dt_override or c['execution']['timestep_s']
    if dt not in (.0005,.00025):raise ValueError('Use bounded .5/.25ms validation')
    definition=force_definition or c['execution'].get('force_definition')
    if task!='push' and definition!='sum':raise ValueError('Approved grip action is the bilateral sum of contact normal forces, N')
    profile=object_profile(c['object']);props={**c['properties']}
    if props['mass_kg'] is None:props['mass_kg']=profile['mass_kg']
    validate_fixed_stiffness_probe(task,props,a,c.get('fixed_stiffness_probe'),descent_scale)
    calibration=Path(calibration or c['calibration']).resolve();cal=json.loads(calibration.read_text())
    material=scene_settings(profile,cal,props,dt,task=task);x,W,H=profile['dimensions_xyz_m'];execution=c['execution']
    if 'contact_model' in c:material['contact_model']=c['contact_model']
    if 'initial_pose' in c:material['initial_arm_qpos']=list(c['initial_pose']['arm_qpos_rad'])
    if c['fixture'].get('width_ratio',INSERTION_SLOT_WIDTH_RATIO)!=INSERTION_SLOT_WIDTH_RATIO:
        raise ValueError('Current approved insertion width ratio is .95')
    fixture={**c['fixture'],'gap_m':insertion_slot_width(W),'width_ratio':INSERTION_SLOT_WIDTH_RATIO}
    # Apply one explicit compliance setting to every research contact surface,
    # including slot walls; action.json must describe the actual applied value.
    if 'solref' in c.get('contact_model',{}):fixture['solref']=list(c['contact_model']['solref'])
    layout=None
    if c.get('initial_layout',{}).get('mode')=='home_gripper_front':
        layout=apply_home_gripper_layout(material,fixture,profile['dimensions_xyz_m'],
                                        c['initial_layout']['front_clearance_m'],DEFAULT_ROBOT)
    elif c.get('initial_layout',{}).get('mode')=='home_contact_frames':
        layout=apply_home_contact_layout(material,fixture,profile['dimensions_xyz_m'],
                                        c['initial_layout']['front_clearance_m'],DEFAULT_ROBOT,task,
                                        c['initial_layout']['reference_height_ratio'][task],
                                        c['initial_layout'].get('push_working_clearance_m',0.),
                                        c['initial_layout'].get('insertion_working_clearance_m',c['initial_layout'].get('working_clearance_m',0.)) if task=='insertion' else c['initial_layout'].get('working_clearance_m',0.))
    log=EpisodeLog(output);start=time.monotonic();phase='setup';steps=0;obs=None;m=d=None;viewer=None
    summary=dict(task=task,status='started',J=None,raw_score=None,research_success=None,eligible_for_dataset=False,
                 evaluation_complete=False,numerically_valid=None,score_valid=False)
    if task=='insertion':
        summary.update(requested_height_ratio=a['height_ratio'],requested_descent_scale=descent_scale,
                       insertion_path_search_enabled=path_search_enabled)
    viewer_threads_before=set()
    gaps=[];phase_end={};normals=[0.,0.];gap=2*material['piper_scene_development_only']['initial_gripper_joint7_m'];force_active=False;command=np.zeros(3)
    max_compression=0.;max_pen=0.;min_volume=1.;hold_elapsed=0.;hold_good=0.;reached=None;release=None;recontact=False
    baseline=None;lift_deadline=None
    log.write_json('action.json',dict(task=task,action=a,execution=execution,force_definition=definition,
        fixed_targets=dict(lift_bottom_m=.05,lift_hold_s=4.,push_translation_m=.07,post_release_s=.3,insertion_depth_m=.015,insertion_speed_m_s=.01),fixture=fixture))
    log.write_json('scene_config.json',material);log.write_json('configuration.json',c);log.write_json('calibration.json',cal)
    if layout:log.write_json('initial_layout.json',layout)
    log.write_json('provenance.json',dict(mujoco=mujoco.__version__,python=sys.version,executable=sys.executable,host=platform.node(),
        configuration_source=str(Path(config).resolve()),configuration_sha256=sha256(config),calibration_source=str(calibration),calibration_sha256=sha256(calibration),
        sources={f:sha256(path) for f,path in {'research_tasks.py':Path(__file__),
            'push_horizontal_reference.py':Path(sys.modules['push_horizontal_reference'].__file__),
            'upward_reference.py':Path(__file__).with_name('upward_reference.py'),
            **{f:ROOT/f for f in ['research_spec.py','build_piper_scene.py','episode_log.py','sim_observation.py','push_observation.py','insertion_observation.py','insertion_geometry.py','grasp_insertion_geometry.py']}}.items()},
        robot_sha256=sha256(DEFAULT_ROBOT/'piper.xml'),coordinates=dict(state='t after step',force='t-dt applied normals',W='initial world y closing width',H='initial world z height',
        EE='link6 wrist; pad transform from actual robot model',shape='max positive whole-object closing-axis width reduction / W',depth='min(left,right) along world -z; fixed initial bottom x-end edges, shallowest vertex per edge; legacy leading depth retained'),
        real_sensor_data='not collected; simulator truth initial alignment; D435i integration outside B3–B5',command=sys.argv))
    def archive(name):
        state=np.empty(mujoco.mj_stateSize(m,mujoco.mjtState.mjSTATE_INTEGRATION));mujoco.mj_getState(m,d,state,mujoco.mjtState.mjSTATE_INTEGRATION)
        np.savez_compressed(log.path/name,integration=state,qpos=d.qpos,qvel=d.qvel,ctrl=d.ctrl,time=d.time)
    def report_error(exc):
        numerical=isinstance(exc,(FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError))
        summary.update(status='numerical_invalid' if numerical else 'execution_error',error=repr(exc),
            traceback=traceback.format_exc(),J=None,raw_score=None,evaluation_complete=False,numerically_valid=False if numerical else None,
            pre_model_failure=m is None,
            error_kind='numerical' if numerical else 'ik' if isinstance(exc,IKError)
            else 'task_initialization' if isinstance(exc,TaskInitializationError)
            else 'expected_execution' if isinstance(exc,ExpectedTaskError) else 'unexpected_programming_error')
        log.event(dict(type=summary['status'],phase=phase,error=repr(exc),time_s=float(d.time) if d is not None else None))
        if numerical:
            log.write_json('numerical_diagnostics.json',dict(error=repr(exc),phase=phase,
                qpos_finite=bool(np.isfinite(d.qpos).all()) if d is not None else None,
                qvel_finite=bool(np.isfinite(d.qvel).all()) if d is not None else None,
                warning_counters=d.warning.number.tolist() if d is not None else None,
                last_recorded_metrics=phase_end.get(phase),final_state_archive='final_state.npz'))
    try:
        scene=(build_insertion_scene(DEFAULT_ROBOT,log.path/'scene_config.json',fixture,log.path/'scene.xml') if task=='insertion' else build_scene(DEFAULT_ROBOT,log.path/'scene_config.json',log.path/'scene.xml'))
        m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
        initial_key='research_initial' if 'initial_pose' in c else 'development_open'
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,initial_key));mujoco.mj_forward(m,d)
        wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');grip=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_ACTUATOR,'gripper')
        table=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'research_table');top=float(d.geom_xpos[table,2]+m.geom_size[table,2]);q=d.qpos[:6].copy()
        joint_planner=InsertionJointPlanner(m,q) if task=='insertion' else None
        if task=='push' and not layout:
            origin=d.xpos[wrist].copy();R=d.xmat[wrist].reshape(3,3).copy();pad=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'link7_collision_0')
            dz=top+a['height_ratio']*H-d.geom_xpos[pad,2];q=solve_offset(m,q,origin,R,execution['push_start_offset_m'],dz)
            # Legacy pre-episode robot initialization only. No live teleport.
            d.qpos[:6]=q;d.qpos[6:8]=0;d.ctrl[:6]=q;d.ctrl[grip]=0;gap=0.;mujoco.mj_forward(m,d)
        obs=InsertionObserver(m,d,fixture) if task=='insertion' else PushObserver(m,d)
        pad_force_sides={g:side for side in (0,1) for g in obs.pads[side*2:side*2+2]}
        contact_force_buffer=np.zeros(6)
        if task=='insertion':
            summary['joint6_return']=dict(target_rad=0.,status='not_reached',
                actual_start_rad=None,actual_end_rad=None,held_position_joint_reference_rad=None)
            log.write_json('insertion_endpoints.json',dict(score_version='fixed_initial_end_edges_min_depth_v1',
                definition='initial bottom z layer, min/max initial x edges; all y IDs frozen; max actual z per edge',
                insertion_axis_world=[0,0,-1],mouth_world_m=fixture['mouth_world_m'],
                left_vertex_ids=obs.end_vertex_ids[0].tolist(),right_vertex_ids=obs.end_vertex_ids[1].tolist(),
                reference_vertices_world_m=obs.reference.tolist()))
        if task=='push' and a['lateral_offset_ratio']:
            # Offset is realized by the robot trajectory, not a shift of the object.
            pass
        command=d.xpos[wrist].copy();stride=max(1,round(execution['detail_period_s']/dt))
        servo=NormalForceServo(a.get('grip_force_N',0.),definition or 'per_finger')
        actual_mass=float(obs.mass.sum())
        xml_mass=float(ET.parse(scene).getroot().find('.//flexcomp').get('mass'))
        summary['mass_verification']=mass_verification(props['mass_kg'],xml_mass,actual_mass)
        log.write_json('mass_verification.json',summary['mass_verification'])
        if not summary['mass_verification']['passed']:raise RuntimeError('Compiled total flex mass differs from requested mass')
        log.write_json('model.json',dict(mass_kg=actual_mass,nq=m.nq,dt=dt,young_pa=material['young_pa'],keff_target_N_mm=props['keff_N_mm'],
           keff_virtual_measured_N_mm=cal['keff_N_mm'],geom_friction=m.geom_friction.tolist(),actuator_gainprm=m.actuator_gainprm.tolist(),
           actuator_forcerange=m.actuator_forcerange.tolist(),actuator_ctrlrange=m.actuator_ctrlrange.tolist(),scene_sha256=sha256(scene),force_control='normal-contact feedback through unchanged position actuators'))
        archive('initial_state.npz')
        if view:
            from mujoco import viewer as mjviewer
            viewer_threads_before=set(threading.enumerate())
            viewer=mjviewer.launch_passive(m,d)
            viewer.cam.lookat[:]=[.49,0.,.39];viewer.cam.distance=.65;viewer.cam.azimuth=135;viewer.cam.elevation=-25
        def transition(name):
            nonlocal phase
            phase=name;log.event(dict(type='phase_enter',phase=name,time_s=float(d.time)))
        def record(state,valid=True):
            nonlocal max_compression,min_volume
            row,arrays,contacts=obs.detailed(d,state,phase,applied_valid=valid)
            if any(isinstance(value,(float,np.floating)) and not np.isfinite(value) for value in row.values()):
                raise FloatingPointError('Nonfinite observation metrics')
            max_compression=max(max_compression,max(0.,(W-row['width_closing_axis_m'])/W));min_volume=min(min_volume,row['volume_ratio_min'])
            row.update(grip_force_command_N=a.get('grip_force_N'),grip_contact_measured_N=force_measure(normals,definition or 'per_finger'),
                force_definition=definition or 'not_used',command_gap_m=gap,max_compression_fraction=max_compression,
                command_wrist_x_m=float(command[0]),command_wrist_y_m=float(command[1]),command_wrist_z_m=float(command[2]),
                actual_wrist_x_m=float(obs.s.xpos[wrist,0]),actual_wrist_y_m=float(obs.s.xpos[wrist,1]),
                hold_elapsed_s=hold_elapsed,hold_valid_time_s=hold_good)
            arrays['arm_reference_qpos']=q.copy()
            if task=='insertion':
                for j in range(6):
                    row[f'joint{j+1}_actual_rad']=float(d.qpos[j])
                    row[f'joint{j+1}_reference_rad']=float(q[j])
            log.frame(row,arrays,contacts);phase_end[phase]=row
            if row['inverted_tetrahedra']:raise FloatingPointError('Observed tetrahedron inversion')
        def advance(joints,command_position=None):
            nonlocal steps,gap,normals,max_pen,hold_good,hold_elapsed,max_compression
            if task=='insertion' and (joints[0]!=0. or joints[3]!=0.):
                raise IKError('Insertion fixed Joint 1/4 command invariant violated')
            if command_position is not None:command[:]=command_position
            if force_active:gap=servo.update(gap,normals,dt)
            d.ctrl[:6]=joints;d.ctrl[grip]=gap/2
            mujoco.mj_step(m,d);steps+=1
            if push_step_observer is not None:
                push_step_observer(m,d,steps,phase,command)
            if not np.isfinite(d.qpos).all() or not np.isfinite(d.qvel).all() or d.warning.number.sum():raise FloatingPointError('Nonfinite state or MuJoCo warning')
            normals=[0.,0.]
            for i,contact in enumerate(d.contact):
                if contact.flex[0]<0 and contact.flex[1]<0:continue
                mujoco.mj_contactForce(m,d,i,contact_force_buffer)
                for side in [0,1]:
                    if pad_force_sides.get(int(contact.geom[0]))==side or pad_force_sides.get(int(contact.geom[1]))==side:
                        normals[side]+=max(0.,float(contact_force_buffer[0]))
            max_pen=max(max_pen,max(0.,-float(d.contact.dist.min())) if d.ncon else 0.)
            state=obs.state(d)
            if push_state_observer is not None:
                push_state_observer(m,obs.s,d,steps,phase,command,state)
            if not np.isfinite(obs.s.flexvert_xpos).all():raise FloatingPointError('Nonfinite flex coordinates')
            axis=obs.s.xaxis[obs.joint7];max_compression=max(max_compression,max(0.,(W-float(np.ptp(obs.s.flexvert_xpos@axis)))/W))
            if reached is not None and d.time<=reached+4.+dt*.1:
                hold_elapsed+=dt;hold_good+=dt*int(state['envelope_height_m']>=.05)
            if steps%stride==0:record(state)
            if task=='insertion' and phase=='transport' and (state.get('insertion_wall_left_contacts',0) or state.get('insertion_wall_right_contacts',0)):
                record(state);raise PhysicalStop('early_fixture_contact_transport')
            if state['robot_table_contacts'] or state.get('robot_fixture_contacts',0):
                if task == 'push':
                    for contact in obs.s.contact:
                        ids = tuple(map(int, contact.geom))
                        groups = {contact_group(m, i) for i in ids}
                        if (contact.dist <= 0 and not contact.exclude and min(ids) >= 0
                                and 'table' in groups and groups & {'tool', 'other_robot'}):
                            log.event(dict(type='robot_table_contact', phase=phase, time_s=float(d.time),
                                geom_names=[obs.geom_names[i] for i in ids], geom_ids=list(ids),
                                position_world_m=contact.pos.tolist(), distance_m=float(contact.dist)))
                record(state);raise PhysicalStop('robot_environment_contact')
            if viewer and steps%20==0:
                if not viewer.is_running():raise PhysicalStop('viewer_closed')
                viewer.sync()
            return state
        def hold(joints,duration,name):
            transition(name)
            for _ in range(round(duration/dt)):state=advance(joints)
            record(state);return state
        def release_gripper_and_observe():
            nonlocal force_active,gap,release
            force_active=False;transition('release');release_tracker=ContactReleaseTracker(.3)
            for _ in range(round(.07/.01/dt)):
                gap=min(.07,gap+.01*dt);state=advance(q);previous=release_tracker.time
                ready=release_tracker.observe(float(d.time),bool(state['robot_contacts']),state['center'])
                if previous is None and release_tracker.time is not None:transition('post_release')
                elif previous is not None and release_tracker.time is None:
                    log.event(dict(type='recontact_before_evaluation',time_s=float(d.time)));transition('release')
                if ready:break
            if not ready:raise PhysicalStop('release_not_observed')
            release=release_tracker.time;summary['pre_evaluation_recontacts']=release_tracker.recontacts
            log.event(dict(type='actual_release',time_s=release,confirmed_at_s=float(d.time)))
            record(state);return state
        def evaluate_insertion(state):
            depth=state['effective_depth_m']
            # Conservative separating-plane proof, unchanged from the baseline.
            local=obs.s.flexvert_xpos-np.asarray(fixture['mouth_world_m'])
            low=np.array([-fixture['length_m']/2,-fixture['gap_m']/2,-fixture['cavity_depth_m']]);high=np.array([fixture['length_m']/2,fixture['gap_m']/2,0.])
            fully_out=bool(np.any(local.max(axis=0)<low) or np.any(local.min(axis=0)>high))
            raw=insertion_score(depth or 0.,max_compression,fully_out)
            summary.update(raw_score=raw,J=None if recontact else raw,Q_depth=float(np.clip((depth or 0.)/.015,0,1)),Q_shape=shape_score(max_compression),
                evaluated_depth_m=depth,evaluated_left_depth_m=state['left_depth_m'],evaluated_right_depth_m=state['right_depth_m'],
                legacy_inside_leading_depth_m=state['inside_leading_depth_m'],score_version='fixed_initial_end_edges_min_depth_v1',
                evaluated_object_rotation_rad=phase_end[phase].get('object_rotation_from_initial_rad'),
                fully_out=fully_out,release_s=release,post_release_s=float(d.time-release),recontact=recontact,engineering_result='evaluated')
        def observe_physical_failure(reason):
            nonlocal q,force_active,reached,release
            start_observation=float(d.time);force_active=False
            # Stationary servo reference only: no qpos edits or further carrying.
            q=d.qpos[:6].copy();state=obs.state(d);command[:]=obs.s.xpos[wrist]
            summary.update(failure_reason=reason,failure_time_s=start_observation,physical_failure_observed=True)
            if task=='lift':
                deadline=reached+4. if reached is not None else (lift_deadline or start_observation+4.)
                summary['failure_observation_deadline_s']=deadline;transition('failure_observation')
                while float(d.time)<deadline-dt/2:
                    state=advance(q)
                    if reached is None and state['envelope_height_m']>=.05:
                        reached=float(d.time);deadline=reached+4.
                        summary['failure_observation_deadline_s']=deadline
                        log.event(dict(type='target_height_reached',time_s=reached,during_failure_observation=True))
                record(state);fraction=hold_good/4. if reached is not None else 0.
                score=observed_failure_score('lift',dict(numerically_valid=True,evaluation_complete=True,hold_fraction=fraction,compression=max_compression))
                summary.update(J=score,raw_score=score,R_hold=fraction,Q_shape=lift_shape_score(max_compression),
                    target_reached_s=reached,hold_window_start_s=reached,hold_elapsed_s=hold_elapsed,
                    final_bottom_m=state['envelope_height_m'])
            elif task=='insertion':
                state=release_gripper_and_observe();evaluate_insertion(state)
                summary['J']=observed_failure_score('insertion',dict(numerically_valid=True,evaluation_complete=True,
                    depth_m=summary['evaluated_depth_m'] or 0.,compression=max_compression,fully_out=summary['fully_out']))
            else:
                tracker=ContactReleaseTracker(.3);transition('failure_observation')
                tracker.observe(float(d.time),bool(state['robot_contacts']),state['center'])
                for _ in range(round((.04/.02)/dt)):
                    state=advance(q)
                    if tracker.observe(float(d.time),bool(state['robot_contacts']),state['center']):break
                else:raise PhysicalStop('release_not_observed')
                release=tracker.time;record(state)
                error=float(np.linalg.norm(state['center'][:2]-(baseline[:2]+[.07,0])))
                fallen=state['outside_vertices']==m.nflexvert and state['center'][2]<top
                score=observed_failure_score('push',dict(numerically_valid=True,evaluation_complete=True,position_error_m=error,fallen=fallen))
                summary.update(J=score,raw_score=score,position_error_m=error,fallen=fallen,release_s=release,
                    post_release_s=float(d.time-release),actual_displacement_m=(state['center']-baseline).tolist(),
                    post_release_displacement_m=(state['center']-tracker.center).tolist(),pre_evaluation_recontacts=tracker.recontacts)
                log.event(dict(type='actual_release',time_s=release,confirmed_at_s=float(d.time)))
            summary.update(status='completed_physical_failure',engineering_result='physical_failure_evaluated',evaluation_complete=True,
                           score_observation_time_s=float(d.time),failure_observation_seconds=float(d.time)-start_observation)
            transition('done');record(obs.state(d))
        def move(target,Rtarget,name,speed,grasp_required=False,tilt_rad=None):
            nonlocal q
            p=obs.s.xpos[wrist].copy();R=obs.s.xmat[wrist].reshape(3,3).copy()
            if task=='insertion':
                try:seg=(joint_planner.return_segment(q,gap) if name=='tilt_return'
                         else joint_planner.segment(q,np.asarray(target),gap,name,tilt_rad=tilt_rad))
                except ValueError as exc:raise IKError('Restricted Insertion IK: '+str(exc)) from exc
            else:
                try:
                    seg = task_pose_segment(m,d.qpos[:6],p,R,np.asarray(target),Rtarget,gap,name)
                except IKError:
                    if task != 'push' or name != 'lateral_align':
                        raise
                    # Near the wrist singularity, 1-mm samples can exceed the
                    # unchanged joint-step limit even on a continuous branch.
                    seg = pose_segment(m,d.qpos[:6],p,R,np.asarray(target),Rtarget,gap,name,resolution=.00025)
                    seg['waypoint_resolution_m'] = .00025
            if task in ['lift','push','insertion']:
                allow_tool_fixture=task=='insertion' and name=='insert'
                gate=collision_gate(m,d,[seg],allow_tool_fixture=True) if allow_tool_fixture else collision_gate(m,d,[seg])
                path_record=dict(segment=seg,gate=gate)
                if allow_tool_fixture:path_record['tool_fixture_precheck_policy']='record prediction only; do not block tool-slot overlap'
                log.write_json('path_'+name+'.json',path_record)
                if not gate['pass']:raise PhysicalStop('geometry_blocked_'+name)
                if task=='lift' and name=='approach' and gate['min_robot_table_distance_m']<.01:
                    speed=min(speed,.005)
                    log.write_json('approach_speed.json',dict(speed_m_s=speed,reason='planned table clearance below 10mm; preserve existing servo'))
            joint_travel=sum(float(np.max(np.abs(np.asarray(b['q'])-a['q']))) for a,b in zip(seg['items'],seg['items'][1:]))
            transition(name);n=max(1,round(max(seg['distance_m']/speed,seg['angle_rad']/math.radians(10),joint_travel*.7)/dt));items=seg['items']
            for i in range(n):
                alpha=(i+1)/n*(len(items)-1);j=min(int(alpha),len(items)-2);w=alpha-j
                q=np.array(items[j]['q'])*(1-w)+np.array(items[j+1]['q'])*w
                state=advance(q,np.array(items[j]['p'])*(1-w)+np.array(items[j+1]['p'])*w)
                if task!='insertion' and grasp_required and not all(state['counts']):record(state);raise PhysicalStop('bilateral_contact_lost_'+name)
            if (grasp_required and name in ['lift','transport','tilt','align']) or (task=='insertion' and name in ['approach_clearance','approach','lift','transport','tilt','align','tilt_return']) or (task=='push' and name in ['preapproach_raise','contact_height_align','push_preapproach','lateral_align']) or (task=='lift' and name=='preapproach_raise'):
                stable=0.
                for _ in range(round(2./dt)):
                    state=advance(q,np.asarray(items[-1]['p']))
                    if task!='insertion' and grasp_required and not all(state['counts']):record(state);raise PhysicalStop('bilateral_contact_lost_'+name+'_settle')
                    stable=stable+dt if float(np.max(np.abs(d.qvel[:6])))<.02 else 0.
                    if stable>=.1:break
                log.event(dict(type='motion_settle',phase=name,time_s=float(d.time),
                    velocity_max_rad_s=float(np.max(np.abs(d.qvel[:6]))),settled=stable>=.1))
                if stable<.1:raise ExpectedTaskError('Joint motion did not settle after '+name)
            record(state);return state
        transition('initial');record(obs.state(d),False)
        state=hold(q,.5,'settle');baseline=state['center'].copy()
        if task=='push':
            if not layout or layout['mode'] != 'home_contact_frames':
                raise TaskInitializationError('Horizontal Push pilots require the frozen home_contact_frames layout')
            home_R = np.asarray(layout['wrist_R_world'])
            table_normal = obs.s.geom_xmat[table].reshape(3, 3)[:, 2]
            R = horizontal_rotation(home_R, table_normal)
            if layout.get('push_working_clearance_m'):
                p = obs.s.xpos[wrist].copy()
                state = move(p+[0,0,layout['push_working_clearance_m']],home_R,'preapproach_raise',.02)
            kinematics = mujoco.MjData(m)
            kinematics.qpos[:6] = q
            mujoco.mj_fwdPosition(m,kinematics)
            p = kinematics.xpos[wrist].copy()
            current_R = kinematics.xmat[wrist].reshape(3, 3)
            pad_local = current_R.T @ (kinematics.geom_xpos[obs.pads[0]] - p)
            goal_pad_height = top + a['height_ratio'] * H
            target = wrist_at_pad_height(p, R, pad_local, goal_pad_height)
            log.write_json('push_horizontal_reference.json', dict(
                wrist_R_world=R.tolist(), home_wrist_R_world=home_R.tolist(),
                table_normal_world=table_normal.tolist(), distal_pad_link6_m=pad_local.tolist(),
                distal_pad_target_z_m=goal_pad_height, wrist_target_z_m=float(target[2])))
            state = move(target,R,'contact_height_align',.02)
            if layout.get('push_preapproach_m'):
                state = move(target+[layout['push_preapproach_m'],0,0],R,'push_preapproach',.02)
            target = command.copy()
            if a['lateral_offset_ratio']:
                state = move(target+[0,a['lateral_offset_ratio']*W,0],R,'lateral_align',.02)
            transition('approach')
            startp = command.copy()
            first = None
            for i in range(round(execution['push_approach_limit_m']/.02/dt)):
                target = startp+[.02*dt*(i+1),0,0]
                q = solve_offset(m,q,startp,R,target[0]-startp[0],0.)
                state=advance(q,target)
                if state['tool_contacts']:first=float(d.time);log.event(dict(type='first_contact',time_s=first));break
            if first is None:raise PhysicalStop('contact_not_found')
            record(state);transition('push')
            p = command.copy()
            release_center=None;release_tracker=ContactReleaseTracker(.3);ready=False
            travel = execution['push_command_distance_m']
            increment = a['speed_m_s'] * dt
            for i in range(math.ceil(travel/increment)):
                dx, dz = push_offset(increment*(i+1), travel, push_z_rise_m)
                target = p+[dx,0,dz]
                q = solve_offset(m,q,p,R,dx,dz)
                state=advance(q,target)
                previous=release_tracker.time
                ready=release_tracker.observe(float(d.time),bool(state['robot_contacts']),state['center'])
                if previous is not None and release_tracker.time is None:
                    log.event(dict(type='recontact_during_push',time_s=float(d.time)))
                if ready:break  # A full measured .3s absence, never a one-step contact gap.
            record(state)
            transition('release')
            p = command.copy()
            for i in range(0 if ready else round(.04/.02/dt)):
                target = p+[-.02*dt*(i+1),0,0]
                q = solve_offset(m,q,p,R,target[0]-p[0],0.)
                state=advance(q,target);previous=release_tracker.time
                ready=release_tracker.observe(float(d.time),bool(state['robot_contacts']),state['center'])
                if previous is None and release_tracker.time is not None:transition('post_release')
                elif previous is not None and release_tracker.time is None:
                    log.event(dict(type='recontact_before_evaluation',time_s=float(d.time)));transition('release')
                if ready:break
            if not ready:raise PhysicalStop('release_not_observed')
            release=release_tracker.time;release_center=release_tracker.center
            log.event(dict(type='actual_release',time_s=release,confirmed_at_s=float(d.time)))
            summary['pre_evaluation_recontacts']=release_tracker.recontacts
            record(state);goal=baseline[:2]+[.07,0];error=float(np.linalg.norm(state['center'][:2]-goal))
            fallen=state['outside_vertices']==m.nflexvert and state['center'][2]<top
            raw=push_score(error,fallen);summary.update(raw_score=raw,J=None if recontact else raw,position_error_m=error,
                actual_displacement_m=(state['center']-baseline).tolist(),release_s=release,post_release_s=float(d.time-release),recontact=recontact,
                post_release_displacement_m=(state['center']-release_center).tolist(),fallen=fallen,engineering_result='evaluated')
        else:
            if task=='insertion':
                # Freeze nominal geometry before grasp; dropped/slipped objects
                # never redirect or cancel the commanded Insertion route.
                home_p,Rgrasp=joint_planner.fk(np.zeros(6),gap)
                nominal_center=obs.reference.mean(axis=0)
                pad_local=(obs.s.geom_xpos[[obs.pads[0],obs.pads[2]]].mean(axis=0)-obs.s.xpos[wrist])@obs.s.xmat[wrist].reshape(3,3)
                pad_goal=np.array([nominal_center[0],nominal_center[1],top+a['height_ratio']*H])
                insertion_grasp_p=pad_goal-Rgrasp@pad_local
                insertion_grasp_p[1]=joint_planner.reference_p[1]
                nominal_local_vertices=(obs.reference-insertion_grasp_p)@Rgrasp
                clearance=max(.02,layout.get('working_clearance_m',0.) if layout else 0.)
                log.write_json('joint_roles.json',dict(fixed_joint_targets_rad={'joint1':0.,'joint4':0.},
                    position_joints=['joint2','joint3','joint5'],tilt_joint='joint6',
                    tilt_target_rad=math.radians(a['tilt_deg']),grasp_loss_checks=False,
                    tilt_return_target_rad=0.,tilt_return_position_joints='hold inserted Joint 2/3/5 commands',
                    target_reference='frozen initial nominal object geometry; no object-state replanning',
                    home_wrist_R_world=Rgrasp.tolist(),home_joint6_axis_world=Rgrasp[:,2].tolist()))
                move(home_p+[0,0,clearance],Rgrasp,'approach_clearance',.02)
                log.write_json('grasp_target.json',dict(target_m=insertion_grasp_p.tolist(),R=Rgrasp.tolist(),
                    contact_height_ratio=a['height_ratio'],planner='restricted_joints_2_3_5'))
                move(insertion_grasp_p,Rgrasp,'approach',.01)
            else:
                if layout and layout.get('working_clearance_m'):
                    p=obs.s.xpos[wrist].copy();R=obs.s.xmat[wrist].reshape(3,3).copy()
                    move(p+[0,0,layout['working_clearance_m']],R,'preapproach_raise',.02)
                p=obs.s.xpos[wrist].copy();Rgrasp=obs.s.xmat[wrist].reshape(3,3).copy();pad=obs.pads[0]
                dz=top+a['height_ratio']*H-obs.s.geom_xpos[pad,2];target=p+[0,0,dz]
                if layout:
                    pad_center=obs.s.geom_xpos[[obs.pads[0],obs.pads[2]]].mean(axis=0)
                    # The calibrated initial placement defines the grasp target;
                    # do not chase micrometre table-settling drift at a singular home.
                    target[:2]+=np.asarray(material['piper_scene_development_only']['block_center_m'])[:2]-pad_center[:2]
                if layout and layout.get('working_clearance_m'):
                    current_R=obs.s.xmat[wrist].reshape(3,3)
                    local=(obs.s.geom_xpos[[obs.pads[0],obs.pads[2]]].mean(axis=0)-p)@current_R
                    Rgrasp=np.asarray(layout['wrist_R_world'])
                    pad_goal=np.asarray(material['piper_scene_development_only']['block_center_m']).copy()
                    pad_goal[2]=top+a['height_ratio']*H
                    target=pad_goal-Rgrasp@local
                nominal_target=target.copy()
                target=clear_proximal_grasp_target(m,d,target,Rgrasp,gap,state['center'],x,.0015)
                log.write_json('grasp_target.json',dict(target_m=target.tolist(),R=Rgrasp.tolist(),
                    fore_aft_clearance_adjustment_m=float(target[0]-nominal_target[0]),contact_height_ratio=a['height_ratio']))
                move(target,Rgrasp,'approach',.005 if abs(target[0]-nominal_target[0])>1e-6 else .02)
            transition('close');force_active=False
            for _ in range(round(.07/.01/dt)):
                gap=max(.001,gap-.01*dt);state=advance(q)
                if min(normals)>0:break
            if task!='insertion' and min(normals)<=0:raise PhysicalStop('bilateral_force_not_established')
            force_active=True;transition('grasp_settle');stable_time=0.
            # Common controller settings: <=5% force error for100ms, maximum3s.
            # These are force-control settling settings, not score thresholds.
            for _ in range(round(3./dt)):
                state=advance(q)
                stable_time=stable_time+dt if grip_target_reached(a['grip_force_N'],normals) else 0.
                if stable_time>=.1:break
            record(state);summary.update(grasp_normals_N=list(normals),grasp_force_sum_N=sum(normals),
                grasp_force_error_N=sum(normals)-a['grip_force_N'],force_settled=stable_time>=.1)
            if task!='insertion' and stable_time<.1:raise PhysicalStop('grip_force_target_not_settled')
            if task=='lift':
                # 50mm is the evaluated minimum, not an exact-pose objective.
                # Reserve the commanded braking distance; do not change scoring.
                clearance=execution['lift_speed_limit_m_s']**2/(2*a['acceleration_m_s2'])
                control_height=.05+clearance
                kinematics=mujoco.MjData(m);kinematics.qpos[:6]=q;mujoco.mj_fwdPosition(m,kinematics)
                p=kinematics.xpos[wrist].copy();distance=max(0.,control_height-state['envelope_height_m'])
                ts,zs,vs,accs=vertical_profile(distance,a['acceleration_m_s2'],execution['lift_speed_limit_m_s'],dt)
                lift_deadline=float(d.time)+float(ts[-1])+2.+4.
                poses=[];path_seed=q.copy()
                for z in np.linspace(0,distance,101):
                    path_seed=solve_vertical_pose(m,path_seed,p,Rgrasp,float(z));poses.append(path_seed)
                poses=np.asarray(poses)
                transition('rise')
                for z,v,acc in zip(zs[1:],vs[1:],accs[1:]):
                    alpha=z/distance*100;j=min(int(alpha),99);blend=alpha-j;q=poses[j]*(1-blend)+poses[j+1]*blend
                    state=advance(q,p+[0,0,z])
                    if not all(state['counts']):record(state);raise PhysicalStop('bilateral_contact_lost_rise')
                    if reached is None and state['envelope_height_m']>=.05:
                        reached=float(d.time);log.event(dict(type='target_height_reached',time_s=reached))
                # Correct payload lag with measured surface height, not wrist travel.
                # A bounded 20mm catch-up is an execution safeguard, not a new action.
                tracking_origin=command.copy();tracker=LiftHeightTracker(command[2],execution['lift_speed_limit_m_s'],a['acceleration_m_s2'])
                period=max(1,round(.01/dt))
                def track_height():
                    nonlocal q
                    tracker.update(control_height-state['envelope_height_m'],period*dt)
                    if tracker.reference-tracking_origin[2]>.02:raise PhysicalStop('height_tracking_travel_limit')
                    target=tracking_origin.copy();target[2]=tracker.reference
                    q=solve_pose(m,q,target,Rgrasp);command[:]=target
                if reached is None:
                    transition('rise_settle')
                    for i in range(round(2./dt)):
                        if i%period==0:track_height()
                        state=advance(q)
                        if not all(state['counts']):record(state);raise PhysicalStop('bilateral_contact_lost_rise_settle')
                        if state['envelope_height_m']>=.05:
                            reached=float(d.time);log.event(dict(type='target_height_reached',time_s=reached));break
                transition('hold' if reached is not None else 'observe_failure')
                remaining=max(0.,4.-(float(d.time)-reached)) if reached is not None else 4.
                for i in range(round(remaining/dt)):
                    if reached is not None and i%period==0:track_height()
                    state=advance(q)
                    if not all(state['counts']):record(state);raise PhysicalStop('bilateral_contact_lost_'+phase)
                record(state)
                fraction=hold_good/4. if reached is not None else 0.
                summary.update(raw_score=lift_score(fraction,max_compression),J=lift_score(fraction,max_compression),R_hold=fraction,
                    Q_shape=lift_shape_score(max_compression),target_reached_s=reached,engineering_result='evaluated',final_bottom_m=obs.state(d)['envelope_height_m'],
                    height_tracking_extra_m=tracker.reference-tracking_origin[2],control_clearance_m=clearance,
                    hold_window_start_s=reached,hold_elapsed_s=hold_elapsed)
            else:
                lift_target=insertion_grasp_p+[0,0,execution['insertion_lift_m']]
                state=move(lift_target,Rgrasp,'lift',.02)
                transport_target=lift_target+[fixture['mouth_world_m'][0]-nominal_center[0],0,0]
                move(transport_target,Rgrasp,'transport',.02)
                move(transport_target,Rgrasp,'tilt',.02,tilt_rad=math.radians(a['tilt_deg']))
                p,Rtilt=joint_planner.fk(q,gap)
                vertices=p+nominal_local_vertices@Rtilt.T
                leading=vertices[vertices[:,2]<=vertices[:,2].min()+.015]
                footprint=(leading[:,:2].min(axis=0)+leading[:,:2].max(axis=0))/2
                shift_x=fixture['mouth_world_m'][0]-footprint[0]
                log.write_json('alignment_target.json',dict(reference='frozen nominal lower 15mm footprint; fixed wrist y plane',
                    selected_vertices=len(leading),footprint_center_xy_m=footprint.tolist(),shift_x_m=float(shift_x),
                    nominal_lateral_residual_m=float(footprint[1]-fixture['mouth_world_m'][1])))
                move(p+[shift_x,0,0],Rtilt,'align',.02)
                p,Rtilt=joint_planner.fk(q,gap);vertices=p+nominal_local_vertices@Rtilt.T
                ends=np.r_[obs.end_vertex_ids[0],obs.end_vertex_ids[1]]
                descent=fixture['mouth_world_m'][2]-.015-float(vertices[ends,2].max())
                # Apply the approved common 60% descent to ordinary collection too.
                if path_search_enabled or descent_scale!=1.:
                    descent_plan=insertion_descent_plan(p,descent,descent_scale)
                else:
                    descent_plan=dict(baseline_signed_descent_m=float(descent),requested_scale=1.,
                        commanded_signed_descent_m=float(descent),origin_world_m=p.tolist(),
                        target_world_m=(p+[0,0,descent]).tolist(),evaluation_target_depth_m=.015)
                log.write_json('insertion_descent.json',descent_plan)
                summary.update(insertion_descent=descent_plan)
                move(np.asarray(descent_plan['target_world_m']),Rtilt,'insert',.01)
                return_p,return_R=joint_planner.fk(q,gap)
                summary['joint6_return'].update(status='started',actual_start_rad=float(d.qpos[5]),
                    held_position_joint_reference_rad=q[[1,2,4]].tolist())
                move(return_p,return_R,'tilt_return',.02)
                summary['joint6_return'].update(status='completed',actual_end_rad=float(d.qpos[5]))
                state=release_gripper_and_observe();evaluate_insertion(state)
        summary.update(status='completed',evaluation_complete=True,score_observation_time_s=float(d.time));transition('done');record(obs.state(d))
    except PhysicalStop as exc:
        reason=str(exc);log.event(dict(type='physical_failure' if can_observe_failure(reason) else 'physical_stop',
            reason=reason,phase=phase,time_s=float(d.time) if d is not None else None))
        if can_observe_failure(reason):
            try:observe_physical_failure(reason)
            except PhysicalStop as recovery_stop:
                summary.update(stop_outcome(str(recovery_stop)),failure_reason=reason,recovery_stop_reason=str(recovery_stop))
                log.event(dict(type='physical_stop',reason=str(recovery_stop),phase=phase,time_s=float(d.time)))
            except Exception as recovery_error:report_error(recovery_error)
        else:summary.update(stop_outcome(reason),failure_reason=reason)
    except Exception as exc:
        report_error(exc)
    finally:
        if viewer:finish_passive_viewer(viewer,viewer_threads_before)
        if d is not None:
            archive('final_state.npz')
            summary.update(simulated_seconds=float(d.time),warning_counters=d.warning.number.tolist())
        if summary['status'] not in ['numerical_invalid','execution_error']:
            summary['numerically_valid']=d is not None
        summary['score_valid']=bool(summary['numerically_valid'] and summary['evaluation_complete'] and summary['J'] is not None)
        summary.update(steps=steps,termination_phase=phase,phase_end=phase_end,max_compression_fraction=max_compression,
            max_applied_penetration_m=max_pen,min_observed_volume_ratio=min_volume,wall_seconds=time.monotonic()-start,
            physics_review='soft-contact penetration and real-world calibration require review; score is not proof of physical accuracy',
            eligibility_reason='B3–B5 representative engineering verification only; no production dataset generated')
        log.close(summary)
    return summary

def run(task,output,config=DEFAULT_CONFIG,calibration=None,dt_override=None,view=False,force_definition=None,*,push_step_observer=None,push_state_observer=None,push_z_rise_m=0.):
    """Persist explicitly expected pre-model failures; never absorb unknown exceptions."""
    try:
        return _run(task,output,config,calibration,dt_override,view,force_definition,
                    push_step_observer=push_step_observer,push_state_observer=push_state_observer,
                    push_z_rise_m=push_z_rise_m)
    except (ExpectedTaskError,FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError) as exc:
        if Path(output).exists():raise  # Never overwrite a partial directory.
        numerical=isinstance(exc,(FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError))
        c=json.loads(Path(config).read_text());log=EpisodeLog(output)
        log.write_json('configuration.json',c)
        log.write_json('provenance.json',dict(configuration_sha256=sha256(config),
            sources={p.name:sha256(p) for p in ROOT.glob('*.py')}))
        result=dict(task=task,status='numerical_invalid' if numerical else 'execution_error',
            J=None,raw_score=None,score_valid=False,evaluation_complete=False,numerically_valid=False if numerical else None,
            error=repr(exc),traceback=traceback.format_exc(),
            error_kind='numerical' if numerical else 'ik' if isinstance(exc,IKError) else 'task_initialization',
            pre_model_failure=True,termination_phase='initialization',simulated_seconds=0.,steps=0,
            ended_at_unix=time.time())
        log.close(result)
        return result

def main(task=None):
    p=argparse.ArgumentParser(description=__doc__)
    if task is None:p.add_argument('--task',choices=['lift','push','insertion'],required=True)
    p.add_argument('--config',type=Path,default=DEFAULT_CONFIG);p.add_argument('--calibration',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--dt',type=float,choices=[.0005,.00025]);p.add_argument('--view',action='store_true');p.add_argument('--force-definition',choices=['sum'])
    a=p.parse_args();s=run(task or a.task,a.output,a.config,a.calibration,a.dt,a.view,a.force_definition)
    print(json.dumps({k:s.get(k) for k in ['task','status','engineering_result','J','simulated_seconds','max_applied_penetration_m','error']}));return int(s['status'] in ['numerical_invalid','execution_error'])
if __name__=='__main__':raise SystemExit(main())
