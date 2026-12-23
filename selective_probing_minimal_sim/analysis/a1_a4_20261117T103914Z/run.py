"""A1–A4, restricted to frozen Lift/Push data. Run with Python -B.

Writes exclusively beside this file and refuses existing artifacts. Never
imports simulation modules or launches subprocesses. NumPy is the only package.
"""
import csv
import hashlib
import json
import platform
import sys
import time
from pathlib import Path
import numpy as np
from mlp import MLP, block_splits, derived_score, fit, metrics

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = ROOT/'data_collection/saltelli_main_20261115T052708Z'
SEED = 20261117
BOUNDS = {
    'lift': [[.01,.2],[.3,1.],[.1,1.],[.3,3.],[.55,1.],[.05,.2]],
    'push': [[.01,.2],[.3,1.],[.1,1.],[.01,.05],[.55,.90],[-.15,.15]],
}
CANDIDATES = [
    dict(hidden=[32,32], lr=.003),
    dict(hidden=[64,32], lr=.003),
    dict(hidden=[64,64], lr=.001),
]
COMMON = dict(l2=.0001, batch_size=64, max_epochs=2000, patience=150, eval_every=10)


def write_json(name, data):
    with (OUT/name).open('x') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)


def write_csv(name, records):
    with (OUT/name).open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


class Inputs:
    def __init__(self):
        self.files = {}

    def read(self, path):
        path = Path(path).resolve()
        data = path.read_bytes()
        st = path.stat()
        record = dict(sha256=hashlib.sha256(data).hexdigest(),
                      bytes=st.st_size, mtime_ns=st.st_mtime_ns)
        key = str(path.relative_to(ROOT))
        if key in self.files:
            assert self.files[key] == record, ('input changed during read', key)
        self.files[key] = record
        return data

    def json(self, path):
        return json.loads(self.read(path))

    def verify_unchanged(self):
        for name, before in self.files.copy().items():
            self.read(ROOT/name)
            assert self.files[name] == before


