"""NumPy float64 continuous-score MLP; no simulation or hardware dependencies.

Hidden activation tanh; sigmoid output; MSE regression, mini-batch Adam.
The sigmoid bounds the predicted continuous J, and is not a classifier.
Saved bounds use the physical input units, including mass in kg.
"""
import json
import numpy as np


def derived_score(task, raw):
    if task not in ('lift', 'push'):
        raise ValueError('Only Lift and Push are authorized')
    if raw is None:
        if task != 'push':
            raise ValueError('Only Push null scores may become zero')
        return 0., True
    if not np.isfinite(raw) or not 0 <= raw <= 1:
        raise ValueError('Expected finite score in [0,1]')
    return float(raw), False


def block_splits(blocks, seed):
    blocks = np.asarray(blocks)
    ids = np.unique(blocks)
    if len(ids) != 128 or any(np.sum(blocks == i) != 8 for i in ids):
        raise ValueError('Expected 128 complete eight-row Saltelli blocks')
    order = np.random.default_rng(seed).permutation(ids)
    dev_ids, test_ids = order[26:], order[:26]
    rows = lambda groups: np.flatnonzero(np.isin(blocks, groups))
    folds = [(rows(np.setdiff1d(dev_ids, v)), rows(v))
             for v in np.array_split(dev_ids, 3)]
    return rows(dev_ids), rows(test_ids), folds


def metrics(y, pred):
    y, pred = np.asarray(y), np.asarray(pred)
    if y.shape != pred.shape or not len(y) or not np.isfinite(pred).all():
        raise ValueError('Finite aligned nonempty predictions required')
    error = pred-y
    denom = float(np.sum((y-y.mean())**2))
    zero = y == 0
    return dict(n=len(y), MAE=float(np.mean(np.abs(error))),
                RMSE=float(np.sqrt(np.mean(error**2))),
                R2=float(1-np.sum(error**2)/denom) if denom > 0 else None,
                zero_J=dict(n=int(zero.sum()),
                            MAE=float(np.mean(np.abs(error[zero]))) if zero.any() else None,
                            RMSE=float(np.sqrt(np.mean(error[zero]**2))) if zero.any() else None))


class MLP:
    def __init__(self, sizes, seed):
        rng = np.random.default_rng(seed)
        self.sizes = tuple(sizes)
        self.weights = [rng.normal(0, np.sqrt(2/(a+b)), (a,b))
                        for a,b in zip(sizes[:-1], sizes[1:])]
        self.biases = [np.zeros(b) for b in sizes[1:]]

    def parameters(self):
        return [p for pair in zip(self.weights, self.biases) for p in pair]

    def forward(self, x):
        activations = [np.asarray(x)]
        for i, (w,b) in enumerate(zip(self.weights, self.biases)):
            z = activations[-1] @ w+b
            if i == len(self.weights)-1:
                # tanh form is stable without clipping the computational graph.
                a = .5*(1+np.tanh(.5*z))
            else:
                a = np.tanh(z)
            activations.append(a)
        return activations

    def predict(self, x):
        return self.forward(x)[-1][:,0]

    def loss_grad(self, x, y, l2):
        a = self.forward(x)
        err = a[-1]-np.asarray(y)[:,None]
        loss = float(np.mean(err**2) + .5*l2*sum(np.sum(w*w) for w in self.weights))
        delta = 2*err/len(y)*a[-1]*(1-a[-1])
        grads = []
        for layer in reversed(range(len(self.weights))):
            dw = a[layer].T @ delta + l2*self.weights[layer]
            db = delta.sum(axis=0)
            grads[0:0] = [dw, db]
            if layer:
                delta = (delta @ self.weights[layer].T)*(1-a[layer]**2)
        return loss, grads

    def save(self, path, bounds, columns):
        with open(path, 'xb') as f:
            np.savez_compressed(f, sizes=self.sizes, bounds=np.asarray(bounds),
                                columns=np.asarray(columns),
                                metadata=json.dumps(dict(hidden='tanh', output='sigmoid',
                                    target='continuous J', normalization='(x-low)/(high-low)')),
                                **{f'p{i}':p for i,p in enumerate(self.parameters())})

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as z:
            model = cls(tuple(z['sizes']), 0)
            for i,p in enumerate(model.parameters()):
                p[...] = z[f'p{i}']
            return model, z['bounds'].copy(), z['columns'].tolist()


def fit(x, y, cfg, seed, validation=None, epochs=None):
    model = MLP((x.shape[1], *cfg['hidden'], 1), seed)
    params = model.parameters()
    mom = [np.zeros_like(p) for p in params]
    vel = [np.zeros_like(p) for p in params]
    rng = np.random.default_rng(seed+1)
    best, best_epoch, best_params, step = np.inf, 0, None, 0
    history = []
    limit = epochs if epochs is not None else cfg['max_epochs']
    if epochs is None and validation is None:
        raise ValueError('Fixed epochs or inner validation required')
    for epoch in range(1, limit+1):
        order = rng.permutation(len(y))
        for begin in range(0, len(y), cfg['batch_size']):
            idx = order[begin:begin+cfg['batch_size']]
            loss, grads = model.loss_grad(x[idx], y[idx], cfg['l2'])
            if not np.isfinite(loss):
                raise FloatingPointError('Nonfinite MLP training loss')
            step += 1
            for p,m,v,g in zip(params, mom, vel, grads):
                m *= .9
                m += .1*g
                v *= .999
                v += .001*g*g
                p -= cfg['lr']*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        if epoch % cfg['eval_every'] == 0 or epoch == limit:
            train_mse = float(np.mean((model.predict(x)-y)**2))
            val_mse = (float(np.mean((model.predict(validation[0])-validation[1])**2))
                       if validation is not None else None)
            history.append(dict(epoch=epoch, train_mse=train_mse, validation_mse=val_mse))
            if val_mse is not None and val_mse < best-1e-8:
                best, best_epoch = val_mse, epoch
                best_params = [p.copy() for p in params]
            if epochs is None and epoch-best_epoch >= cfg['patience']:
                break
    if epochs is None:
        for p, value in zip(params, best_params):
            p[...] = value
    return model, dict(seed=seed, epochs_run=epoch,
                      selected_epoch=best_epoch if epochs is None else limit,
                      best_validation_mse=best if validation is not None else None,
                      history=history)
