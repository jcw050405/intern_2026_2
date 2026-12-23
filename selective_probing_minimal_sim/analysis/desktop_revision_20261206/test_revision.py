import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import mujoco

import replay_scores
import push_design
from push_step_telemetry import PushStepTelemetry

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / 'validation/ab_independent_20261124T115800Z/episodes'


class ScoresTest(unittest.TestCase):
    def test_lift_score_reconstructs_from_recorded_summary(self):
        path = EVAL / 'lift/lift_S000_C0'
        score = replay_scores.ScoreDisplay(path, 125)
        self.assertAlmostEqual(score.recomputed, .7153074891469132, places=12)
        self.assertIn('delta', score.labels)
        self.assertIn('Valid hold / elapsed', score.labels)
        self.assertEqual(score.live_rows(0)[0][0], 'Recorded frame only')

    def test_push_score_uses_position_score_and_fall_gate(self):
        path = EVAL / 'push/push_S000_C0'
        score = replay_scores.ScoreDisplay(path, 125)
        self.assertAlmostEqual(score.recomputed, .7979669414235638, places=12)
        self.assertIn('Q_pos', score.labels)
        self.assertIn('Fall multiplier', score.labels)
        self.assertIn('Baseline XY', score.labels)

    def test_push_null_cannot_be_recreated_from_intermediate_geometry(self):
        path = ROOT / 'validation/ab_independent_20261124T115800Z/episodes/push'
        for run in sorted(path.iterdir()):
            value = json.loads((run/'summary.json').read_text())
            if value['J'] is None:
                score = replay_scores.ScoreDisplay(run, 125)
                self.assertIsNone(score.recomputed)
                self.assertIn('null', score.values)
                self.assertIn('N/A', score.values)
                return
        self.fail('Expected a saved Push null episode')


class PushDomainTest(unittest.TestCase):
    def test_endpoints_and_saltelli_block(self):
        rows = push_design.assemble(np.zeros((1, 6)), np.ones((1, 6)), 17)
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0]['values'][3:], [.05, .55, -.15])
        self.assertEqual(rows[-1]['values'][3:], [2., .9, .15])
        for dimension, row in enumerate(rows[1:-1]):
            expected = rows[0]['values'].copy()
            expected[dimension] = rows[-1]['values'][dimension]
            self.assertEqual(row['values'], expected)
        np.testing.assert_allclose(push_design.normalize([r['values'] for r in rows]),
                                   [r['normalized'] for r in rows])

    def test_invalid_and_old_push_domain(self):
        with self.assertRaises(ValueError):
            push_design.normalize([[.105, .65, .55, .049, .7, 0.]])
        self.assertEqual(push_design.pilot_candidates(), (.05, .1, .2, .5, 1., 2.))

    def test_telemetry_matches_saved_wrist_velocity_without_mutating_state(self):
        prior = ROOT / 'analysis/desktop_redesign_20261206T043651Z'
        episode = prior / 'push_3m_s'
        with (prior/'push_3m_s_wrist_samples.csv').open() as stream:
            sample = next(row for row in csv.DictReader(stream)
                          if row['inside_command_window']=='True')
        model = mujoco.MjModel.from_xml_path(str(episode/'scene.xml'))
        data = mujoco.MjData(model)
        with np.load(episode/'trajectory.npz', allow_pickle=False) as archive:
            index = int(np.flatnonzero(archive['time_s']==float(sample['time_s']))[0])
            data.time = float(sample['time_s'])
            data.qpos[:] = archive['qpos'][index]
            data.qvel[:] = archive['qvel'][index]
        initial_qpos, initial_qvel = data.qpos.copy(), data.qvel.copy()
        stream = io.StringIO()
        record = PushStepTelemetry(stream)
        record(model, data, 1, 'push', np.zeros(3))
        np.testing.assert_array_equal(data.qpos,initial_qpos)
        np.testing.assert_array_equal(data.qvel,initial_qvel)
        data.qvel[0] = np.nan
        record(model, data, 2, 'push', np.zeros(3))
        valid, rejected = list(csv.DictReader(io.StringIO(stream.getvalue())))
        self.assertAlmostEqual(float(valid['wrist_speed_m_s']), float(sample['speed_m_s']), places=12)
        self.assertEqual(rejected['state_finite'],'False')
        self.assertEqual(rejected['wrist_speed_m_s'],'')

    def test_push_collection_statically_prepares_without_episode_or_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)/'collection'
            push_design.prepare_collection(target, 20261206)
            from collect_parallel import verify_frozen
            manifest = verify_frozen(target)
            self.assertEqual(manifest['tasks'], ['push'])
            self.assertFalse(manifest['collection_started'])
            self.assertEqual(manifest['planned_total'], 1024)
            self.assertEqual(list((target/'rows').iterdir()), [])
            self.assertFalse((target/'episodes').exists())
