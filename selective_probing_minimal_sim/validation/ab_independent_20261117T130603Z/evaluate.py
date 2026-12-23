"""Frozen A/B independent evaluation: prepare, run, summarize. No core changes."""
import os
for _name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
import argparse
import csv
import fcntl
from itertools import product
import json
from pathlib import Path
import shutil
import sys
import time
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
A=ROOT/'analysis/a1_a4_20261117T103914Z'
B=ROOT/'analysis/b1_b5_20261117T112513Z'
sys.path.insert(0,str(ROOT/'minimal_scene'))
sys.path.insert(0,str(B))
import collect_parallel as collector
from selector import ActionSelector, PROPERTIES

SEED=2026111703
SELECTOR_SEED=20261117
BOUNDS=np.array([[.01,.2],[.3,1.],[.1,1.]])


def write_new(name,value):
    with (OUT/name).open('x') as f:
        json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False)


def scenarios(seed):
    rng=np.random.default_rng(seed)
    unit=rng.uniform(0,1,(84,3)).tolist()+list(map(list,product((0.,1.),repeat=3)))
    for axis in range(3):
        for end in (0.,1.):
            face=[.5,.5,.5];face[axis]=end;unit.append(face)
    order=rng.permutation(98)
    return [dict(scenario_id=f'S{i:03d}',stratum='uniform' if j<84 else 'boundary',
                 unit_properties=unit[j],properties=dict(zip(PROPERTIES,(BOUNDS[:,0]+np.array(unit[j])*(BOUNDS[:,1]-BOUNDS[:,0])).tolist())))
            for i,j in enumerate(order)]


def update_guard(state,row,result):
    key=row['task']+'_'+row['condition']
    entry=state.setdefault(key,dict(consecutive_null=0,finished=0,null=0))
    null=result.get('J') is None
    entry['consecutive_null']=entry['consecutive_null']+1 if null else 0
    entry['finished']+=1;entry['null']+=int(null);entry['last_id']=row['sample_id']
    return entry['consecutive_null']>=3


def analysis_score(task,raw,finished):
    if not finished:return None,False
    if raw is None:return (0.,True) if task=='push' else (None,False)
    return float(raw),False


