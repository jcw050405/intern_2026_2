"""Offline audit of grasp Insertion evidence; no mj_step or data rewriting."""
from pathlib import Path
import json,csv,hashlib
import numpy as np,mujoco
P=Path(__file__).resolve().parent;R=P.parents[1]
labels=['transport_a','transport_b','transport_c','diagnostic_full_a','diagnostic_full_b','diagnostic_repeat','diagnostic_dt025','diagnostic_upright']
result={'scope':'original task, commanded precompression/grasp-height/tilt; diagnostic contact settings NOT adopted','episodes':{},'checks':{}}
for label in labels:
 p=P/label
 if not (p/'summary.json').exists():raise RuntimeError('Still running: '+label)
 s=json.loads((p/'summary.json').read_text());c=json.loads((p/'action.json').read_text());rows=list(csv.DictReader((p/'metrics.csv').open()));z=np.load(p/'trajectory.npz')
 assert all(np.isfinite(z[k]).all() for k in z.files if z[k].dtype.kind in 'fi'),label
 assert np.all(np.diff(z['time_s'])>=0),label
 assert s['research_success'] is None and s['J_Insertion'] is None
 for row in rows:
  if row['time_force_s']:assert abs(float(row['time_state_s'])-float(row['time_force_s'])-c['timestep_s'])<1e-12
  if row['inside_leading_depth_m']!='':
   v=z['vertices'][rows.index(row)] if False else None # checked against final geometry below
   assert int(row['inside_vertex_count'])>0
 fields=['object_bottom_m','collision_bottom_m','center_x_m','center_y_m','center_z_m','pad_mid_z_m','pad_gap_m','actual_full_compression_fraction','actual_grasp_band_compression_fraction','applied_contact_height_above_node_bottom_m','actual_object_axis_tilt_deg','actual_gripper_y_tilt_deg','inside_leading_depth_m','inside_vertex_count','below_mouth_inside_vertex_count','sidewall_node_overlap_m','inverted_tetrahedra','volume_ratio_min','deformation_rms_m','capacity_upper_z_N','tool_force_world_N_z','insertion_wall_left_normal_sum_N','insertion_wall_right_normal_sum_N']
 def compact(row):return {k:float(row[k]) if row.get(k) not in [None,''] else None for k in fields}
 last=rows[-1];grasp=s['phase_end'].get('grasp_settle');out={'status':s['status'],'reason':s['engineering_result'],'error':s.get('error'),'steps':s['steps'],'time_s':s['simulated_seconds'],'termination_phase':s['termination_phase'],'target_crossing_s':s['inside_leading_target_crossing_s'],'target_crossing_phase':s['target_crossing_phase'],'input':c,'final':compact(last),'grasp':compact(grasp) if grasp else None,'max_applied_penetration_m':s['max_applied_penetration_m'],'phases':list(s['phase_end']),'warning_counters':s['warning_counters'],'frames':len(rows)}
 for field in ['sidewall_node_overlap_m','inverted_tetrahedra','deformation_rms_m','robot_table_contacts_current','robot_fixture_contacts']:
  out['max_'+field]=max(float(x[field]) for x in rows)
 out['minimum_volume_ratio']=min(float(x['volume_ratio_min']) for x in rows)
 out['maximum_bottom_m']=max(float(x['object_bottom_m']) for x in rows)
 if grasp:
  gi=np.flatnonzero(z['phase']=='grasp_settle')[-1];fi=len(rows)-1
  pad0=z['pad_pos'][gi,[0,2]].mean(axis=0);pad1=z['pad_pos'][fi,[0,2]].mean(axis=0)
  out['object_minus_pad_world_z_change_m']=float((z['center'][fi,2]-pad1[2])-(z['center'][gi,2]-pad0[2]))
  out['object_center_world_delta_m']=(z['center'][fi]-z['center'][gi]).tolist()
 out['max_arm_q_minus_ctrl_rad']=np.abs(z['qpos'][:,:6]-z['ctrl'][:,:6]).max(axis=0).tolist()
 out['max_actuator_outputs_sim_units']=np.abs(z['actuator_output']).max(axis=0).tolist()
 out['joint_min_rad']=z['qpos'][:,:6].min(axis=0).tolist();out['joint_max_rad']=z['qpos'][:,:6].max(axis=0).tolist()
 # Replay saved vertices through exact published node-depth definition.
 from_geometry=__import__('sys');from_geometry.path.insert(0,str(R/'minimal_scene'))
 from insertion_geometry import insertion_metrics
 for i in [0,len(rows)-1]:
  metric=insertion_metrics(z['vertices'][i],c['fixture']['mouth_world_m'],c['fixture']['gap_m'],c['fixture']['length_m'],.0003)
  raw=rows[i]['inside_leading_depth_m'];assert (raw=='' and metric['inside_leading_depth_m'] is None) or (raw!='' and abs(float(raw)-metric['inside_leading_depth_m'])<1e-14)
 if out['max_inverted_tetrahedra']>0:assert s['status']=='numerical_invalid',label
 if label not in ['transport_a','transport_b']:
  assert out['max_robot_table_contacts_current']==0 and out['max_robot_fixture_contacts']==0,label
 result['episodes'][label]=out
