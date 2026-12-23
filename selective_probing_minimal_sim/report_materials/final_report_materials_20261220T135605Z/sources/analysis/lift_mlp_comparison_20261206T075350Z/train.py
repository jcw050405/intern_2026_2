"""Run the fixed Lift comparison. Heldout predictions are produced by evaluate.py."""
import hashlib
import time

import numpy as np

from models import (BRANCHES, COMMON, FIT_SEED, FROZEN, LEARNING_RATES, OUT,
                    fit_model, load_model, read_json, save_model, write_json)

PROTECTED = ('lift_data.csv','lift_data.npz','lift_splits.json','lift_normalization.json',
             'lift_validation_model.npz','lift_model.npz','lift_inner_predictions.csv',
             'lift_heldout_predictions.csv','mlp.py','selector_adapter.py','c2_selection.json',
             'lift_metrics.json')


def verify_frozen():
    manifest = read_json(FROZEN/'artifact_manifest.json')
    hashes = {}
    for name in PROTECTED:
        hashes[name] = hashlib.sha256((FROZEN/name).read_bytes()).hexdigest()
        assert hashes[name] == manifest[name]['sha256'], name
    return hashes


def load_data():
    with np.load(FROZEN/'lift_data.npz',allow_pickle=False) as archive:
        data = dict(archive)
    split = read_json(FROZEN/'lift_splits.json')
    block = data['base_index']
    dev = np.array(split['development_rows'])
    held = np.array(split['heldout_rows'])
    assert len(dev)==816 and len(held)==208
    assert np.array_equal(np.sort(np.r_[dev,held]),np.arange(1024))
    assert np.array_equal(dev,np.flatnonzero(np.isin(block,split['development_blocks'])))
    assert np.array_equal(held,np.flatnonzero(np.isin(block,split['heldout_blocks'])))
    folds = [(np.flatnonzero(np.isin(block,f['train_blocks'])),
              np.flatnonzero(np.isin(block,f['validation_blocks']))) for f in split['inner_folds']]
    for train, valid in folds:
        assert len(train)==544 and len(valid)==272 and np.array_equal(np.sort(np.r_[train,valid]),dev)
    assert np.array_equal(np.sort(np.concatenate([v for _,v in folds])),dev)
    return data,dev,held,folds


def main():
    start = time.perf_counter()
    before = verify_frozen()
    data,dev,_,folds = load_data()
    x,y = data['x'],data['y']
    fit_results, oof_selected = {}, {}
    for name,branches in BRANCHES.items():
        candidates = []
        predictions = {}
        for lr in LEARNING_RATES:
            oof = np.full(len(y),np.nan)
            fold_logs = []
            for k,(train,valid) in enumerate(folds):
                t = time.perf_counter()
                model, logs = fit_model(name, x[train], y[train], lr, validation=(x[valid],y[valid]))
                oof[valid] = model.predict(x[valid])
                rmse = float(np.sqrt(np.mean((oof[valid]-y[valid])**2)))
                durations = time.perf_counter()-t
                fold_logs.append(dict(fold=k, rmse=rmse, seconds=durations, branches=logs))
                print(f'{name} lr={lr} fold={k+1}/3 RMSE={rmse:.5f} seconds={durations:.2f}',flush=True)
            pooled = float(np.sqrt(np.mean((oof[dev]-y[dev])**2)))
            candidates.append(dict(lr=lr, pooled_oof_rmse=pooled, folds=fold_logs))
            predictions[lr] = oof[dev]
        winner = min(candidates,key=lambda c:c['pooled_oof_rmse'])
        epochs = {branch:int(np.median([f['branches'][branch]['selected_epoch'] for f in winner['folds']]))
                  for branch in branches}
        oof_selected[name] = predictions[winner['lr']]
        fit_results[name] = dict(candidates=candidates, selected_lr=winner['lr'], refit_epochs=epochs)
    # Persist all choices before constructing the refits and before heldout inference.
    write_json(OUT/'selection.json',dict(seed=FIT_SEED,shuffle_seed=FIT_SEED+1,common=COMMON,
        n_cv_comparisons=18, input_hashes=before, models=fit_results))
    with (OUT/'oof_predictions.npz').open('xb') as stream:
        np.savez_compressed(stream, row_indexes=dev, **oof_selected)
    refits = {}
    for name,result in fit_results.items():
        t = time.perf_counter()
        model, logs = fit_model(name,x[dev],y[dev],result['selected_lr'],epochs=result['refit_epochs'])
        target = OUT/f'{name}.npz'
        save_model(target,name,model,data['bounds'],data['columns'])
        loaded = load_model(target,data['bounds'],data['columns'])
        np.testing.assert_array_equal(model.predict(x[dev]),loaded.predict(x[dev]))
        refits[name] = dict(seconds=time.perf_counter()-t, branches=logs)
        print(f'{name} refit epochs={result["refit_epochs"]} seconds={refits[name]["seconds"]:.2f}',flush=True)
    assert before == verify_frozen()
    write_json(OUT/'refits.json',dict(total_training_wall_s=time.perf_counter()-start,models=refits))


if __name__=='__main__':
    main()
