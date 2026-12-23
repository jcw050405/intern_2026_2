"""Read frozen Lift and complete fresh Push records for Sobol and linear PCA."""

import argparse
from collections import Counter
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
FROZEN = ROOT / 'analysis/new_mlp_selection_20261124T111340Z'
SOBOL = ROOT / 'analysis/lift_push_resume_20261123T061755Z'
ESTIMATOR = ROOT / 'analysis/lift_revision_resaltelli_20261122T105958Z/analyze_sobol.py'
MODEL_DIR = ROOT / 'validation/lift_hurdle_push_20261206T081004Z/lift'
PUSH = ROOT / 'data_collection/push_saltelli_final_20261206T111110Z'
PLOT_PACKAGES = ROOT / 'analysis/task_score_visualization_20261121T061936Z/plot_packages'
N, D, BLOCK = 128, 6, 8
TOTAL = N * BLOCK
BOOTSTRAP_SEED, BOOTSTRAP_RESAMPLES = 20261116, 20000
PROPERTIES = ('mass_kg', 'keff_N_mm', 'mu_table')
PUSH_COLUMNS = (*PROPERTIES, 'speed_m_s', 'height_ratio', 'lateral_offset_ratio')
PUSH_BOUNDS = np.array([[.01, .2], [.3, 1.], [.1, 1.], [.05, 2.], [.55, .9], [-.15, .15]])
APPROVED_PHYSICAL_STOPS = ('robot_environment_contact', 'release_not_observed')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text())


