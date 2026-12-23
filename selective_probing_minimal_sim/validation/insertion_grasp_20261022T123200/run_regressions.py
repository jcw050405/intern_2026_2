from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import subprocess,json,sys,os,time
P=Path(__file__).resolve().parent;R=P.parents[1];items=[]
for task in ['lift','push']:
 items.append({'label':task+'_regression','status':'running','command':[sys.executable,'-B',str(R/'minimal_scene'/(task+'_task.py')),'--output',str(P/(task+'_regression'))],'start_unix':time.time()})
file=P/'regression_executions.json'
with file.open('x') as f:json.dump(items,f,indent=2)
def run(item):
 with (P/(item['label']+'.log')).open('x') as f:return subprocess.run(item['command'],cwd=R,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},stdout=f,stderr=subprocess.STDOUT,timeout=360).returncode
with ThreadPoolExecutor(max_workers=2) as ex:
 futures={ex.submit(run,item):item for item in items}
 for fut in as_completed(futures):
  i=futures[fut];i.update(returncode=fut.result(),status='executed',end_unix=time.time());file.write_text(json.dumps(items,indent=2));print(i['label'],i['returncode'],flush=True)
