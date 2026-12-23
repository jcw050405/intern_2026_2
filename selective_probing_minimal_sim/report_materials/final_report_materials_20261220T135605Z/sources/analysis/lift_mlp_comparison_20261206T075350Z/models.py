"""Lift-only models for the offline comparison."""
import json
from pathlib import Path
import sys

import numpy as np

OUT = Path(__file__).resolve().parent
FROZEN = OUT.parent / 'new_mlp_selection_20261124T111340Z'
sys.path.insert(0, str(FROZEN))
from mlp import MLP, fit as fit_mse

SIZES = (6, 64, 32, 1)
HURDLE_SIZES = (6, 32, 16, 1)
FIT_SEED = 20262124
LEARNING_RATES = (.001, .003)
COMMON = dict(batch_size=64, beta1=.9, beta2=.999, epsilon=1e-8, l2=.0001,
              max_epochs=2000, eval_every=10, patience=150, min_improvement=1e-8)
BRANCHES = {'M0': ('score',), 'A': ('score',), 'B': ('gate', 'quality')}


class BCE(MLP):
    """Identical forward architecture with logit BCE for soft or binary labels."""
    def data_loss(self, x, y):
        activations = self.forward(x)
        logits = (activations[-2] @ self.weights[-1] + self.biases[-1])[:, 0]
        return float(np.mean(np.logaddexp(0., logits) - y*logits))

    def loss_grad(self, x, y, l2):
        a = self.forward(x)
        target = np.asarray(y)[:, None]
        logits = a[-2] @ self.weights[-1] + self.biases[-1]
        loss = np.mean(np.logaddexp(0., logits) - target*logits)
        loss += .5*l2*sum(np.sum(w*w) for w in self.weights)
        delta = (a[-1]-target)/len(y)
        grads = []
        for layer in reversed(range(len(self.weights))):
            dw = a[layer].T @ delta + l2*self.weights[layer]
            db = delta.sum(axis=0)
            grads[0:0] = [dw, db]
            if layer:
                delta = (delta @ self.weights[layer].T)*(1-a[layer]**2)
        return float(loss), grads


class Hurdle:
    def __init__(self, gate, quality):
        self.gate, self.quality = gate, quality

    def components(self, x):
        return self.gate.predict(x), self.quality.predict(x)

    def predict(self, x):
        gate, quality = self.components(x)
        return gate*quality


def fit_bce(x, y, sizes, lr, validation=None, epochs=None):
    model = BCE(sizes, FIT_SEED)
    params = model.parameters()
    moments = [np.zeros_like(p) for p in params]
    variances = [np.zeros_like(p) for p in params]
    rng = np.random.default_rng(FIT_SEED+1)
    cfg = COMMON
    beta1, beta2, epsilon = (cfg[k] for k in ('beta1', 'beta2', 'epsilon'))
    best, best_epoch, best_params = np.inf, 0, None
    history = []
    limit = cfg['max_epochs'] if epochs is None else epochs
    step = 0
    for epoch in range(1, limit+1):
        order = rng.permutation(len(y))
        for begin in range(0, len(y), cfg['batch_size']):
            idx = order[begin:begin+cfg['batch_size']]
            loss, grads = model.loss_grad(x[idx], y[idx], cfg['l2'])
            if not np.isfinite(loss):
                raise FloatingPointError('Nonfinite BCE loss')
            step += 1
            m_correction, v_correction = 1-beta1**step, 1-beta2**step
            for param, moment, variance, grad in zip(params, moments, variances, grads):
                moment *= beta1
                moment += .1*grad
                variance *= beta2
                variance += .001*grad*grad
                param -= lr*(moment/m_correction)/(np.sqrt(variance/v_correction)+epsilon)
        if epoch % cfg['eval_every'] == 0 or epoch == limit:
            val_loss = model.data_loss(*validation) if validation is not None else None
            history.append(dict(epoch=epoch, train_loss=model.data_loss(x, y), validation_loss=val_loss))
            if val_loss is not None and val_loss < best-cfg['min_improvement']:
                best, best_epoch = val_loss, epoch
                best_params = [p.copy() for p in params]
        if epochs is None and epoch-best_epoch >= cfg['patience']:
            break
    if epochs is None:
        for param, value in zip(params, best_params):
            param[...] = value
    return model, dict(epochs_run=epoch, selected_epoch=best_epoch if epochs is None else limit,
                       history=history)


def branch_data(name, x, y):
    if name == 'gate':
        return x, (y > 0).astype(float)
    if name == 'quality':
        return x[y > 0], y[y > 0]
    return x, y


def fit_model(name, x, y, lr, validation=None, epochs=None):
    models, logs = {}, {}
    for branch in BRANCHES[name]:
        tx, ty = branch_data(branch, x, y)
        valid = branch_data(branch, *validation) if validation is not None else None
        limit = epochs[branch] if epochs is not None else None
        if name == 'M0':
            cfg = dict(COMMON, hidden=SIZES[1:-1], lr=lr)
            model, log = fit_mse(tx, ty, cfg, FIT_SEED, validation=valid, epochs=limit)
            log['history'] = [dict(epoch=e['epoch'], train_loss=e['train_mse'],
                                   validation_loss=e['validation_mse']) for e in log['history']]
        else:
            sizes = HURDLE_SIZES if name == 'B' else SIZES
            model, log = fit_bce(tx, ty, sizes, lr, validation=valid, epochs=limit)
        logs[branch] = dict(train_rows=len(ty), validation_rows=None if valid is None else len(valid[1]),
                            parameter_count=sum(p.size for p in model.parameters()), **log)
        models[branch] = model
    return (Hurdle(models['gate'],models['quality']) if name == 'B' else models['score']), logs


def save_model(path, name, model, bounds, columns):
    parts = dict(gate=model.gate, quality=model.quality) if name == 'B' else dict(score=model)
    arrays = {f'{branch}_p{i}': p for branch, net in parts.items() for i,p in enumerate(net.parameters())}
    sizes = HURDLE_SIZES if name == 'B' else SIZES
    with path.open('xb') as stream:
        np.savez_compressed(stream, sizes=sizes, name=name, bounds=bounds, columns=columns, **arrays)


def load_model(path, bounds, columns):
    with np.load(path, allow_pickle=False) as archive:
        name = str(archive['name'])
        assert np.array_equal(archive['bounds'], bounds) and archive['columns'].tolist() == list(columns)
        sizes = tuple(archive['sizes'])
        assert sizes == (HURDLE_SIZES if name == 'B' else SIZES)
        networks = {}
        for branch in BRANCHES[name]:
            net = MLP(sizes, FIT_SEED)
            for index, param in enumerate(net.parameters()):
                param[:] = archive[f'{branch}_p{index}']
                param.setflags(write=False)
            networks[branch] = net
    return Hurdle(networks['gate'],networks['quality']) if name == 'B' else networks['score']


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
