"""Run authorized calibration/pilot gates only. Never start a collection."""
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
BASE = ROOT / 'validation/failure_evaluation_20261103T201659'
CASES = [('P01','lift',.01,.4,.1), ('P02','lift',.2,1.,1.),
         ('P03','lift',.2,.4,1.), ('P04','push',.01,1.,.1),
         ('P05','push',.2,.4,.1), ('P06','insertion',.01,.4,1.),
         ('P07','insertion',.2,1.,.1)]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_new(p, value):
    with p.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)


def main():
    if (OUT/'manifest.json').exists():
        raise RuntimeError('Existing run: no overwrite or automatic retry')
    source=ROOT/'minimal_scene/material_calibration.py'
    before=(OUT/'source_before/material_calibration.py').read_text()
    after=source.read_text()
    if after != before.replace('contact_solref_s=.02,','contact_solref_s=.004,'):
        raise RuntimeError('Unexpected source changes beyond metadata consistency')
    with (OUT/'changes.patch').open('x') as stream:
        stream.writelines(difflib.unified_diff(before.splitlines(True),after.splitlines(True),
            fromfile='before/material_calibration.py',tofile='after/material_calibration.py'))
    for name in ['logs','inputs','source_frozen','calibrations']:
        (OUT/name).mkdir()
    files=[*sorted((ROOT/'minimal_scene').glob('*.py')),
           *sorted((ROOT/'minimal_scene/config').glob('*.json')),
           ROOT/'robot_models/mujoco_menagerie/agilex_piper/piper.xml']
    fingerprints={str(p.relative_to(ROOT)):digest(p) for p in files}
    for p in files:
        dest=OUT/'source_frozen'/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,dest)
    write_new(OUT/'manifest.json',dict(headless=True,python=sys.executable,
        calibrations=[dict(id='C01',mass_kg=.01,target_keff_N_mm=.4),dict(id='C02',mass_kg=.2,target_keff_N_mm=1.)],
        cases=[dict(id=s,task=t,mass_kg=m,target_keff_N_mm=k,mu_table=mu) for s,t,m,k,mu in CASES],
        source_fingerprints=fingerprints,collection_started=False,
        gate='Stop at calibration failure or pilot IK/numerical/execution error. No retries.',
        seed='No simulation RNG added. Existing frozen Saltelli design untouched.'))
    executions=[]
    result=dict(status='started',collection_started=False,stage4_prepared=False,
                calibrations={},pilots={},stop_reason=None)
    cache={}

    def call(cmd,name):
        log=OUT/'logs'/(name+'.log');start=time.monotonic()
        with log.open('x') as stream:
            code=subprocess.run(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}).returncode
        executions.append(dict(name=name,command=cmd,returncode=code,
                               wall_seconds=time.monotonic()-start,log=str(log)))
        return code

    def calibrate(name,mass,stiffness):
        path=OUT/name if name in ['C01','C02'] else OUT/'calibrations'/name
        print('CALIBRATION_START',name,mass,stiffness,flush=True)
        code=call([sys.executable,'-B',str(source),'--object','squishy',
            '--mass-kg',str(mass),'--keff',str(stiffness),'--output',str(path)],name)
        f=path/'calibration.json';cal=json.loads(f.read_text()) if f.exists() else {}
        passed=bool(code==0 and cal.get('status')=='virtual_calibrated'
                    and abs(cal['keff_N_mm']/stiffness-1)<.05
                    and cal['protocol']['contact_solref_s']==.004)
        result['calibrations'][name]=dict(path=str(path),passed=passed,returncode=code,
            status=cal.get('status'),target_keff_N_mm=stiffness,keff_N_mm=cal.get('keff_N_mm'),
            error=cal.get('error'),source_sha256=cal.get('source_sha256'))
        print('CALIBRATION_END',name,cal.get('status'),cal.get('keff_N_mm'),'pass',passed,flush=True)
        if passed:cache[mass,stiffness]=f
        return passed

    try:
        for name,mass,k in [('C01',.01,.4),('C02',.2,1.)]:
            if not calibrate(name,mass,k):
                result.update(status='halted_calibration',stop_reason=name)
                return 1
        for sid,task,mass,k,mu in CASES:
            if (mass,k) not in cache:
                name=f'm{int(mass*1000):03d}g_k{k:.1f}'
                if not calibrate(name,mass,k):
                    result.update(status='halted_calibration',stop_reason=name)
                    return 1
            config=json.loads((BASE/task/'configuration.json').read_text())
            config['properties']=dict(mass_kg=mass,keff_N_mm=k,mu_table=mu)
            config['calibration']=str(cache[mass,k])
            cfg=OUT/'inputs'/(sid+'.json');write_new(cfg,config)
            print('PILOT_START',sid,task,mass,k,mu,flush=True)
            code=call([sys.executable,'-B',str(ROOT/'minimal_scene/research_tasks.py'),
                '--task',task,'--config',str(cfg),'--output',str(OUT/sid)],sid)
            sf=OUT/sid/'summary.json';summary=json.loads(sf.read_text()) if sf.exists() else {}
            valid=bool(summary.get('score_valid') and summary.get('numerically_valid')
                       and summary.get('evaluation_complete') and summary.get('J') is not None)
            result['pilots'][sid]=dict(task=task,returncode=code,status=summary.get('status'),
                J=summary.get('J'),valid_score=valid,error=summary.get('error'),
                failure_reason=summary.get('failure_reason'),termination_phase=summary.get('termination_phase'),
                simulated_seconds=summary.get('simulated_seconds'),path=str(OUT/sid))
            print('PILOT_END',sid,summary.get('status'),summary.get('J'),'valid',valid,flush=True)
            if code or summary.get('status') in ['execution_error','numerical_invalid'] or not valid:
                result.update(status='halted_pilot',stop_reason=sid)
                return 1
        # Collection preparation is a separate, non-executing step after every gate.
        result.update(status='pilot_gates_passed',stop_reason=None)
        return 0
    finally:
        hashes=json.loads((OUT/'protected_hashes_before.json').read_text())
        changed=[p for p,h in hashes.items() if digest(ROOT/p)!=h]
        result.update(changed_protected_files=changed,
                      only_metadata_source_changed=changed==['minimal_scene/material_calibration.py'])
        write_new(OUT/'execution.json',executions)
        write_new(OUT/'result.json',result)
        print('FINAL',json.dumps(result),flush=True)


if __name__=='__main__':
    raise SystemExit(main())
