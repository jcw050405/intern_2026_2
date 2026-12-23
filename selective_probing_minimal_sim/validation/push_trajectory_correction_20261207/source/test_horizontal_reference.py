"""Regression using the scene and planned contact-height target of push_0000."""
import json
from pathlib import Path
import sys
import unittest

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
VICTIM = ROOT / 'data_collection/push_saltelli_final_20261206T111110Z/episodes/push/push_0000'


class HorizontalReferenceTest(unittest.TestCase):
    def test_preserve_pad_height_and_close_axis_when_leveling(self):
        from push_horizontal_reference import horizontal_rotation, wrist_at_pad_height

        model = mujoco.MjModel.from_xml_path(str(VICTIM / 'scene.xml'))
        data = mujoco.MjData(model)
        mujoco.mj_fwdPosition(model, data)
        wrist = model.body('link6').id
        pad = model.geom('link7_collision_0').id
        table = model.geom('research_table').id
        normal = data.geom_xmat[table].reshape(3, 3)[:, 2]
        prior_R = np.asarray(json.loads((VICTIM / 'initial_layout.json').read_text())['wrist_R_world'])
        planned = json.loads((VICTIM / 'path_contact_height_align.json').read_text())['segment']['items'][-1]
        R = horizontal_rotation(prior_R, normal)
        np.testing.assert_allclose(R[:, 2], [1, 0, 0], atol=1e-12)
        self.assertGreater(float(R[:, 1] @ prior_R[:, 1]), 0.999)
        self.assertAlmostEqual(np.linalg.det(R), 1.)
        local_pad = data.xmat[wrist].reshape(3, 3).T @ (data.geom_xpos[pad] - data.xpos[wrist])
        height = data.geom_xpos[table, 2] + model.geom_size[table, 2] + .045 * .6132891175802797
        position = wrist_at_pad_height(np.asarray(planned['p']), R, local_pad, height)
        np.testing.assert_allclose(position[:2], planned['p'][:2], atol=1e-12)
        self.assertAlmostEqual((position + R @ local_pad)[2], height)
        self.assertGreater(position[2] - planned['p'][2], .01)


if __name__ == '__main__':
    unittest.main()
