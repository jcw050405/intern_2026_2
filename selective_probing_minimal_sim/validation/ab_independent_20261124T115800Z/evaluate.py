"""Versioned Oracle C0/C1/C2 evaluation; pilot18 then remaining570, no core edits."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import csv
import fcntl
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
MODELS=ROOT/'analysis/new_mlp_selection_20261124T111340Z'
LATEST=ROOT/'analysis/lift_push_final_20261122T112342Z'
OLD=ROOT/'validation/ab_independent_20261117T130603Z'
SEED=2026112401
SELECTOR_SEED=20261124
sys.path.insert(0,str(ROOT/'minimal_scene'))
sys.path.insert(0,str(MODELS))
import collect_parallel as collector
from selector_adapter import ActionSelector,base
PROPERTIES=base.PROPERTIES
# Reuse the existing 84-uniform/14-boundary design and unchanged null-streak guard.
spec=importlib.util.spec_from_file_location('_old_independent_evaluator',OLD/'evaluate.py')
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
scenarios=old.scenarios
update_guard=old.update_guard


def write_new(name,data):
    with (OUT/name).open('x') as f:json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)


def pilot_ids(scenes):
    # Determined from inputs alone, before model predictions or task outcomes.
    candidates=[s for s in scenes if s['stratum']=='uniform']
    result=[]
    for target in ((.10,.15,.5),(.5,.5,.5),(.90,.85,.5)):
        chosen=min((s for s in candidates if s['scenario_id'] not in result),
                   key=lambda s:float(np.sum((np.array(s['unit_properties'])-target)**2)))
        result.append(chosen['scenario_id'])
    return result


def estimates_for(condition,theta,c2):
    if condition=='C0':return {}
    if condition=='C1':return theta.copy()
    if condition=='C2':return {c2:theta[c2]}
    raise ValueError('Unknown information condition')


def derived_score(task,result):
    value=result.get('J')
    if value is not None:
        if not np.isfinite(value) or not 0<=value<=1:raise ValueError('Invalid non-null J')
        return float(value),False
    if result.get('status')=='numerical_invalid' and 'Observed tetrahedron inversion' in str(result.get('error')):
        return 0.,True
    if task=='push' and result.get('status')=='physical_stop' and result.get('failure_reason') in ('robot_environment_contact','release_not_observed'):
        return 0.,True
    raise ValueError('Unapproved null type; preserve raw record and halt: '+repr(result))


def protected_snapshots():
    files=set()
    for folder in (MODELS,ROOT/'analysis/a1_a4_20261117T103914Z',ROOT/'analysis/b1_b5_20261117T112513Z',OLD):
        files.update(p for p in folder.iterdir() if p.is_file() and p.suffix in ('.json','.csv','.npz','.py','.md'))
    for task in ('lift','push'):
        folder=LATEST/f'{task}_main'
        files.update(p for p in folder.iterdir() if p.is_file() and p.suffix in ('.json','.csv'))
        files.update(p for p in (folder/'design').iterdir() if p.is_file())
    return {str(p.relative_to(ROOT)):dict(sha256=collector.digest(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns) for p in sorted(files)}


def verify_protected():
    saved=json.loads((OUT/'protected_inputs.json').read_text())
    if saved!=protected_snapshots():raise RuntimeError('Protected original input/model changed')
    for name,h in json.loads((OUT/'evaluation_code_manifest.json').read_text()).items():
        if collector.digest(OUT/name)!=h or collector.digest(OUT/'evaluation_source_frozen'/name)!=h:
            raise RuntimeError('Evaluation source changed: '+name)
    collector.verify_frozen(OUT)


def prepare():
    if (OUT/'collection_manifest.json').exists():raise FileExistsError('Already frozen; do not regenerate')
    protected=protected_snapshots()
    for name,record in json.loads((MODELS/'artifact_manifest.json').read_text()).items():
        assert collector.digest(MODELS/name)==record['sha256'],name
    sources=collector.fingerprints()
    for task in ('lift','push'):
        assert json.loads((LATEST/f'{task}_main/collection_manifest.json').read_text())['source_fingerprints']==sources
    base_path=LATEST/'lift_main/base_config.json'
    assert base_path.read_bytes()==(LATEST/'push_main/base_config.json').read_bytes()
    for name in ('design','rows','worker_results','row_locks','calibration_locks'):(OUT/name).mkdir()
    shutil.copy2(base_path,OUT/'base_config.json')
    scenes=scenarios(SEED)
    pilots=pilot_ids(scenes)
    write_new('scenarios.json',dict(seed=SEED,shared_across_tasks=True,pilot_ids=pilots,scenarios=scenes))
    selectors={task:ActionSelector(task) for task in ('lift','push')}
    assert selectors['lift'].c2_property=='mass_kg' and selectors['push'].c2_property=='mu_table'
    training={}
    for task in selectors:
        with np.load(MODELS/f'{task}_data.npz',allow_pickle=False) as z:training[task]=z['physical'].copy()
        for scene in scenes:
            theta=np.array([scene['properties'][k] for k in PROPERTIES])
            assert not np.any(np.all(training[task][:,:3]==theta,axis=1))
    c0={t:s.select('C0',{},SELECTOR_SEED) for t,s in selectors.items()}
    order=[next(s for s in scenes if s['scenario_id']==sid) for sid in pilots]+[s for s in scenes if s['scenario_id'] not in pilots]
    rows=[]
    with (OUT/'selection_records.jsonl').open('x') as selection_log:
        for scene in order:
            for task,selector in selectors.items():
                theta=np.array([scene['properties'][k] for k in PROPERTIES])
                for condition in ('C0','C1','C2'):
                    estimates=estimates_for(condition,scene['properties'],selector.c2_property)
                    selected=c0[task] if condition=='C0' else selector.select(condition,estimates,SELECTOR_SEED)
                    selected['estimate_source']='Oracle noise-free virtual property estimates; NOT probing or sensor measurements' if estimates else 'No measured properties'
                    action=selected['action_physical']
                    physical=np.r_[theta,[action[k] for k in selector.frozen.columns[3:]]]
                    assert not np.any(np.all(training[task]==physical,axis=1))
                    point=float(selector.frozen.model.predict(selector.frozen.normalize(physical[None,:]))[0])
                    row=dict(task=task,sample_id=f'{task}_{scene["scenario_id"]}_{condition}',row_index=len(rows),
                        scenario_id=scene['scenario_id'],condition=condition,property_stratum=scene['stratum'],
                        pilot=scene['scenario_id'] in pilots,seed=SEED,selector_seed=SELECTOR_SEED,
                        columns=selector.frozen.columns,values=physical.tolist(),estimates=estimates,
                        estimate_semantics='Oracle noise-free virtual estimates, NOT sensors',c2_property=selector.c2_property,
                        selected_action=action,action_normalized=selected['action_normalized'],
                        point_prediction=point,selection_expected_prediction=selected['predicted_expected_score'],
                        model_hash=selected['source_hashes'][f'{task}_model.npz'])
                    rows.append(row)
                    selection_log.write(json.dumps(dict(sample_id=row['sample_id'],selection=selected),allow_nan=False)+'\n')
            if len(rows)%60==0:print('ACTIONS FROZEN',len(rows),flush=True)
    assert len(rows)==588 and sum(r['pilot'] for r in rows)==18
    with (OUT/'design/samples.jsonl').open('x') as f:
        for row in rows:f.write(json.dumps(row,allow_nan=False)+'\n')
    for name in sources:
        dst=OUT/'source_frozen'/name;dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,dst)
    write_new('collection_manifest.json',dict(mode='oracle_independent_evaluation_not_saltelli',
        source_fingerprints=sources,base_config_sha256=collector.digest(OUT/'base_config.json'),
        design_fingerprints={'samples.jsonl':collector.digest(OUT/'design/samples.jsonl')},
        planned_total=588,planned_per_task=294,scenarios_per_task=98,scenario_seed=SEED,
        selector_seed=SELECTOR_SEED,models=str(MODELS),workers_max=6,collection_started=False,
        stop_policy='unchanged prior evaluator: 3 consecutive original nulls per Task/condition; stop assignment and drain',
        null_policy='approved inversion nulls in both tasks; Push robot_environment_contact/release_not_observed; derived only',
        task_timestep_s={'lift':.0005,'push':.0005},pilot_rows=18,remaining_rows=570,
        strata={'uniform':84,'boundary':14},oracle=True))
    write_new('protected_inputs.json',protected)
    target=OUT/'evaluation_source_frozen';target.mkdir()
    names=('evaluate.py','analyze.py','test_evaluate.py')
    for name in names:shutil.copy2(OUT/name,target/name)
    write_new('evaluation_code_manifest.json',{name:collector.digest(OUT/name) for name in names})
    verify_protected()
    write_new('preflight.json',dict(training_property_and_input_overlap=0,protected_files=len(protected),
        pilot_ids=pilots,pilot_episodes=18,frozen_episodes=588,disk_free_bytes=shutil.disk_usage(OUT).free,
        expected_required_bytes=collector.MIN_FREE_BYTES+588*80*1024**2,model_weights_unchanged=True,
        all_conditions_same_seed=SELECTOR_SEED,oracle_not_probing=True))
    print('PREPARED 588 rows; pilot IDs',pilots,flush=True)


def guarded_worker(path,row):
    verify_code=json.loads((Path(path)/'evaluation_code_manifest.json').read_text())
    for name,h in verify_code.items():
        if collector.digest(Path(path)/name)!=h:raise RuntimeError('Evaluation code changed during run')
    result=collector.execute_worker(path,row)
    collector.validate_episode_completion(path,row,result)
    normalized,_=collector.normalize_result(result)
    path=Path(path)
    with (path/'evaluation_guard.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        file=path/'evaluation_guard.json'
        state=json.loads(file.read_text()) if file.exists() else {}
        accounted=state.setdefault('_accounted_sample_ids',[])
        if row['sample_id'] in accounted:raise RuntimeError('Duplicate guard accounting / execution')
        repeated=update_guard(state,row,normalized)
        accounted.append(row['sample_id'])
        unknown=None
        try:derived_score(row['task'],normalized)
        except ValueError as exc:unknown=str(exc)
        if (repeated or unknown) and '_halt' not in state:
            state['_halt']=dict(sample_id=row['sample_id'],task=row['task'],condition=row['condition'],
                reason='unapproved_null_type' if unknown else 'three_consecutive_raw_nulls_same_task_condition',
                detail=unknown,group=state[row['task']+'_'+row['condition']].copy(),result=normalized)
        collector.atomic_json(file,state)
        if '_halt' in state and not (path/'STOP_REQUESTED.json').exists():
            collector.atomic_json(path/'abnormal_stop.json',state['_halt'])
            collector.request_stop(path,state['_halt']['reason'])
    return result


def designs():
    return [json.loads(line) for line in (OUT/'design/samples.jsonl').read_text().splitlines()]


def initial_audit(rows):
    verified=[];unverified=[]
    keys=sorted({(r['task'],r['scenario_id']) for r in rows})
    for task,sid in keys:
        paths=[OUT/'episodes'/task/f'{task}_{sid}_{c}'/'initial_state.npz' for c in ('C0','C1','C2')]
        if not all(p.exists() for p in paths):
            unverified.append(dict(task=task,scenario_id=sid,missing=[str(p.relative_to(OUT)) for p in paths if not p.exists()]))
            continue
        with np.load(paths[0],allow_pickle=False) as ref:
            for p in paths[1:]:
                with np.load(p,allow_pickle=False) as other:
                    assert ref.files==other.files
                    for key in ref.files:np.testing.assert_array_equal(ref[key],other[key])
        verified.append(dict(task=task,scenario_id=sid))
    return dict(verified_triples=verified,unverified_triples=unverified)


def validate_finished(rows,reconcile=False):
    count=0
    for row in rows:
        file=OUT/'rows'/(row['sample_id']+'.json')
        if not file.exists():continue
        record=json.loads(file.read_text())
        if record['state']!='finished':
            if record['state'] in ('running','interrupted'):
                receipt_path=OUT/'worker_results'/(row['sample_id']+'.json')
                if not reconcile or not receipt_path.exists():
                    raise RuntimeError('Unsealed interruption requires explicit recovery; no automatic rerun')
                guard_file=OUT/'evaluation_guard.json'
                guard=json.loads(guard_file.read_text()) if guard_file.exists() else {}
                if row['sample_id'] not in guard.get('_accounted_sample_ids',[]):
                    raise RuntimeError('Receipt guard accounting uncertain; preserve outcome, refuse automatic recovery')
                if '_halt' in guard:raise RuntimeError('Latched guard halt prohibits receipt recovery')
                saved=json.loads(receipt_path.read_text())
                assert saved['sample']==record['sample']==row
                assert saved['source_fingerprints']==json.loads((OUT/'collection_manifest.json').read_text())['source_fingerprints']
                collector.validate_episode_completion(OUT,row,saved['result'])
                normalized,valid=collector.normalize_result(saved['result'])
                history=OUT/'sessions';history.mkdir(exist_ok=True)
                shutil.copy2(file,history/f'{row["sample_id"]}_before_receipt_recovery_{time.time_ns()}.json')
                record.update(state='finished',result=normalized,valid_score_row=valid,
                              recovered_from_receipt=True,ended_at_unix=normalized['ended_at_unix'])
                collector.atomic_json(file,record)
            else:continue
        receipt=json.loads((OUT/'worker_results'/(row['sample_id']+'.json')).read_text())
        assert receipt['sample']==record['sample']==row
        normalized,valid=collector.normalize_result(receipt['result'])
        assert record['result']==normalized and record['valid_score_row']==valid
        collector.validate_episode_completion(OUT,row,receipt['result'])
        count+=1
    return count


def run_phase(pilot,resume=False):
    # Serialize phase transitions, including receipt reconciliation before core lock.
    with (OUT/'evaluation_phase.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _run_phase(pilot,resume)


def _run_phase(pilot,resume=False):
    verify_protected()
    if (OUT/'STOP_REQUESTED.json').exists():raise RuntimeError('Safety stop present; no automatic resume')
    guard_file=OUT/'evaluation_guard.json'
    if guard_file.exists() and '_halt' in json.loads(guard_file.read_text()):
        collector.request_stop(OUT,'latched_evaluation_guard')
        raise RuntimeError('Durable evaluation guard halt; refuse resume')
    rows=designs()
    finished=validate_finished(rows,reconcile=resume)
    if pilot and finished and not resume:raise RuntimeError('Pilot already has results; use explicit resume, never duplicate')
    pilot_done=validate_finished([r for r in rows if r['pilot']])
    if pilot and (finished!=pilot_done or pilot_done>18):
        raise RuntimeError('Pilot phase mismatch; do not silently repeat/finalize a prior phase')
    if not pilot:
        audit=json.loads((OUT/'pilot_verification.json').read_text())
        assert audit['passed'] is True
    runtime=OUT/'runtime.json'
    if runtime.exists():
        prior=json.loads(runtime.read_text())
        if prior.get('state') in ('halted_system_error','interrupted_coordinator','stopped_by_request'):
            raise RuntimeError('Prior system/safety halt; refuse automatic resume')
        sessions=OUT/'sessions';sessions.mkdir(exist_ok=True)
        shutil.copy2(runtime,sessions/f'runtime_before_{time.time_ns()}.json')
    if pilot and pilot_done==18:
        result=dict(phase='limited',audit_only=True,submitted_this_run=0)
    else:
        result=collector.run_coordinator(OUT,rows,workers=6,limit=18-pilot_done if pilot else None,
            worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2)
    verify_protected()
    print('PHASE RESULT',json.dumps(result),flush=True)
    if pilot:
        pilot_rows=[r for r in rows if r['pilot']]
        done=validate_finished(pilot_rows)
        initial=initial_audit(pilot_rows)
        passed=done==18 and not initial['unverified_triples'] and result['phase']=='limited' and not (OUT/'STOP_REQUESTED.json').exists()
        for row in pilot_rows:
            file=OUT/'rows'/(row['sample_id']+'.json')
            if not file.exists():passed=False;continue
            rec=json.loads(file.read_text())
            res=rec.get('result',{})
            if not res.get('task_executed') or res.get('input_verified') is not True:passed=False
            try:derived_score(row['task'],res)
            except ValueError:passed=False
        write_new('pilot_verification.json',dict(passed=passed,finished=done,initial_state=initial,
            no_duplicate_rows=True,protected_files_unchanged=True,phase=result['phase'],
            outcome_semantics='physical failure and approved numerical invalidity are recorded outcomes, not automatically system defects'))
        if not passed:return False
    return result['phase'] in ('limited','attempts_finished') and not (OUT/'STOP_REQUESTED.json').exists()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','pilot','run','resume','summarize','all'))
    args=parser.parse_args()
    if args.command=='prepare':prepare();return
    if args.command=='summarize':
        from analyze import main as analyze
        analyze();return
    if args.command=='pilot':run_phase(True);return
    if args.command=='run':run_phase(False);return
    if args.command=='resume':
        audit=OUT/'pilot_verification.json'
        if audit.exists():
            if not json.loads(audit.read_text())['passed']:raise RuntimeError('Failed pilot; no automatic bypass')
            run_phase(False,resume=True)
        else:run_phase(True,resume=True)
        return
    # User authorized this exact pilot -> main sequence, with no tuning between.
    try:
        prepare()
        passed=run_phase(True)
        if passed:run_phase(False)
    except BaseException as exc:
        if (OUT/'collection_manifest.json').exists():
            collector.atomic_json(OUT/'session_error.json',dict(error=repr(exc),at_unix=time.time()))
            if (OUT/'runtime.json').exists():collector.request_stop(OUT,'session_exception')
        raise
    finally:
        if (OUT/'collection_manifest.json').exists():
            from analyze import main as analyze
            analyze()


if __name__=='__main__':main()
