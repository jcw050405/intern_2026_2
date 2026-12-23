"""Checkpoint and input-only Kernel PCA audit. No training or physics."""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
ART = ROOT / 'analysis/new_mlp_selection_20261124T111340Z'
OLD_PCA = ROOT / 'analysis/task_score_visualization_20261121T061936Z'
EVAL = ROOT / 'validation/ab_independent_20261124T115800Z'
os.environ.setdefault('MPLCONFIGDIR', str(OUT / 'plot_cache'))
sys.path.extend([str(ART), str(OLD_PCA / 'plot_packages')])

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mlp import MLP

TASKS = ('lift', 'push')
FEATURES = {'mass_kg': 'Mass (kg)', 'keff_N_mm': 'Target stiffness (N/mm)',
            'mu_table': 'Table friction', 'grip_force_N': 'Grip normal force sum (N)',
            'height_ratio': 'Height / H', 'acceleration_m_s2': 'Lift acceleration (m/s²)',
            'speed_m_s': 'Push command speed (m/s)', 'lateral_offset_ratio': 'Offset / W'}


def read_csv(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def json_file(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_inputs():
    for folder in (ART, EVAL):
        for name, expected in json_file(folder / 'artifact_manifest.json').items():
            assert digest(folder / name) == expected['sha256'], folder / name
    for path, expected in json_file(ART / 'input_provenance.json')['files'].items():
        assert digest(ROOT / path) == expected, path

    counts = {}
    for task in TASKS:
        collection = Path(json_file(ART / 'input_provenance.json')['collections'][task]['path'])
        manifest = json_file(collection / 'collection_manifest.json')
        for path, expected in manifest['source_fingerprints'].items():
            assert digest(collection / 'source_frozen' / path) == expected, path
        for path in ('minimal_scene/research_tasks.py', 'minimal_scene/research_spec.py'):
            assert digest(ROOT / path) == manifest['source_fingerprints'][path], path
        ledger = [json_file(path) for path in (collection / 'rows').glob('*.json')]
        counts[task] = dict(finished=sum(r['state']=='finished' for r in ledger),
                            valid=sum(r['valid_score_row'] for r in ledger),
                            frozen_sources=len(manifest['source_fingerprints']))
        assert counts[task]['finished'] == 1024
    counts['independent'] = dict(finished=len(read_csv(EVAL / 'evaluation_results.csv')),
                                 verification=json_file(EVAL / 'final_verification.json'))
    assert counts['independent']['finished'] == 588
    return counts


def describe(values):
    return dict(n=len(values),
                q_0_05_25_50_75_95_100=np.quantile(values, [0,.05,.25,.5,.75,.95,1]).tolist(),
                mean=float(np.mean(values)))


def model_audit(task, data, rows, axes):
    x, y, mask = (data[k] for k in ('x','y','null_mask'))
    assert np.array_equal(mask, [r['original_J']=='' for r in rows])
    raw = np.array([float(r['original_J']) if r['original_J'] else np.nan for r in rows])
    assert np.array_equal(y, np.where(mask, 0., raw))
    splits = json_file(ART / f'{task}_splits.json')
    dev, test = [np.array(splits[f'{name}_rows']) for name in ('development','heldout')]
    assert set(dev).isdisjoint(test) and len(dev)+len(test)==len(x)
    assert set(data['base_index'][dev]).isdisjoint(data['base_index'][test])
    recorded = read_csv(ART / f'{task}_heldout_predictions.csv')
    assert [rows[i]['sample_id'] for i in test] == [r['sample_id'] for r in recorded]
    report = {}
    for label, idx, suffix in [('deployment training (all)', np.arange(len(x)), 'model'),
                               ('development fit', dev, 'validation_model'),
                               ('heldout', test, 'validation_model')]:
        model, bounds, columns = MLP.load(ART / f'{task}_{suffix}.npz')
        assert np.array_equal(bounds,data['bounds']) and columns==data['columns'].tolist()
        a = model.forward(x[idx])
        logits = (a[-2] @ model.weights[-1] + model.biases[-1])[:, 0]
        pred = a[-1][:, 0]
        if label == 'heldout':
            np.testing.assert_allclose(pred, [float(r['prediction']) for r in recorded], atol=1e-12)
        valid = raw[idx][~mask[idx]]
        clip = np.clip(logits,0,1)
        report[label] = dict(n=len(idx), raw_null=int(mask[idx].sum()), observed_J=describe(valid),
            valid_exact_zero=int(np.sum(valid==0)), valid_exact_one=int(np.sum(valid==1)),
            derived_J=describe(y[idx]), prediction=describe(pred), preactivation=describe(logits),
            output_le_001=int(np.sum(pred<=.01)), output_ge_099=int(np.sum(pred>=.99)),
            hard_clip_outside_open_0_1=int(np.sum((logits<=0)|(logits>=1))),
            mae_on_derived_J=float(np.mean(np.abs(pred-y[idx]))),
            frozen_logits_hard_clip_mae=float(np.mean(np.abs(clip-y[idx]))))
        axes[0].hist(valid, bins=np.linspace(0,1,31), label=f'{label} · null {mask[idx].sum()}', histtype='step')
        axes[1].hist(pred, bins=np.linspace(0,1,31), label=label, histtype='step')
        axes[2].hist(logits, bins=40, label=label, histtype='step')
    oof = read_csv(ART / f'{task}_inner_predictions.csv')
    oof_prediction = np.array([float(r['prediction']) for r in oof])
    assert len(oof)==len(dev) and {r['sample_id'] for r in oof}=={rows[i]['sample_id'] for i in dev}
    report['inner out-of-fold prediction'] = describe(oof_prediction)
    axes[1].hist(oof_prediction, bins=np.linspace(0,1,31), label='development out-of-fold', histtype='step')
    for ax, label in zip(axes, ['Observed J (nulls omitted)', 'Predicted continuous J', 'Final affine preactivation z']):
        ax.set_title(f'{task.title()} · {label}')
        ax.set_ylabel('Rows')
        ax.legend(fontsize=7)
    return report


def embedding(kernel):
    # Double-center the input kernel, then scale eigenvectors by sqrt(eigenvalue).
    centered = kernel - kernel.mean(0) - kernel.mean(1)[:,None] + kernel.mean()
    values, vectors = np.linalg.eigh(centered)
    order = np.argsort(values)[::-1]
    values, vectors = values[order], vectors[:,order[:3]]
    for column in vectors.T:
        column *= 1. if column[np.argmax(np.abs(column))]>=0 else -1.
    assert values[2] > 0
    return vectors * np.sqrt(values[:3]), (values[:3]/values[values>0].sum()).tolist()


def outcomes(ax, coordinates, raw, failed, normalize):
    null = np.isnan(raw)
    ordinary = ~(null|failed)
    ax.scatter(*coordinates[ordinary].T, c=raw[ordinary], cmap='viridis', norm=normalize, s=10, alpha=.75)
    ax.scatter(*coordinates[failed].T, marker='s', facecolors='none', edgecolors='#eb911d',
               linewidths=.6, s=19, label='Scored physical failure')
    ax.scatter(*coordinates[null].T, marker='x', c='#b92249', linewidths=.65, s=13, label='Raw J=null')


def kpca(task, data, rows, axes, ax_3d, normalize):
    x = data['x']  # Approved-bound [0,1] scaling, matching the historical PCA.
    raw = np.array([float(r['original_J']) if r['original_J'] else np.nan for r in rows])
    failed = (np.array([r['status'] for r in rows])=='completed_physical_failure') & np.isfinite(raw)
    gram = x @ x.T
    squared_norm = np.sum(x*x, axis=1)
    dist2 = np.maximum(0., squared_norm[:,None]+squared_norm-2*gram)
    median = np.median(dist2[np.triu_indices(len(x),k=1)])
    midpoint = 1./median
    kernels = [('Linear PCA',None,gram)]
    for factor in (.25,1.,4.):
        gamma = factor*midpoint
        kernels.append((f'RBF {factor:g}× median heuristic',gamma,np.exp(-gamma*dist2)))
    metadata = dict(rows=len(x), columns=data['columns'].tolist(), bounds=data['bounds'].tolist(),
                    median_pairwise_squared_distance=float(median), embeddings={})
    coord_arrays = {}
    for ax, (name,gamma,kernel) in zip(axes,kernels):
        coordinates, share = embedding(kernel)
        outcomes(ax, coordinates[:,:2], raw, failed, normalize)
        ax.set_title(f'{task.title()} · {name}')
        ax.set_xlabel('Component 1')
        ax.set_ylabel('Component 2')
        ax.set_aspect('equal', adjustable='datalim')
        coord_arrays[name] = coordinates
        metadata['embeddings'][name] = dict(gamma=gamma, first_three_centered_kernel_eigenvalue_share=share)
    chosen = coord_arrays[kernels[2][0]]
    outcomes(ax_3d, chosen, raw, failed, normalize)
    ax_3d.set_title(f'{task.title()} · RBF gamma={midpoint:.3g}')
    ax_3d.set_xlabel('Component 1')
    ax_3d.set_ylabel('Component 2')
    ax_3d.set_zlabel('Component 3')
    fig, panels = plt.subplots(2,3,figsize=(10.5,6.4),layout='constrained')
    for column, panel in enumerate(panels.flat):
        feature = data['columns'][column]
        colored = panel.scatter(*chosen[:,:2].T,c=data['physical'][:,column],cmap='cividis',s=8)
        panel.set_title(FEATURES[feature])
        panel.set_xlabel('Component 1')
        panel.set_ylabel('Component 2')
        panel.set_aspect('equal', adjustable='datalim')
        fig.colorbar(colored,ax=panel)
    fig.suptitle(f'{task.title()} · RBF Kernel PCA by property (top) and action (bottom)')
    fig.savefig(OUT / f'{task}_kpca_features.png',dpi=145)
    plt.close(fig)
    with (OUT / f'{task}_pca_coordinates.csv').open('x',newline='') as stream:
        keys = ['sample_id','base_index','matrix','original_J','original_null','J_derived','status',
                'error','failure_reason']
        writer = csv.writer(stream)
        writer.writerow(keys+[f'{name} component {i}' for name in coord_arrays for i in range(1,4)])
        for index,row in enumerate(rows):
            writer.writerow([row[key] for key in keys]+[v for coordinates in coord_arrays.values()
                                                      for v in coordinates[index]])
    return metadata


def main():
    report = dict(verification=verify_inputs(), models={}, kpca={})
    hist, model_axes = plt.subplots(2,3,figsize=(12.5,6.5),layout='constrained')
    scatter, axes = plt.subplots(2,4,figsize=(15,7),layout='constrained')
    three = plt.figure(figsize=(10.5,5.5),layout='constrained')
    norm = matplotlib.colors.Normalize(0,1)
    for i, task in enumerate(TASKS):
        rows = read_csv(ART / f'{task}_data.csv')
        with np.load(ART / f'{task}_data.npz',allow_pickle=False) as data:
            report['models'][task] = model_audit(task,data,rows,model_axes[i])
            report['kpca'][task] = kpca(task,data,rows,axes[i],three.add_subplot(1,2,i+1,projection='3d'),norm)
    for fig, name in [(scatter,'kpca_2d'), (three,'kpca_3d')]:
        fig.axes[-1].legend(loc='upper center',bbox_to_anchor=(.5,-.15),fontsize=8)
        fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm,cmap='viridis'),ax=fig.axes[:],label='Observed J',shrink=.75)
        fig.savefig(OUT / f'{name}.png',dpi=145)
    hist.savefig(OUT/'mlp_distributions.png',dpi=145)
    with (OUT/'offline_audit.json').open('x') as stream:
        json.dump(report,stream,indent=2)


if __name__ == '__main__':
    main()
