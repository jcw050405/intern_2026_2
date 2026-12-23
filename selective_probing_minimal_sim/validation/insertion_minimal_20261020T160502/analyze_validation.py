"""Offline evidence checks; no physics integration."""
import json,csv
from pathlib import Path
import numpy as np
import mujoco
P=Path(__file__).resolve().parent;R=P.parents[1]
ledger=json.loads((P/'executions.json').read_text());last=json.loads((P/'final_execution.json').read_text());ledger=ledger+[last,json.loads((P/'last_execution.json').read_text())]
assert len(ledger)==8 and all(x['status']=='executed' and x['returncode']==0 for x in ledger)
(P/'all_executions.json').write_text(json.dumps(ledger,indent=2)+'\n')
labels=['wide_dt05_a','wide_dt05_b','wide_dt05_c','wide_dt025','wide_dt05_final','wide_dt05_verified']
result={'scope':'bounded engineering baseline; physical Insertion not reached','physics_episodes':8,'checks':{},'episodes':{}}
for name in labels:
 p=P/name;s=json.loads((p/'summary.json').read_text());z=np.load(p/'trajectory.npz');rows=list(csv.DictReader((p/'metrics.csv').open()))
 assert s['status']=='physical_stop' and s['engineering_result']=='tool_contact_absent_raw'
 assert s['research_success'] is None and s['J_Insertion'] is None and s['inside_leading_target_crossing_s'] is None
 assert not any(s['warning_counters'])
 assert all(np.isfinite(z[k]).all() for k in z.files if z[k].dtype.kind in 'fi')
 assert np.all(np.diff(z['time_s'])>=0)
 assert all(int(row['inside_vertex_count'])==0 and row['inside_leading_depth_m']=='' for row in rows)
 assert max(int(x['robot_fixture_contacts']) for x in rows)==0
 assert max(int(x['inverted_tetrahedra']) for x in rows)==0
 assert all(s['phase_end'][phase]['time_state_s']>=0 for phase in s['phase_end'])
 events=[json.loads(x) for x in (p/'events.jsonl').read_text().splitlines()]
 phases=[e['phase'] for e in events if e['type']=='phase_enter']
 assert phases==['initial','initial_settle','approach','close','grasp_settle','transfer_up']
 assert events[-1]['type']=='physical_stop' and events[-1]['time_s']==s['simulated_seconds']
 g=s['phase_end']['grasp_settle'];end=s['phase_end']['transfer_up']
 assert end['tool_contacts_current']==0 and end['table_contacts_current']>0
 assert all(int(row['insertion_wall_left_contacts_current'])==int(row['insertion_wall_right_contacts_current'])==int(row['insertion_floor_contacts_current'])==0 for row in rows)
 contacts=[json.loads(x) for x in (p/'contacts.jsonl').read_text().splitlines()]
 assert {x['group'] for x in contacts}=={'table','tool'}
 for row in rows:
  if row['time_force_s']:assert abs(float(row['time_state_s'])-float(row['time_force_s'])-json.loads((p/'action.json').read_text())['timestep_s'])<1e-12
 def mx(key):return max(abs(float(x[key])) for x in rows if x[key])
 a={'status':s['status'],'engineering_result':s['engineering_result'],'steps':s['steps'],'stop_time_s':s['simulated_seconds'],'inside_leading_depth_m':None,'last_phase':phases[-1],
    'final_unqualified_leading_depth_m':end['leading_depth_m'],'final_table_node_clearance_m':end['object_bottom_m'],'final_table_collision_clearance_m':end['collision_bottom_m'],
    'max_applied_penetration_m':s['max_applied_penetration_m'],'max_deformation_rms_m':mx('deformation_rms_m'),'max_force_projection_error_N':mx('force_projection_error_N'),'max_momentum_error_N':mx('momentum_error_N'),
    'wrist_rise_after_grasp_m':end['actual_wrist_z_m']-g['actual_wrist_z_m'],'command_wrist_rise_after_grasp_m':end['command_wrist_z_m']-g['command_wrist_z_m'],
    'pad_mid_rise_after_grasp_m':end['pad_mid_z_m']-g['pad_mid_z_m'],'object_center_rise_after_grasp_m':end['center_z_m']-g['center_z_m'],
    'object_minus_pad_world_z_change_m':(end['center_z_m']-end['pad_mid_z_m'])-(g['center_z_m']-g['pad_mid_z_m']),
    'grasp_pad_gap_m':g['pad_gap_m'],'final_pad_gap_m':end['pad_gap_m'],'final_table_support_N':end['table_force_world_N_z'],'weight_N':end['weight_N'],
    'final_center_world_m':[end['center_x_m'],end['center_y_m'],end['center_z_m']],'frames':len(rows),'contacts_records':len(contacts)}
 result['episodes'][name]=a
