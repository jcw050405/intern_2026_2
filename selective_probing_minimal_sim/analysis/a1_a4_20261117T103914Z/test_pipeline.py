"""Tests catch split leakage, wrong score policy, gradients and lost model weights."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
import mlp


class PipelineTests(unittest.TestCase):
    def test_complete_blocks_and_holdout_isolation(self):
        blocks = np.repeat(np.arange(128), 8)
        dev, holdout, folds = mlp.block_splits(blocks, 20261117)
        self.assertEqual((len(dev), len(holdout)), (816, 208))
        self.assertFalse(set(blocks[dev]) & set(blocks[holdout]))
        self.assertEqual(set(np.concatenate([v for _, v in folds])), set(dev))
        for train, val in folds:
            self.assertEqual((len(train), len(val)), (544, 272))
            self.assertFalse(set(blocks[train]) & set(blocks[val]))
            self.assertFalse(set(train) & set(holdout))
        for a, b in zip((dev, holdout), mlp.block_splits(blocks, 20261117)[:2]):
            np.testing.assert_array_equal(a, b)

    def test_null_policy_is_push_only_and_retains_valid_zero(self):
        self.assertEqual(mlp.derived_score('push', None), (0., True))
        self.assertEqual(mlp.derived_score('lift', 0.), (0., False))
        self.assertEqual(mlp.derived_score('push', .375), (.375, False))
        with self.assertRaises(ValueError):
            mlp.derived_score('lift', None)
        with self.assertRaises(ValueError):
            mlp.derived_score('insertion', None)

    def test_backprop_matches_central_difference_for_all_parameters(self):
        model = mlp.MLP((2, 3, 1), 11)
        x = np.array([[.1,.8],[.7,.3],[.5,.2]])
        y = np.array([0.,.4,1.])
        _, grad = model.loss_grad(x, y, .002)
        eps = 1e-6
        for param, g in zip(model.parameters(), grad):
            for idx in np.ndindex(param.shape):
                old = param[idx]
                param[idx] = old + eps
                plus = model.loss_grad(x, y, .002)[0]
                param[idx] = old - eps
                minus = model.loss_grad(x, y, .002)[0]
                param[idx] = old
                self.assertAlmostEqual(g[idx], (plus-minus)/(2*eps), places=7)

    def test_continuous_regression_learning_and_model_reload(self):
        rng = np.random.default_rng(7)
        x = rng.uniform(0, 1, (80, 2))
        y = .15 + .6*x[:, 0] + .1*x[:, 1]
        cfg = dict(hidden=[8,8], lr=.01, l2=0., batch_size=16,
                   max_epochs=400, patience=100, eval_every=10)
        model, log = mlp.fit(x, y, cfg, 13, epochs=400)
        pred = model.predict(x)
        self.assertLess(np.mean((pred-y)**2), .001)
        self.assertEqual(log['epochs_run'], 400)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'model.npz'
            model.save(p, np.array([[10.,200.],[.3,1.]]), ['mass_g','k'])
            loaded, bounds, columns = mlp.MLP.load(p)
            np.testing.assert_array_equal(pred, loaded.predict(x))
            np.testing.assert_array_equal(bounds, [[10.,200.],[.3,1.]])
            self.assertEqual(columns, ['mass_g','k'])

    def test_metrics_include_zero_subset_and_undefined_r2(self):
        m = mlp.metrics(np.array([0.,0.,1.]), np.array([.1,.3,.8]))
        self.assertAlmostEqual(m['MAE'], .2)
        self.assertAlmostEqual(m['RMSE'], np.sqrt(.14/3))
        self.assertEqual(m['zero_J']['n'], 2)
        self.assertAlmostEqual(m['zero_J']['MAE'], .2)
        self.assertIsNone(mlp.metrics(np.zeros(2), np.ones(2))['R2'])


if __name__ == '__main__':
    unittest.main()
