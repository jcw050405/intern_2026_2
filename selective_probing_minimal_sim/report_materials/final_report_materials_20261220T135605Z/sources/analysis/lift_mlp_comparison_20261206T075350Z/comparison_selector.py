"""Existing C0/C1/C2 selector with an offline Lift checkpoint override."""
import argparse
import json

import numpy as np

from models import FROZEN, Hurdle, MLP, OUT, load_model
from selector_adapter import base


def input_gradient(network, x):
    a = network.forward(x)
    pred = a[-1]
    delta = pred*(1-pred)
    for layer in reversed(range(len(network.weights))):
        delta = delta @ network.weights[layer].T
        if layer:
            delta *= 1-a[layer]**2
    return pred[:,0],delta


class ComparisonFrozen(base.FrozenModel):
    def __init__(self, name):
        super().__init__('lift', FROZEN)
        if name == 'existing':
            self.model_path = FROZEN/'lift_validation_model.npz'
            self.model, bounds, columns = MLP.load(self.model_path)
            assert np.array_equal(bounds,self.bounds) and columns==self.columns
            manifest = json.loads((FROZEN/'artifact_manifest.json').read_text())
            assert base.sha256(self.model_path)==manifest[self.model_path.name]['sha256']
            for parameter in self.model.parameters():
                parameter.setflags(write=False)
        else:
            self.model_path = OUT/f'{name}.npz'
            self.model = load_model(self.model_path,self.bounds,self.columns)
        self.source_hashes[self.model_path.name] = base.sha256(self.model_path)

    def score_input_gradient(self, normalized):
        if not isinstance(self.model,Hurdle):
            return super().score_input_gradient(normalized)
        x = base._matrix(normalized,6,'Normalized MLP inputs')
        gate, grad_gate = input_gradient(self.model.gate,x)
        quality, grad_quality = input_gradient(self.model.quality,x)
        return gate*quality, quality[:,None]*grad_gate+gate[:,None]*grad_quality


class ActionSelector(base.ActionSelector):
    def __init__(self, task, c2_property=None, settings=base.OptimizerSettings(), *, model='M0'):
        if task != 'lift':
            raise ValueError('Only Lift is in the comparison')
        if model not in ('existing','M0','A','B'):
            raise ValueError('Use an existing or one of the three comparison checkpoints')
        self.frozen = ComparisonFrozen(model)
        self.settings = settings
        self.c2_property = self.frozen.default_c2 if c2_property is None else c2_property
        if self.c2_property not in base.PROPERTIES:
            raise ValueError('Unknown C2 property')

    def select(self, condition, estimates=None, seed=20261117):
        result = super().select(condition,estimates,seed)
        result['model_path'] = str(self.frozen.model_path)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task',required=True,choices=['lift'])
    parser.add_argument('--model',required=True,choices=['existing','M0','A','B'])
    parser.add_argument('--condition',required=True,choices=['C0','C1','C2'])
    parser.add_argument('--estimates',default='{}')
    parser.add_argument('--seed',type=int,default=20261124)
    args = parser.parse_args()
    result = ActionSelector(args.task,model=args.model).select(args.condition,json.loads(args.estimates),args.seed)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
