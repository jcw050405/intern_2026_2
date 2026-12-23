"""One Push episode: distance starts at first contact, not initial approach."""

import csv
import tempfile
import unittest
from pathlib import Path

from push_development import position_score, run_push


ROOT = Path(__file__).resolve().parent
ROBOT = ROOT.parent / "robot_models/mujoco_menagerie/agilex_piper"


class PushEpisodeCheck(unittest.TestCase):
    def test_contact_push_release_and_final_position_are_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "push.csv"
            summary = run_push(ROBOT, ROOT / "config/push_development.json", path)
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertTrue({"settle", "approach", "push", "release", "post_release"}
                            <= {row["phase"] for row in rows})
            self.assertTrue(summary["first_contact_detected"])
            self.assertTrue(summary["contact_release_detected"])
            self.assertAlmostEqual(summary["command_push_distance_m"], 0.07)
            self.assertAlmostEqual(summary["command_push_speed_m_s"], 0.02)
            self.assertGreater(summary["actual_wrist_push_travel_m"], 0.065)
            self.assertGreater(summary["object_displacement_x_m"], 0.03)
            self.assertLess(summary["max_robot_table_contacts"], 1)
            self.assertLess(summary["max_penetration_m"], 0.005)
            self.assertIsNone(summary["Q_pos"])
            self.assertAlmostEqual(summary["post_release_observation_s"], 0.3)

    def test_approved_position_function_has_no_baked_in_coefficients(self):
        self.assertAlmostEqual(position_score(0, .005, .002), 1)
        self.assertGreater(position_score(.003, .005, .002),
                           position_score(.010, .005, .002))


if __name__ == "__main__":
    unittest.main()
