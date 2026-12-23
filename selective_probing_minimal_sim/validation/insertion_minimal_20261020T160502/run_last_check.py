from pathlib import Path
import subprocess,sys,json,os,time,shutil
P=Path(__file__).resolve().parent;R=P.parents[1]
(P/'source_verified').mkdir()
for f in (R/'minimal_scene').glob('*insertion*.py'):shutil.copy2(f,P/'source_verified'/f.name)
item={'label':'wide_dt05_verified','purpose':'final rotation-vs-tilt observation-definition fix; last approved slot','start_unix':time.time(),'command':[sys.executable,'-B',str(R/'minimal_scene/insertion_task.py'),'--output',str(P/'wide_dt05_verified')]}
(P/'last_execution.json').write_text(json.dumps(item,indent=2))
with (P/'wide_dt05_verified.log').open('x') as f:r=subprocess.run(item['command'],cwd=R,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},stdout=f,stderr=subprocess.STDOUT,timeout=180)
item.update(returncode=r.returncode,status='executed' if r.returncode==0 else 'error',end_unix=time.time());(P/'last_execution.json').write_text(json.dumps(item,indent=2));print(item['label'],item['status'])