def prepare(inputs):
    runtime = inputs.json(SOURCE/'runtime.json')
    progress = inputs.json(SOURCE/'progress.json')
    assert runtime['state'] == progress['phase'] == 'stopped_by_request'
    assert progress['counts']['running'] == 0
    assert (SOURCE/'STOP_REQUESTED.json').is_file()
    design = inputs.json(SOURCE/'design/manifest.json')
    manifest = inputs.json(SOURCE/'collection_manifest.json')
    assert (design['N'], design['D'], design['calc_second_order']) == (128,6,False)
    raw = inputs.read(SOURCE/'design/samples.jsonl')
    assert hashlib.sha256(raw).hexdigest() == design['samples_sha256']
    samples = [json.loads(line) for line in raw.splitlines()]
    csv_rows = list(csv.DictReader(inputs.read(SOURCE/'results.csv').decode().splitlines()))
    selected = [r for r in csv_rows if r['task'] in ('lift','push')]
    scores = {r['sample_id']:r for r in selected}
    assert len(scores) == len(selected) == 2048
    for name in ('research_spec.py','research_tasks.py','saltelli_design.py'):
        rel = 'minimal_scene/'+name
        for path in (ROOT/rel, SOURCE/'source_frozen'/rel):
            assert hashlib.sha256(inputs.read(path)).hexdigest() == manifest['source_fingerprints'][rel]
    datasets = {}
    for task in ('lift','push'):
        rows = [r for r in samples if r['task'] == task]
        assert len(rows) == 1024
        bounds = np.array(BOUNDS[task])
        np.testing.assert_array_equal(design[task]['bounds'], bounds)
        npz_path = SOURCE/'design'/f'{task}.npz'
        assert hashlib.sha256(inputs.read(npz_path)).hexdigest() == design[task]['npz_sha256']
        with np.load(npz_path, allow_pickle=False) as z:
            a,b,ab,x = [z[k].copy() for k in ('A_unit','B_unit','AB_unit','X')]
            assert z['columns'].tolist() == rows[0]['columns']
        assert a.shape == b.shape == (128,6) and ab.shape == (128,6,6)
        assert x.shape == (1024,6)
        exported = []
        for index, row in enumerate(rows):
            base, pos = divmod(index,8)
            sid = f'{task}_{index:04d}'
            assert row['sample_id'] == sid and row['row_index'] == index and row['base_index'] == base
            assert row['seed'] == design[task]['seed']
            assert row['columns'] == design[task]['columns']
            assert row['matrix'] == ('A' if pos == 0 else 'B' if pos == 7 else 'AB')
            assert row['swap_index'] == (pos-1 if 1 <= pos <= 6 else None)
            u = (b[base] if pos == 7 else a[base]).copy()
            if 1 <= pos <= 6:
                u[pos-1] = b[base,pos-1]
                assert row['swap_variable'] == row['columns'][pos-1]
                np.testing.assert_array_equal(u, ab[base,pos-1])
            np.testing.assert_array_equal(row['normalized'], u)
            np.testing.assert_array_equal(row['values'], x[index])
            np.testing.assert_allclose(x[index], bounds[:,0]+u*(bounds[:,1]-bounds[:,0]), rtol=0, atol=1e-15)
            ledger = inputs.json(SOURCE/f'rows/{sid}.json')
            receipt = inputs.json(SOURCE/f'worker_results/{sid}.json')
            config = inputs.json(SOURCE/f'inputs/{sid}.json')
            ep = SOURCE/'episodes'/task/sid
            summary = inputs.json(ep/'summary.json')
            action = inputs.json(ep/'action.json')
            calibration = inputs.json(ep/'calibration.json')
            marker = inputs.json(ep/'episode_complete.json')
            result = ledger['result']
            assert ledger['sample'] == receipt['sample'] == row
            assert receipt['source_fingerprints'] == manifest['source_fingerprints']
            assert ledger['state'] == scores[sid]['state'] == 'finished'
            assert result['J'] == receipt['result']['J'] == summary['J']
            assert result['status'] == receipt['result']['status'] == summary['status'] == marker['status'] == scores[sid]['status']
            assert marker['sample_id'] == sid and marker['task'] == task
            assert marker['files']['summary.json']['sha256'] == inputs.files[str((ep/'summary.json').relative_to(ROOT))]['sha256']
            # Full trajectories are neither loaded nor replayed for score learning.
            assert (ep/'trajectory.npz').stat().st_size == marker['files']['trajectory.npz']['size_bytes']
            for key,value in zip(row['columns'][:3],row['values'][:3]):
                assert config['properties'][key] == value
            for key,value in zip(row['columns'][3:],row['values'][3:]):
                assert config['actions'][task][key] == action['action'][key] == value
            assert calibration['target_keff_N_mm'] == x[index,1]
            assert calibration['keff_N_mm'] == result['calibrated_keff_N_mm']
            assert calibration['status'] == 'virtual_calibrated'
            assert result['input_verified'] is True
            raw_j = result['J']
            assert (scores[sid]['J'] == '' if raw_j is None else float(scores[sid]['J']) == raw_j)
            assert ledger['valid_score_row'] == (raw_j is not None)
            assert scores[sid]['valid_score_row'] == str(raw_j is not None)
            if raw_j is not None:
                assert all(summary[k] is True and result[k] is True for k in ('numerically_valid','score_valid','evaluation_complete'))
            j, imputed = derived_score(task, raw_j)
            exported.append(dict(sample_id=sid, row_index=index, base_index=base,
                matrix=row['matrix'], swap_index=row['swap_index'], swap_variable=row['swap_variable'],
                design_seed=row['seed'], **dict(zip(row['columns'], row['values'])),
                mass_g=float(x[index,0]*1000), calibrated_keff_N_mm=calibration['keff_N_mm'],
                original_J=raw_j, J=j, null_to_zero=imputed, original_status=summary['status'],
                original_numerically_valid=summary['numerically_valid'],
                original_score_valid=summary['score_valid'], original_evaluation_complete=summary['evaluation_complete'],
                original_failure_reason=result.get('failure_reason'),
                original_error_kind=result.get('error_kind'), original_error=result.get('error'),
                original_termination_phase=result.get('termination_phase')))
        y = np.array([r['J'] for r in exported])
        mask = np.array([r['null_to_zero'] for r in exported])
        assert int(mask.sum()) == (210 if task == 'push' else 0)
        assert int(sum(y == 0)) == (210 if task == 'push' else 690)
        write_csv(f'{task}_data.csv', exported)
        normalized = (x-bounds[:,0])/(bounds[:,1]-bounds[:,0])
        assert np.all((normalized >= 0) & (normalized <= 1))
        with (OUT/f'{task}_data.npz').open('xb') as f:
            np.savez_compressed(f, X_physical=x, X_normalized=normalized, Y=y,
                                original_Y=np.where(mask,np.nan,y), null_to_zero=mask,
                                base_index=np.repeat(np.arange(128),8),
                                columns=np.array(rows[0]['columns']), bounds=bounds)
        units = ['kg','N/mm','dimensionless'] + (['N','H ratio','m/s^2'] if task == 'lift' else ['m/s','H ratio','W ratio'])
        write_json(f'{task}_normalization.json',dict(columns=rows[0]['columns'], units=units,
            bounds=bounds.tolist(), formula='(physical_input-low)/(high-low)',
            stiffness_coordinate='design target k_eff, not calibrated realized k_eff',
            target='original continuous J' if task == 'lift' else 'original J when non-null, otherwise 0 (user-adopted derived score)'))
        datasets[task] = dict(x=normalized, y=y, mask=mask, columns=rows[0]['columns'],
                              bounds=bounds, records=exported)
        print(f'A1 {task}: 1024 rows verified; null_to_zero={int(mask.sum())}', flush=True)
    return datasets


