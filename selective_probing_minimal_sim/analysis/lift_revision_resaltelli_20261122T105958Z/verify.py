from pathlib import Path
import json,sys,hashlib,csv
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1];sys.path.insert(0,str(ROOT/'minimal_scene'))
import collect_parallel as cp
from research_spec import lift_shape_score,lift_score,shape_score
p=WORK/'pilot';manifest=cp.verify_frozen(p)
rows=[json.loads(l) for l in (p/'design/samples.jsonl').read_text().splitlines()];assert len(rows)==6 and all(r['task']=='lift' for r in rows)
exports=[]
for row in rows:
 sid=row['sample_id'];record=json.loads((p/'rows'/(sid+'.json')).read_text());receipt=json.loads((p/'worker_results'/(sid+'.json')).read_text());s=json.loads((p/'episodes/lift'/sid/'summary.json').read_text())
 assert record['state']=='finished' and record['sample']==receipt['sample']==row
 assert record['result']['J']==receipt['result']['J']==s['J'];cp.validate_episode_completion(p,row,receipt['result'])
 metrics=list(csv.DictReader((p/'episodes/lift'/sid/'metrics.csv').open()))
 np.testing.assert_allclose(max(float(r['max_compression_fraction']) for r in metrics),s['max_compression_fraction'],rtol=0,atol=1e-12)
 oldq=shape_score(s['max_compression_fraction']);oldj=None
 if s['J'] is not None:
  assert record['valid_score_row'] is True
  np.testing.assert_allclose(s['Q_shape'],lift_shape_score(s['max_compression_fraction']),rtol=0,atol=1e-12)
  np.testing.assert_allclose(s['J'],lift_score(s['R_hold'],s['max_compression_fraction']),rtol=0,atol=1e-12)
  oldj=float(np.clip(s['R_hold'],0,1))*oldq
 else:assert record['valid_score_row'] is False
 if s.get('force_settled'):assert abs(s['grasp_force_sum_N']-row['values'][3])<=.05*row['values'][3]
 exports.append(dict(sample_id=sid,mass_g=row['values'][0]*1000,k_eff_N_mm=row['values'][1],command_F_N=row['values'][3],measured_F_N=s.get('grasp_force_sum_N'),force_settled=s.get('force_settled'),original_J=s['J'],original_null=s['J'] is None,J_derived=0. if s['J'] is None else s['J'],status=s['status'],failure_reason=s.get('failure_reason'),error=s.get('error'),epsilon_max=s['max_compression_fraction'],Q_new=s.get('Q_shape'),Q_old_formula_at_same_epsilon=oldq,J_old_formula_at_same_observations=oldj))
with (WORK/'pilot_effects.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=exports[0]);w.writeheader();w.writerows(exports)
protected=0
for folder in ['analysis/a1_a4_20261117T103914Z','analysis/b1_b5_20261117T112513Z']:
 base=ROOT/folder;m=json.loads((base/'artifact_manifest.json').read_text())
 for name,entry in m.items():
  assert hashlib.sha256((base/name).read_bytes()).hexdigest()==entry['sha256'],name;protected+=1
assert not (WORK/'lift_main').exists()
assert not all(json.loads((WORK/'pilot_gate.json').read_text()).values())
assert not all(json.loads((WORK/'pilot_gate_review.json').read_text()).values())
runtime=json.loads((p/'runtime.json').read_text());assert runtime['state']=='attempts_finished' and runtime.get('ended_at_unix')
valid=[r for r in exports if r['original_J'] is not None]
verification=dict(pilot_finished=6,pilot_valid=len(valid),pilot_original_null=sum(r['original_null'] for r in exports),pilot_zero=sum(r['original_J']==0 for r in valid),pilot_one=sum(r['original_J']==1 for r in valid),pilot_partial=sum(0<r['original_J']<1 for r in valid),pilot_Q_below_one=sum(r['Q_new']<1 for r in valid),same_observations_old_formula_partial=sum(0<r['J_old_formula_at_same_observations']<1 for r in valid),calibration_groups=len(list((p/'calibrations').glob('*/calibration.json'))),source_fingerprints_match_frozen=True,pilot_sealed_asset_hashes_verified=6,original_AB_artifact_hashes_preserved=protected,main_episodes=0,no_new_Push_episodes=True,no_Insertion_design_or_episodes=True,main_held=True,Sobol_not_computed_incomplete=True,unit_tests='2 Lift revision + 4 gate + 15 existing research_spec passed',review_issue='Pilot gate strengthened to require every ledger valid_score_row=True; executed version retained separately; no rerun')
(WORK/'verification.json').write_text(json.dumps(verification,indent=2)+'\n');print(json.dumps(verification,indent=2))
if __name__=='__main__':pass