def read_csv(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def read_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return dict(archive)


def write_json(name, data):
    path = OUT / name
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def write_csv(name, records):
    with (OUT / name).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hash_paths(paths):
    return {str(path.relative_to(ROOT)): sha(path) for path in paths}


def raw_number(value):
    return float(value) if value not in (None, '') else np.nan


def normalized(physical, bounds):
    require(physical.shape == (TOTAL, D) and bounds.shape == (D, 2), 'Invalid input dimensions')
    low, high = bounds.T
    require(np.all(high > low), 'Invalid bounds')
    require(np.isfinite(physical).all() and np.all((physical >= low) & (physical <= high)),
            'Input outside approved physical range')
    return (physical - low) / (high - low)


def null_cause(result):
    if result['status'] == 'numerical_invalid' and 'Observed tetrahedron inversion' in (result.get('error') or ''):
        return 'tetrahedron_inversion'
    if result['status'] == 'physical_stop' and result.get('failure_reason') in APPROVED_PHYSICAL_STOPS:
        return result['failure_reason']
    return None


def counts(data, causes):
    raw = data['raw_J']
    null_mask = data['null_mask']
    valid = raw[~null_mask]
    derived = data['y']
    require(np.array_equal(np.isnan(raw), null_mask), 'Raw scores and null mask differ')
    require(np.isfinite(valid).all() and np.all((valid >= 0) & (valid <= 1)), 'Raw score out of range')
    np.testing.assert_array_equal(derived[~null_mask], valid)
    np.testing.assert_array_equal(derived[null_mask], 0.)
    return {
        'rows': len(raw),
        'complete_blocks': N,
        'raw_valid': len(valid),
        'raw_zero': int((valid == 0).sum()),
        'raw_positive': int((valid > 0).sum()),
        'raw_one': int((valid == 1).sum()),
        'raw_partial': int(((valid > 0) & (valid < 1)).sum()),
        'raw_null': int(null_mask.sum()),
        'raw_null_causes': dict(Counter(causes)),
        'derived_zero': int((derived == 0).sum()),
        'derived_positive': int((derived > 0).sum()),
    }


def verify_blocks(physical, columns, task, row_meta):
    require(len(row_meta) == TOTAL, f'{task}: expected {TOTAL} sample rows')
    require(tuple(columns[:3]) == PROPERTIES and len(set(columns)) == D, f'{task}: unexpected columns')
    matrix = physical.reshape(N, BLOCK, D)
    expected = np.repeat(matrix[:, 0:1], D, axis=1)
    diagonal = np.arange(D)
    expected[:, diagonal, diagonal] = matrix[:, -1]
    np.testing.assert_array_equal(matrix[:, 1:-1], expected)
    for i, row in enumerate(row_meta):
        base, step = divmod(i, BLOCK)
        kind = 'A' if step == 0 else 'B' if step == BLOCK - 1 else 'AB'
        swap = step - 1 if kind == 'AB' else None
        raw_swap = row['swap_index']
        require(row['task'] == task and row['sample_id'] == f'{task}_{i:04d}'
                and int(row['base_index']) == base and row['matrix'] == kind
                and (int(raw_swap) if raw_swap not in (None, '') else None) == swap,
                f'{task}: invalid row ordering at {i}')


def load_lift():
    paths = [FROZEN / name for name in ('lift_data.npz', 'lift_data.csv', 'lift_normalization.json')]
    archived_bootstrap = SOBOL / 'lift_sobol_bootstrap.npz'
    sobol_path = SOBOL / 'lift_sobol.json'
    training_path = MODEL_DIR / 'final_training.json'
    saved_predictions = MODEL_DIR / 'training_predictions.npz'
    checkpoint = MODEL_DIR / 'lift_hurdle_final.npz'
    hashes = hash_paths([*paths, archived_bootstrap, sobol_path, training_path, saved_predictions, checkpoint])
    manifest = read_json(FROZEN / 'artifact_manifest.json')
    meta = read_json(training_path)
    for path in paths:
        digest = hashes[str(path.relative_to(ROOT))]
        require(digest == manifest[path.name]['sha256'] == meta['frozen_inputs'][path.name],
                f'Frozen Lift source hash mismatch for {path.name}')
    require(hashes[str(checkpoint.relative_to(ROOT))] == meta['sha256'], 'Lift Hurdle checkpoint hash mismatch')
    data = read_npz(paths[0])
    rows = read_csv(paths[1])
    norm = read_json(paths[2])
    columns = data['columns'].tolist()
    require(columns == norm['columns'], 'Lift normalization columns differ')
    np.testing.assert_array_equal(data['bounds'], norm['bounds'])
    np.testing.assert_array_equal(data['physical'], [[float(r[c]) for c in columns] for r in rows])
    np.testing.assert_array_equal(data['y'], [float(r['J_derived']) for r in rows])
    np.testing.assert_array_equal(data['null_mask'], [r['original_null'] == 'True' for r in rows])
    np.testing.assert_array_equal(data['base_index'], [int(r['base_index']) for r in rows])
    np.testing.assert_allclose(data['x'], normalized(data['physical'], data['bounds']), atol=2e-15, rtol=0)
    verify_blocks(data['physical'], columns, 'lift', rows)
    data['raw_J'] = np.array([raw_number(row['original_J']) for row in rows])
    data['sample_id'] = np.array([row['sample_id'] for row in rows])
    causes = [null_cause(row) for row, is_null in zip(rows, data['null_mask']) if is_null]
    require(None not in causes, 'Lift contains an unapproved null type')
    summary = counts(data, causes)
    old_sobol = read_json(sobol_path)
    archived = read_npz(archived_bootstrap)
    np.testing.assert_array_equal(archived['Y'], data['y'])
    np.testing.assert_array_equal(archived['original_null'], data['null_mask'])
    require([entry['variable'] for entry in old_sobol['estimates']] == columns
            and old_sobol['D'] == D and old_sobol['N'] == N
            and old_sobol['bootstrap_seed'] == BOOTSTRAP_SEED
            and old_sobol['bootstrap_resamples'] == BOOTSTRAP_RESAMPLES, 'Lift Sobol metadata differs')
    for i, entry in enumerate(old_sobol['estimates']):
        for order in ('S1', 'ST'):
            require(entry[order] == archived[order][i], f'Lift archived {order} mismatch')
            np.testing.assert_array_equal(entry[f'{order}_CI95'], archived[f'{order}_CI'][:, i])
    ranked = sorted(old_sobol['estimates'][:3], key=lambda item: -item['ST'])
    require([item['variable'] for item in ranked] == old_sobol['property_ST_rank']
            and ranked[0]['variable'] == 'mass_kg', 'Unexpected Lift C2 rank')
    sys.path.insert(0, str(ROOT / 'analysis/lift_mlp_comparison_20261206T075350Z'))
    from models import load_model
    model = load_model(checkpoint, data['bounds'], columns)
    frozen = read_npz(saved_predictions)
    np.testing.assert_array_equal(frozen['y'], data['y'])
    np.testing.assert_array_equal(frozen['null_mask'], data['null_mask'])
    gate, quality = model.components(data['x'])
    prediction = model.predict(data['x'])
    for observed, stored in [(gate, 'gate'), (quality, 'quality'), (prediction, 'J_hat')]:
        np.testing.assert_allclose(observed, frozen[stored], rtol=0, atol=2e-15)
    require(hashes == hash_paths([*paths, archived_bootstrap, sobol_path, training_path, saved_predictions, checkpoint]),
            'A frozen Lift source changed')
    write_json('lift_reuse_verification.json', {
        'dataset': summary,
        'selected_C2_property': ranked[0]['variable'],
        'checkpoint': str(checkpoint.relative_to(ROOT)),
        'checkpoint_sha256': meta['sha256'],
        'checkpoint_architecture': meta['architecture'],
        'training_metrics_from_checkpoint_metadata': meta['training_metrics'],
        'predictions_verified_against_saved_archive': len(prediction),
        'maximum_prediction_abs_difference': float(np.abs(prediction - frozen['J_hat']).max()),
        'sobol_points_intervals_and_scores_verified_against_saved_archive': True,
        'frozen_source_sha256': hashes,
        'training_jobs': 0,
        'new_physics_episodes': 0,
    })
    return data, {**old_sobol, 'source': str(sobol_path.relative_to(ROOT)),
                  'selected_C2_property': ranked[0]['variable'], 'score_counts': summary}


def push_design(collection):
    design = collection / 'design'
    manifest = read_json(design / 'manifest.json')
    path = design / 'samples.jsonl'
    block_count = manifest.get('rows')
    design_spec = manifest.get('push', manifest)
    require(manifest['N'] == N and manifest['D'] == D and manifest['calc_second_order'] is False
            and design_spec.get('rows', block_count) == TOTAL, 'Unexpected Push Saltelli design')
    require(manifest['samples_sha256'] == sha(path), 'Push design sample hashes differ')
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    archive = read_npz(design / 'push.npz')
    columns = archive.get('columns', np.array(rows[0]['columns'])).tolist()
    bounds = np.array(design_spec['bounds'])
    require(tuple(columns) == PUSH_COLUMNS, 'Unexpected Push design columns')
    np.testing.assert_array_equal(bounds, PUSH_BOUNDS)
    physical = archive['X']
    x = normalized(physical, bounds)
    verify_blocks(physical, columns, 'push', rows)
    np.testing.assert_array_equal(physical, [row['values'] for row in rows])
    require(all(row['columns'] == columns and row['seed'] == design_spec['seed'] and row['row_index'] == i
                for i, row in enumerate(rows)), 'Mismatched Push design metadata')
    a, b, ab = (archive[key] for key in ('A_unit', 'B_unit', 'AB_unit'))
    require(a.shape == b.shape == (N, D) and ab.shape == (N, D, D), 'Unexpected Push design matrix shape')
    expected_ab = np.repeat(a[:, None], D, axis=1)
    diagonal = np.arange(D)
    expected_ab[:, diagonal, diagonal] = b
    np.testing.assert_array_equal(ab, expected_ab)
    expected_unit = np.concatenate([a[:, None], ab, b[:, None]], axis=1).reshape(TOTAL, D)
    np.testing.assert_array_equal(expected_unit, [row['normalized'] for row in rows])
    np.testing.assert_allclose(x, expected_unit, rtol=0, atol=2e-15)
    return rows, dict(x=x, physical=physical, bounds=bounds, columns=np.array(columns)), design_spec['seed']


def load_push(collection):
    progress = read_json(collection / 'progress.json')
    counter = progress['counts'].get('push', progress['counts'])
    require(progress['phase'] in ('complete', 'completed', 'attempts_finished')
            and counter.get('planned') == TOTAL
            and counter.get('finished', counter.get('finished_rows')) == TOTAL
            and all(counter.get(state, 0) == 0 for state in ('pending', 'running', 'interrupted')),
            f'Push collection is not complete: {progress["phase"]}, {counter}')
    rows, data, seed = push_design(collection)
    results = read_csv(collection / 'results.csv')
    require([r['sample_id'] for r in rows] == [r['sample_id'] for r in results], 'Push results IDs or order differ')
    for name in ('rows', 'worker_results'):
        require({path.stem for path in (collection / name).glob('*.json')} == {r['sample_id'] for r in rows},
                f'Push {name} files are missing or contain unplanned rows')
    records = []
    for row, reported in zip(rows, results):
        sid = row['sample_id']
        ledger = read_json(collection / 'rows' / f'{sid}.json')
        receipt = read_json(collection / 'worker_results' / f'{sid}.json')
        episode = read_json(collection / 'episodes/push' / sid / 'summary.json')
        require(ledger['state'] == reported['state'] == 'finished' and ledger['sample'] == receipt['sample'] == row,
                f'{sid}: receipt or ledger identity mismatch')
        result = ledger['result']
        j = result['J']
        require(result['status'] == receipt['result']['status'] == episode['status'] == reported['status']
                and j == receipt['result']['J'] == episode['J']
                and (reported['J'] == '' if j is None else j == float(reported['J'])),
                f'{sid}: inconsistent recorded raw score or terminal status')
        require(result.get('task_executed') is True and result.get('input_verified') is True,
                f'{sid}: Push did not execute with verified inputs')
        require(ledger['valid_score_row'] == (j is not None), f'{sid}: raw score validity mismatch')
        cause = null_cause(result) if j is None else None
        if j is None:
            require(cause is not None, f'{sid}: unapproved raw null: {result["status"]}, {result.get("error")}')
        else:
            require(result['status'] in ('completed', 'completed_physical_failure') and np.isfinite(j) and 0 <= j <= 1,
                    f'{sid}: invalid scored result')
        records.append(dict(sample_id=sid, raw_J=j, derived_J=j if j is not None else 0.,
                            raw_null=j is None, null_cause=cause, status=result['status'],
                            failure_reason=result.get('failure_reason'), error=result.get('error'),
                            base_index=row['base_index'], matrix=row['matrix'], swap_index=row['swap_index'],
                            **dict(zip(row['columns'], row['values']))))
    data.update(y=np.array([r['derived_J'] for r in records]),
                raw_J=np.array([raw_number(r['raw_J']) for r in records]),
                null_mask=np.array([r['raw_null'] for r in records]),
                base_index=np.array([r['base_index'] for r in records]),
                sample_id=np.array([r['sample_id'] for r in records]))
    summary = counts(data, [r['null_cause'] for r in records if r['raw_null']])
    require(counter.get('valid') == summary['raw_valid'], 'Push progress valid count differs')
    return data, summary, seed, records


def estimate_push(data, summary, seed, collection):
    spec = importlib.util.spec_from_file_location('existing_direct_sobol', ESTIMATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    r = module.estimates(data['y'], seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES)
    columns = data['columns'].tolist()
    rank = np.argsort(-r['ST'][:3], kind='stable')
    first, second = rank[:2]
    differences = r['ST_bootstrap'][:, first] - r['ST_bootstrap'][:, second]
    top = np.argmax(r['ST_bootstrap'][:, :3], axis=1)
    report = dict(task='push', N=N, D=D, design_seed=seed, bootstrap_seed=BOOTSTRAP_SEED,
                  bootstrap_resamples=BOOTSTRAP_RESAMPLES, bootstrap_unit='128 complete A/AB_0..AB_5/B blocks',
                  calc_second_order=False, source=str(collection.relative_to(ROOT)), score_counts=summary,
                  score_definition='Observed J retained. Approved null rows receive zero in the derived array.',
                  estimator_source=str(ESTIMATOR.relative_to(ROOT)), estimator_sha256=sha(ESTIMATOR),
                  estimates=[dict(variable=column, S1=float(r['S1'][i]), ST=float(r['ST'][i]),
                                  S1_CI95=r['S1_CI'][:, i].tolist(), ST_CI95=r['ST_CI'][:, i].tolist())
                             for i, column in enumerate(columns)],
                  property_ST_rank=[columns[i] for i in rank],
                  selected_C2_property=columns[first],
                  top_minus_second_ST=float(r['ST'][first] - r['ST'][second]),
                  top_minus_second_CI95=np.quantile(differences, [.025, .975]).tolist(),
                  property_top1_bootstrap_fraction={c: float(np.mean(top == i))
                                                     for i, c in enumerate(columns[:3])})
    np.savez_compressed(OUT / 'push_sobol_bootstrap.npz', Y=data['y'], original_null=data['null_mask'], **r)
    return report


def compare_push(report):
    previous_path = SOBOL / 'push_sobol.json'
    previous = read_json(previous_path)
    previous_counts = read_json(SOBOL / 'new_data_summary.json')['push']
    previous_c2 = previous['property_ST_rank'][0]
    table = []
    for old, new in zip(previous['estimates'], report['estimates']):
        require(old['variable'] == new['variable'], 'Current and legacy Push columns differ')
        row = {'variable': new['variable']}
        for order in ('S1', 'ST'):
            row.update({f'previous_{order}': old[order],
                        f'previous_{order}_CI95_low': old[f'{order}_CI95'][0],
                        f'previous_{order}_CI95_high': old[f'{order}_CI95'][1],
                        f'current_{order}': new[order],
                        f'current_{order}_CI95_low': new[f'{order}_CI95'][0],
                        f'current_{order}_CI95_high': new[f'{order}_CI95'][1],
                        f'change_{order}': new[order] - old[order]})
        table.append(row)
    write_csv('push_previous_sobol_comparison.csv', table)
    return dict(previous_source=str(previous_path.relative_to(ROOT)),
                previous_sobol_sha256=sha(previous_path), previous_score_counts=previous_counts,
                previous_design_seed=previous['design_seed'],
                previous_property_ST_rank=previous['property_ST_rank'],
                previous_selected_C2_property=previous_c2,
                current_selected_C2_property=report['selected_C2_property'],
                selected_C2_property_changed=(previous_c2 != report['selected_C2_property']),
                previous_top_minus_second_ST=previous['top_minus_second_ST'],
                previous_top_minus_second_CI95=previous['top_minus_second_CI95'],
                previous_property_top1_bootstrap_fraction=previous['property_top1_bootstrap_fraction'],
                effect_differences='Current minus previous point estimates for separate complete designs.',
                estimates=table)


def write_sobol_summary(task, item):
    path = OUT / 'sobol_summary.json'
    results = read_json(path) if path.exists() else {}
    results[task] = item
    write_json(path.name, results)
    table = []
    for name, result in results.items():
        for entry in result['estimates']:
            table.append(dict(task=name, variable=entry['variable'], S1=entry['S1'],
                              S1_CI95_low=entry['S1_CI95'][0], S1_CI95_high=entry['S1_CI95'][1],
                              ST=entry['ST'], ST_CI95_low=entry['ST_CI95'][0],
                              ST_CI95_high=entry['ST_CI95'][1],
                              selected_C2_property=entry['variable'] == result['selected_C2_property']))
    write_csv('sobol_indices.csv', table)


def pca_projection(data):
    x = normalized(data['physical'], data['bounds'])
    mean = x.mean(axis=0)
    centered = x - mean
    _, singular, loadings = np.linalg.svd(centered, full_matrices=False)
    pivots = np.argmax(np.abs(loadings), axis=1)
    loadings *= np.where(loadings[np.arange(D), pivots] < 0, -1., 1.)[:, None]
    scores = centered @ loadings.T
    variance = singular**2 / (len(x) - 1)
    ratio = variance / variance.sum()
    cumulative = np.cumsum(ratio)
    np.testing.assert_allclose(loadings @ loadings.T, np.eye(D), atol=1e-12, rtol=0)
    np.testing.assert_allclose(scores @ loadings, centered, atol=1e-12, rtol=0)
    np.testing.assert_allclose(scores.var(axis=0, ddof=1), variance, atol=1e-12, rtol=0)
    return scores, mean, loadings, variance, ratio, cumulative


def plot_pca(task, scores, ratio, raw, mpl_cache):
    os.environ['MPLCONFIGDIR'] = mpl_cache
    sys.path.insert(0, str(PLOT_PACKAGES))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    from matplotlib.lines import Line2D

    masks = (np.isfinite(raw) & (raw > 0), raw == 0, np.isnan(raw))
    low = Normalize(vmin=0, vmax=1)
    for dimensions in (2, 3):
        fig = plt.figure(figsize=(8.1, 6.0))
        ax = fig.add_subplot(projection='3d' if dimensions == 3 else None)
        positive, zero, missing = masks
        label = task.title()
        points = ax.scatter(*scores[positive, :dimensions].T, c=raw[positive], cmap='viridis', norm=low,
                            s=16, linewidths=0, alpha=.76, **({'depthshade': False} if dimensions == 3 else {}))
        ax.scatter(*scores[zero, :dimensions].T, c='#b33b55', s=17, linewidths=.45, marker='o',
                   edgecolors='white', alpha=.72, **({'depthshade': False} if dimensions == 3 else {}))
        ax.scatter(*scores[missing, :dimensions].T, c='#404852', s=21, marker='x', linewidths=.9,
                   alpha=.67, **({'depthshade': False} if dimensions == 3 else {}))
        ax.set_xlabel(f'PC1 ({ratio[0]:.1%})', labelpad=9)
        ax.set_ylabel(f'PC2 ({ratio[1]:.1%})', labelpad=9)
        if dimensions == 3:
            ax.set_zlabel(f'PC3 ({ratio[2]:.1%})', labelpad=8)
            ax.view_init(elev=23, azim=-58)
        ax.set_title(f'{label} input PCA · {dimensions}D', pad=14, fontsize=14, loc='left', fontweight='bold')
        colorbar = fig.colorbar(points, ax=ax, pad=.115 if dimensions == 3 else .035, shrink=.73 if dimensions == 3 else .89)
        colorbar.set_label(f'Observed J > 0 (n={positive.sum()})', labelpad=10)
        legend = [
            Line2D([], [], marker='o', color='#b33b55', linestyle='None', label=f'Valid J = 0 (n={zero.sum()})'),
            Line2D([], [], marker='x', color='#404852', linestyle='None', label=f'Raw J = null (n={missing.sum()})'),
        ]
        fig.legend(handles=legend, loc='lower center', ncol=2, frameon=False, bbox_to_anchor=(.46, .014))
        ax.grid(alpha=.22)
        fig.subplots_adjust(left=.11 if dimensions == 2 else .04, right=.9, top=.9, bottom=.13)
        fig.savefig(OUT / f'{task}_pca_{dimensions}d.png', dpi=180, bbox_inches='tight', pad_inches=.28)
        plt.close(fig)


def write_pca(task, data):
    scores, mean, loadings, variance, ratio, cumulative = pca_projection(data)
    columns = data['columns'].tolist()
    raw = data['raw_J']
    write_json(f'{task}_pca_summary.json', dict(
        rows=TOTAL, input_columns=columns, bounds=data['bounds'].tolist(),
        normalization='(input minus approved lower bound) / approved range; subtract sample mean',
        normalized_input_mean=mean.tolist(), score_used_as_input=False,
        loading_definition='Unit component coefficients in normalized input order',
        loading_sign='Largest absolute loading is positive',
        explained_variance=variance.tolist(), explained_variance_ratio=ratio.tolist(),
        cumulative_explained_variance_ratio=cumulative.tolist(),
        PC1_PC2_PC3_loadings=loadings[:3].tolist(),
        plot_counts=dict(raw_null=int(data['null_mask'].sum()), valid_zero=int((raw == 0).sum()),
                         positive=int((raw > 0).sum())),
    ))
    write_csv(f'{task}_pca_explained_variance.csv',
              [dict(component=f'PC{i + 1}', explained_variance=variance[i], explained_variance_ratio=ratio[i],
                    cumulative_explained_variance_ratio=cumulative[i]) for i in range(D)])
    write_csv(f'{task}_pca_loadings.csv',
              [dict(variable=column, PC1=loadings[0, i], PC2=loadings[1, i], PC3=loadings[2, i])
               for i, column in enumerate(columns)])
    write_csv(f'{task}_pca_coordinates.csv',
              [dict(sample_id=sid, PC1=score[0], PC2=score[1], PC3=score[2],
                    raw_J=None if missing else j, derived_J=derived,
                    score_class='raw_null' if missing else 'valid_zero' if j == 0 else 'positive')
               for sid, score, j, derived, missing in zip(data['sample_id'], scores, raw, data['y'], data['null_mask'])])
    with TemporaryDirectory(prefix='final-pca-') as cache:
        plot_pca(task, scores, ratio, raw, cache)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task', choices=('lift', 'push'))
    args = parser.parse_args()
    if args.task == 'lift':
        data, report = load_lift()
    else:
        data, summary, seed, records = load_push(PUSH)
        write_csv('push_scores.csv', records)
        np.savez_compressed(OUT / 'push_data.npz', **data)
        report = estimate_push(data, summary, seed, PUSH)
        report['previous_push_comparison'] = compare_push(report)
    write_sobol_summary(args.task, report)
    write_pca(args.task, data)
    print(json.dumps({'task': args.task, 'selected_C2_property': report['selected_C2_property'],
                      'score_counts': report['score_counts']}, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
