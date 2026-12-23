from pathlib import Path
import json,hashlib,difflib,sys,shutil
import numpy as np
sys.path.insert(0,'minimal_scene')
from research_spec import mass_matches
from collect_preliminary import prepare,fingerprints,is_ik,validate_design
out=Path(Path('/tmp/ik_stab_out').read_text().strip());reports=json.loads((out/'final_results.json').read_text());protected=json.loads((out/'protected_before.json').read_text());assert len(reports)==10
assert all(Path(p).stat().st_size==v[0] and Path(p).stat().st_mtime_ns==v[1] for p,v in protected.items())
for ID,r in reports.items():
 p=Path(r['path']);s=json.loads((p/'summary.json').read_text());c=json.loads((p/'configuration.json').read_text());a=json.loads((p/'action.json').read_text());cal=json.loads((p/'calibration.json').read_text());task=s['task']
 assert r['initial_zero_verified'] and not any(s['warning_counters']) and r['max_recorded_inversions']==0
 assert c['execution']['insertion_lift_m']==.06 and c['fixture']['width_ratio']==.95
 assert s['mass_verification']['passed'] and mass_matches(s['mass_verification']['compiled_flex_kg'],c['properties']['mass_kg'])
 assert abs(cal['keff_N_mm']/c['properties']['keff_N_mm']-1)<.05
 if ID.startswith('I60_P') or ID=='REP_I60':ref=Path('validation/insertion_lift60_20261108T221351')/ID
 elif ID=='REP_LIFT':ref=Path('validation/task_recovery_20261108/lift')
 else:ref=Path('validation/task_recovery_20261108/push_workspace/push')
 assert a['action']==json.loads((ref/'action.json').read_text())['action']
 if not s['score_valid']:assert s['J'] is None
 assert (p/'trajectory.npz').stat().st_size>0 and (p/'scene.xml').stat().st_size>0
for name in ['research_spec.py','material_calibration.py','grasp_development.py','push_development.py','build_piper_scene.py']:
 assert (out/'source_before/minimal_scene'/name).read_bytes()==(Path('minimal_scene')/name).read_bytes(),name
for name in ['research_tasks.py','grasp_insertion_geometry.py']:
 assert (out/'candidate_v4/minimal_scene'/name).read_bytes()==(Path('minimal_scene')/name).read_bytes()
prepared=json.loads((out/'collection_prepared_final.json').read_text());path=Path(prepared['path']);original=Path('data_collection/saltelli_preliminary_v3_20261104');rows=prepare(path,original)
assert len(rows)==3072 and not (path/'rows').exists() and not (path/'episodes').exists() and not (path/'collector.lock').exists()
assert json.loads((path/'collection_manifest.json').read_text())['source_fingerprints']==fingerprints()
sample_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path('data_collection/saltelli_20261103T205659/design/samples.jsonl'),Path('data_collection/saltelli_preliminary_v2_20261104/design/samples.jsonl'),original/'design/samples.jsonl',path/'design/samples.jsonl']}
assert len(set(sample_hashes.values()))==1
assert is_ik({'status':'execution_error','error_kind':'ik','error':"IKError('Cartesian path requires a discontinuous wrist branch')"})
changed=[]
with (out/'code_changes.patch').open('x') as stream:
 for p in (out/'source_before').rglob('*'):
  if p.is_file():
   rel=p.relative_to(out/'source_before');now=Path(rel)
   if now.read_bytes()!=p.read_bytes():
    changed.append(str(rel));stream.writelines(difflib.unified_diff(p.read_text().splitlines(True),now.read_text().splitlines(True),fromfile='before/'+str(rel),tofile='after/'+str(rel)))
attempts=sum(len(json.loads(p.read_text())) for p in out.glob('round*/results.json'))
verification=dict(attempts=attempts,latest_conditions=10,valid_scores=sum(v['score_valid'] for v in reports.values()),zero_scores=sum(v['J']==0 for v in reports.values()),IK_errors=sum(v['error_kind']=='ik' for v in reports.values()),numerical_invalid=sum(v['status']=='numerical_invalid' for v in reports.values()),safety_stops=[k for k,v in reports.items() if not v['score_valid']],software_regressions_passed=47,recorded_IK_and_bounded_route_diagnostics='passed; no physics steps',changed_source_files=changed,protected_original_files_unchanged=len(protected),sample_hashes=sample_hashes,prepared_collection=str(path),collection_attempts=0,code_config_fingerprint_matches=True,old_results_inherited=False,calibrations_within_5_percent=True,new_calibrations=0,root_task_code_matches_validated_candidate=True,validation_versions='Per-episode source snapshots preserved; final selection recorded in final_results.json. Later changes only affect diagnosed branches; no re-labeling of old runs.',ready_for_collection=False,unresolved=['P01 actual actuator tracking unsafe; feedback declined','P03 fixed-orientation tool/table interference; orientation change declined','Insertion post-release rotation about29deg and contact penetration need physical review'],source_fingerprints=fingerprints(),disk_free_bytes=shutil.disk_usage('.').free)
with (out/'verification.json').open('x') as f:json.dump(verification,f,indent=2)
shutil.copy2('/tmp/ik_stab_final_tests.log',out/'diagnostics/final_tests.log')
print(json.dumps({k:v for k,v in verification.items() if k not in ['source_fingerprints','sample_hashes']},indent=2))