def train(task, data):
    x,y = data['x'],data['y']
    blocks = np.repeat(np.arange(128),8)
    dev,test,folds = block_splits(blocks,SEED)
    write_json(f'{task}_splits.json',dict(seed=SEED,unit='complete Saltelli base block (8 rows)',
        development_blocks=np.unique(blocks[dev]).tolist(), heldout_blocks=np.unique(blocks[test]).tolist(),
        inner_folds=[dict(train_blocks=np.unique(blocks[t]).tolist(),validation_blocks=np.unique(blocks[v]).tolist()) for t,v in folds],
        development_rows=dev.tolist(), heldout_rows=test.tolist(),
        caveat='Whole-block separation prevents direct A/AB/B leakage; finite scrambled Sobol design dependence across blocks remains. This is development holdout, not independent MuJoCo evaluation.'))
    candidates, predictions = [], []
    for candidate_id, candidate in enumerate(CANDIDATES):
        cfg = {**COMMON, **candidate}
        oof = np.full(1024,np.nan)
        fold_runs = []
        for k,(tr,val) in enumerate(folds):
            model, log = fit(x[tr],y[tr],cfg,SEED+100*k,
                             validation=(x[val],y[val]))
            oof[val] = model.predict(x[val])
            fold_runs.append(dict(fold=k,training_rows=len(tr),validation_rows=len(val),
                                  metrics=metrics(y[val],oof[val]),**log))
            print(f'A2 {task} candidate={candidate_id} fold={k} best_epoch={log["selected_epoch"]} RMSE={fold_runs[-1]["metrics"]["RMSE"]:.5f}',flush=True)
        candidates.append(dict(candidate_id=candidate_id,config=cfg,folds=fold_runs,
                               pooled_inner_metrics=metrics(y[dev],oof[dev])))
        predictions.append(oof)
    winner = min(range(len(candidates)),key=lambda i:candidates[i]['pooled_inner_metrics']['RMSE'])
    selected = candidates[winner]
    cfg = selected['config']
    epochs = int(np.median([f['selected_epoch'] for f in selected['folds']]))
    write_json(f'{task}_development.json',dict(selection='minimum pooled inner-fold RMSE; no outer scores used',
        candidates=candidates,selected_candidate=winner,refit_epochs=epochs,
        epoch_rule='median of selected candidate best epochs across 3 inner folds'))
    write_csv(f'{task}_inner_predictions.csv',[
        dict(sample_id=data['records'][i]['sample_id'],base_index=int(blocks[i]),
             J=float(y[i]),prediction=float(predictions[winner][i]),null_to_zero=bool(data['mask'][i])) for i in dev])
    validation_model, validation_log = fit(x[dev],y[dev],cfg,SEED+1000,epochs=epochs)
    pred = validation_model.predict(x[test])
    baseline = np.full(len(test),y[dev].mean())
    validation_model.save(OUT/f'{task}_validation_model.npz',data['bounds'],data['columns'])
    deployed_model, deployment_log = fit(x,y,cfg,SEED+2000,epochs=epochs)
    deployed_model.save(OUT/f'{task}_model.npz',data['bounds'],data['columns'])
    # Saved and in-memory predictions must match exactly before reporting.
    for filename,model in ((f'{task}_validation_model.npz',validation_model),(f'{task}_model.npz',deployed_model)):
        restored,bounds,columns = MLP.load(OUT/filename)
        np.testing.assert_array_equal(restored.predict(x),model.predict(x))
        np.testing.assert_array_equal(bounds,data['bounds'])
        assert columns == data['columns']
    heldout = metrics(y[test],pred)
    subsets = {}
    for label,select in [('original_valid',~data['mask'][test]),('null_to_zero',data['mask'][test])]:
        subsets[label] = metrics(y[test][select],pred[select]) if select.any() else None
    report = dict(architecture=[6,*cfg['hidden'],1],hidden_activation='tanh',output_activation='sigmoid',
        target='continuous score J regression',loss='MSE + 0.5*l2*sum(weight^2)',optimizer='Adam beta1=.9 beta2=.999 eps=1e-8',
        config=cfg,selected_epochs=epochs,split_seed=SEED,
        validation_fit_seed=SEED+1000,deployment_fit_seed=SEED+2000,
        training_rows_for_heldout_model=len(dev),heldout_rows=len(test),deployment_training_rows=1024,
        heldout_metrics=heldout,heldout_subsets=subsets,
        training_mean_baseline_heldout_metrics=metrics(y[test],baseline),
        validation_model_training_metrics=metrics(y[dev],validation_model.predict(x[dev])),
        deployment_training_metrics_NOT_validation=metrics(y,deployed_model.predict(x)),
        model_reload_exact=True,independent_simulation_evaluation=False,action_selection_evaluated=False,
        limitations=['One fixed heldout split, limited 128 base blocks; no independent simulation or real-world evaluation.',
                    'Heldout metrics apply to the 816-row validation model, not the all-1024-row deployment refit.',
                    'Inner CV is used for model/epoch selection and is optimistic as a performance estimate.',
                    'Push target includes zero-assigned numerical/safety/release errors under explicit user approval.'])
    write_json(f'{task}_metrics.json',report)
    write_json(f'{task}_refit_history.json',dict(validation=validation_log,deployment=deployment_log))
    write_csv(f'{task}_heldout_predictions.csv',[
        dict(sample_id=data['records'][i]['sample_id'],base_index=int(blocks[i]),split='heldout',
             J=float(y[i]),prediction=float(p),error=float(p-y[i]),baseline=float(b),
             original_J=data['records'][i]['original_J'],null_to_zero=bool(data['mask'][i]),
             original_status=data['records'][i]['original_status']) for i,p,b in zip(test,pred,baseline)])
    print(f'A3 {task}: heldout {json.dumps(heldout)}',flush=True)
    return report


