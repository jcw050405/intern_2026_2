import unittest

import numpy as np

from models import BCE, Hurdle


class ModelTest(unittest.TestCase):
    def test_soft_label_bce_is_stable_and_keeps_continuous_target(self):
        model = BCE((6, 64, 32, 1), 20262124)
        for p in model.parameters():
            p.fill(0.)
        model.biases[-1][:] = 1000.
        x = np.zeros((1, 6))
        loss, gradients = model.loss_grad(x, [.25], l2=.0001)
        self.assertEqual(loss, 750.)
        self.assertAlmostEqual(float(gradients[-1][0]), .75)
        self.assertEqual(sum(p.size for p in model.parameters()), 2561)

    def test_hurdle_combines_independent_models(self):
        gate = BCE((6, 32, 16, 1), 20262124)
        quality = BCE((6, 32, 16, 1), 20262124)
        for net in (gate, quality):
            for param in net.parameters():
                param.fill(0.)
        gate.biases[-1][:] = np.log(1/3)
        quality.biases[-1][:] = np.log(3.)
        hurdle = Hurdle(gate, quality)
        self.assertFalse(np.shares_memory(gate.biases[-1], quality.biases[-1]))
        self.assertAlmostEqual(hurdle.predict(np.zeros((1, 6)))[0], .25*.75)
        self.assertEqual(sum(p.size for net in (gate,quality) for p in net.parameters()),1538)
