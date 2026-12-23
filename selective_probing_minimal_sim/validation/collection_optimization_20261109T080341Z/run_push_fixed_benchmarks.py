from pathlib import Path
import os
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[name]='1'

def main():
 import json,os,subprocess,time
 root=Path(__file__).resolve().parents[2];out=Path(__file__).resolve().parent
 reference=root/'validation/action_depth_7cases_20261109T054038Z'
 env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
 results={}
 for name,task,sid,source in [('push_closed_only_fixed','push','P04','source_closed_only')]:
  print('START',name,flush=True);start=time.monotonic();target=out/name
  command=['/usr/bin/time','-v','-o',str(out/(name+'_resources.txt')),'/home/rllab/selective_probing_sim/.venv/bin/python','-B',str(out/source/'research_tasks.py'),'--task',task,'--config',str(reference/sid/'configuration.json'),'--output',str(target)]
  with (out/(name+'.log')).open('x') as stream:code=subprocess.run(command,cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT).returncode
  s=json.loads((target/'summary.json').read_text());elapsed=time.monotonic()-start
  results[name]=dict(task=task,status=s['status'],J=s.get('J'),outer_wall_seconds=elapsed,episode_wall_seconds=s['wall_seconds'],simulated_seconds=s.get('simulated_seconds'),steps=s.get('steps'),bytes=sum(p.stat().st_size for p in target.rglob('*') if p.is_file()),storage=s.get('storage'),returncode=code,error=s.get('error'),failure_reason=s.get('failure_reason'))
  (out/'push_fixed_benchmarks.json').write_text(json.dumps(results,indent=2));print('END',name,json.dumps(results[name]),flush=True)
 print('TWO_PUSH_GATE_FIXED_ATTEMPTS_COMPLETE',flush=True)
 
 # A single bounded actual coordinator/worker smoke shares the optimized Push run.
 import sys
 sys.path.insert(0,str(root/'minimal_scene'))
 from collect_parallel import fingerprints,run_coordinator,atomic_json,digest,calibration_identity,ensure_calibration
 from research_spec import ACTION_BOUNDS
 path=out/'worker_smoke';path.mkdir()
 for folder in ['rows','worker_results','row_locks','calibration_locks']:(path/folder).mkdir()
 base=root/'minimal_scene/config/research_b3_b5.json';__import__('shutil').copy2(base,path/'base_config.json')
 row=dict(task='push',sample_id='push_0000',row_index=0,columns=['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS['push']],values=[.01,1.,.1,.05,.8,-.15])
 atomic_json(path/'collection_manifest.json',dict(mode='single_engineering_task_not_saltelli',planned_total=1,source_fingerprints=fingerprints(),base_config_sha256=digest(path/'base_config.json'),collection_started=False,design_fingerprints={}))
 print('START push_optimized_coordinator_smoke',flush=True);start=time.monotonic()
 report=run_coordinator(path,[row],workers=1,estimated_episode_bytes=64*1024**2)
 record=json.loads((path/'rows/push_0000.json').read_text());result=record['result'];target=path/'episodes/push/push_0000'
 summary=json.loads((target/'summary.json').read_text())
 key,spec=calibration_identity(path,row);cache_start=time.monotonic();hit=ensure_calibration(path,key,spec);hit_time=time.monotonic()-cache_start
 results['push_optimized_fixed']=dict(task='push',status=summary['status'],J=summary.get('J'),outer_wall_seconds=result['wall_seconds'],episode_wall_seconds=summary['wall_seconds'],simulated_seconds=summary['simulated_seconds'],steps=summary['steps'],bytes=sum(p.stat().st_size for p in target.rglob('*') if p.is_file()),storage=summary.get('storage'),episode_path=str(target),worker_result=result,cache_hit_recheck_seconds=hit_time,cache_hit_result=hit,coordinator_progress=report)
 (out/'push_fixed_benchmarks.json').write_text(json.dumps(results,indent=2));print('END push_optimized_coordinator_smoke',json.dumps(results['push_optimized_fixed']),flush=True)
 # Verify completed row is not scheduled again; this performs no task physics.
 again=run_coordinator(path,[row],workers=1,estimated_episode_bytes=64*1024**2)
 assert again['submitted_this_run']==0
 (out/'worker_resume_verification.json').write_text(json.dumps(again,indent=2))

if __name__=='__main__':main()
