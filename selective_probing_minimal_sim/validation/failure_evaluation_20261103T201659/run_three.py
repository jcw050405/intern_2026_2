"""Exactly one new episode per task, with unchanged baseline controllers."""
from pathlib import Path
import subprocess,sys,json
out=Path(__file__).resolve().parent
root=out.parents[1]
results={}
for task in ['lift','push','insertion']:
    config=out/(task+'_config.json')
    settings=json.loads(config.read_text())
    calibration=json.loads(Path(settings['calibration']).read_text())
    if calibration['status']!='virtual_calibrated':raise RuntimeError('No valid stiffness calibration: '+task)
    command=[sys.executable,'-B',str(root/'minimal_scene/research_tasks.py'),'--task',task,'--config',str(config),'--output',str(out/task)]
    with (out/(task+'.log')).open('x') as stream:
        result=subprocess.run(command,cwd=root,stdout=stream,stderr=subprocess.STDOUT)
    p=out/task/'summary.json'
    summary=json.loads(p.read_text()) if p.exists() else {'status':'no_summary'}
    results[task]={'command':command,'returncode':result.returncode,**{k:summary.get(k) for k in ['status','engineering_result','J','error','simulated_seconds','termination_phase']}}
    (out/'execution.json').write_text(json.dumps(results,indent=2))
    print(task,json.dumps(results[task],ensure_ascii=False),flush=True)
