"""Synthetic evidence contracts; no dynamics or calibration experiments."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from insertion_search_analysis import analyze_episode


class InsertionSearchAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def episode(self, grasp=True, loss=False, insert=True, J=0., valid=True, status='completed'):
        rows = []
        for i, phase in enumerate(['grasp_settle', 'lift', 'transport'] + (['insert'] if insert else [])):
            positive = grasp and not (loss and phase == 'transport')
            rows.append(dict(phase=phase, time_state_s=i, center_z_m=.2 + min(i, 2) * .02,
                             wrist_z_m=.3 + (.02 if phase == 'lift' else -.01 if phase == 'insert' else 0),
                             relative_x_m=0., relative_y_m=0., relative_z_m=.05,
                             finger7_contacts_current=int(positive), finger8_contacts_current=int(positive),
                             finger7_normal_N=3. if positive else 0., finger8_normal_N=3. if positive else 0.,
                             effective_depth_m=-.003, left_depth_m=-.003, right_depth_m=.001,
                             object_rotation_from_initial_rad=.1 * i))
        with (self.path / 'metrics.csv').open('w', newline='') as stream:
            writer = csv.DictWriter(stream, rows[0].keys()); writer.writeheader(); writer.writerows(rows)
        summary = dict(status=status, J=J, score_valid=valid, numerically_valid=valid,
                       evaluation_complete=valid, force_settled=grasp, phase_end={r['phase']: r for r in rows},
                       joint6_return=dict(status='completed'))
        (self.path / 'summary.json').write_text(json.dumps(summary))
        (self.path / 'action.json').write_text(json.dumps(dict(action=dict(height_ratio=.9, grip_force_N=6., tilt_deg=10.))))
        return summary

    def test_valid_zero_normal_path_is_A_not_task_success(self):
        self.episode()
        d = analyze_episode(self.path)
        self.assertEqual(d['category'], 'A')
        self.assertTrue(d['path_resolved']); self.assertTrue(d['null_resolved'])
        self.assertFalse(d['task_success']); self.assertEqual(d['J'], 0.)
        self.assertEqual(d['grip']['normal_sum_N'], 6.)
        self.assertAlmostEqual(d['grip']['center_lift_m'], .04)
        self.assertIsNone(d['descent']['baseline_signed_descent_m'])
        json.dumps(d, allow_nan=False)

    def test_valid_zero_without_grasp_is_never_resolved_path(self):
        self.episode(grasp=False)
        d = analyze_episode(self.path)
        self.assertEqual(d['category'], 'C'); self.assertTrue(d['null_resolved'])
        self.assertFalse(d['path_resolved']); self.assertFalse(d['real_grasp'])
        self.assertFalse(d['grip']['established_then_loss'])

    def test_grasp_then_loss_is_B(self):
        self.episode(loss=True)
        d = analyze_episode(self.path)
        self.assertEqual(d['category'], 'B'); self.assertFalse(d['path_resolved'])
        self.assertTrue(d['grip']['established_then_loss'])
        self.assertEqual(d['grip']['first_loss_phase'], 'transport')

    def test_null_ik_stays_D_and_none(self):
        summary = self.episode(grasp=False, J=None, valid=False, status='execution_error')
        summary.update(error_kind='ik', error='IKError: unreachable', termination_phase='align')
        (self.path / 'summary.json').write_text(json.dumps(summary))
        d = analyze_episode(self.path)
        self.assertEqual(d['category'], 'D'); self.assertIsNone(d['J'])
        self.assertFalse(d['null_resolved']); self.assertEqual(d['error_phase'], 'align')

    def test_no_actual_lift_is_not_carry(self):
        summary = self.episode()
        for row in summary['phase_end'].values():
            row['center_z_m'] = .2
        (self.path / 'metrics.csv').unlink()
        (self.path / 'summary.json').write_text(json.dumps(summary))
        d = analyze_episode(self.path)
        self.assertEqual(d['category'], 'B'); self.assertFalse(d['real_carry'])

    def test_one_positive_contact_does_not_establish_bilateral_grasp(self):
        summary = self.episode()
        summary['phase_end']['grasp_settle']['finger8_normal_N'] = 0.
        (self.path / 'summary.json').write_text(json.dumps(summary))
        self.assertEqual(analyze_episode(self.path)['category'], 'C')

    def test_pose_descent_and_replay_evidence(self):
        self.episode(J=.5)
        angle = np.deg2rad(30.)
        rotation = np.array([[np.cos(angle), -np.sin(angle), 0], [np.sin(angle), np.cos(angle), 0], [0, 0, 1.]])
        np.savez(self.path / 'trajectory.npz', object_fit_R=np.array([np.eye(3), rotation]),
                 vertices=np.zeros((1, 1, 3)))
        (self.path / 'scene.xml').write_text('<mujoco/>')
        (self.path / 'insertion_descent.json').write_text(json.dumps(dict(
            baseline_signed_descent_m=-.02, requested_scale=1.5, commanded_signed_descent_m=-.03)))
        d = analyze_episode(self.path)
        self.assertTrue(d['replay_possible']); self.assertTrue(d['task_success'])
        self.assertAlmostEqual(d['pose']['final_zyx_deg'][0], 30.)
        self.assertAlmostEqual(d['pose']['max_sampled_rotation_deg'], 30.)
        self.assertAlmostEqual(d['descent']['actual_insert_signed_descent_m'], -.01)
        self.assertEqual(d['descent']['commanded_signed_descent_m'], -.03)
        json.dumps(d, allow_nan=False)

    def test_geometry_stop_preserves_cause(self):
        summary = self.episode(J=None, valid=False, status='geometry_blocked')
        summary['failure_reason'] = 'geometry_blocked_insert'
        (self.path / 'summary.json').write_text(json.dumps(summary))
        (self.path / 'path_insert.json').write_text(json.dumps(dict(gate=dict(
            **{'pass': False}, robot_table_collision=True))))
        d = analyze_episode(self.path)
        self.assertEqual(d['category'], 'D'); self.assertEqual(d['gate_cause'], 'robot_table')

    def test_geometry_cause_does_not_confuse_positive_table_distance(self):
        self.episode(J=None, valid=False, status='geometry_blocked')
        (self.path / 'path_insert.json').write_text(json.dumps(dict(gate=dict(
            **{'pass': False}, min_robot_table_distance_m=.02,
            first_self_collision=None,
            first_fixture_collision=dict(robot_geom='link8_collision_0')))))
        d = analyze_episode(self.path)
        self.assertEqual(d['gate_cause'], 'tool_fixture')


if __name__ == '__main__':
    unittest.main()