def snapshots():
    return {str(p.relative_to(ROOT)):dict(sha256=collector.digest(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns)
            for folder in (A,B) for p in folder.iterdir() if p.is_file()}


def seal_sources(folder=OUT):
    folder=Path(folder)
    names=('evaluate.py','test_evaluate.py','PLAN.md')
    hashes={name:collector.digest(folder/name) for name in names}
    with (folder/'evaluation_code_manifest.json').open('x') as f:json.dump(hashes,f,indent=2)
    target=folder/'evaluation_source_frozen';target.mkdir()
    for name in names:shutil.copy2(folder/name,target/name)


def verify_evaluation_source(folder=OUT):
    folder=Path(folder)
    hashes=json.loads((folder/'evaluation_code_manifest.json').read_text())
    for name,h in hashes.items():
        if collector.digest(folder/name)!=h or collector.digest(folder/'evaluation_source_frozen'/name)!=h:
            raise RuntimeError('Evaluation source changed: '+name)


def prepare():
    if (OUT/'collection_manifest.json').exists():
        raise FileExistsError('Evaluation is already prepared; no regeneration/resume')
    protected=snapshots()
    for folder in (A,B):
        for name,record in json.loads((folder/'artifact_manifest.json').read_text()).items():
            assert collector.digest(folder/name)==record['sha256']
    original=ROOT/'data_collection/saltelli_main_20261115T052708Z'
    base=original/'base_config.json'
    assert collector.digest(base)==json.loads((original/'collection_manifest.json').read_text())['base_config_sha256']
    for name in ('design','rows','worker_results','row_locks','calibration_locks'):(OUT/name).mkdir()
    shutil.copy2(base,OUT/'base_config.json')
    design=scenarios(SEED)
    write_new('scenarios.json',design)
    selectors={task:ActionSelector(task) for task in ('lift','push')}
    c0={task:selector.select('C0',{},SELECTOR_SEED) for task,selector in selectors.items()}
    training={}
    for task in selectors:
        with np.load(A/f'{task}_data.npz',allow_pickle=False) as z:training[task]=z['X_physical'].copy()
        for scene in design:
            theta=np.array([scene['properties'][k] for k in PROPERTIES])
            assert not np.any(np.all(training[task][:,:3]==theta,axis=1))
    rows=[]
    for scene in design:
        for task,selector in selectors.items():
            theta=np.array([scene['properties'][k] for k in PROPERTIES])
            for condition in ('C0','C1','C2'):
                estimates={} if condition=='C0' else scene['properties'].copy() if condition=='C1' else {'mass_kg':float(theta[0])}
                chosen=c0[task] if condition=='C0' else selector.select(condition,estimates,SELECTOR_SEED)
                action=chosen['action_physical']
                physical=np.r_[theta,list(action.values())]
                assert not np.any(np.all(training[task]==physical,axis=1))
                normalized=selector.frozen.normalize(physical[None,:])
                point=float(selector.frozen.model.predict(normalized)[0])
                rows.append(dict(task=task,sample_id=f'{task}_{scene["scenario_id"]}_{condition}',
                    row_index=len(rows),scenario_id=scene['scenario_id'],condition=condition,
                    property_stratum=scene['stratum'],seed=SEED,selector_seed=SELECTOR_SEED,
                    columns=selector.frozen.columns,values=physical.tolist(),
                    estimates=estimates,estimate_semantics='noise-free virtual estimate of simulator property, NOT sensor output',
                    selected_action=action,action_normalized=chosen['action_normalized'],
                    point_prediction=point,selection_expected_prediction=chosen['predicted_expected_score'],
                    optimizer_selected_start=chosen['optimizer_trace']['selected_start'],
                    optimizer_selected_step=chosen['optimizer_trace']['selected_step']))
        if len(rows)%60==0:print('actions_frozen',len(rows),flush=True)
    assert len(rows)==588
    with (OUT/'design/samples.jsonl').open('x') as f:
        for row in rows:f.write(json.dumps(row,allow_nan=False)+'\n')
    source=collector.fingerprints()
    for name in source:
        dst=OUT/'source_frozen'/name;dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,dst)
    assert source==collector.fingerprints()
    write_new('collection_manifest.json',dict(mode='ab_independent_evaluation_not_saltelli',
        planned_total=588,planned_per_task=294,scenarios_per_task=98,
        source_fingerprints=source,base_config_sha256=collector.digest(OUT/'base_config.json'),
        design_fingerprints={'samples.jsonl':collector.digest(OUT/'design/samples.jsonl')},
        scenario_seed=SEED,selector_seed=SELECTOR_SEED,workers_max=6,worker_threads=1,
        task_timestep_s={'lift':.0005,'push':.0005},source_A=str(A),source_B=str(B),
        point_prediction_semantics='fixed MLP evaluated at actual theta and selected action, distinct from conditional mean objective',
        stop_policy='3 consecutive raw nulls per Task/C group; stop new assignments and drain',
        conditions=['C0','C1','C2'],initial_state='same deterministic initial setup per Task/scenario; action only differs',
        no_training_overlap=True,scenario_strata={'uniform':84,'boundary':14},
        collection_started=False))
    write_new('protected_AB.json',protected)
    write_new('preflight.json',dict(planned_rows=len(rows),training_property_and_input_overlap=0,
        source_fingerprints_match=True,A_B_unchanged=protected==snapshots(),
        disk_free_bytes=shutil.disk_usage(OUT).free,episode_budget=588,
        required_virtual_calibration='existing protocol, shared by exact mass/k across six scenario episodes; no extra task-score samples',
        selected_actions_cover_full_6D=False,no_random_action_episode_budget=True))
    print('Prepared 588 independent selected-action rows',flush=True)


