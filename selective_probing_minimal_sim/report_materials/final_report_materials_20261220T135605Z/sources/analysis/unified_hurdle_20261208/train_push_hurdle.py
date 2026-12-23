"""Fit only the shared Hurdle architecture on the frozen 8 mm Push data."""
from collections import Counter
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / 'analysis/push_compensation8_20261208/artifacts'
COLLECTION = ROOT / 'data_collection/push_saltelli_compensation8_20261208'
VERSION = 'push_hurdle_compensation8_20261208'
OUT = HERE / 'artifacts'
sys.path.insert(0, str(ROOT / 'analysis/final_lift_push_20261206T111110Z/push_mlp'))
from train_push import (
    BRANCHES, COMMON, FIT_SEED, HURDLE_SIZES, LEARNING_RATES, SPLIT_SEED,
    action_groups, block_splits, digest, fit_model, load_model, normalize_setup,
    ranking, read_json, save_model, summarize, write_json,
)

PROTECTED = (
    SOURCE / 'push_data.npz', SOURCE / 'normalization.json', SOURCE / 'final_training.json',
    SOURCE / 'heldout_predictions.npz', SOURCE / 'push_final.npz', SOURCE / 'push_scores.csv',
    SOURCE / 'sobol_summary.json', COLLECTION / 'collection_manifest.json',
    COLLECTION / 'base_config.json', COLLECTION / 'results.csv', COLLECTION / 'progress.json',
)


def check_source(data, hashes):
    manifest = read_json(COLLECTION / 'collection_manifest.json')
    progress = read_json(COLLECTION / 'progress.json')['counts']
    m0 = read_json(SOURCE / 'final_training.json')
    c2 = read_json(SOURCE / 'sobol_summary.json')['selected_C2_property']
    if (manifest['fixed_push_z_rise_m'] != .008 or manifest['tasks'] != ['push']
            or manifest['base_config_sha256'] != hashes[COLLECTION / 'base_config.json']
            or progress['finished'] != 1024 or any(progress[k] for k in ('pending', 'running', 'interrupted'))
            or m0['version'] != 'push_compensation8_20261208' or m0['split_seed'] != SPLIT_SEED
            or m0['derived_training_data_sha256'] != hashes[SOURCE / 'push_data.npz']
            or m0['checkpoint_sha256'] != hashes[SOURCE / 'push_final.npz'] or c2 != 'mu_table'):
        raise ValueError('Unexpected Push collection, split, or previous model provenance')
    normal = read_json(SOURCE / 'normalization.json')
    expected = normalize_setup(data)
    for key in ('columns', 'units', 'bounds', 'formula'):
        if normal[key] != expected[key]:
            raise ValueError(f'Push normalization mismatch: {key}')
    with (COLLECTION / 'results.csv').open(newline='') as stream:
        raw = list(csv.DictReader(stream))
    with (SOURCE / 'push_scores.csv').open(newline='') as stream:
        scored = list(csv.DictReader(stream))
    np.testing.assert_array_equal([r['sample_id'] for r in raw], data['sample_id'])
    np.testing.assert_array_equal([r['sample_id'] for r in scored], data['sample_id'])
    np.testing.assert_array_equal([r['J'] == '' for r in raw], data['null_mask'])
    np.testing.assert_array_equal([float(r['J']) if r['J'] else np.nan for r in raw], data['raw_J'])
    np.testing.assert_array_equal(np.where(data['null_mask'], 0., data['raw_J']), data['y'])
    counts = Counter(r['null_cause'] for r in scored if r['raw_null'] == 'True')
    if counts != {'tetrahedron_inversion': 175, 'robot_environment_contact': 77} or (data['y'] > 0).sum() != 772:
        raise ValueError(f'Unexpected Push score distribution: {counts}')
    return c2, dict(raw_valid=772, raw_null=252, null_causes=counts)


def tune(stage, x, y, dev, held, folds, hashes):
    trials, predictions = [], {}
    for rate in LEARNING_RATES:
        oof = np.full(len(y), np.nan)
        fold_records = []
        for index, (train, valid) in enumerate(folds, start=1):
            start = perf_counter()
            model, history = fit_model('B', x[train], y[train], rate, validation=(x[valid], y[valid]))
            oof[valid] = model.predict(x[valid])
            rmse = float(np.sqrt(np.mean((y[valid] - oof[valid])**2)))
            seconds = perf_counter() - start
            fold_records.append(dict(fold=index, rmse=rmse, seconds=seconds, branches=history))
            print(f'Push B lr={rate:g} fold={index}/3 RMSE={rmse:.6f} ({seconds:.2f} s)', flush=True)
        if not np.isfinite(oof[dev]).all():
            raise ValueError('Incomplete development out-of-fold predictions')
        pooled = float(np.sqrt(np.mean((y[dev] - oof[dev])**2)))
        trials.append(dict(lr=rate, pooled_oof_rmse=pooled, folds=fold_records))
        predictions[rate] = oof[dev]
    best = min(trials, key=lambda row: row['pooled_oof_rmse'])
    epochs = {branch: int(np.median([row['branches'][branch]['selected_epoch'] for row in best['folds']]))
              for branch in BRANCHES['B']}
    selected = dict(lr=best['lr'], epochs=epochs, pooled_oof_rmse=best['pooled_oof_rmse'])
    write_json(stage / 'selection.json', dict(
        selected=selected, trials=trials, n_cv_fits=len(trials)*len(folds), tag=VERSION,
        development_rows=dev.tolist(), heldout_rows=held.tolist(),
        folds=[dict(train=train.tolist(), validation=valid.tolist()) for train, valid in folds],
        protocol=COMMON, split_seed=SPLIT_SEED, initialization_seed=FIT_SEED, shuffle_seed=FIT_SEED+1,
        inputs={str(path.relative_to(ROOT)): sha for path, sha in hashes.items()},
    ))
    return selected, predictions[best['lr']]


