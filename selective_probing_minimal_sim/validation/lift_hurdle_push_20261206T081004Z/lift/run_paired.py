"""Seal and run exactly the already-approved 294 paired Lift rows."""
import os
for env in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[env]='1'
import argparse
import csv
import fcntl
import json
from pathlib import Path
import shutil
import sys
import time

import numpy as np

from final_model import OUT, ROOT, ActionSelector, CHECKPOINT, read_json, sha, write_json

BASELINE = ROOT/'validation/ab_independent_20261124T115800Z'
SOURCE = OUT/'source_frozen'
sys.path.insert(0,str(SOURCE/'minimal_scene'))
import collect_parallel as collector
from selector_adapter import ActionSelector as ExistingSelector

PARTS = ('mass_kg','keff_N_mm','mu_table')
CONDS = ('C0','C1','C2')


def baseline_rows():
    return [r for line in (BASELINE/'design/samples.jsonl').read_text().splitlines()
            if (r:=json.loads(line))['task']=='lift']


def baseline_csv():
    with (BASELINE/'evaluation_results.csv').open(newline='') as stream:
        return {r['sample_id']:r for r in csv.DictReader(stream) if r['task']=='lift'}


def read_design():
    return [json.loads(line) for line in (OUT/'design/samples.jsonl').read_text().splitlines()]


def source_seals():
    old = read_json(BASELINE/'collection_manifest.json')
    spec = collector.fingerprints()
    assert spec==old['source_fingerprints'], 'Frozen physics and assets differ from the original evaluation'
    assert sha(BASELINE/'base_config.json')==old['base_config_sha256']
    assert sha(BASELINE/'design/samples.jsonl')==old['design_fingerprints']['samples.jsonl']
    man=read_json(BASELINE/'artifact_manifest.json')
    for name in ('evaluation_results.csv','scenarios.json','final_verification.json'):
        assert sha(BASELINE/name)==man[name]['sha256']
    prior_check=read_json(BASELINE/'final_verification.json')
    assert prior_check['seals_verified']==588 and prior_check['integrity_error'] is None
    return old


def selected(selector,condition,estimates,seed):
    start=time.perf_counter()
    result=selector.select(condition,estimates,seed=seed)
    return result,time.perf_counter()-start


