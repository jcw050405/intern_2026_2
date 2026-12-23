from pathlib import Path
import json,csv,math,sys
import numpy as np
out=Path(Path('/tmp/ik_stab_out').read_text().strip())
selection={'REP_I60':'round5_insertion','I60_P01':'round2','I60_P02':'round3','I60_P03':'round1','I60_P04':'round1','I60_P05':'round4','I60_P06':'round4','I60_P07':'round4','REP_LIFT':'round5_lift','REP_PUSH':'round1'}
report={}
for ID,roundname in selection.items():
 p=out/roundname/ID
 if not (p/'summary.json').exists():continue
 s=json.loads((p/'summary.json').read_text());c=json.loads((p/'configuration.json').read_text());a=json.loads((p/'action.json').read_text());cal=json.loads((p/'calibration.json').read_text());metrics=list(csv.DictReader((p/'metrics.csv').open()))
 r={k:s.get(k) for k in ['task','status','J','score_valid','error_kind','error','failure_reason','termination_phase','simulated_seconds','evaluated_depth_m','post_release_s','max_applied_penetration_m','min_observed_volume_ratio']};r.update(path=str(p),properties=c['properties'],action=a['action'],calibrated_keff_N_mm=cal['keff_N_mm'],max_recorded_inversions=max(int(x['inverted_tetrahedra']) for x in metrics),warning_counters=s['warning_counters'])
 errs=[]
 for x in metrics:
  target=[float(x['command_wrist_'+v+'_m']) for v in 'xyz'];actual=[float(x['actual_wrist_x_m']),float(x['actual_wrist_y_m']),float(x['wrist_z_m'])];errs.append(float(np.linalg.norm(np.array(target)-actual)))
 r['EE_tracking_max_mm']=1000*max(errs);r['EE_tracking_final_mm']=1000*errs[-1]
 with np.load(p/'trajectory.npz') as ar:
  r['initial_zero_verified']=bool(np.array_equal(ar['qpos'][0,:6],np.zeros(6)) and np.array_equal(ar['ctrl'][0,:6],np.zeros(6)) and not ar['qvel'][0].any())
  angles=np.degrees(np.arccos(np.clip((np.einsum('nij,ij->n',ar['object_fit_R'],ar['object_fit_R'][0])-1)/2,-1,1)))
  r['max_object_rotation_deg']=float(angles.max());r['final_object_rotation_deg']=float(angles[-1]);r['EE_max_displacement_mm']=1000*float(np.linalg.norm(ar['wrist_pos']-ar['wrist_pos'][0],axis=1).max());r['object_max_displacement_mm']=1000*float(np.linalg.norm(ar['center']-ar['center'][0],axis=1).max());r['phase_end_rotations_deg']={ph:float(angles[np.flatnonzero(ar['phase']==ph)[-1]]) for ph in dict.fromkeys(ar['phase'].tolist())}
 auditfile=out/roundname/'audits'/(ID+'.json');r['transport_clearance']=json.loads(auditfile.read_text()).get('transport') if auditfile.exists() else None
 report[ID]=r
print(json.dumps(report,indent=2))
if len(report)==10:
 with (out/'final_results.json').open('x') as f:json.dump(report,f,indent=2)
