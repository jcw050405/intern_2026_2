"""Resume frozen rows only. Expected inversion is a recorded outcome, not a system crash."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import json,sys,fcntl,time,shutil,hashlib
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1];OLD=ROOT/'analysis/lift_push_final_20261122T112342Z'
sys.path.insert(0,str(OLD));import run as base
p=base.p

def resume_worker(path,row):
 if row['task'] not in ('lift','push'):raise RuntimeError('Insertion is not authorized')
 if row['task']=='lift' and row['row_index']<712:raise RuntimeError('Previously completed Lift row must never be executed')
 session=json.loads((WORK/'session_manifest.json').read_text());assert p.digest(WORK/'resume.py')==session['driver_sha256']
 result=p.execute_worker(path,row)
 # Known mesh-inversion rows terminate and seal normally. Preserve their nulls.
 guard=WORK/('guard_'+row['task']+'.json')
 with (WORK/('guard_'+row['task']+'.lock')).open('a') as f:
  fcntl.flock(f,fcntl.LOCK_EX)
  state=json.loads(guard.read_text()) if guard.exists() else dict(events=[],consecutive_numerical=[])
  numeric=result.get('status')=='numerical_invalid'
  state['events'].append(dict(sample_id=row['sample_id'],base_index=row['base_index'],status=result.get('status'),J=result.get('J'),error=result.get('error'),task_executed=result.get('task_executed'),time=time.time()))
  state['consecutive_numerical']=(state['consecutive_numerical']+[row['base_index']])[-24:] if numeric else []
  reason=None
  if not base.approved_zero(result):reason='unexpected_or_unapproved_null'
  if result.get('input_verified') is False:reason='input_mismatch'
  # Distinguish one correlated Saltelli block from failure across input regions.
  if len(state['consecutive_numerical'])>=24 and len(set(state['consecutive_numerical']))>=3:reason='24_consecutive_numerical_outcomes_across_at_least_three_base_blocks'
  if reason:p.request_stop(path,reason);state['stop_reason']=reason
  p.atomic_json(guard,state)
 return result

def derive_current(path,task,rows):
 records=[]
 for row in rows:
  f=path/'rows'/(row['sample_id']+'.json')
  if not f.exists():continue
  rec=json.loads(f.read_text())
  if rec['state']!='finished':continue
  res=rec['result'];sf=path/'episodes'/task/row['sample_id']/'summary.json';s=json.loads(sf.read_text()) if sf.exists() else {}
  records.append(dict(task=task,sample_id=row['sample_id'],base_index=row['base_index'],matrix=row['matrix'],swap_index=row['swap_index'],**dict(zip(row['columns'],row['values'])),original_J=res['J'],original_null=res['J'] is None,J_derived=res['J'] if res['J'] is not None else 0. if base.approved_zero(res) else None,status=res['status'],error=res.get('error'),failure_reason=res.get('failure_reason'),Q_shape=s.get('Q_shape'),R_hold=s.get('R_hold'),max_compression_fraction=s.get('max_compression_fraction')))
 p.atomic_json(WORK/(task+'_derived_scores.json'),records)
 import csv
 with (WORK/(task+'_derived_scores.csv')).open('x',newline='') as f:
  if records:w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
 return records

def main():
 before=json.loads((WORK/'preflight.json').read_text());assert len(before['completed'])==712 and len(before['pending'])==312
 if (WORK/'session_manifest.json').exists():raise RuntimeError('Resume session already started; do not launch twice')
 p.atomic_json(WORK/'session_manifest.json',dict(driver_sha256=p.digest(WORK/'resume.py'),old_collection=before['collection'],lift_seed=2026112203,push_seed=2026112204,previous_completed_ids=before['completed'],policy='Expected sealed mesh inversion stays raw null/derived0; original related-row3of8 rule not reused. Unknown/system/integrity failure stops. 24 consecutive numerical outcomes over>=3 bases stops.',physical_or_score_source_changes=False,started_at=time.time()))
 col=Path(before['collection']);p.verify_frozen(col)
 stop=col/'STOP_REQUESTED.json';assert stop.exists()
 # Preserve the actual stop file and old derived analyses, rather than erasing them.
 stop.rename(WORK/'state_before'/'STOP_REQUESTED_moved_from_collection.json')
 for task in ('lift','push'):
  if task=='lift':path=col;rows=[json.loads(s) for s in (path/'design/samples.jsonl').read_text().splitlines()]
  else:
   a,b=base.generate_base(128,2026112204);rows=base.assemble_rows('push',a,b,2026112204);path=base.prepare('push_main','push',rows,'Saltelli')
   ab=np.stack([a.copy() for _ in range(6)],axis=1)
   for j in range(6):ab[:,j,j]=b[:,j]
   np.savez_compressed(path/'design/push.npz',A_unit=a,B_unit=b,AB_unit=ab,X=np.array([r['values'] for r in rows]),columns=np.array(rows[0]['columns']))
   m=json.loads((path/'collection_manifest.json').read_text());m.update(resume_session_driver=str(WORK/'resume.py'),resume_session_sha256=p.digest(WORK/'resume.py'),design_fingerprints={f.name:p.digest(f) for f in (path/'design').iterdir()});p.atomic_json(path/'collection_manifest.json',m)
  print('RESUME/START',task,str(path),flush=True)
  result=p.run_coordinator(path,rows,workers=6,worker_fn=resume_worker,estimated_episode_bytes=80*1024**2)
  records=derive_current(path,task,rows);p.atomic_json(WORK/(task+'_end.json'),result);print('END',task,json.dumps(result),flush=True)
  if result['phase']!='attempts_finished' or result['counts'].get('finished')!=1024 or (path/'STOP_REQUESTED.json').exists():print('SESSION HELD, next task not started',flush=True);break
 print('SESSION ENDED',flush=True)
if __name__=='__main__':main()
