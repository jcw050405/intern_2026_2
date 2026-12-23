"""Drag development episode checks the planned interval and actual release."""

import csv
import tempfile
import unittest
from pathlib import Path

from drag_development import run_drag


ROOT = Path(__file__).resolve().parent
ROBOT = ROOT.parent / "robot_models/mujoco_menagerie/agilex_piper"


class DragEpisodeCheck(unittest.TestCase):
    def test_grasp_drag_release_and_diagnostic_are_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "drag.csv"
            summary = run_drag(ROBOT, ROOT / "config/drag_development.json", path)
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertTrue({"settle", "prepose", "close", "drag", "release", "post_release"}
                            <= {row["phase"] for row in rows})
            self.assertAlmostEqual(summary["command_final_gap_m"], .027)
            self.assertAlmostEqual(summary["command_grasp_height_above_table_m"], .015)
            self.assertAlmostEqual(summary["command_closing_gap_speed_m_s"], .007, delta=1e-5)
            self.assertAlmostEqual(summary["planned_drag_duration_s"], 3.5)
            self.assertGreater(summary["actual_wrist_drag_travel_m"], .065)
            self.assertTrue(summary["contact_release_detected"])
            self.assertAlmostEqual(summary["post_release_observation_s"], .3, delta=1e-9)
            gaps = [float(row["command_gap_m"]) for row in rows
                    if row["phase"] in {"release", "contact_release_confirmed", "post_release"}]
            self.assertLess(max(b-a for a, b in zip(gaps, gaps[1:])), .001)
            self.assertGreater(summary["two_sided_contact_fraction_during_drag_diagnostic"], .9)
            self.assertLess(summary["max_robot_table_contacts"], 1)
            self.assertLess(summary["max_penetration_m"], .005)
            self.assertIsNone(summary["Q_pos"])
            self.assertIsNone(summary["R_grip"])
            self.assertIsNone(summary["J_drag"])
            self.assertTrue(all("relative_object_in_gripper_shift_m" in row for row in rows))


if __name__ == "__main__":
    unittest.main()
