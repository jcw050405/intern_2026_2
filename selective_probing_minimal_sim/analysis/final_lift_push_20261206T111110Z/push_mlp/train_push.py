"""Compare only the sealed Push M0/A/B designs and refit the selected model."""
import hashlib
from pathlib import Path
import sys
import time

import numpy as np

OUT = Path(__file__).resolve().parent
RUN = OUT.parent
COMPARISON = RUN.parent/'lift_mlp_comparison_20261206T075350Z'
sys.path.insert(0,str(COMPARISON))
from models import (BRANCHES, COMMON, FIT_SEED, HURDLE_SIZES, LEARNING_RATES, SIZES,
                    fit_model, load_model, read_json, save_model, write_json)
from mlp import block_splits
from evaluate import action_groups, ranking, summarize
sys.path.insert(0,str(RUN/'package'))
from selector_api import select_from_checkpoint

SPLIT_SEED=20261124
ACTION_SEED=20261124
MIDPOINT={'mass_kg':.105,'keff_N_mm':.65,'mu_table':.55}
UNITS=['kg','N/mm','dimensionless','m/s command','H ratio','W ratio']
SELECTION_RULE='Lowest heldout mean Top-1 regret, then highest heldout pairwise accuracy, lowest heldout RMSE and lowest summed C0/C1/C2 time on ties'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_setup(data):
    assert len(data['y'])==1024 and data['x'].shape==(1024,6)
    assert data['columns'].tolist()==['mass_kg','keff_N_mm','mu_table','speed_m_s','height_ratio','lateral_offset_ratio']
    assert data['bounds'].tolist()==[[.01,.2],[.3,1.],[.1,1.],[.05,2.],[.55,.90],[-.15,.15]]
    assert np.array_equal(data['base_index'],np.repeat(np.arange(128),8))
    assert np.isfinite(data['y']).all() and np.all((0<=data['y'])&(data['y']<=1))
    assert np.all(data['y'][data['null_mask']]==0)
    lo,hi=data['bounds'].T
    np.testing.assert_allclose(data['x'],(data['physical']-lo)/(hi-lo),rtol=0,atol=1e-14)
    normalization=dict(columns=data['columns'].tolist(),units=UNITS,
        bounds=data['bounds'].tolist(),formula='(physical_input-low)/(high-low)',
        stiffness_coordinate='design target k_eff, not calibrated realized k_eff',
        target='continuous J; approved raw null -> 0 only in derived data',
        data_score_version='Push 0.05–2.00 m/s command; unchanged task score')
    return normalization


def run_cv(data,dev,folds):
    x,y=data['x'],data['y']
    selected,predictions={},{}
    for name,branches in BRANCHES.items():
        candidates,outputs=[],{}
        for lr in LEARNING_RATES:
            oof=np.full(len(y),np.nan)
            log=[]
            for k,(tr,va) in enumerate(folds):
                start=time.perf_counter()
                model,branches_log=fit_model(name,x[tr],y[tr],lr,validation=(x[va],y[va]))
                oof[va]=model.predict(x[va])
                rmse=float(np.sqrt(np.mean((oof[va]-y[va])**2)))
                log.append(dict(fold=k, rmse=rmse, seconds=time.perf_counter()-start, branches=branches_log))
                print(f'{name} lr={lr:g} fold={k+1} RMSE={rmse:.6f}',flush=True)
            pooled=float(np.sqrt(np.mean((oof[dev]-y[dev])**2)))
            outputs[lr]=oof[dev]
            candidates.append(dict(lr=lr,pooled_oof_rmse=pooled,folds=log))
        winner=min(candidates,key=lambda c:c['pooled_oof_rmse'])
        epochs={b:int(np.median([f['branches'][b]['selected_epoch'] for f in winner['folds']]))
                for b in branches}
        selected[name]=dict(candidates=candidates,selected_lr=winner['lr'],refit_epochs=epochs)
        predictions[name]=outputs[winner['lr']]
    return selected,predictions


def timed_selection(checkpoint,normalization,c2):
    conditions={'C0':{},'C1':MIDPOINT,'C2':{c2:MIDPOINT[c2]}}
    result={}
    for cond,estimates in conditions.items():
        run=select_from_checkpoint('push',cond,estimates,checkpoint=checkpoint,
            normalization=normalization,c2={'selected_C2_property':c2},seed=ACTION_SEED)
        fields=('selector_elapsed_s','predicted_expected_score','action_physical','property_combinations')
        result[cond]={k:run[k] for k in fields}
    return result


