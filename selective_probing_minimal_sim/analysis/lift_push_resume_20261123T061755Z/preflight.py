from pathlib import Path
import json,sys,hashlib,shutil,fcntl,time
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1];OLD=ROOT/'analysis/lift_push_final_20261122T112342Z';COL=OLD/'lift_main'
sys.path.insert(0,str(ROOT/'minimal_scene'));import collect_parallel as cp

def main():
 assert not (WORK/'preflight.json').exists(),'Preflight already saved; no silent overwrite'
 manifest=cp.verify_frozen(COL);rows=[json.loads(s) for s in (COL/'design/samples.jsonl').read_text().splitlines()]
 assert len(rows)==1024 and rows[0]['seed']==2026112203
 for lockname in ['collector.lock','workers.lock']:
  with (COL/lockname).open('a') as f:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
 completed=[];pending=[];hashes={};assets={}
 for row in rows:
  sid=row['sample_id'];f=COL/'rows'/(sid+'.json')
  if not f.exists():pending.append(sid);continue
  rec=json.loads(f.read_text());assert rec['state']=='finished' and rec['sample']==row
  receipt=json.loads((COL/'worker_results'/(sid+'.json')).read_text());assert receipt['sample']==row
  assert receipt['result']==rec['result'] or cp.normalize_result(receipt['result'])[0]==rec['result']
  assert receipt['source_fingerprints']==manifest['source_fingerprints']
  cp.validate_episode_completion(COL,row,receipt['result'])
  for g in [f,COL/'worker_results'/(sid+'.json'),COL/'episodes/lift'/sid/'summary.json',COL/'episodes/lift'/sid/'episode_complete.json']:
   hashes[str(g.relative_to(ROOT))]=cp.digest(g)
  trajectory=COL/'episodes/lift'/sid/'trajectory.npz';st=trajectory.stat();assets[str(trajectory.relative_to(ROOT))]=dict(bytes=st.st_size,mtime_ns=st.st_mtime_ns)
  completed.append(sid)
  if len(completed)%100==0:print('verified completed',len(completed),flush=True)
 assert completed==[f'lift_{i:04d}' for i in range(712)]
 assert pending==[f'lift_{i:04d}' for i in range(712,1024)]
 assert not (OLD/'push_main').exists()
 before=WORK/'state_before';before.mkdir()
 for name in ['runtime.json','progress.json','results.csv','collection_manifest.json','STOP_REQUESTED.json','safety_guard.json','derived_scores.csv','derived_scores.json']:
  if (COL/name).exists():shutil.copy2(COL/name,before/name)
 for name in ['REPORT.md','new_data_summary.json','verification.json','stop_analysis.json']:
  shutil.copy2(OLD/name,before/('previous_'+name))
 data=dict(collection=str(COL),completed=completed,pending=pending,completed_immutable_hashes=hashes,trajectory_metadata=assets,source_fingerprints=manifest['source_fingerprints'],design_fingerprints=manifest['design_fingerprints'],lift_seed=2026112203,push_seed=2026112204,no_source_or_physics_changes=True,receipt_assets_all_verified=True,checkpoint_archive=str(before),time_unix=time.time())
 (WORK/'preflight.json').write_text(json.dumps(data,indent=2)+'\n');print('SAFE RESUME:712 completed,312 pending; Push not yet prepared.',flush=True)
if __name__=='__main__':main()
