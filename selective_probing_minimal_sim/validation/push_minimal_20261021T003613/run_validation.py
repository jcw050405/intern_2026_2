"""Bounded Python-managed validation. No automatic retries or output overwrite."""
import concurrent.futures
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent
PY='/home/rllab/selective_probing_sim/.venv/bin/python'


def main():
    ledger_path=HERE/'executions.json'
    if ledger_path.exists():raise FileExistsError('Validation already reserved; inspect ledger before further execution')
    first=json.loads((HERE/'push_dt05_a/summary.json').read_text());assert first['status']=='completed'
    ledger=[{'label':'push_dt05_a','status':'passed','returncode':0,'origin':'initial single execution'}]
    commands=[]
    for label,dt in [('push_dt05_b',.0005),('push_dt05_c',.0005),('push_dt025',.00025)]:
        commands.append((label,[PY,'-B',str(ROOT/'minimal_scene/push_task.py'),'--output',str(HERE/label),'--dt',str(dt)]))
    commands.append(('lift_regression',[PY,'-B',str(ROOT/'minimal_scene/lift_task.py'),'--output',str(HERE/'lift_regression')]))
    target=HERE/'legacy_push';target.mkdir()
    shutil.copytree(ROOT/'minimal_scene',target/'minimal_scene',ignore=shutil.ignore_patterns('model','results','__pycache__'))
    (target/'robot_models').symlink_to(ROOT/'robot_models',target_is_directory=True);(target/'episode').mkdir()
    code=f"""import sys,unittest,contextlib
sys.path.insert(0,{str(target/'minimal_scene')!r})
import test_push_development as t
t.tempfile.TemporaryDirectory=lambda:contextlib.nullcontext({str(target/'episode')!r})
r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([t.PushEpisodeCheck('test_contact_push_release_and_final_position_are_recorded')]))
raise SystemExit(not r.wasSuccessful())
"""
    commands.append(('legacy_push',[PY,'-B','-c',code]))
    assert len(ledger)+len(commands)==6
    for label,cmd in commands:ledger.append({'label':label,'command':cmd,'status':'reserved'})
    ledger_path.write_text(json.dumps(ledger,indent=2));lock=threading.Lock()
    def execute(item):
        label,cmd=item;entry=next(x for x in ledger if x['label']==label)
        with lock:entry.update(status='running',start_unix=time.time());ledger_path.write_text(json.dumps(ledger,indent=2))
        with (HERE/(label+'.log')).open('x') as f:
            try:
                r=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=360,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'});code=r.returncode
            except subprocess.TimeoutExpired:code=124
        with lock:entry.update(status='passed' if code==0 else 'failed',returncode=code,end_unix=time.time());ledger_path.write_text(json.dumps(ledger,indent=2))
        print(label,entry['status'],flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(execute,commands))


if __name__=='__main__':main()
