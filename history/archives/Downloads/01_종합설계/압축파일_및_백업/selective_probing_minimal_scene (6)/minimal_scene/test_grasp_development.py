"""Development episode checks for the approved Grasp motion envelope."""

import csv
import tempfile
import unittest
from pathlib import Path

from grasp_development import run_grasp, shape_score


ROOT = Path(__file__).resolve().parent
ROBOT = ROOT.parent / "robot_models/mujoco_menagerie/agilex_piper"


class GraspEpisodeCheck(unittest.TestCase):
    def test_one_episode_records_actual_lift_and_unresolved_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grasp.csv"
            summary = run_grasp(ROBOT, ROOT / "config/grasp_development.json", path)
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            phases = {row["phase"] for row in rows}
            self.assertTrue({"settle", "prepose", "close", "lift", "hold"} <= phases)
            self.assertAlmostEqual(summary["command_final_gap_m"], 0.027, delta=1e-6)
            self.assertAlmostEqual(summary["command_close_gap_speed_m_s"], 0.007, delta=1e-6)
            self.assertGreater(summary["command_lift_height_m"], 0.049)
            self.assertGreater(summary["actual_gripper_lift_m"], 0.045)
            self.assertGreater(summary["actual_object_bottom_after_lift_m"], 0.045)
            self.assertGreater(summary["actual_object_bottom_after_hold_m"], 0.020)
            self.assertGreater(summary["hold_object_height_drop_m"], 0)
            self.assertGreater(summary["max_finger_flex_contacts"], 0)
            self.assertLess(summary["max_penetration_m"], 0.003)
            self.assertIsNone(summary["J_grasp"])
            self.assertGreaterEqual(summary["Q_shape"], 0)
            self.assertLessEqual(summary["Q_shape"], 1)

    def test_approved_shape_penalty(self):
        self.assertAlmostEqual(shape_score(0.10), 1.0)
        self.assertAlmostEqual(shape_score(0.15), 0.782, delta=0.002)
        self.assertAlmostEqual(shape_score(0.20), 0.363, delta=0.002)


if __name__ == "__main__":
    unittest.main()
