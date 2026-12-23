"""Evaluate the sealed Lift comparison on the original heldout and dev blocks."""
from collections import defaultdict
import csv
from itertools import combinations
import statistics
import time

import numpy as np

from comparison_selector import ActionSelector
from models import BRANCHES, FROZEN, MLP, OUT, read_json, write_json
from train import load_data, verify_frozen

HIGH_J = .90
ACTION_SEED = 20261124
ESTIMATES = {'C0': {}, 'C1': {'mass_kg':.105,'keff_N_mm':.65,'mu_table':.55},
             'C2': {'mass_kg':.105}}


def read_csv(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def errors(y,prediction):
    if len(y)==0:
        return dict(n=0, R2=None, MAE=None, RMSE=None, bias=None)
    e = prediction-y
    mse = float(np.mean(e**2))
    denom = float(np.sum((y-y.mean())**2))
    return dict(n=len(y),R2=1-float(np.sum(e**2))/denom if denom else None,
                MAE=float(np.mean(np.abs(e))),RMSE=float(np.sqrt(mse)),bias=float(e.mean()))


def summarize(y,prediction,null):
    assert np.isfinite(prediction).all() and np.all((0<=prediction)&(prediction<=1))
    subsets = {'high_J_ge_0p90': y>=HIGH_J, 'null_to_zero': null,
               'valid_zero': (y==0)&~null, 'positive': y>0}
    return dict(overall=errors(y,prediction),
                subgroups={name:errors(y[mask],prediction[mask]) for name,mask in subsets.items()})


def action_groups(x,blocks):
    grouped = defaultdict(list)
    cross_block = defaultdict(set)
    for i,(row,block) in enumerate(zip(x,blocks)):
        key = tuple(row[:3])
        grouped[(int(block),key)].append(i)
        cross_block[key].add(int(block))
    assert all(len(v)==1 for v in cross_block.values())
    groups = [np.array(indices) for indices in grouped.values() if len(indices)>1]
    assert all(len(g)==len({tuple(row) for row in x[g,3:]}) for g in groups)
    return groups


def ranking(y,prediction,groups,null):
    regrets = []
    hit_sum = compared = true_ties = 0
    agreement = 0.
    for indices in groups:
        true = y[indices]
        pred = prediction[indices]
        regret = float(np.max(true)-true[np.argmax(pred)])
        regrets.append(regret)
        hit_sum += regret==0.
        for i,j in combinations(range(len(true)),2):
            if true[i]==true[j]:
                true_ties += 1
                continue
            compared += 1
            if pred[i]==pred[j]:
                agreement += .5
            else:
                agreement += (pred[i]>pred[j])==(true[i]>true[j])
    return dict(groups=len(groups), candidate_count=sum(map(len,groups)),
                groups_containing_raw_null=sum(bool(null[g].any()) for g in groups),
                mean_top1_regret=float(np.mean(regrets)), median_top1_regret=float(np.median(regrets)),
                top1_optimal_fraction=hit_sum/len(groups), non_tied_actual_pairs=compared,
                exact_actual_ties=true_ties, pairwise_accuracy=agreement/compared,
                regret_by_group=regrets)


def gradient_check(selector,x):
    h = 1e-5
    model = selector.frozen
    value,analytical = model.score_input_gradient(x)
    numer = np.empty_like(analytical)
    for axis in range(x.shape[1]):
        delta = np.zeros(x.shape[1])
        delta[axis] = h
        numer[:,axis] = (model.model.predict(x+delta)-model.model.predict(x-delta))/(2*h)
    np.testing.assert_allclose(value,model.model.predict(x),rtol=0,atol=1e-14)
    np.testing.assert_allclose(analytical,numer,rtol=1e-5,atol=1e-7)
    return dict(epsilon=h, inputs=x.tolist(), analytical=analytical.tolist(), finite_difference=numer.tolist(),
                max_abs_error=float(np.max(np.abs(analytical-numer))), atol=1e-7, rtol=1e-5)


def time_selection(selector):
    timings = {}
    for condition, estimates in ESTIMATES.items():
        warm = selector.select(condition,estimates,seed=ACTION_SEED)
        seconds = []
        for _ in range(3):
            start = time.perf_counter()
            result = selector.select(condition,estimates,seed=ACTION_SEED)
            seconds.append(time.perf_counter()-start)
            assert result['action_normalized']==warm['action_normalized']
            assert result['predicted_expected_score']==warm['predicted_expected_score']
        timings[condition] = dict(seconds=seconds,median_s=statistics.median(seconds),
            **{k:warm[k] for k in ('property_combinations','known_properties','action_normalized',
               'action_physical','predicted_expected_score','settings','seed','model_path')},
            initial_actions=warm['optimizer_trace']['initial_actions'])
    return timings


def main():
    selected = read_json(OUT/'selection.json')
    before = verify_frozen()
    assert selected['input_hashes']==before and selected['n_cv_comparisons']==18
    data,dev,held,_ = load_data()
    x,y,physical,null,blocks = (data[k] for k in ('x','y','physical','null_mask','base_index'))
    rows = read_csv(FROZEN/'lift_data.csv')
    np.testing.assert_array_equal(null,[row['original_J']=='' for row in rows])
    np.testing.assert_array_equal(y,[float(row['original_J']) if row['original_J'] else 0. for row in rows])
    np.testing.assert_allclose(x,(physical-data['bounds'][:,0])/np.ptp(data['bounds'],axis=1),rtol=0,atol=1e-14)
    checkpoint_oof = read_csv(FROZEN/'lift_inner_predictions.csv')
    np.testing.assert_array_equal([row['sample_id'] for row in checkpoint_oof],[rows[i]['sample_id'] for i in dev])
    checkpoint_held = read_csv(FROZEN/'lift_heldout_predictions.csv')
    np.testing.assert_array_equal([row['sample_id'] for row in checkpoint_held],[rows[i]['sample_id'] for i in held])
    groups = {key:action_groups(physical[idx],blocks[idx])
              for key,idx in (('development_oof',dev),('heldout',held))}
    with np.load(OUT/'oof_predictions.npz',allow_pickle=False) as archive:
        np.testing.assert_array_equal(archive['row_indexes'],dev)
        oof = {name:archive[name] for name in BRANCHES}
    oof['existing'] = np.array([float(row['prediction']) for row in checkpoint_oof])
    summary = dict(high_threshold=HIGH_J, models={})
    save_predictions = {}
    for name in ('existing',*BRANCHES):
        selector = ActionSelector('lift',model=name)
        net = selector.frozen.model
        predictions = dict(development_fit=net.predict(x[dev]),development_oof=oof[name],heldout=net.predict(x[held]))
        if name=='existing':
            np.testing.assert_allclose(predictions['heldout'],[float(row['prediction']) for row in checkpoint_held],
                                       rtol=0,atol=1e-12)
        fit = {}
        for split,idx in (('development_fit',dev),('development_oof',dev),('heldout',held)):
            yp = predictions[split]
            fit[split] = summarize(y[idx],yp,null[idx])
            if split in groups:
                fit[split]['ranking'] = ranking(y[idx],yp,groups[split],null[idx])
            save_predictions[f'{name}_{split}'] = yp
        if name=='B':
            summary['hurdle_gradient'] = gradient_check(selector,x[held[[0,70,140]]])
            gate,quality = net.components(x[held])
            save_predictions.update(B_gate_heldout=gate,B_quality_heldout=quality)
        summary['models'][name] = dict(scores=fit, selector_timing=time_selection(selector))
        print(f"{name}: heldout RMSE={fit['heldout']['overall']['RMSE']:.5f}; "
              f"regret={fit['heldout']['ranking']['mean_top1_regret']:.5f}",flush=True)
    operating,bounds,columns = MLP.load(FROZEN/'lift_model.npz')
    assert np.array_equal(bounds,data['bounds']) and columns==data['columns'].tolist()
    summary['operational_checkpoint_seen_rows'] = {
        label:summarize(y[idx],operating.predict(x[idx]),null[idx])
        for label,idx in (('all',np.arange(len(x))),('development',dev),('heldout_rows_seen_in_training',held))
    }
    for condition in ESTIMATES:
        canonical = summary['models']['existing']['selector_timing'][condition]
        for model in summary['models'].values():
            other = model['selector_timing'][condition]
            for key in ('initial_actions','settings','property_combinations','known_properties'):
                assert canonical[key]==other[key]
    assert before==verify_frozen()
    with (OUT/'predictions.npz').open('xb') as stream:
        np.savez_compressed(stream,development_indices=dev,heldout_indices=held,
            development_y=y[dev],heldout_y=y[held],heldout_null=null[held],
            heldout_sample_ids=[rows[i]['sample_id'] for i in held],**save_predictions)
    write_json(OUT/'evaluation.json',summary)


if __name__=='__main__':
    main()
