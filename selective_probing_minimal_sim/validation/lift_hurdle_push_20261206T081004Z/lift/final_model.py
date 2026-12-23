"""Full-data Lift Hurdle refit and offline selector facade."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
COMPARISON = ROOT/'analysis/lift_mlp_comparison_20261206T075350Z'
sys.path.insert(0,str(COMPARISON))
from models import COMMON, FIT_SEED, FROZEN, fit_model, load_model, read_json, save_model, write_json
from train import load_data, verify_frozen
from comparison_selector import ActionSelector as ComparisonSelector

CHECKPOINT = OUT/'lift_hurdle_final.npz'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fit_final():
    if CHECKPOINT.exists() or (OUT/'final_training.json').exists():
        raise FileExistsError('Preserve the completed final refit')
    frozen = verify_frozen()
    selection = read_json(COMPARISON/'selection.json')
    refits = read_json(COMPARISON/'refits.json')
    assert frozen==selection['input_hashes']
    assert selection['seed']==FIT_SEED and selection['common']==COMMON
    chosen = selection['models']['B']
    assert all(refits['models']['B']['branches'][name]['selected_epoch']==epoch
               for name,epoch in chosen['refit_epochs'].items())
    data, _, _, _ = load_data()
    x,y = data['x'],data['y']
    start = time.perf_counter()
    model, log = fit_model('B',x,y,chosen['selected_lr'],epochs=chosen['refit_epochs'])
    duration = time.perf_counter()-start
    save_model(CHECKPOINT,'B',model,data['bounds'],data['columns'])
    restored = load_model(CHECKPOINT,data['bounds'],data['columns'])
    for a,b in zip(restored.components(x),model.components(x)):
        np.testing.assert_array_equal(a,b)
    pred = restored.predict(x)
    diff = pred-y
    np.testing.assert_array_equal(y[data['null_mask']],0.)
    np.testing.assert_equal(len(y),1024)
    with (OUT/'training_predictions.npz').open('xb') as stream:
        gate,quality = restored.components(x)
        np.savez_compressed(stream,y=y,gate=gate,quality=quality,J_hat=pred,null_mask=data['null_mask'])
    normalization=read_json(FROZEN/'lift_normalization.json')
    write_json(OUT/'normalization.json',normalization)
    assert frozen==verify_frozen()
    write_json(OUT/'final_training.json',dict(checkpoint=CHECKPOINT.name,sha256=sha(CHECKPOINT),
        elapsed_s=duration,selection_file=str(COMPARISON/'selection.json'),
        selection_sha256=sha(COMPARISON/'selection.json'),comparison_checkpoint_sha256=sha(COMPARISON/'B.npz'),
        frozen_inputs=frozen,lr=chosen['selected_lr'],epochs=chosen['refit_epochs'],seed=FIT_SEED,shuffle_seed=FIT_SEED+1,
        settings=COMMON,architecture=[6,32,16,1],hidden=['tanh','tanh'],output='sigmoid',
        per_branch_parameters=769,parameters=1538,shared_parameters=0,branches=log,
        gate_target='derived J > 0',quality_target='continuous J on positive rows',
        training_metrics=dict(n=len(y),positive=int((y>0).sum()),raw_null=int(data['null_mask'].sum()),
            MAE=float(np.mean(abs(diff))),RMSE=float(np.sqrt(np.mean(diff**2))),
            R2=float(1-np.sum(diff**2)/np.sum((y-y.mean())**2))),independent_test=False))
    print('Final Lift Hurdle checkpoint',CHECKPOINT,flush=True)


class ActionSelector(ComparisonSelector):
    def __init__(self, task='lift'):
        super().__init__(task,model='B')
        meta=read_json(OUT/'final_training.json')
        assert sha(CHECKPOINT)==meta['sha256']
        self.frozen.model=load_model(CHECKPOINT,self.frozen.bounds,self.frozen.columns)
        self.frozen.model_path=CHECKPOINT
        self.frozen.source_hashes.pop('B.npz')
        self.frozen.source_hashes[CHECKPOINT.name]=meta['sha256']
        assert self.c2_property=='mass_kg'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['fit','select','predict'])
    parser.add_argument('--condition',choices=['C0','C1','C2'])
    parser.add_argument('--estimates',default='{}')
    parser.add_argument('--seed',type=int,default=20261124)
    parser.add_argument('--inputs',help='JSON N×6 physical input matrix in the frozen column order')
    args=parser.parse_args()
    if args.command=='fit':
        fit_final()
    else:
        selector=ActionSelector()
        if args.command=='select':
            print(json.dumps(selector.select(args.condition,json.loads(args.estimates),args.seed),allow_nan=False))
        else:
            x=selector.frozen.normalize(json.loads(args.inputs))
            g,q=selector.frozen.model.components(x)
            print(json.dumps(dict(gate=g.tolist(),quality=q.tolist(),J_hat=(g*q).tolist()),allow_nan=False))


if __name__=='__main__':
    main()