def prepare():
    prior = source_seals()
    for name in ('design','rows','worker_results','row_locks','calibration_locks','calibrations'):
        (OUT/name).mkdir()
    shutil.copyfile(BASELINE/'base_config.json',OUT/'base_config.json')
    shutil.copyfile(BASELINE/'scenarios.json',OUT/'scenarios.json')
    scenes=read_json(OUT/'scenarios.json')
    physical={s['scenario_id']:s for s in scenes['scenarios']}
    old_rows,old_csv=baseline_rows(),baseline_csv()
    assert len(old_rows)==len(old_csv)==294 and len(physical)==98
    assert {(r['scenario_id'],r['condition']) for r in old_rows}=={(s,c) for s in physical for c in CONDS}
    for c,reference in zip(CONDS,(.796535,.884081,.867523)):
        scores=[float(r['analysis_J']) for r in old_csv.values() if r['condition']==c]
        assert len(scores)==98 and abs(float(np.mean(scores))-reference)<5.1e-7

    new = ActionSelector()
    old = ExistingSelector('lift')
    assert old.c2_property==new.c2_property=='mass_kg' and old.settings==new.settings
    assert np.array_equal(old.frozen.bounds,new.frozen.bounds)
    assert old.frozen.columns==new.frozen.columns
    seed=prior['selector_seed']
    C0_old,C0_new=selected(old,'C0',{},seed),selected(new,'C0',{},seed)
    recs=[]
    with (OUT/'design/samples.jsonl').open('x') as stream, (OUT/'selection_timing.jsonl').open('x') as times:
        for i,row in enumerate(old_rows):
            sid,condition=row['scenario_id'],row['condition']
            sample=row['sample_id']
            theta=physical[sid]['properties']
            original=old_csv[sample]
            old_result=read_json(BASELINE/'rows'/f'{sample}.json')['result']
            assert original['task_executed']=='True' and original['input_verified']=='True'
            assert old_result['input_verified'] and old_result['task_executed']
            assert row['columns']==new.frozen.columns and row['seed']==scenes['seed'] and row['selector_seed']==seed
            assert row['values'][:3]==[theta[k] for k in PARTS]
            estimates={} if condition=='C0' else theta.copy() if condition=='C1' else {'mass_kg':theta['mass_kg']}
            assert estimates==row['estimates'] and json.loads(original['estimates'])==estimates
            if condition=='C0':
                (previous,t_old),(current,t_new)=C0_old,C0_new
            elif i%2:
                current,t_new=selected(new,condition,estimates,seed)
                previous,t_old=selected(old,condition,estimates,seed)
            else:
                previous,t_old=selected(old,condition,estimates,seed)
                current,t_new=selected(new,condition,estimates,seed)
            np.testing.assert_allclose(list(previous['action_physical'].values()),[row['selected_action'][k] for k in row['columns'][3:]],rtol=0,atol=1e-12)
            assert previous['optimizer_trace']['initial_actions']==current['optimizer_trace']['initial_actions']
            assert previous['property_combinations']==current['property_combinations']=={'C0':1000,'C1':1,'C2':100}[condition]
            action=current['action_physical']
            values=row['values'][:3]+[action[k] for k in row['columns'][3:]]
            old_point=float(old.frozen.model.predict(old.frozen.normalize([row['values']]))[0])
            assert abs(old_point-row['point_prediction'])<1e-12
            normalized=new.frozen.normalize([values])
            g,q=new.frozen.model.components(normalized)
            output=dict(row,row_index=i,values=values,selected_action=action,action_normalized=current['action_normalized'],
                        point_prediction=float(g[0]*q[0]),point_gate=float(g[0]),point_quality=float(q[0]),
                        selection_expected_prediction=current['predicted_expected_score'],model_hash=sha(CHECKPOINT),
                        baseline_calibration_key=old_result['calibration_key'])
            recs.append(output)
            stream.write(json.dumps(output,allow_nan=False)+'\n')
            times.write(json.dumps(dict(sample_id=sample,condition=condition,previous_s=t_old,new_s=t_new,
                         c0_cached_for_other_scenarios=condition=='C0'),allow_nan=False)+'\n')
    assert len(recs)==294
    write_json(OUT/'collection_manifest.json',dict(mode='lift_hurdle_paired_oracle',
         tasks=['lift'],source_fingerprints=prior['source_fingerprints'],
         base_config_sha256=sha(OUT/'base_config.json'),
         design_fingerprints={'samples.jsonl':sha(OUT/'design/samples.jsonl')},
         planned_total=294, planned_per_task=294,scenarios_per_task=98,
         scenario_seed=scenes['seed'],selector_seed=seed,workers_max=6,collection_started=False,
         baseline=str(BASELINE),baseline_results_sha256=sha(BASELINE/'evaluation_results.csv'),
         model_sha256=sha(CHECKPOINT), runner_sha256=sha(Path(__file__)), oracle=True,
         scoring='raw J preserved; only approved observed mesh inversion null maps to derived zero',
         stopping='original task/condition streak 3; stop assignments on unexpected null, mismatch or worker failure'))
    count=0
    for row in recs:
        key,identity=collector.calibration_identity(OUT,row)
        assert key==row['baseline_calibration_key']
        source=BASELINE/'calibrations'
        report=source/key/'calibration.json'
        target=OUT/'calibrations'/key
        ident=source/f'{key}.identity.json'
        assert read_json(ident)==identity and read_json(report)['status']=='virtual_calibrated'
        if not target.exists():
            target.mkdir()
            shutil.copyfile(report,target/'calibration.json')
            shutil.copyfile(ident,target.parent/ident.name)
            count+=1
    write_json(OUT/'preflight.json',dict(rows=294,scenarios=len(physical),cached_calibrations=count,
         original_source_hashes=len(prior['source_fingerprints']),original_means_verified=True,
         same_oracle_inputs=True,exact_original_selector_reproduction=True,repeat_baseline_physics=0))
    print(f'Sealed 294 Lift rows, reused {count} original calibration reports',flush=True)


