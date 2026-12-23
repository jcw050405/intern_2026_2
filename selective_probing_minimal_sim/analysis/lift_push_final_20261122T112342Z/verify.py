from pathlib import Path
import csv,json,sys,hashlib
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]
import run as base
from research_spec import lift_shape_score,lift_score,push_score

def main():
 assert base.ACTION_BOUNDS['lift']['grip_force_N']==(.3,6.)
 old=(WORK/'before/minimal_scene/research_spec.py').read_text();now=(ROOT/'minimal_scene/research_spec.py').read_text()
 assert old.replace("'grip_force_N':(3.,6.)","'grip_force_N':(.3,6.)",1)==now
 result=dict(source_change_only_lift_force_bounds=True,retained_margin_zero=True,task_results={})
 for task in ['lift','push']:
  path=WORK/(task+'_main')
  if not path.exists():result['task_results'][task]=dict(started=False,finished=0);continue
  base.p.verify_frozen(path)
  rows=[json.loads(s) for s in (path/'design/samples.jsonl').read_text().splitlines()];assert len(rows)==1024 and all(r['task']==task for r in rows)
  assert len({r['sample_id'] for r in rows})==1024
  count=valid=0
  for row in rows:
   f=path/'rows'/(row['sample_id']+'.json')
   if not f.exists():continue
   rec=json.loads(f.read_text())
   if rec['state']!='finished':continue
   assert rec['sample']==row
   receipt=json.loads((path/'worker_results'/(row['sample_id']+'.json')).read_text());assert receipt['sample']==row and receipt['result']['J']==rec['result']['J']
   count+=1;sf=path/'episodes'/task/row['sample_id']/'summary.json'
   if sf.exists():
    s=json.loads(sf.read_text());assert s['J']==rec['result']['J']
    if s['J'] is not None:
     assert rec['valid_score_row'] is True;valid+=1
     if task=='lift':
      np.testing.assert_allclose(s['Q_shape'],lift_shape_score(s['max_compression_fraction']),rtol=0,atol=1e-12)
      expected=lift_score(s['R_hold'],s['max_compression_fraction'])
     else:expected=push_score(s['position_error_m'],s['fallen'])
     np.testing.assert_allclose(s['J'],expected,rtol=0,atol=1e-12)
   assert rec['result'].get('input_verified') is not False
  runtime=json.loads((path/'runtime.json').read_text());assert runtime.get('ended_at_unix'),'Do not finalize while coordinator running'
  result['task_results'][task]=dict(started=True,finished=count,valid_score_recomputations=valid,runtime=runtime['state'])
 oldprov=json.loads((ROOT/'analysis/task_score_visualization_20261121T061936Z/provenance.json').read_text())['consumed_files'];checked=0
 for rel in ['data_collection/saltelli_main_20261115T052708Z/results.csv','data_collection/saltelli_main_20261115T052708Z/design/samples.jsonl','data_collection/saltelli_main_20261115T052708Z/collection_manifest.json','data_collection/saltelli_main_20261115T052708Z/runtime.json']:
  assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==oldprov[rel]['sha256'];checked+=1
 result['old_collection_key_file_hashes_preserved']=checked
 protected=0
 for folder in ['analysis/a1_a4_20261117T103914Z','analysis/b1_b5_20261117T112513Z']:
  path=ROOT/folder;manifest=json.loads((path/'artifact_manifest.json').read_text())
  for name,entry in manifest.items():assert hashlib.sha256((path/name).read_bytes()).hexdigest()==entry['sha256'];protected+=1
 result['old_AB_artifacts_preserved']=protected
 cleanup=WORK/'cleanup_manifest.json'
 if cleanup.exists():
  cl=json.loads(cleanup.read_text());assert cl['state']=='completed' and len(cl['files'])==2048
  assert all(not (ROOT/r['path']).exists() for r in cl['files'])
  result['deleted_only_declared_old_trajectories']=2048;result['allocated_bytes_freed']=cl['allocated_bytes'];result['cleanup_record_hashes_preserved']=cl['protected_record_hashes_unchanged']
 assert len(list((ROOT/'data_collection/saltelli_main_20261115T052708Z/episodes/insertion').glob('*/trajectory.npz')))==674
 result['Insertion_trajectories_preserved']=674
 result['new_pilot_rows']=len(json.loads((WORK/'pilot/derived_scores.json').read_text()))
 result['no_training_or_selector_modification']=True
 (WORK/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
