"""Offline integrity and numerical comparisons; never steps physics."""
import csv,json,hashlib
from pathlib import Path
import numpy as np
import mujoco
P=Path(__file__).resolve().parent
R=P.parents[1]
labels=['push_dt05_a','push_dt05_b','push_dt05_c','push_dt025']
result={'mujoco':mujoco.__version__,'episodes':{},'checks':{}}
ledger=json.loads((P/'executions.json').read_text())
assert len(ledger)==6 and all(x['status']=='passed' and x['returncode']==0 for x in ledger)
result['checks']['six_episodes_passed']=True
for name in labels:
 p=P/name;s=json.loads((p/'summary.json').read_text());rows=list(csv.DictReader((p/'metrics.csv').open()))
 z=np.load(p/'trajectory.npz');ev=[json.loads(x) for x in (p/'events.jsonl').read_text().splitlines()]
 phases=[x['phase'] for x in ev if x['type']=='phase_enter']
 assert phases==['initial','settle','approach','push','release','post_release','done']
 assert s['status']=='completed' and s['engineering_result']=='observation_completed' and s['post_release_valid']
 assert s['research_success'] is None and s['J_Push'] is None and s['Q_pos'] is None
 assert not any(s['warning_counters']) and not s['unexpected_robot_contact'] and not s['post_release_recontact']
 assert abs(s['post_release_elapsed_s']-.3)<1e-9
 assert s['planned_push_command_m']==s['executed_push_command_m']==.07
 assert np.allclose(np.array(s['final_center_m'])-s['settled_center_m'],s['object_displacement_m'],rtol=0,atol=1e-15)
 assert np.allclose(np.array(s['final_center_m'])-s['release_center_m'],s['post_release_displacement_m'],rtol=0,atol=1e-15)
 assert np.allclose(np.array(s['settled_center_m'])[:2]+[.07,0],s['fixed_goal_xy_m'],rtol=0,atol=1e-15)
 assert abs(np.linalg.norm(np.array(s['final_center_m'])[:2]-s['fixed_goal_xy_m'])-s['qualified_target_error_m'])<1e-15
 assert np.all(np.diff(z['time_s'])>=0)
 assert all(np.isfinite(z[k]).all() for k in z.files if z[k].dtype.kind in 'fi')
 assert max(int(x['inverted_tetrahedra']) for x in rows)==0
 assert max(int(x['other_robot_contacts_current']) for x in rows)==0
 assert max(int(x['robot_table_contacts_current']) for x in rows)==0
 first=next(x for x in ev if x['type']=='first_tool_contact_raw')
 release=next(x for x in ev if x['type']=='robot_object_release_raw')
 assert first['time_s']==s['first_contact_s'] and release['time_s']==s['release_s']
 release_state=next(x for x in ev if x['type']=='robot_object_contact_state' and x['time_s']==s['release_s'])
 assert release_state['tool_count']==release_state['other_robot_count']==0
 for row in rows:
  if row['phase'] in ['post_release','done']:assert int(row['robot_contacts_current'])==0
 assert s['phase_end']['release']['time_state_s']==s['release_s']
 assert s['phase_end']['push']['time_state_s']-s['first_contact_s']>3.499999
 contacts=[json.loads(x) for x in (p/'contacts.jsonl').read_text().splitlines()]
 assert {x['group'] for x in contacts}=={'table','tool'}
 assert all(np.isfinite(x['local_force_N']).all() and np.isfinite(x['object_force_world_N']).all() for x in contacts)
 def maximum(field):return max(abs(float(x[field])) for x in rows if x[field])
 def mean_phase(field,phase):return float(np.mean([float(x[field]) for x in rows if x['phase']==phase and x[field]]))
 result['episodes'][name]={k:s[k] for k in ['object_displacement_m','target_planar_error_raw_m','first_contact_s','release_s','post_release_displacement_m','actual_wrist_push_travel_m','steps','max_applied_penetration_m','max_outside_table_vertices','wall_seconds_excluding_archive']}
 result['episodes'][name].update(frames=len(rows),contact_records=len(contacts),max_force_projection_error_N=maximum('force_projection_error_N'),max_momentum_error_N=maximum('momentum_error_N'),max_deformation_rms_m=maximum('deformation_rms_m'),minimum_collision_bottom_m=min(float(x['collision_bottom_m']) for x in rows),post_release_mean_table_support_z_N=mean_phase('table_force_world_N_z','post_release'),push_mean_tool_x_N=mean_phase('tool_force_world_N_x','push'),push_mean_table_x_N=mean_phase('table_force_world_N_x','push'),weight_N=float(rows[-1]['weight_N']),table_mu=sorted(set(x['mu_sliding'] for x in contacts if x['group']=='table')),tool_mu=sorted(set(x['mu_sliding'] for x in contacts if x['group']=='tool')))
