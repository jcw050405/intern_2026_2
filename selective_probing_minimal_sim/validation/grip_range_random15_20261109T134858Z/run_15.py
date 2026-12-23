from pathlib import Path
import os
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
import csv,json,shutil,sys,time,threading,traceback,hashlib
import numpy as np
root=Path(__file__).resolve().parents[2];out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'minimal_scene'))
import collect_parallel as collector
from research_spec import PROPERTY_BOUNDS,ACTION_BOUNDS

SEED=2026110915
prepared=root/'data_collection/saltelli_closed_push_optimized_prepared_20261109T080341Z_v2'

def file_hashes(path):
 return {str(p.relative_to(path)):collector.digest(p) for p in path.rglob('*') if p.is_file()}

def monitor(done):
 with (out/'resources.jsonl').open('x') as stream:
  while not done.is_set():
   processes={}
   for p in Path('/proc').iterdir():
    if not p.name.isdigit():continue
    try:
     stat=(p/'stat').read_text();tail=stat[stat.rfind(')')+2:].split();ppid=int(tail[1]);rss=int(tail[21])*os.sysconf('SC_PAGE_SIZE')
     processes[int(p.name)]=(ppid,rss)
    except (OSError,ValueError,IndexError):continue
   ids={os.getpid()}
   while True:
    add={pid for pid,(ppid,rss) in processes.items() if ppid in ids}-ids
    if not add:break
    ids|=add
   records=[]
   for pid in ids:
    if pid not in processes:continue
    pss=None
    try:
     for line in Path(f'/proc/{pid}/smaps_rollup').read_text().splitlines():
      if line.startswith('Pss:'):pss=int(line.split()[1])*1024;break
    except (OSError,ValueError):pass
    records.append(dict(pid=pid,ppid=processes[pid][0],rss_bytes=processes[pid][1],pss_bytes=pss))
   stream.write(json.dumps(dict(time_unix=time.time(),rss_sum_bytes=sum(r['rss_bytes'] for r in records),pss_sum_bytes=sum(r['pss_bytes'] or 0 for r in records),processes=records))+'\n');stream.flush()
   done.wait(1.)

def main():
 manifest=dict(source_fingerprints=collector.fingerprints(),base_config_sha256=collector.digest(prepared/'base_config.json'))
 original=file_hashes(prepared)
 prior20=root/'validation/random20_parallel_pilot_20261109T083332Z'
 previous_records=file_hashes(prior20)
 (out/'previous20_files_before.json').write_text(json.dumps(previous_records,indent=2))
 (out/'production_files_before.json').write_text(json.dumps(original,indent=2))
 shutil.copy2(prepared/'base_config.json',out/'base_config.json')
 for name in manifest['source_fingerprints']:
  source=root/name;target=out/'source_frozen'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
 for name in ['design','rows','worker_results','row_locks','calibration_locks']:(out/name).mkdir()
 rng=np.random.default_rng(SEED);rows=[]
 for task,count in [('lift',5),('push',5),('insertion',5)]:
  names=['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS[task]]
  bounds=np.vstack([PROPERTY_BOUNDS,np.asarray(list(ACTION_BOUNDS[task].values()))])
  values=rng.uniform(bounds[:,0],bounds[:,1],size=(count,6))
  for i,x in enumerate(values,1):
   rows.append(dict(task=task,sample_id=f'{task}_random_{i:02d}',row_index=i-1,seed=SEED,columns=names,values=x.tolist(),sampling='independent_uniform_pilot_not_saltelli'))
 with (out/'design/samples.jsonl').open('x') as stream:
  for row in rows:stream.write(json.dumps(row,allow_nan=False)+'\n')
 np.savez_compressed(out/'design/inputs.npz',X=np.asarray([r['values'] for r in rows]),task=np.asarray([r['task'] for r in rows]),sample_id=np.asarray([r['sample_id'] for r in rows]))
 with (out/'inputs.csv').open('x',newline='') as stream:
  fields=['task','sample_id','mass_kg','mass_g','keff_N_mm','mu_table','action1_name','action1','action2_name','action2','action3_name','action3']
  writer=csv.DictWriter(stream,fields);writer.writeheader()
  for row in rows:
   v=dict(zip(row['columns'],row['values']));writer.writerow(dict(task=row['task'],sample_id=row['sample_id'],mass_kg=v['mass_kg'],mass_g=v['mass_kg']*1000,keff_N_mm=v['keff_N_mm'],mu_table=v['mu_table'],**{k:val for i,(name,val) in enumerate(zip(row['columns'][3:],row['values'][3:]),1) for k,val in [(f'action{i}_name',name),(f'action{i}',val)]}))
 pilot_manifest=dict(mode='grip_range_random15_not_saltelli',seed=SEED,planned_total=15,planned_per_task=dict(lift=5,push=5,insertion=5),workers_max=6,worker_threads=1,
  source_fingerprints=manifest['source_fingerprints'],base_config_sha256=manifest['base_config_sha256'],design_fingerprints={p.name:collector.digest(p) for p in (out/'design').iterdir()},
  production_collection=str(prepared),collection_started=False,production_collection_started=False,not_part_of_main_dataset=True,
  distribution='six independent uniform inputs per task',bounds={t:{k:list(v) for k,v in ACTION_BOUNDS[t].items()} for t in ACTION_BOUNDS})
 collector.atomic_json(out/'collection_manifest.json',pilot_manifest)
 collector._checkpoint(out,rows,{},'pilot_prepared',0)
 print('GENERATED_15_SEED',SEED,flush=True)
 for r in rows:print('INPUT',r['sample_id'],json.dumps(r['values']),flush=True)
 done=threading.Event();thread=threading.Thread(target=monitor,args=(done,),daemon=True)
 thread.start();start=time.monotonic();collector.atomic_json(out/'timing.json',dict(start_unix=time.time(),workers=6,planned=15))
 try:
  report=collector.run_coordinator(out,rows,workers=6,estimated_episode_bytes=128*1024**2)
 except BaseException as exc:
  collector.atomic_json(out/'pilot_launcher_error.json',dict(error=repr(exc),traceback=traceback.format_exc()));raise
 finally:
  elapsed=time.monotonic()-start;done.set();thread.join()
  collector.atomic_json(out/'timing.json',dict(start_unix=json.loads((out/'timing.json').read_text())['start_unix'],end_unix=time.time(),wall_seconds=elapsed,workers=6,planned=15))
  after=file_hashes(prepared);unchanged=original==after
  previous_unchanged=previous_records==file_hashes(prior20)
  collector.atomic_json(out/'previous20_preservation.json',dict(all_previous20_files_hash_equal=previous_unchanged,previous_file_count=len(previous_records)))
  if not previous_unchanged:raise RuntimeError('Previous20 records changed')
  collector.atomic_json(out/'production_preservation.json',dict(all_production_files_hash_equal=unchanged,production_file_count=len(original),production_started=json.loads((prepared/'collection_manifest.json').read_text())['collection_started']))
  if not unchanged:raise RuntimeError('Prepared production files changed')
 print('PILOT_FINISHED',json.dumps(report),flush=True)
 print('NO_PRODUCTION_COLLECTION_STARTED',flush=True)

if __name__=='__main__':main()
