"""Reviewed main-stage driver; consumes completed pilots without rerunning them."""
from pathlib import Path
import json,fcntl,time
import numpy as np
import run as base
p=base.p;WORK=base.WORK

def update_guard(state,row,result):
 numerical=result.get('status')=='numerical_invalid'
 state.setdefault('finished',0);state.setdefault('consecutive_numerical',0);state.setdefault('numerical_total',0);state.setdefault('recent_numerical',[]);state.setdefault('events',[])
 state['finished']+=1;state['numerical_total']+=int(numerical);state['consecutive_numerical']=state['consecutive_numerical']+1 if numerical else 0
 state['recent_numerical']=(state['recent_numerical']+[bool(numerical)])[-8:]
 state['events'].append(dict(sample_id=row['sample_id'],status=result.get('status'),error=result.get('error'),time=time.time()))
 reason=None
 if not base.approved_zero(result):reason='unapproved_null_or_execution_failure'
 if state['consecutive_numerical']>=3:reason='three_consecutive_numerical_failures'
 if len(state['recent_numerical'])==8 and sum(state['recent_numerical'])>=3:reason='three_numerical_failures_in_last_eight_completions'
 if state['finished']>=32 and state['numerical_total']/state['finished']>=.20:reason='numerical_rate_at_least_20percent_after_32_completions'
 if reason:state['stop_reason']=reason
 return reason

def guarded_worker(path,row):
 path=Path(path);manifest=json.loads((path/'collection_manifest.json').read_text())
 assert p.digest(WORK/'main_driver.py')==manifest['driver_sha256'],'Main driver changed'
 assert p.digest(WORK/'run.py')==manifest['launcher_sha256'],'Preparation source changed'
 result=p.execute_worker(path,row)
 with (path/'safety_guard.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  state=json.loads((path/'safety_guard.json').read_text()) if (path/'safety_guard.json').exists() else {}
  reason=update_guard(state,row,result)
  if reason:p.request_stop(path,reason)
  p.atomic_json(path/'safety_guard.json',state)
 return result

def main():
 pilot=WORK/'pilot';runtime=json.loads((pilot/'runtime.json').read_text());assert runtime.get('ended_at_unix'),'Pilot coordinator still active'
 rows=[json.loads(s) for s in (pilot/'design/samples.jsonl').read_text().splitlines()]
 records=json.loads((pilot/'derived_scores.json').read_text())
 for row in rows:
  rec=json.loads((pilot/'rows'/(row['sample_id']+'.json')).read_text());assert rec['state']=='finished'
 stop=json.loads((pilot/'STOP_REQUESTED.json').read_text());assert stop['reason'].startswith('orchestration_review_hold_after_all_six_pilots_submitted')
 gate=base.pilot_gate(records,dict(phase='attempts_finished' if runtime['state']=='stopped_by_request' else runtime['state']))
 gate['review_hold_note']='Original six pilot episodes completed without reruns; manual hold was solely for driver review; raw runtime/stop marker unchanged.'
 p.atomic_json(WORK/'pilot_gate_reviewed.json',gate)
 print('REVIEWED PILOT GATE',json.dumps(gate),flush=True)
 if not gate['passed']:print('MAIN HELD; no replay cleanup',flush=True);return
 base.cleanup_replay()
 for task,seed in [('lift',2026112203),('push',2026112204)]:
  a,b=base.generate_base(128,seed);rows=base.assemble_rows(task,a,b,seed);path=base.prepare(task+'_main',task,rows,'Saltelli')
  ab=np.stack([a.copy() for _ in range(6)],axis=1)
  for j in range(6):ab[:,j,j]=b[:,j]
  np.savez_compressed(path/'design'/(task+'.npz'),A_unit=a,B_unit=b,AB_unit=ab,X=np.array([r['values'] for r in rows]),columns=np.array(rows[0]['columns']))
  manifest=json.loads((path/'collection_manifest.json').read_text());manifest.update(driver_sha256=p.digest(WORK/'main_driver.py'),design_fingerprints={f.name:p.digest(f) for f in (path/'design').iterdir()},guard='3 consecutive numerical OR 3/last8 OR >=20% after32; unknown null immediate; any abnormal task stop blocks next task')
  p.atomic_json(path/'collection_manifest.json',manifest)
  print('MAIN START',task,seed,flush=True)
  result=p.run_coordinator(path,rows,workers=6,worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2)
  base.summarize(path,rows);print('MAIN END',task,json.dumps(result),flush=True)
  if result['phase']!='attempts_finished' or (path/'STOP_REQUESTED.json').exists() or result['counts'].get('finished',0)!=1024:
   print('MAIN SEQUENCE HELD; next task not started',flush=True);break
if __name__=='__main__':main()
