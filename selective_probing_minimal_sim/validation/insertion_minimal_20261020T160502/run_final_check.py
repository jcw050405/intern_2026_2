from pathlib import Path
import subprocess,sys,json,os,time,shutil
P=Path(__file__).resolve().parent;R=P.parents[1]
p=P/'source_final';p.mkdir()
for f in (R/'minimal_scene').glob('*insertion*.py'):shutil.copy2(f,p/f.name)
cmd=[sys.executable,'-B',str(R/'minimal_scene/insertion_task.py'),'--output',str(P/'wide_dt05_final')]
item={'label':'wide_dt05_final','purpose':'post-review error-path fixes default-trajectory regression','command':cmd,'start_unix':time.time()}
(P/'final_execution.json').write_text(json.dumps(item,indent=2))
with (P/'wide_dt05_final.log').open('x') as f:r=subprocess.run(cmd,cwd=R,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},stdout=f,stderr=subprocess.STDOUT,timeout=180)
item.update(returncode=r.returncode,end_unix=time.time(),status='executed' if r.returncode==0 else 'error')
(P/'final_execution.json').write_text(json.dumps(item,indent=2));print(item['label'],item['status'])
