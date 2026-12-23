"""Bounded native execution ledger; never retries automatically."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import subprocess,os,json,time,sys
P=Path(__file__).resolve().parent;R=P.parents[1];PY=sys.executable
assert (P/'wide_dt05_a/summary.json').exists()
ledger=[{'label':'wide_dt05_a','status':'executed','returncode':0,'origin':'initial single physics episode'}]
jobs=[('wide_dt05_b','insertion_task.py',['--dt','.0005']),('wide_dt05_c','insertion_task.py',['--dt','.0005']),('wide_dt025','insertion_task.py',['--dt','.00025']),('lift_regression','lift_task.py',[]),('push_regression','push_task.py',[])]
for label,script,args in jobs:ledger.append({'label':label,'status':'reserved','command':[PY,'-B',str(R/'minimal_scene'/script),'--output',str(P/label),*args]})
file=P/'executions.json'
with file.open('x') as f:json.dump(ledger,f,indent=2)
def save():file.write_text(json.dumps(ledger,indent=2)+'\n')
def run(item):
 item['status']='running';item['start_unix']=time.time()
 env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
 with (P/(item['label']+'.log')).open('x') as f:
  r=subprocess.run(item['command'],cwd=R,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=360)
 return r.returncode
with ThreadPoolExecutor(max_workers=3) as executor:
 futures={executor.submit(run,item):item for item in ledger[1:]}
 for future in as_completed(futures):
  item=futures[future]
  try:item['returncode']=future.result();item['status']='executed' if item['returncode']==0 else 'error'
  except Exception as e:item['status']='launcher_error';item['error']=repr(e)
  item['end_unix']=time.time();save();print(item['label'],item['status'],flush=True)
save()
