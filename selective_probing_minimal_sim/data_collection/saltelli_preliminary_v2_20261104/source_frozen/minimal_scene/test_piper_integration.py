"""One meaningful integration check for the development PiPER scene."""

import tempfile
import unittest
import csv
from pathlib import Path

import mujoco

from build_piper_scene import build_scene
from piper_integration_probe import run


ROOT = Path(__file__).resolve().parent
ROBOT = ROOT.parent / "robot_models/mujoco_menagerie/agilex_piper"


class PiperSceneCheck(unittest.TestCase):
    def test_open_gripper_and_flex_rest_without_robot_table_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "integrated.xml"
            build_scene(ROBOT, ROOT / "config/development.json", scene)
            model = mujoco.MjModel.from_xml_path(str(scene))
            self.assertEqual(model.nflex, 1)
            self.assertEqual(model.opt.integrator, mujoco.mjtIntegrator.mjINT_DISCRETE)
            key = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "development_open")
            table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "research_table")
            block = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_FLEX, "block")
            self.assertGreaterEqual(min(key, table, block), 0)

            data = mujoco.MjData(model)
            mujoco.mj_resetDataKeyframe(model, data, key)
            mujoco.mj_forward(model, data)
            bottom = float(data.flexvert_xpos[:, 2].min())
            self.assertAlmostEqual(bottom, 0.3505, delta=0.002)
            for _ in range(500):
                mujoco.mj_step(model, data)
            self.assertLess(abs(float(data.flexvert_xpos[:, 2].min()) - 0.35), 0.003)
            self.assertTrue(any(
                table in (data.contact[i].geom1, data.contact[i].geom2)
                and -1 in (data.contact[i].geom1, data.contact[i].geom2)
                for i in range(data.ncon)))
            self.assertFalse(any(
                data.contact[i].dist < -0.003
                for i in range(data.ncon)))

    def test_gripper_contact_and_release_are_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.csv"
            summary = run(ROBOT, ROOT / "config/development.json", path)
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            settled = next(row for row in reversed(rows) if row["phase"] == "settle")
            held = next(row for row in reversed(rows) if row["phase"] == "hold")
            recovered = rows[-1]
            self.assertGreater(summary["peak_finger_flex_contacts"], 0)
            self.assertEqual(summary["peak_robot_table_contacts"], 0)
            self.assertLess(summary["max_penetration_m"], 0.003)
            self.assertLess(float(held["actual_joint7_m"]), float(settled["actual_joint7_m"]))
            self.assertLess(abs(float(held["block_width_y_m"]) - float(settled["block_width_y_m"])), 0.001)
            self.assertLess(abs(float(recovered["block_width_y_m"]) - float(settled["block_width_y_m"])), 0.001)

    def test_separate_visual_demo_has_measurable_reversible_deformation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "visual.csv"
            summary = run(ROBOT, ROOT / "config/piper_visual_demo.json", path)
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            settled = next(row for row in reversed(rows) if row["phase"] == "settle")
            held = next(row for row in reversed(rows) if row["phase"] == "hold")
            recovered = rows[-1]
            compressed = float(settled["block_width_y_m"]) - float(held["block_width_y_m"])
            self.assertGreater(compressed, 0.0007)
            self.assertLess(abs(float(recovered["block_width_y_m"]) - float(settled["block_width_y_m"])), 0.0002)
            self.assertLess(summary["max_penetration_m"], 0.002)
            self.assertEqual(summary["peak_robot_table_contacts"], 0)


if __name__ == "__main__":
    unittest.main()
