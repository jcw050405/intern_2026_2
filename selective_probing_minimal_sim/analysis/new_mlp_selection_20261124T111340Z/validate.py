"""Heldout point-prediction diagnostics and six offline selection checks only."""
import csv
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from workflow import OUT, ROOT, SEED, digest, write_json, load_training_module
from selector_adapter import ActionSelector, base


def write_csv(name, rows):
    with (OUT/name).open('x',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def parameter_hash(frozen):
    return hashlib.sha256(b''.join(p.tobytes() for p in frozen.model.parameters())).hexdigest()


def diagnostics(module):
    summary, plots = {},{}
    for task in ('lift','push'):
        with np.load(OUT/f'{task}_data.npz',allow_pickle=False) as z:
            x,y,mask,physical = [z[k] for k in ('x','y','null_mask','physical')]
        rows = list(csv.DictReader((OUT/f'{task}_data.csv').open()))
        split = json.loads((OUT/f'{task}_splits.json').read_text())
        dev,test = np.array(split['development_rows']),np.array(split['heldout_rows'])
        assert not set(dev//8)&set(test//8)
        m,bounds,columns = module.MLP.load(OUT/f'{task}_validation_model.npz')
        pred = m.predict(x[test])
        saved = list(csv.DictReader((OUT/f'{task}_heldout_predictions.csv').open()))
        np.testing.assert_array_equal(pred,[float(r['prediction']) for r in saved])
        target,null = y[test],mask[test]
        subsets = {}
        for name,sub in [('original_valid_zero',(~null)&(target==0)),('imputed_null_zero',null),
                         ('original_valid_continuous',(~null)&(target>0)&(target<1)),
                         ('original_valid_one',(~null)&(target==1)),('all_original_valid',~null)]:
            subsets[name] = module.metrics(target[sub],pred[sub]) if sub.any() else dict(n=0)
        regions = []
        # Descriptive heldout diagnostics only; no further model selection.
        for j in range(6):
            edges = np.linspace(*bounds[j],4)
            bin_id = np.clip(np.searchsorted(edges,physical[test,j],side='right')-1,0,2)
            for k,label in enumerate(('low','middle','high')):
                sub = bin_id==k
                error = pred[sub]-target[sub]
                regions.append(dict(feature=columns[j],region=label,bounds=edges[k:k+2].tolist(),
                    upper_inclusive=k==2,n=int(sub.sum()),null_count=int(null[sub].sum()),
                    bias=float(error.mean()) if sub.any() else None,
                    MAE=float(np.abs(error).mean()) if sub.any() else None,
                    overprediction_gt_0_2=int(np.sum(error>.2))))
        cases = []
        for local in np.argsort(pred-target)[-5:][::-1]:
            i = int(test[local]); r = rows[i]
            cases.append(dict(sample_id=r['sample_id'],base_index=i//8,
                physical_inputs=dict(zip(columns,physical[i].tolist())),prediction=float(pred[local]),
                original_J=r['original_J'],derived_J=float(y[i]),error=float(pred[local]-y[i]),
                original_null=bool(mask[i]),status=r['status'],failure_reason=r['failure_reason'],raw_error=r['error']))
        summary[task] = dict(heldout=module.metrics(target,pred),subsets=subsets,
            regions=regions,largest_overpredictions=cases,
            interpretation='Point predictions at known heldout physical inputs, not marginalized C0/C2 expectations; regions descriptive with limited sample sizes')
        plots[task] = (target,pred,null)
    write_json('prediction_diagnostics.json',summary)
    # Reuse already available plotting dependencies; never install or write there.
    sys.path.insert(0,str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
    import os
    os.environ['MPLCONFIGDIR'] = str(OUT/'plot_cache')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for ax,(task,(actual,pred,null)) in zip(axes,plots.items()):
        ax.scatter(actual[~null],pred[~null],s=20,alpha=.65,label='Original valid J')
        ax.scatter(actual[null],pred[null],s=30,c='gray',marker='x',label='Raw null -> derived 0')
        ax.plot([0,1],[0,1],color='black',lw=1)
        ax.set(xlim=(-.03,1.03),ylim=(-.03,1.03),xlabel='Heldout derived J',ylabel='MLP point prediction',title=f'{task.capitalize()}: 26 heldout blocks (208 rows)')
        ax.legend(fontsize=8)
    fig.savefig(OUT/'heldout_predictions.png',dpi=160)
    plt.close(fig)
    return summary


def selection_checks():
    examples,starts,checks = [],[],{}
    mock = dict(mass_kg=.105,keff_N_mm=.65,mu_table=.55)
    for task in ('lift','push'):
        selector = ActionSelector(task)
        frozen = selector.frozen
        before = parameter_hash(frozen)
        initial = None
        for condition in ('C0','C1','C2'):
            estimates = {} if condition=='C0' else mock.copy() if condition=='C1' else {selector.c2_property:mock[selector.c2_property]}
            objective,grid = selector.objective(condition,estimates)
            assert len(grid)==dict(C0=1000,C1=1,C2=100)[condition]
            known = [] if condition=='C0' else list(base.PROPERTIES) if condition=='C1' else [selector.c2_property]
            for j,key in enumerate(base.PROPERTIES):
                if key in known:
                    np.testing.assert_array_equal(grid[:,j],np.full(len(grid),mock[key]))
                else:
                    np.testing.assert_array_equal(np.unique(grid[:,j]),np.linspace(*frozen.bounds[j],10))
            # A true property vector cannot be smuggled into a C0/C2 request.
            invalid = dict(mock) if condition!='C1' else {k:v for k,v in mock.items() if k!='mu_table'}
            try:
                selector.objective(condition,invalid)
            except ValueError:
                pass
            else:
                raise AssertionError('Information barrier failed')
            probe = np.array([[.35,.45,.55]])
            value,grad = objective(probe)
            for j in range(3):
                step = np.zeros((1,3)); step[0,j]=1e-6
                finite = (objective(probe+step)[0]-objective(probe-step)[0])/2e-6
                np.testing.assert_allclose(grad[:,j],finite,atol=2e-7,rtol=1e-4)
            # Explicit arithmetic checks prevent quadrature/action shape mistakes.
            full = np.column_stack((frozen.normalize_properties(grid),np.tile(probe,(len(grid),1))))
            np.testing.assert_allclose(value,frozen.model.predict(full).mean(),atol=1e-14)
            result = selector.select(condition,estimates,SEED)
            result['estimate_source'] = 'offline mock estimates; no probing or sensor measurements' if known else 'no measured property input'
            trace = result['optimizer_trace']
            history = np.array(trace['score_history'])
            action_history = np.array(trace['action_history'])
            assert history.shape==(51,8) and action_history.shape==(51,8,3)
            assert np.all((action_history>=0)&(action_history<=1))
            if initial is None:
                initial = np.array(trace['initial_actions'])
            np.testing.assert_array_equal(trace['initial_actions'],initial)
            assert trace['score']==history.max()
            np.testing.assert_array_equal(trace['action'],action_history[trace['selected_step'],trace['selected_start']])
            np.testing.assert_allclose(objective(np.array(trace['action'])[None,:])[0],trace['score'],atol=1e-14)
            assert all(r['best_score']>=r['initial_score'] for r in trace['per_start'])
            physical = np.array(list(result['action_physical'].values()))
            assert np.all(physical>=frozen.bounds[3:,0]) and np.all(physical<=frozen.bounds[3:,1])
            normalized = (physical-frozen.bounds[3:,0])/(frozen.bounds[3:,1]-frozen.bounds[3:,0])
            np.testing.assert_allclose(normalized,trace['action'],atol=2e-16)
            # This point value is a synthetic-input prediction, never ground truth.
            point = np.r_[list(mock.values()),physical][None,:]
            result['mock_reference_point_prediction_NOT_actual_J'] = float(frozen.model.predict(frozen.normalize(point))[0])
            result['mock_reference_properties_NOT_selection_input'] = mock
            result['verification'] = dict(gradient_finite_difference=True,mean_objective_verified=True,
                identical_starts_and_budget=True,range_and_best_visited_verified=True)
            for row in trace['per_start']:
                starts.append(dict(task=task,condition=condition,**{k:v for k,v in row.items() if not k.endswith('_action')}))
            examples.append(result)
            print(f'{task} {condition}: {result["action_physical"]} expected={trace["score"]:.6f}',flush=True)
        # C0 determinism; hidden references never enter selection.
        repeated = selector.select('C0',{},SEED)
        np.testing.assert_array_equal(list(repeated['action_normalized'].values()),list(examples[-3]['action_normalized'].values()))
        assert repeated['predicted_expected_score']==examples[-3]['predicted_expected_score']
        assert parameter_hash(frozen)==before
        assert all(not p.flags.writeable for p in frozen.model.parameters())
        checks[task] = dict(parameters_before=before,parameters_after=parameter_hash(frozen),weights_readonly=True,
            C0_determinism=True,C0_no_true_properties=True,C1_all_mock_estimates=True,C2_only_selected_estimate=True,
            c2_property=selector.c2_property,normalization_roundtrip=True,gradient_checks=9,
            all_starts_same=True,optimizer_unchanged=True,new_policy_actual_performance_evaluated=False)
    write_json('selection_examples.json',examples)
    write_csv('optimization_per_start.csv',starts)
    return checks


def main():
    module = load_training_module()
    diagnostics(module)
    checks = selection_checks()
    protected = json.loads((OUT/'protected_inputs.json').read_text())
    for name,expected in protected.items():
        assert digest(ROOT/name)==expected,name
    write_json('offline_verification.json',dict(tasks=checks,protected_files_unchanged=len(protected),
        simulations_launched=0,independent_new_policy_evaluation=False,
        note='Offline MLP objective optimization is not proof of actual task improvement; old Lift independent J uses a different score/range version'))
    print('OFFLINE VALIDATION COMPLETE',flush=True)


if __name__=='__main__':
    main()