def reuse_sobol(inputs, task, data):
    folder = ROOT/'analysis'/('main_review_20261116T044748Z' if task == 'lift' else 'push_null_zero_hypothesis_20261116T050625Z')
    json_path = folder/('lift_sobol.json' if task == 'lift' else 'sobol_results.json')
    npz_path = folder/('lift_bootstrap.npz' if task == 'lift' else 'sobol_bootstrap.npz')
    old = inputs.json(json_path)
    inputs.read(npz_path)
    with np.load(npz_path,allow_pickle=False) as z:
        np.testing.assert_array_equal(z['Y'],data['y'])
        if task == 'push':
            np.testing.assert_array_equal(z['null_mask'],data['mask'])
        idx = z['bootstrap_block_indices']
        expected_indices = np.random.default_rng(20261116).integers(0,128,size=(20000,128))
        np.testing.assert_array_equal(idx,expected_indices)
        blocks = (data['y']-data['y'].mean()).reshape(128,8)
        a,b,ab = blocks[:,0],blocks[:,7],blocks[:,1:7]
        var = np.var(np.r_[a,b],ddof=0)
        s1 = np.mean(b[:,None]*(ab-a[:,None]),axis=0)/var
        st = .5*np.mean((a[:,None]-ab)**2,axis=0)/var
        np.testing.assert_array_equal(z['S1'],s1)
        np.testing.assert_array_equal(z['ST'],st)
        # Check the existing 20,000 stored replicates, in bounded-memory chunks.
        for start in range(0,20000,1000):
            ix = idx[start:start+1000]
            av,bv,abv = a[ix],b[ix],ab[ix]
            v = np.var(np.concatenate((av,bv),axis=1),axis=1,ddof=0)
            np.testing.assert_array_equal(z['S1_bootstrap'][start:start+1000],np.mean(bv[:,:,None]*(abv-av[:,:,None]),axis=1)/v[:,None])
            np.testing.assert_array_equal(z['ST_bootstrap'][start:start+1000],.5*np.mean((av[:,:,None]-abv)**2,axis=1)/v[:,None])
        assert old['bootstrap_seed'] == 20261116 and old['bootstrap_resamples'] == 20000
        assert old['D'] == 6 and old['N'] == 128 and old['calc_second_order'] is False
        slo,shi = np.quantile(z['S1_bootstrap'],[.025,.975],axis=0)
        tlo,thi = np.quantile(z['ST_bootstrap'],[.025,.975],axis=0)
        for i,e in enumerate(old['estimates']):
            assert e['variable'] == data['columns'][i]
            np.testing.assert_array_equal([e['S1'],e['ST']],[s1[i],st[i]])
            np.testing.assert_array_equal(e['S1_CI95'],[slo[i],shi[i]])
            np.testing.assert_array_equal(e['ST_CI95'],[tlo[i],thi[i]])
        frequencies = {data['columns'][i]:float(np.mean(np.argmax(z['ST_bootstrap'][:,:3],axis=1) == i)) for i in range(3)}
        delta_ci = np.quantile(z['ST_bootstrap'][:,0]-z['ST_bootstrap'][:,2],[.025,.975]).tolist()
    report = dict(task=task,source_json=str(json_path.relative_to(ROOT)),source_bootstrap=str(npz_path.relative_to(ROOT)),
        estimates=old['estimates'],N=128,D=6,rows=1024,bootstrap_resamples=20000,bootstrap_seed=20261116,
        S1_estimator='Saltelli',ST_estimator='Jansen',CI_method='complete-block percentile bootstrap, pointwise 95%, no clipping',
        score_definition='original valid J including zeros' if task == 'lift' else 'user-approved derived J: original non-null J, null -> 0',
        source_historical_status='original Lift direct analysis' if task == 'lift' else 'source artifact was labeled hypothesis; latest user now authorizes this derived score for analysis/training',
        original_null_rows=int(data['mask'].sum()),all_stored_bootstrap_replicates_verified=True,
        selected_C2_property='mass_kg',selection_rule='highest point-estimate ST among three properties only',
        property_top1_bootstrap_fraction=frequencies,
        ST_mass_minus_mu=float(st[0]-st[2]),ST_mass_minus_mu_CI95=delta_ci,
        statistically_clear_mass_over_mu=bool(delta_ci[0] > 0),
        uncertainty='Mass is the point-estimate winner; bootstrap does not establish a clear winner over table friction.' if task == 'push' else 'Retain Lift C2=mass; finite-design result, not real-world validation.')
    assert np.argmax(st[:3]) == 0
    write_json(f'{task}_sobol.json',report)
    return report


