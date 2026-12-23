import json
from pathlib import Path
import unittest

from replay_episode import overlay

ROOT = Path(__file__).resolve().parents[2]
EPISODES = ROOT / 'validation/ab_independent_20261124T115800Z/episodes'


class NativeOverlayTest(unittest.TestCase):
    def overlay_for(self, task, name):
        path = EPISODES/task/name
        return overlay(path, json.loads((path/'summary.json').read_text()))

    def test_lift_score_terms_are_readable_without_native_truncation(self):
        labels, values = self.overlay_for('lift', 'lift_S000_C0')
        rows = dict(zip(labels.splitlines(), values.splitlines()))
        self.assertEqual(rows['R_hold raw / clipped'], '1.000000000000126 / 1')
        self.assertAlmostEqual(float(rows['J recalculated']), .7153074891469132)
        self.assertIn('Q_shape raw / clipped', rows)
        self.assertTrue(max(len(labels.encode()), len(values.encode())) < 430)

    def test_push_score_terms_are_readable_without_native_truncation(self):
        labels, values = self.overlay_for('push', 'push_S000_C0')
        rows = dict(zip(labels.splitlines(), values.splitlines()))
        self.assertAlmostEqual(float(rows['Q_pos']), .7979669414235638)
        self.assertEqual(rows['Fallen / multiplier'], 'no / 1')
        self.assertAlmostEqual(float(rows['e (mm)']), 2.9346453526948686)
        self.assertTrue(max(len(labels.encode()), len(values.encode())) < 430)

    def test_null_is_distinct_from_a_measured_zero(self):
        labels, values = overlay(ROOT, {'task':'push','J':None,'status':'numerical_invalid'})
        rows = dict(zip(labels.splitlines(),values.splitlines()))
        self.assertEqual(rows['Q_pos'],'N/A')
        self.assertEqual(rows['J recalculated'],'N/A')

    def test_insertion_keeps_the_legacy_overlay(self):
        self.assertIsNone(overlay(ROOT, {'task':'insertion','J':0.}))
