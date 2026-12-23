"""Run B1–B5 on A-stage models and save new artifacts only in this directory."""
from dataclasses import asdict
import csv
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
from selector import ActionSelector, DEFAULT_ARTIFACTS, sha256, PROPERTIES

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
SEED=20261117
MOCK_ESTIMATES=dict(mass_kg=.08,keff_N_mm=.6,mu_table=.5)


def write(name,value):
    with (OUT/name).open('x') as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def artifact_snapshot():
    # The A-stage has only 36 small files. No MuJoCo archives are read here.
    return {str(p.relative_to(ROOT)):dict(sha256=sha256(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns)
            for p in DEFAULT_ARTIFACTS.iterdir() if p.is_file()}


def main():
    if (OUT/'examples.json').exists():
        raise FileExistsError('B-stage outputs already exist; never overwrite a prior run')
    started=time.time()
    before=artifact_snapshot()
    original_manifest=json.loads((DEFAULT_ARTIFACTS/'artifact_manifest.json').read_text())
    for name,record in original_manifest.items():
        assert sha256(DEFAULT_ARTIFACTS/name)==record['sha256']
    collection=ROOT/'data_collection/saltelli_main_20261115T052708Z'
    protected=[ROOT/'minimal_scene/research_spec.py',ROOT/'minimal_scene/research_tasks.py',collection/'runtime.json',collection/'progress.json',collection/'STOP_REQUESTED.json']
    protected_before={str(p.relative_to(ROOT)):sha256(p) for p in protected}
    assert json.loads((collection/'runtime.json').read_text())['state']=='stopped_by_request'
    examples,verification,records=[],{},[]
    random_actions=np.random.default_rng(SEED+1).uniform(0,1,(128,3))
    for task in ('lift','push'):
        selector=ActionSelector(task)
        weights_before=[p.copy() for p in selector.frozen.model.parameters()]
        with np.load(DEFAULT_ARTIFACTS/f'{task}_data.npz',allow_pickle=False) as data:
            existing_actions=data['X_normalized'][:,3:].copy()
            existing_rows=len(existing_actions)
        initial_reference=None
        for condition in ('C0','C1','C2'):
            estimates={} if condition=='C0' else MOCK_ESTIMATES.copy() if condition=='C1' else {'mass_kg':MOCK_ESTIMATES['mass_kg']}
            objective,properties=selector.objective(condition,estimates)
            expected_count={'C0':1000,'C1':1,'C2':100}[condition]
            assert properties.shape==(expected_count,3)
            if condition=='C1':
                np.testing.assert_array_equal(properties,[[MOCK_ESTIMATES[k] for k in PROPERTIES]])
            if condition=='C2':
                assert np.all(properties[:,0]==MOCK_ESTIMATES['mass_kg'])
                assert len(np.unique(properties[:,1]))==len(np.unique(properties[:,2]))==10
            # Verify actual posterior-average gradients on both deployed models.
            probe=np.array([[.31,.42,.57],[.62,.53,.44]])
            _,analytic=objective(probe)
            numerical=np.empty_like(analytic)
            for j in range(3):
                plus,minus=probe.copy(),probe.copy()
                plus[:,j]+=1e-6;minus[:,j]-=1e-6
                numerical[:,j]=(objective(plus)[0]-objective(minus)[0])/(2e-6)
            np.testing.assert_allclose(analytic,numerical,rtol=1e-5,atol=1e-8)
            result=selector.select(condition,estimates,SEED)
            result['validation_estimate_source']='explicit mock estimates, NOT real probing/sensor results'
            trace=result['optimizer_trace']
            actions=np.asarray(trace['action_history'])
            scores=np.asarray(trace['score_history'])
            assert actions.shape==(51,8,3) and scores.shape==(51,8)
            assert np.all((actions>=0)&(actions<=1))
            if initial_reference is None:
                initial_reference=actions[0].copy()
            np.testing.assert_array_equal(initial_reference,actions[0])
            chosen=np.array(list(result['action_normalized'].values()))
            physical=np.array(list(result['action_physical'].values()))
            assert np.all(physical>=selector.frozen.bounds[3:,0]) and np.all(physical<=selector.frozen.bounds[3:,1])
            assert trace['score']==scores.max()==result['predicted_expected_score']
            np.testing.assert_allclose(objective(chosen[None,:])[0][0],trace['score'],rtol=1e-14,atol=1e-14)
            # Independently re-evaluate all eight returned per-start best points.
            best_actions=np.array([row['best_action'] for row in trace['per_start']])
            per_start_scores=objective(best_actions)[0]
            np.testing.assert_allclose(per_start_scores,[row['best_score'] for row in trace['per_start']],rtol=1e-14,atol=1e-14)
            assert trace['selected_start']==int(np.argmax(per_start_scores))
            reference_scores=objective(random_actions)[0]
            reference_best=int(np.argmax(reference_scores))
            result['random_action_reference']=dict(candidates=128,seed=SEED+1,
                best_predicted_expected_score=float(reference_scores[reference_best]),
                best_action_normalized=random_actions[reference_best].tolist(),
                adam_minus_random_score=float(trace['score']-reference_scores[reference_best]),
                use='MLP objective diagnostic only; not incorporated into selected Adam result')
            matches=int(np.all(existing_actions==chosen,axis=1).sum())
            result['existing_data_evaluation']=dict(existing_rows=existing_rows,exact_selected_action_matches=matches,
                independent_ground_truth_available=False,actual_selected_action_score=None,
                reason='All 1024 A-stage rows trained the deployed MLP; no independent selected-action evaluation set. No surrogate score is promoted to ground truth.')
            label=f'{task}_{condition}'
            verification[label]=dict(property_combinations=expected_count,
                actual_model_expected_gradient_max_abs_error=float(np.max(np.abs(analytic-numerical))),
                identical_starts_and_budget=True,action_bounds_pass=True,best_of_eight_pass=True,
                initial_to_best_non_decrease=all(r['best_score']>=r['initial_score'] for r in trace['per_start']),
                starts_final_score_below_initial=sum(r['final_score']<r['initial_score'] for r in trace['per_start']))
            if condition=='C0':
                # These two hypothetical truths stay entirely outside the selector API.
                unrelated_truth_contexts=[dict(mass_kg=.01,keff_N_mm=.3,mu_table=.1),dict(mass_kg=.2,keff_N_mm=1.,mu_table=1.)]
                repeated=selector.select('C0',{},SEED)
                for key in ('action_normalized','action_physical','predicted_expected_score','optimizer_trace'):
                    assert repeated[key]==result[key]
                verification[label]['same_no_information_under_two_external_truth_contexts']=dict(
                    contexts_never_passed_to_selector=unrelated_truth_contexts,repeat_exact=True)
            # Reject rather than silently consume unmeasured properties.
            for bad in ([{'mass_kg':.08}] if condition=='C0' else [dict(mass_kg=.08)] if condition=='C1' else [MOCK_ESTIMATES]):
                try:
                    selector.objective(condition,bad)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Information barrier accepted unexpected estimate keys')
            verification[label]['strict_information_key_check']=True
            examples.append(result)
            for row in trace['per_start']:
                records.append(dict(task=task,condition=condition,**row))
            print(label,result['action_physical'],f'E[J_hat]={trace["score"]:.9f}',flush=True)
        for old,current in zip(weights_before,selector.frozen.model.parameters()):
            np.testing.assert_array_equal(old,current)
            assert not current.flags.writeable
        verification[task+'_weights_unchanged']=True
    assert examples[0]['optimizer_trace']['initial_actions']==examples[3]['optimizer_trace']['initial_actions']
    after=artifact_snapshot()
    assert before==after
    for p in protected:
        assert sha256(p)==protected_before[str(p.relative_to(ROOT))]
    write('config.json',dict(seed=SEED,optimizer=asdict(selector.settings),grid_points=10,endpoints_included=True,
        mock_estimates=MOCK_ESTIMATES,mock_estimates_are_sensor_results=False,
        c2_defaults={'lift':'mass_kg','push':'mass_kg'},python=sys.version,numpy=np.__version__,
        platform=platform.platform(),artifacts_dir=str(DEFAULT_ARTIFACTS),
        command=f'OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 {sys.executable} -B {Path(__file__).resolve()}',
        action_selection_rule='best visited point per start, then best start; exactly 50 updates; no early stopping'))
    write('examples.json',examples)
    with (OUT/'per_start.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    write('source_provenance.json',dict(A_stage_files=before,protected_files=protected_before,
        A_stage_full_snapshot_unchanged=True,protected_files_unchanged=True))
    write('verification.json',dict(checks=verification,
        actual_model_input_gradients_checked=True,model_weights_and_A_files_unchanged=True,
        all_six_same_start_array=True,all_six_settings_identical=True,
        no_new_simulations=True,collector_resumed=False,insertion_work=False,
        independent_action_selection_performance='deferred: no independent ground truth',wall_seconds=time.time()-started))
    print('B1-B4 and B5 algorithm verification complete; actual action performance deferred.',flush=True)


if __name__=='__main__':main()