result['checks']['record_integrity']=True
base=np.load(P/labels[0]/'trajectory.npz')
for name in labels[1:3]:
 z=np.load(P/name/'trajectory.npz');assert base.files==z.files
 assert all(np.array_equal(base[k],z[k]) for k in base.files)
result['checks']['three_dt05_trajectories_exactly_equal']=True
old=np.load(R/'validation/lift_minimal_20261021T000451/lift_final_dt05/trajectory.npz');new=np.load(P/'lift_regression/trajectory.npz')
assert old.files==new.files and all(np.array_equal(old[k],new[k]) for k in old.files)
result['checks']['lift_trajectory_exactly_equal_to_previous']=True
s=json.loads((P/'lift_regression/summary.json').read_text())
result['lift_regression']={'engineering_result':s['engineering_result'],'final_bottom_m':s['phase_end']['done']['object_bottom_m']}
# Compiled model checks exclude timestep only; source models are untouched.
a=mujoco.MjModel.from_xml_path(str(P/'push_dt05_a/scene.xml'))
b=mujoco.MjModel.from_xml_path(str(P/'legacy_push/minimal_scene/model/generated_push_development.xml'))
fields=['body_mass','body_inertia','body_gravcomp','geom_size','geom_friction','geom_solref','geom_solimp','geom_priority','geom_contype','geom_conaffinity','flex_radius','flex_damping','flex_stiffness','flex_edgestiffness','flex_edgedamping','eq_solref','eq_solimp','actuator_gainprm','actuator_biasprm','actuator_forcerange','actuator_ctrlrange','dof_damping','dof_frictionloss']
for field in fields:assert np.array_equal(getattr(a,field),getattr(b,field)),field
for field in ['gravity','integrator','solver','impratio','iterations','tolerance','noslip_iterations','cone','jacobian']:
 assert np.array_equal(getattr(a.opt,field),getattr(b.opt,field)),field
result['checks']['compiled_legacy_physics_identical_except_dt']=True
result['model_compared_fields']=fields
x=result['episodes']['push_dt05_a'];y=result['episodes']['push_dt025']
result['dt025_minus_dt05']={k:y[k]-x[k] for k in ['target_planar_error_raw_m','first_contact_s','release_s','max_applied_penetration_m','max_deformation_rms_m']}
result['dt025_minus_dt05']['final_center_delta_m']=(np.array(json.loads((P/'push_dt025/summary.json').read_text())['final_center_m'])-json.loads((P/'push_dt05_a/summary.json').read_text())['final_center_m']).tolist()
result['dt025_minus_dt05']['displacement_delta_m']=(np.array(y['object_displacement_m'])-x['object_displacement_m']).tolist()
(P/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'checks':result['checks'],'dt_comparison':result['dt025_minus_dt05'],'episodes':{k:{f:v[f] for f in ['object_displacement_m','target_planar_error_raw_m','first_contact_s','release_s','max_applied_penetration_m']} for k,v in result['episodes'].items()}},indent=2))
