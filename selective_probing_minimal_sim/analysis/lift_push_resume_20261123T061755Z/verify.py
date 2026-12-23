from pathlib import Path
import json,sys,hashlib
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1];OLD=WORK.parent/'lift_push_final_20261122T112342Z';sys.path.insert(0,str(OLD));import run as base
from research_spec import lift_score,lift_shape_score,push_score

def main():
 before=json.loads((WORK/'preflight.json').read_text());checked=0
 for rel,h in before['completed_immutable_hashes'].items():assert base.p.digest(ROOT/rel)==h;checked+=1
 for rel,s in before['trajectory_metadata'].items():
  now=(ROOT/rel).stat();assert now.st_size==s['bytes'] and now.st_mtime_ns==s['mtime_ns']
 result=dict(original_712_immutable_record_hashes_unchanged=checked,original_712_trajectories_unchanged=True,score_and_physics_source_unchanged=True,tasks={})
 for task,seed in [('lift',2026112203),('push',2026112204)]:
  path=OLD/(task+'_main')
  if not path.exists():result['tasks'][task]=dict(finished=0,started=False);continue
  base.p.verify_frozen(path);rows=[json.loads(s) for s in (path/'design/samples.jsonl').read_text().splitlines()];assert len(rows)==1024 and all(r['task']==task and r['seed']==seed for r in rows)
  n=valid=0
  for row in rows:
   f=path/'rows'/(row['sample_id']+'.json')
   if not f.exists():continue
   rec=json.loads(f.read_text())
   if rec['state']!='finished':continue
   receipt=json.loads((path/'worker_results'/(row['sample_id']+'.json')).read_text());assert receipt['sample']==rec['sample']==row and receipt['result']['J']==rec['result']['J'];n+=1
   sf=path/'episodes'/task/row['sample_id']/'summary.json'
   if sf.exists():
    s=json.loads(sf.read_text());assert s['J']==rec['result']['J']
    if s['J'] is not None:
     expected=lift_score(s['R_hold'],s['max_compression_fraction']) if task=='lift' else push_score(s['position_error_m'],s['fallen'])
     np.testing.assert_allclose(s['J'],expected,rtol=0,atol=1e-12);valid+=1
   assert rec['result'].get('input_verified') is not False
  rt=json.loads((path/'runtime.json').read_text());assert rt.get('ended_at_unix'),'Coordinator still running'
  result['tasks'][task]=dict(finished=n,valid_scores_recomputed=valid,seed=seed,runtime=rt['state'])
 for p in list((WORK/'state_before').iterdir()):assert p.is_file()
 result['no_source_modifications']=base.p.fingerprints()==before['source_fingerprints']
 assert result['no_source_modifications']
 (WORK/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
