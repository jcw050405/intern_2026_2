"""Verify saved A1–A4 artifacts without fitting or importing the simulator."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from mlp import MLP, metrics

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]


def load(name):
    return json.loads((OUT/name).read_text())


def main():
    result = {}
    for task in ('lift','push'):
        with np.load(OUT/f'{task}_data.npz',allow_pickle=False) as z:
            x,y,mask,blocks,bounds = [z[k].copy() for k in ('X_normalized','Y','null_to_zero','base_index','bounds')]
            np.testing.assert_allclose(x,(z['X_physical']-bounds[:,0])/(bounds[:,1]-bounds[:,0]),rtol=0,atol=0)
            np.testing.assert_array_equal(np.isnan(z['original_Y']),mask)
            np.testing.assert_array_equal(z['original_Y'][~mask],y[~mask])
        split = load(f'{task}_splits.json')
        train,test = split['development_rows'],split['heldout_rows']
        assert len(train) == 816 and len(test) == 208
        assert set(train).isdisjoint(test) and set(train)|set(test) == set(range(1024))
        assert set(blocks[train]).isdisjoint(blocks[test])
        val_blocks = []
        for fold in split['inner_folds']:
            tr,va = set(fold['train_blocks']),set(fold['validation_blocks'])
            assert tr.isdisjoint(va) and tr|va == set(split['development_blocks'])
            val_blocks.extend(va)
        assert len(val_blocks) == len(set(val_blocks)) == 102
        report = load(f'{task}_metrics.json')
        model,stored_bounds,columns = MLP.load(OUT/f'{task}_validation_model.npz')
        np.testing.assert_array_equal(bounds,stored_bounds)
        pred = model.predict(x[test])
        assert metrics(y[test],pred) == report['heldout_metrics']
        saved = list(csv.DictReader((OUT/f'{task}_heldout_predictions.csv').open()))
        np.testing.assert_array_equal(pred,[float(r['prediction']) for r in saved])
        assert [r['sample_id'] for r in saved] == [f'{task}_{i:04d}' for i in test]
        deployment,_,_ = MLP.load(OUT/f'{task}_model.npz')
        assert metrics(y,deployment.predict(x)) == report['deployment_training_metrics_NOT_validation']
        data_csv = list(csv.DictReader((OUT/f'{task}_data.csv').open()))
        assert len(data_csv) == 1024
        assert sum(r['null_to_zero'] == 'True' for r in data_csv) == int(mask.sum()) == (210 if task == 'push' else 0)
        for i,row in enumerate(data_csv):
            assert row['original_J'] == '' if mask[i] else float(row['original_J']) == y[i]
            assert int(row['base_index']) == blocks[i] and float(row['J']) == y[i]
        error = np.abs(pred-y[test])
        result[task] = dict(saved_predictions_and_metrics_verified=True,block_splits_disjoint=True,
            final_model_reload_verified=True,physical_normalization_verified=True,
            heldout_absolute_error_p95=float(np.quantile(error,.95)),
            heldout_absolute_error_max=float(error.max()),
            heldout_absolute_errors_over_0_5=int(sum(error>.5)))
    # Verify recorded consumed inputs, not large trajectories or Insertion episodes.
    provenance = load('input_provenance.json')
    for rel,record in provenance.items():
        p = ROOT/rel
        st = p.stat()
        assert (st.st_size,st.st_mtime_ns) == (record['bytes'],record['mtime_ns'])
    result['consumed_input_metadata_unchanged'] = len(provenance)
    result['content_hash_check'] = 'All consumed input SHA256 values were rechecked by run.py after learning; metadata rechecked here.'
    result['independent_muJoCo_or_action_selection_evaluation'] = False
    with (OUT/'verification.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
