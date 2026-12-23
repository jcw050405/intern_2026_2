from pathlib import Path
import json,numpy as np,csv,xml.etree.ElementTree as ET,hashlib
out=Path('/tmp/lift60_output_path').read_text().strip();out=Path(out)
manifest=json.loads((out/'manifest.json').read_text());report={}
for case in manifest['cases']:
 ID=case['id'];p=out/ID
 if not (p/'summary.json').exists():continue
 s=json.loads((p/'summary.json').read_text());a0=json.loads((p/'action.json').read_text());c=json.loads((p/'configuration.json').read_text());cal=json.loads((p/'calibration.json').read_text())
 assert a0['action']==case['action'];assert c['properties']=={k:case[k] for k in ['mass_kg','keff_N_mm','mu_table']}
 assert c['execution']['insertion_lift_m']==.06
 r={k:s.get(k) for k in ['status','J','score_valid','error_kind','error','failure_reason','termination_phase','simulated_seconds','evaluated_depth_m','max_applied_penetration_m','min_observed_volume_ratio','grasp_force_sum_N','post_release_s']}
 r['applied_mass_kg']=s.get('mass_verification',{}).get('compiled_flex_kg');r['measured_keff_N_mm']=cal['keff_N_mm'];r['initial_pose_verified']=False
 if (p/'trajectory.npz').exists():
  with np.load(p/'trajectory.npz') as a:
   r['initial_pose_verified']=bool(np.array_equal(a['qpos'][0,:6],np.zeros(6)) and np.array_equal(a['ctrl'][0,:6],np.zeros(6)) and not a['qvel'][0].any())
   R=a['object_fit_R'];E=a['wrist_R'];angles=np.degrees(np.arccos(np.clip((np.einsum('nij,ij->n',R,R[0])-1)/2,-1,1)))
   eeangles=np.degrees(np.arccos(np.clip((np.einsum('nij,ij->n',E,E[0])-1)/2,-1,1)))
   r['final_object_rotation_deg']=float(angles[-1]);r['max_object_rotation_deg']=float(angles.max());r['phase_end_rotations_deg']={};r['phase_end_ee_rotations_deg']={}
   for ph in dict.fromkeys(a['phase'].tolist()):
    j=np.flatnonzero(a['phase']==ph)[-1];r['phase_end_rotations_deg'][ph]=float(angles[j]);r['phase_end_ee_rotations_deg'][ph]=float(eeangles[j])
   r['EE_max_m']=float(np.linalg.norm(a['wrist_pos']-a['wrist_pos'][0],axis=1).max());r['object_max_m']=float(np.linalg.norm(a['center']-a['center'][0],axis=1).max())
   if case['task']=='insertion' and np.any(a['phase']=='lift'):
    j=np.flatnonzero(a['phase']=='lift')[-1];k=np.flatnonzero(a['phase']=='grasp_settle')[-1]
    r['actual_lift_ee_delta_z_m']=float(a['wrist_pos'][j,2]-a['wrist_pos'][k,2]);r['post_lift_min_node_world_z_m']=float(a['vertices'][j,:,2].min());r['post_lift_center_world_z_m']=float(a['center'][j,2])
    radius=float(ET.parse(p/'scene.xml').getroot().find('.//flexcomp').get('radius'));r['post_lift_envelope_above_wall_top_m']=r['post_lift_min_node_world_z_m']-radius-a0['fixture']['mouth_world_m'][2]
 r['clearance_audit']=json.loads((out/'audits'/(ID+'.json')).read_text()).get('transport')
 if s['status'] in ['execution_error','numerical_invalid']:assert s['J'] is None
 report[ID]=r
print(json.dumps(report,indent=2));
if len(report)==8:
 with (out/'analysis_summary.json').open('x') as f:json.dump(report,f,indent=2)