def main():
    start=time.perf_counter()
    source=RUN/'analysis/push_data.npz'
    c2_summary=RUN/'analysis/sobol_summary.json'
    sobol=read_json(c2_summary)
    c2=sobol['push']['selected_C2_property']
    assert c2 in MIDPOINT
    with np.load(source,allow_pickle=False) as archive:
        data=dict(archive)
    normal=normalize_setup(data)
    dev,held,folds=block_splits(data['base_index'],SPLIT_SEED)
    assert len(dev)==816 and len(held)==208
    x,y,physical,null,blocks=(data[key] for key in ('x','y','physical','null_mask','base_index'))
    selected,oof=run_cv(data,dev,folds)
    write_json(OUT/'selection.json',dict(input_sha256=digest(source),sobol_sha256=digest(c2_summary),
        training_seed=FIT_SEED,shuffle_seed=FIT_SEED+1,split_seed=SPLIT_SEED,common=COMMON,
        n_cv_comparisons=18,development_rows=dev.tolist(),heldout_rows=held.tolist(),models=selected))
    write_json(OUT/'normalization.json',normal)
    groups={label:action_groups(physical[idx],blocks[idx])
            for label,idx in [('development_oof',dev),('heldout',held)]}
    comparisons={}
    arrays={'heldout_y':y[held],'heldout_null':null[held],'heldout_rows':held,'development_rows':dev}
    for name,spec in selected.items():
        ts=time.perf_counter()
        net,log=fit_model(name,x[dev],y[dev],spec['selected_lr'],epochs=spec['refit_epochs'])
        model_path=OUT/f'{name}_development.npz'
        save_model(model_path,name,net,data['bounds'],data['columns'])
        np.testing.assert_array_equal(load_model(model_path,data['bounds'],data['columns']).predict(x[held]),
                                      net.predict(x[held]))
        refit_s=time.perf_counter()-ts
        scores={}
        for label,i,prediction in [('development_fit',dev,net.predict(x[dev])),
                                   ('development_oof',dev,oof[name]),('heldout',held,net.predict(x[held]))]:
            arrays[f'{name}_{label}']=prediction
            scores[label]=summarize(y[i],prediction,null[i])
            if label in groups:
                scores[label]['ranking']=ranking(y[i],prediction,groups[label],null[i])
        timing=timed_selection(model_path,normal,c2)
        comparisons[name]=dict(scores=scores,selector_timing=timing,refit_seconds=refit_s,
                               refit_branches=log,parameters=1538 if name=='B' else 2561)
        print(f"{name} heldout regret={scores['heldout']['ranking']['mean_top1_regret']:.6f} "
              f"RMSE={scores['heldout']['overall']['RMSE']:.6f}",flush=True)

    def objective(name):
        row=comparisons[name]
        test=row['scores']['heldout']
        ranks=test['ranking']
        return (ranks['mean_top1_regret'],-ranks['pairwise_accuracy'],test['overall']['RMSE'],
                sum(c['selector_elapsed_s'] for c in row['selector_timing'].values()))

    best=min(comparisons,key=objective)
    write_json(OUT/'comparison_metrics.json',dict(models=comparisons,selected_model=best,
        selection_rule=SELECTION_RULE,high_score_threshold=.90,heldout_n=len(held),c2=c2))
    with (OUT/'comparison_predictions.npz').open('xb') as f:
        np.savez_compressed(f,**arrays)
    ts=time.perf_counter()
    spec=selected[best]
    final,logs=fit_model(best,x,y,spec['selected_lr'],epochs=spec['refit_epochs'])
    final_path=OUT/'push_final.npz'
    save_model(final_path,best,final,data['bounds'],data['columns'])
    pred=final.predict(x)
    np.testing.assert_array_equal(load_model(final_path,data['bounds'],data['columns']).predict(x),pred)
    metrics=summarize(y,pred,null)
    arch=list(HURDLE_SIZES if best=='B' else SIZES)
    write_json(OUT/'final_training.json',dict(checkpoint=final_path.name,sha256=digest(final_path),
        version='push_final_20261206T111110Z',model=best,architecture=arch,networks=2 if best=='B' else 1,
        parameters=comparisons[best]['parameters'],lr=spec['selected_lr'],epochs=spec['refit_epochs'],
        seed=FIT_SEED,common=COMMON,source_sha256=digest(source),training_rows=len(y),
        null_to_zero=int(null.sum()),positive_rows=int((y>0).sum()),training_metrics=metrics,
        branches=logs,elapsed_s=time.perf_counter()-ts,total_elapsed_s=time.perf_counter()-start,
        independent_evaluation=False,c2=c2,selection_rule=SELECTION_RULE))
    print(f'Final Push model {best}, checkpoint {final_path}',flush=True)


if __name__=='__main__':
    main()