def guarded_worker(path,row):
    verify_evaluation_source(path)
    result=collector.execute_worker(path,row)
    verify_evaluation_source(path)
    normalized,_=collector.normalize_result(result)
    path=Path(path)
    with (path/'evaluation_guard.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        statefile=path/'evaluation_guard.json'
        state=json.loads(statefile.read_text()) if statefile.exists() else {}
        repeated=update_guard(state,row,normalized)
        collector.atomic_json(statefile,state)
        if repeated and not (path/'STOP_REQUESTED.json').exists():
            collector.atomic_json(path/'abnormal_stop.json',dict(sample_id=row['sample_id'],task=row['task'],condition=row['condition'],
                reason='three_consecutive_raw_nulls_same_task_condition',group=state[row['task']+'_'+row['condition']],result=normalized))
            collector.request_stop(path,'repeated_abnormal_nulls')
    return result


def run():
    verify_evaluation_source()
    if (OUT/'runtime.json').exists():raise RuntimeError('No automatic evaluation resume or duplicate episodes')
    rows=[json.loads(line) for line in (OUT/'design/samples.jsonl').read_text().splitlines()]
    assert len(rows)==588 and set(r['task'] for r in rows)=={'lift','push'}
    result=collector.run_coordinator(OUT,rows,workers=6,worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2)
    print(json.dumps(result),flush=True)
    summarize()


def metric(y,pred):
    if not len(y):return dict(n=0,MAE=None,RMSE=None,R2=None)
    y,pred=np.array(y),np.array(pred)
    err=pred-y;v=np.sum((y-y.mean())**2)
    return dict(n=len(y),MAE=float(np.mean(abs(err))),RMSE=float(np.sqrt(np.mean(err**2))),R2=float(1-np.sum(err**2)/v) if v>0 else None)


def summarize():
    verify_evaluation_source()
    rows=[json.loads(line) for line in (OUT/'design/samples.jsonl').read_text().splitlines()]
    data=[]
    for row in rows:
        p=OUT/'rows'/(row['sample_id']+'.json')
        stored=json.loads(p.read_text()) if p.exists() else {}
        finished=stored.get('state')=='finished'
        result=stored.get('result',{})
        raw=result.get('J') if finished else None
        score,imputed=analysis_score(row['task'],raw,finished)
        data.append(dict(sample_id=row['sample_id'],task=row['task'],scenario_id=row['scenario_id'],condition=row['condition'],
            stratum=row['property_stratum'],state=stored.get('state','pending'),task_executed=result.get('task_executed',False),
            original_J=raw,J=score,push_null_to_zero=imputed,status=result.get('status'),
            failure_reason=result.get('failure_reason'),error_kind=result.get('error_kind'),error=result.get('error'),
            point_prediction=row['point_prediction'],selection_expected_prediction=row['selection_expected_prediction'],
            properties=dict(zip(row['columns'][:3],row['values'][:3])),action=row['selected_action']))
    report={}
    for task in ('lift','push'):
        subset=[r for r in data if r['task']==task]
        defined=[r for r in subset if r['J'] is not None]
        metrics=metric([r['J'] for r in defined],[r['point_prediction'] for r in defined])
        groups={}
        for condition in ('C0','C1','C2'):
            g=[r for r in subset if r['condition']==condition]
            scores=[r['J'] for r in g if r['J'] is not None]
            groups[condition]=dict(planned=98,finished=sum(r['state']=='finished' for r in g),
                task_executed=sum(bool(r['task_executed']) for r in g),defined_scores=len(scores),
                mean_J=float(np.mean(scores)) if scores else None,
                raw_null=sum(r['state']=='finished' and r['original_J'] is None for r in g),
                pending=sum(r['state']=='pending' for r in g),
                state_counts={state:sum(r['state']==state for r in g) for state in ('pending','running','interrupted','finished')},
                prediction_metrics=metric([r['J'] for r in g if r['J'] is not None],[r['point_prediction'] for r in g if r['J'] is not None]))
        lookup={(r['scenario_id'],r['condition']):r for r in subset}
        paired={}
        for c in ('C1','C2'):
            diffs=[dict(scenario_id=sid,difference=lookup[sid,c]['J']-lookup[sid,'C0']['J'])
                   for sid in sorted({r['scenario_id'] for r in subset})
                   if lookup[sid,c]['J'] is not None and lookup[sid,'C0']['J'] is not None]
            paired[c+'-C0']=dict(n=len(diffs),mean_difference=float(np.mean([r['difference'] for r in diffs])) if diffs else None,
                                  values=diffs)
        report[task]=dict(prediction_metrics=metrics,conditions=groups,paired_differences=paired,
            original_valid_score_metrics=metric([r['original_J'] for r in subset if r['original_J'] is not None],
                                               [r['point_prediction'] for r in subset if r['original_J'] is not None]),
            zero_score_metrics=metric([r['J'] for r in defined if r['J']==0],[r['point_prediction'] for r in defined if r['J']==0]),
            continuous_positive_score_metrics=metric([r['J'] for r in defined if 0<r['J']<1],[r['point_prediction'] for r in defined if 0<r['J']<1]),
            null_reason_counts={reason:sum((r['failure_reason'] or r['error_kind'] or r['status'])==reason for r in subset if r['state']=='finished' and r['original_J'] is None)
                for reason in {r['failure_reason'] or r['error_kind'] or r['status'] for r in subset if r['state']=='finished' and r['original_J'] is None}},
            representative_overpredictions=sorted(defined,key=lambda r:r['point_prediction']-r['J'],reverse=True)[:3])
    # All three conditions for a task/scenario must start from identical states.
    initial_comparisons=0
    initial_unverified=[]
    for task in ('lift','push'):
        for scene in scenarios(SEED):
            sid=scene['scenario_id']
            paths=[OUT/'episodes'/task/f'{task}_{sid}_{c}'/'initial_state.npz' for c in ('C0','C1','C2')]
            if all(p.exists() for p in paths):
                with np.load(paths[0],allow_pickle=False) as ref:
                    for p in paths[1:]:
                        with np.load(p,allow_pickle=False) as other:
                            assert ref.files==other.files
                            for key in ref.files:np.testing.assert_array_equal(ref[key],other[key])
                initial_comparisons+=1
            else:
                matching=[r for r in data if r['task']==task and r['scenario_id']==sid]
                initial_unverified.append(dict(task=task,scenario_id=sid,
                    states={r['condition']:r['state'] for r in matching},
                    missing=[str(p.relative_to(OUT)) for p in paths if not p.exists()]))
    old_protected=json.loads((OUT/'protected_AB.json').read_text())
    assert old_protected==snapshots()
    report['evaluation_status']=dict(planned=588,finished=sum(r['state']=='finished' for r in data),
        task_executed=sum(bool(r['task_executed']) for r in data),pending=sum(r['state']=='pending' for r in data),
        state_counts={state:sum(r['state']==state for r in data) for state in ('pending','running','interrupted','finished')},
        runtime=json.loads((OUT/'runtime.json').read_text()),
        abnormal_stop=json.loads((OUT/'abnormal_stop.json').read_text()) if (OUT/'abnormal_stop.json').exists() else None,
        identical_initial_state_triples_verified=initial_comparisons,A_B_unchanged=True,
        initial_state_unverified_triples=initial_unverified,
        interpretation='Independent selected-action evaluation; not global 6D accuracy. 84 uniform + 14 boundary scenarios. C1/C2 use noise-free virtual estimates. If stopped early, summaries are partial and may be biased.',
        virtual_calibration_count=len(list((OUT/'calibrations').glob('*/calibration.json'))))
    write_new('evaluation_results.json',data)
    write_new('summary.json',report)
    print('SUMMARY',json.dumps({t:report[t]['prediction_metrics'] for t in ('lift','push')}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','seal','run','summarize'))
    args=p.parse_args()
    {'prepare':prepare,'seal':seal_sources,'run':run,'summarize':summarize}[args.command]()


if __name__=='__main__':main()