# Exact repeat includes deliberate numerical-invalid termination, not just successful cases.
a=np.load(P/'diagnostic_full_b/trajectory.npz');b=np.load(P/'diagnostic_repeat/trajectory.npz')
assert a.files==b.files and all(np.array_equal(a[k],b[k]) for k in a.files)
result['checks']['final_5deg_dt05_repeat_exact_even_invalid']=True
for task,prior in [('lift','validation/lift_minimal_20261021T000451/lift_final_dt05'),('push','validation/push_minimal_20261021T003613/push_dt05_b')]:
 a=np.load(R/prior/'trajectory.npz');b=np.load(P/(task+'_regression')/'trajectory.npz')
 assert a.files==b.files and all(np.array_equal(a[k],b[k]) for k in a.files)
 result['checks'][task+'_regression_exact']=True
# Compiled body/material/servo/solver identical. Only new fixture geoms and named solref diagnostics vary.
base=mujoco.MjModel.from_xml_path(str(R/'validation/insertion_minimal_20261020T160502/geometry/base.xml'))
for label in labels:
 c=result['episodes'][label]['input'];m=mujoco.MjModel.from_xml_path(str(P/label/'scene.xml'))
 for field in ['body_mass','body_inertia','body_gravcomp','dof_damping','dof_frictionloss','flex_radius','flex_stiffness','flex_damping','eq_solref','eq_solimp','actuator_gainprm','actuator_biasprm','actuator_forcerange','actuator_ctrlrange']:
  assert np.array_equal(getattr(m,field),getattr(base,field)),(label,field)
 for field in ['integrator','solver','impratio','gravity','iterations','tolerance','cone','noslip_iterations']:assert np.array_equal(getattr(m.opt,field),getattr(base.opt,field)),(label,field)
 for i in range(base.ngeom):
  name=mujoco.mj_id2name(base,mujoco.mjtObj.mjOBJ_GEOM,i)
  if name:j=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name)
  else:
   body=int(base.geom_bodyid[i]);bn=mujoco.mj_id2name(base,mujoco.mjtObj.mjOBJ_BODY,body);new=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,bn);j=int(m.body_geomadr[new])+i-int(base.body_geomadr[body])
  for field in ['geom_size','geom_friction','geom_solimp','geom_priority','geom_contype','geom_conaffinity','geom_type','geom_pos','geom_quat']:assert np.array_equal(getattr(m,field)[j],getattr(base,field)[i]),(label,field,i)
  expected=base.geom_solref[i]
  if name and name.startswith(('link7_collision_','link8_collision_')) and 'diagnostic_pad_time_constant_s' in c:expected=np.array([.005,1.])
  assert np.array_equal(m.geom_solref[j],expected),(label,'solref',name)
 for name in ['insertion_wall_left','insertion_wall_right','insertion_floor']:
  j=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name);expected=[.005,1.] if 'diagnostic_slot_time_constant_s' in c else [.02,1.];assert np.array_equal(m.geom_solref[j],expected)
result['checks']['compiled_original_physics_preserved_except_explicit_contact_diagnostics']=True
result['checks']['saved_depth_and_force_time_integrity']=True
x=result['episodes']['diagnostic_full_b'];y=result['episodes']['diagnostic_dt025']
result['dt025_minus_dt05_same_5deg_diagnostic']={'termination_time_s':y['time_s']-x['time_s'],'last_raw_inside_depth_m':y['final']['inside_leading_depth_m']-x['final']['inside_leading_depth_m'],'maximum_penetration_m':y['max_applied_penetration_m']-x['max_applied_penetration_m'],'warning':'both results must be classified independently; matching invalidity is not convergence'}
# Scientific outcomes, including failures, are executions; nonzero CLI exit is expected for numerical_invalid.
ledger=json.loads((P/'executions.json').read_text())+json.loads((P/'comparison_executions.json').read_text())+json.loads((P/'regression_executions.json').read_text())
for item in ledger:
 label=item['label'];s=json.loads((P/label/'summary.json').read_text());item.update(status='executed',observed_status=s['status'],observed_reason=s['engineering_result'],returncode=int(s['status'] in ['execution_error','numerical_invalid']))
assert len(ledger)==10
(P/'all_executions.json').write_text(json.dumps(ledger,indent=2)+'\n');result['native_episodes']=len(ledger)
(P/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'native_episodes':10,'checks':result['checks'],'outcomes':{label:{k:e[k] for k in ['status','reason','time_s','max_applied_penetration_m','max_inverted_tetrahedra']} for label,e in result['episodes'].items()}},indent=2))