base=np.load(P/'wide_dt05_a/trajectory.npz')
for name in ['wide_dt05_b','wide_dt05_c','wide_dt05_final','wide_dt05_verified']:
 z=np.load(P/name/'trajectory.npz');assert z.files==base.files and all(np.array_equal(z[k],base[k]) for k in base.files)
result['checks']['five_dt05_trajectories_exactly_equal_including_final_fixes']=True
for task,prior in [('lift','validation/lift_minimal_20261021T000451/lift_final_dt05'),('push','validation/push_minimal_20261021T003613/push_dt05_b')]:
 old=np.load(R/prior/'trajectory.npz');new=np.load(P/(task+'_regression')/'trajectory.npz');assert old.files==new.files and all(np.array_equal(old[k],new[k]) for k in old.files)
 result['checks'][task+'_regression_exact_match']=True
ns=json.loads((P/'narrow_gate/summary.json').read_text());assert ns['steps']==0 and ns['status']=='geometry_blocked'
result['checks']['narrow_gate_zero_steps']=True
result['geometry']=json.loads((P/'geometry/final_gate.json').read_text());assert result['geometry']['wide']['pass'] and not result['geometry']['narrow']['pass']
result['height_geometry_checks']=json.loads((P/'geometry/provisional_height_checks.json').read_text());assert all(not v['pass'] for v in result['height_geometry_checks'].values())
# Added fixtures may enlarge world geom arrays; all original model entries match.
a=mujoco.MjModel.from_xml_path(str(P/'wide_dt05_final/scene.xml'));b=mujoco.MjModel.from_xml_path(str(P/'geometry/base.xml'))
attrs=['body_mass','body_inertia','body_gravcomp','dof_damping','dof_frictionloss','flex_radius','flex_stiffness','flex_damping','flex_edgestiffness','eq_solref','eq_solimp','actuator_gainprm','actuator_biasprm','actuator_forcerange','actuator_ctrlrange']
for field in attrs:assert np.array_equal(getattr(a,field),getattr(b,field)),field
for i in range(b.ngeom):
 name=mujoco.mj_id2name(b,mujoco.mjtObj.mjOBJ_GEOM,i)
 j=mujoco.mj_name2id(a,mujoco.mjtObj.mjOBJ_GEOM,name) if name else i
 # added world fixtures shift body-geom IDs, so match unnamed body geoms by body and within-body index.
 if not name:
  body=int(b.geom_bodyid[i]);bodyname=mujoco.mj_id2name(b,mujoco.mjtObj.mjOBJ_BODY,body)
  abody=mujoco.mj_name2id(a,mujoco.mjtObj.mjOBJ_BODY,bodyname)
  j=int(a.body_geomadr[abody])+i-int(b.body_geomadr[body])
 for field in ['geom_size','geom_friction','geom_solref','geom_solimp','geom_priority','geom_contype','geom_conaffinity','geom_type','geom_pos','geom_quat']:
  assert np.array_equal(getattr(a,field)[j],getattr(b,field)[i]),(field,i,j)
for field in ['timestep','integrator','solver','impratio','gravity','iterations','tolerance','cone','noslip_iterations']:assert np.array_equal(getattr(a.opt,field),getattr(b.opt,field)),field
result['checks']['original_model_physics_preserved_with_only_three_fixture_geoms_added']=True
assert a.ngeom==b.ngeom+3
x=result['episodes']['wide_dt05_a'];y=result['episodes']['wide_dt025']
result['dt025_minus_dt05_preparation_only']={k:y[k]-x[k] for k in ['stop_time_s','final_table_node_clearance_m','max_applied_penetration_m','max_deformation_rms_m','wrist_rise_after_grasp_m','object_center_rise_after_grasp_m']}
result['checks']['data_and_force_time_integrity']=True
result['native_unexercised_phases']=['transfer_over','insert','terminal_observe','done']
(P/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'checks':result['checks'],'dt_preparation':result['dt025_minus_dt05_preparation_only'],'baseline':result['episodes']['wide_dt05_a']},indent=2))