def compare_initial(path,row):
    name=row['sample_id']
    new=path/'episodes'/'lift'/name
    old=BASELINE/'episodes'/'lift'/name
    with np.load(new/'initial_state.npz',allow_pickle=False) as a,np.load(old/'initial_state.npz',allow_pickle=False) as b:
        if a.files!=b.files or any(not np.array_equal(a[k],b[k]) for k in a.files):
            raise ValueError(f'Initial integration state differs: {name}')
    if (new/'calibration.json').read_bytes()!=(old/'calibration.json').read_bytes():
        raise ValueError(f'Calibration report differs: {name}')
    a,b=[read_json(folder/'configuration.json') for folder in (new,old)]
    for config in (a,b):
        config['actions'].pop('lift')
        config.pop('calibration',None)
    if a!=b:
        raise ValueError(f'Non-action experiment configuration differs: {name}')


def guarded_worker(path,row):
    path=Path(path)
    result=collector.execute_worker(path,row)
    collector.validate_episode_completion(path,row,result)
    normalized,_=collector.normalize_result(result)
    try:
        compare_initial(path,row)
        mismatch=None
    except (ValueError,OSError,KeyError) as exc:
        mismatch=str(exc)
    with (path/'evaluation_guard.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        file=path/'evaluation_guard.json'
        state=read_json(file) if file.exists() else {}
        accounted=state.setdefault('_accounted_sample_ids',[])
        if row['sample_id'] in accounted:
            raise RuntimeError('Duplicate episode accounting')
        accounted.append(row['sample_id'])
        entry=state.setdefault(row['condition'],dict(consecutive_null=0,finished=0,null=0))
        null=normalized.get('J') is None
        entry['consecutive_null']=entry['consecutive_null']+1 if null else 0
        entry['finished']+=1
        entry['null']+=int(null)
        entry['last_id']=row['sample_id']
        inversion=(normalized.get('status')=='numerical_invalid' and
                   'Observed tetrahedron inversion' in str(normalized.get('error')))
        reason='initial_or_configuration_mismatch' if mismatch else ('unapproved_null_type' if null and not inversion else
              'three_consecutive_raw_nulls_same_task_condition' if entry['consecutive_null']>=3 else None)
        if reason and '_halt' not in state:
            state['_halt']=dict(reason=reason,sample_id=row['sample_id'],detail=mismatch,result=normalized)
        collector.atomic_json(file,state)
        if '_halt' in state and not (path/'STOP_REQUESTED.json').exists():
            collector.request_stop(path,state['_halt']['reason'])
    return result


def run():
    assert (OUT/'preflight.json').exists()
    manifest=collector.verify_frozen(OUT)
    assert sha(Path(__file__))==manifest['runner_sha256'] and sha(CHECKPOINT)==manifest['model_sha256']
    rows=read_design()
    assert len(rows)==294 and all(r['task']=='lift' for r in rows)
    if (OUT/'STOP_REQUESTED.json').exists():
        raise RuntimeError('Original evaluation guard has stopped further assignment')
    summary=collector.run_coordinator(OUT,rows,workers=6,worker_fn=guarded_worker,
                    estimated_episode_bytes=80*1024**2)
    print('Lift final coordinator status',json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','run','both'))
    args=parser.parse_args()
    if args.command in ('prepare','both'):
        prepare()
    if args.command in ('run','both'):
        run()