def refit(stage, name, data, rows, selected):
    start = perf_counter()
    x, y = data['x'], data['y']
    model, branches = fit_model('B', x[rows], y[rows], selected['lr'], epochs=selected['epochs'])
    path = stage / name
    save_model(path, 'B', model, data['bounds'], data['columns'])
    reloaded = load_model(path, data['bounds'], data['columns'])
    np.testing.assert_array_equal(model.predict(x), reloaded.predict(x))
    return reloaded, branches, perf_counter() - start


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    hashes = {path: digest(path) for path in PROTECTED}
    with np.load(SOURCE / 'push_data.npz', allow_pickle=False) as z:
        data = dict(z)
    c2, counts = check_source(data, hashes)
    x, y, null, blocks = (data[k] for k in ('x', 'y', 'null_mask', 'base_index'))
    dev, held, folds = block_splits(blocks, SPLIT_SEED)
    if (len(dev), len(held), len(folds)) != (816, 208, 3) or np.intersect1d(blocks[dev], blocks[held]).size:
        raise ValueError('Unexpected Saltelli block split')
    with np.load(SOURCE / 'heldout_predictions.npz', allow_pickle=False) as z:
        prior = dict(z)
    np.testing.assert_array_equal(data['sample_id'][held], prior['sample_id'])
    np.testing.assert_array_equal(data['raw_J'][held], prior['raw_J'])
    np.testing.assert_array_equal(y[held], prior['training_J'])

    # With second-order terms disabled, A and its three action swaps form
    # the one equal-property group in each A / AB / B block.
    groups = action_groups(data['physical'][held], blocks[held])
    if len(groups) != len(np.unique(blocks[held])) or any(len(group) != 4 for group in groups):
        raise ValueError('Unexpected equal-property candidate groups')

    start = perf_counter()
    with TemporaryDirectory(prefix='hurdle_', dir=HERE) as temp:
        stage = Path(temp) / 'artifacts'
        stage.mkdir()
        selected, oof = tune(stage, x, y, dev, held, folds, hashes)
        cv_seconds = perf_counter() - start
        development, dev_branches, dev_seconds = refit(stage, 'push_hurdle_development.npz', data, dev, selected)
        pred_b = development.predict(x[held])
        pred_m0 = prior['prediction']
        comparison = {}
        for name, prediction, parameters in [('M0', pred_m0, 2561), ('B', pred_b, 1538)]:
            comparison[name] = dict(parameters=parameters, **summarize(y[held], prediction, null[held]),
                                    ranking=ranking(y[held], prediction, groups, null[held]))
        expected_m0 = read_json(SOURCE / 'final_training.json')['heldout_metrics']['overall']
        for key in ('R2', 'MAE', 'RMSE'):
            np.testing.assert_allclose(comparison['M0']['overall'][key], expected_m0[key], rtol=0, atol=1e-14)
        gate, quality = development.components(x[held])
        write_json(stage / 'comparison.json', dict(
            heldout_rows=len(held), heldout_blocks=len(np.unique(blocks[held])),
            models=comparison, holdout_used_to_select_hyperparameters=False,
            B_development_oof=summarize(y[dev], oof, null[dev]), B_development_refit=dev_branches,
        ))
        np.savez_compressed(stage / 'predictions.npz', sample_id=data['sample_id'][held],
                            base_index=blocks[held], raw_J=data['raw_J'][held], training_J=y[held],
                            raw_null=null[held], M0=pred_m0, B=pred_b, B_gate=gate, B_quality=quality,
                            development_sample_id=data['sample_id'][dev], B_development_oof=oof)
        final, branches, full_seconds = refit(stage, 'push_hurdle_final.npz', data, slice(None), selected)
        metadata = dict(
            model='B', version=VERSION, architecture=list(HURDLE_SIZES), networks=2,
            parameters=1538, c2_property=c2, compensation_m=.008,
            training_objective={'gate':'Binary BCE + L2 on 1(J > 0)',
                                'quality':'Soft-label BCE + L2 on rows with J > 0'},
            training_rows=len(y), heldout_rows=len(held), score_counts=counts,
            selected=selected, training_settings=COMMON, initialization_seed=FIT_SEED,
            shuffle_seed=FIT_SEED+1, split_seed=SPLIT_SEED, training_history=branches,
            timing_s=dict(cv=cv_seconds, development_refit=dev_seconds, final_refit=full_seconds,
                          total_wall=perf_counter()-start),
            heldout_metrics=comparison['B'], training_metrics=summarize(y, final.predict(x), null),
            training_metrics_independent=False,
            checkpoint_sha256=digest(stage / 'push_hurdle_final.npz'),
            derived_training_data_sha256=hashes[SOURCE / 'push_data.npz'],
            normalization_sha256=hashes[SOURCE / 'normalization.json'],
            collection_manifest_sha256=hashes[COLLECTION / 'collection_manifest.json'],
        )
        write_json(stage / 'final_training.json', metadata)
        if any(digest(path) != sha for path, sha in hashes.items()):
            raise ValueError('Protected source changed during training')
        stage.rename(OUT)
    print(f"Push B selected {selected}, wall={metadata['timing_s']['total_wall']:.2f}s", flush=True)
    for name, result in comparison.items():
        print(name, result['overall'], {k: result['ranking'][k] for k in ('mean_top1_regret','pairwise_accuracy')})


if __name__ == '__main__':
    main()
