from pathlib import Path
import json,os,subprocess,time
root=Path(__file__).resolve().parents[2];out=Path(__file__).resolve().parent
reference=root/'validation/action_depth_7cases_20261109T054038Z'
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
results={}
for name,task,sid,source in [('push_closed_only','push','P04','source_closed_only'),('lift_optimized','lift','P02','source_frozen'),('push_optimized','push','P04','source_frozen'),('insertion_optimized','insertion','P06','source_frozen')]:
 print('START',name,flush=True);start=time.monotonic();target=out/name
 command=['/usr/bin/time','-v','-o',str(out/(name+'_resources.txt')),'/home/rllab/selective_probing_sim/.venv/bin/python','-B',str(out/source/'research_tasks.py'),'--task',task,'--config',str(reference/sid/'configuration.json'),'--output',str(target)]
 with (out/(name+'.log')).open('x') as stream:code=subprocess.run(command,cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT).returncode
 s=json.loads((target/'summary.json').read_text());elapsed=time.monotonic()-start
 results[name]=dict(task=task,status=s['status'],J=s.get('J'),outer_wall_seconds=elapsed,episode_wall_seconds=s['wall_seconds'],simulated_seconds=s.get('simulated_seconds'),steps=s.get('steps'),bytes=sum(p.stat().st_size for p in target.rglob('*') if p.is_file()),storage=s.get('storage'),returncode=code,error=s.get('error'),failure_reason=s.get('failure_reason'))
 (out/'task_benchmarks.json').write_text(json.dumps(results,indent=2));print('END',name,json.dumps(results[name]),flush=True)
print('FOUR_BOUNDED_TASK_ATTEMPTS_COMPLETE',flush=True)