def main():
    if (OUT/'lift_data.csv').exists():
        raise FileExistsError('Run outputs already exist; choose a new work directory rather than overwrite')
    started = time.time()
    inputs = Inputs()
    write_json('run_config.json',dict(seed=SEED,candidates=CANDIDATES,common=COMMON,
        python=sys.version,executable=sys.executable,numpy=np.__version__,platform=platform.platform(),
        command='OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 '+sys.executable+' -B '+str(Path(__file__).resolve()),
        authorization='Latest user request 2026-11-17: Lift/Push A1–A4; Push null210->0 derived only',
        no_new_simulation=True,no_insertion_work=True))
    data = prepare(inputs)
    sobol = {task:reuse_sobol(inputs,task,data[task]) for task in ('lift','push')}
    trained = {task:train(task,data[task]) for task in ('lift','push')}
    inputs.verify_unchanged()
    write_json('input_provenance.json',inputs.files)
    write_json('completion.json',dict(A1='complete',A2='complete',A3='complete: development heldout only',A4='complete',
        consumed_input_files_unchanged=len(inputs.files),wall_seconds=time.time()-started,
        source_collection=str(SOURCE),rows_per_task=1024,push_null_converted=210,
        C2={task:sobol[task]['selected_C2_property'] for task in sobol},
        heldout_metrics={task:trained[task]['heldout_metrics'] for task in trained},
        new_mujoco_episodes=0,independent_evaluation=False,action_selection_evaluation=False))


if __name__ == '__main__':
    main()
