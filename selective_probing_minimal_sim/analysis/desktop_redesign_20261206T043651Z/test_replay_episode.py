import json
from pathlib import Path
import unittest

import replay_episode

ROOT = Path(__file__).resolve().parents[2]
EP = ROOT / 'validation/ab_independent_20261124T115800Z/episodes'


class RecordedScores(unittest.TestCase):
    def overlay(self, task, sample):
        path = EP / task / sample
        summary = json.loads((path / 'summary.json').read_text())
        render = getattr(replay_episode, 'score_overlay', lambda *_: ('J', str(summary['J'])))
        labels, values = render(path, summary)
        return dict(zip(labels.splitlines(), values.splitlines()))

    def test_latest_lift_shows_scoring_terms(self):
        lines = self.overlay('lift', 'lift_S000_C0')
        self.assertAlmostEqual(float(lines['J']), .7153074891469132, places=6)
        self.assertAlmostEqual(float(lines['R_hold']), 1)
        self.assertAlmostEqual(float(lines['Q_shape']), .7153074891469132, places=6)
        self.assertEqual(lines['Score delta'], '0.0589124')
        self.assertEqual(lines['Hold elapsed'], '4 s')

    def test_latest_push_shows_error_and_release(self):
        lines = self.overlay('push', 'push_S000_C0')
        self.assertEqual(lines['Target XY error e'], '2.93465 mm')
        self.assertEqual(lines['Fallen'], 'no')
        self.assertEqual(lines['Post-release window'], '0.3 s')

    def test_missing_push_data_is_distinct_from_false_and_zero(self):
        summary = dict(task='push', status='numerical_invalid', J=None,
                       termination_phase='push', error='Observed tetrahedron inversion')
        render = getattr(replay_episode, 'score_overlay', lambda *_: ('J', 'None'))
        labels, values = render(Path('/'), summary)
        lines = dict(zip(labels.splitlines(), values.splitlines()))
        self.assertEqual(lines['J'], 'null')
        self.assertEqual(lines['Fallen'], 'N/A (not recorded)')
        self.assertEqual(lines['Target XY error e'], 'N/A (not recorded)')
        self.assertIn('Observed tetrahedron inversion', lines['Error'])


if __name__ == '__main__':
    unittest.main()
