from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import subprocess,sys,os,json,time
P=Path(__file__).resolve().parent;R=P.parents[1]
items=[]
for label,dt in [('diagnostic_repeat',.0005),('diagnostic_dt025',.00025)]:
 items.append({'label':label,'status':'running','command':[sys.executable,'-B',str(R/'minimal_scene/grasp_insertion_task.py'),'--config',str(P/'diagnostic_contacts_b.json'),'--output',str(P/label),'--dt',str(dt)],'start_unix':time.time()})
file=P/'comparison_executions.json'
with file.open('x') as f:json.dump(items,f,indent=2)
def run(item):
 with (P/(item['label']+'.log')).open('x') as f:return subprocess.run(item['command'],cwd=R,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},stdout=f,stderr=subprocess.STDOUT,timeout=360).returncode
with ThreadPoolExecutor(max_workers=2) as ex:
 pending={ex.submit(run,item):item for item in items}
 for fut in as_completed(pending):
  item=pending[fut];item.update(returncode=fut.result(),status='executed',end_unix=time.time());file.write_text(json.dumps(items,indent=2));print(item['label'],item['returncode'],flush=True)
