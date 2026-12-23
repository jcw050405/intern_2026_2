"""Regression tests for collection guards; no MuJoCo stepping or IK execution."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from unittest.mock import Mock

import research_spec
import material_calibration as mc
import collect_preliminary as cp
from collect_preliminary import PreliminaryCollection, SystemCollectionError
from test_preliminary_collection import samples, valid
from collect_saltelli import EpisodeExecutor
from execution_failures import CalibrationFailure, TaskInitializationError
import research_tasks as rt


class GuardTests(unittest.TestCase):
    def executor_fixture(self, path):
        base=json.loads(rt.DEFAULT_CONFIG.read_text())
        (path/'base_config.json').write_text(json.dumps(base))
        row=dict(task='lift',sample_id='lift_0000',
                 columns=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','acceleration_m_s2'],
                 values=[.01,.4,.1,1.,.5,.1])
        return row

    def test_expected_calibration_failure_is_complete_and_next_row_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);row=self.executor_fixture(path)
            with patch.object(mc,'compression_trial',side_effect=CalibrationFailure('insufficient compression')):
                result=EpisodeExecutor(path)(row)
            self.assertEqual(result['status'],'calibration_failed')
            self.assertIsNone(result['J']);self.assertIn('CalibrationFailure',result['traceback'])
            self.assertTrue(Path(result['calibration_path']).exists())
            cp.validate_result(result)
            calls=[]
            def execute(sample):
                calls.append(sample['sample_id']);return dict(result)
            collection=PreliminaryCollection(path,samples());collection.run(execute)
            self.assertEqual(len(calls),4)
            stored=collection.results['lift_0000']
            self.assertEqual(stored['sample'],samples()[0])
            self.assertIn('ended_at_unix',stored['result'])
            self.assertIsNone(stored['result']['J'])

    def test_calibration_numerical_invalid_and_unknown_error_remain_distinct(self):
        for exc, expected in [(FloatingPointError('invalid'), 'numerical_invalid'),(NameError('bug'),None),
                              (OSError(28,'disk full'),None)]:
            with self.subTest(exc=type(exc).__name__), tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp);row=self.executor_fixture(path)
                with patch.object(mc,'compression_trial',side_effect=exc):
                    if expected:
                        result=EpisodeExecutor(path)(row)
                        self.assertEqual(result['status'],expected);self.assertIsNone(result['J'])
                        cached=EpisodeExecutor(path)(row)
                        self.assertEqual(cached['status'],expected);self.assertIsNone(cached['J'])
                    else:
                        with self.assertRaises(type(exc)):EpisodeExecutor(path)(row)

    def test_expected_pre_model_failure_is_saved_and_verified_without_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);row=self.executor_fixture(path)
            def task_subprocess(command, **kwargs):
                output=Path(command[command.index('--output')+1]);config=Path(command[command.index('--config')+1])
                with patch.object(rt,'_run',side_effect=TaskInitializationError('expected initialization failure')):
                    result=rt.run('lift',output,config)
                self.assertIsNone(result['J'])
                return Mock(returncode=1)
            def successful_calibration(profile,target,output,**kwargs):
                output.mkdir();(output/'calibration.json').write_text(json.dumps(dict(status='virtual_calibrated',keff_N_mm=.4,young_pa=10000.)))
            with patch.object(mc,'calibrate',side_effect=successful_calibration), \
                 patch('collect_saltelli.subprocess.run',side_effect=task_subprocess), \
                 patch('mujoco.MjModel.from_xml_path',side_effect=AssertionError('must not compile physics')):
                result=EpisodeExecutor(path)(row)
            self.assertEqual(result['status'],'execution_error');self.assertTrue(result['input_verified'])
            self.assertIsNone(result['compiled_inputs_verified']);self.assertIsNone(result['J'])
            self.assertIn('TaskInitializationError',result['traceback'])
            cp.validate_result(result)

    def test_unexpected_pre_model_error_propagates(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(rt,'_run',side_effect=NameError('bug')):
            with self.assertRaises(NameError):rt.run('lift',Path(tmp)/'episode')

    def test_inheritance_keeps_finished_rows_and_leaves_running_row_pending(self):
        inherit=getattr(cp,'inherit_completed',None)
        self.assertTrue(callable(inherit), 'Missing provenance-preserving inheritance')
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'old';dest=Path(tmp)/'new'
            source.mkdir();dest.mkdir();(source/'rows').mkdir()
            (source/'collection_manifest.json').write_text(json.dumps({'source_fingerprints':{'old.py':'old'}}))
            (dest/'collection_manifest.json').write_text(json.dumps({'source_fingerprints':{'new.py':'new'}}))
            rows=samples();old=PreliminaryCollection(source,rows)
            old.evaluate(rows[0],'old',lambda row:valid(.5))
            (source/'rows/lift_0001.json').write_text(json.dumps(dict(sample=rows[1],state='running')))
            before=(source/'rows/lift_0000.json').read_bytes()
            inherit(dest,source,rows)
            calls=[]
            def execute(row):
                calls.append(row['sample_id']);return valid(.25)
            new=PreliminaryCollection(dest,rows);new.run(execute)
            self.assertEqual(calls,['lift_0001','lift_0002','lift_0003'])
            self.assertEqual((source/'rows/lift_0000.json').read_bytes(),before)
            self.assertEqual(new.results['lift_0000']['result']['source_fingerprints'],{'old.py':'old'})
            cp.validate_inherited(dest)
            (source/'rows/lift_0000.json').write_text('{}')
            with self.assertRaises(SystemCollectionError):cp.validate_inherited(dest)

    def test_xml_rounding_passes_but_unit_errors_and_nonfinite_do_not(self):
        compare = getattr(research_spec, 'mass_matches', None)
        self.assertTrue(callable(compare), 'Missing shared mass comparison')
        requested = .11950129988603293
        self.assertTrue(compare(.1195013, requested))
        for actual in [requested * 1000, requested / 1000, requested + .000001,
                       float('nan'), float('inf')]:
            self.assertFalse(compare(actual, requested))

    def test_nonpositive_stiffness_has_complete_failure_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'cal'
            with patch.object(mc, 'compression_trial', return_value={'keff_N_mm': -1.}):
                with self.assertRaises(RuntimeError):
                    mc.calibrate('squishy', .4, out, mass_kg=.01)
            self.assertTrue((out / 'calibration.json').exists(), 'Failure lost final record')
            result = json.loads((out / 'calibration.json').read_text())
            self.assertEqual(result['status'], 'calibration_failed')
            self.assertIn('traceback', result)

    def test_unknown_programming_error_is_not_finalized_as_row_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            collection = PreliminaryCollection(Path(tmp), samples())
            with self.assertRaises(NameError):
                collection.evaluate(samples()[0], 'test',
                                    lambda row: (_ for _ in ()).throw(NameError('bug')))
            self.assertEqual(collection.results['lift_0000']['state'], 'running')

    def test_programming_error_in_summary_stops_collection(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = dict(status='execution_error', J=None, error="NameError('bug')",
                          error_kind='unexpected_programming_error')
            with self.assertRaises(SystemCollectionError):
                PreliminaryCollection(Path(tmp), samples()).run(lambda row: result)

    def test_failure_to_commit_row_is_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            collection = PreliminaryCollection(Path(tmp), samples())
            import collect_preliminary as cp
            original = cp.atomic_json
            def save(path, value):
                if value.get('state') == 'finished':
                    raise OSError(28, 'disk full')
                return original(path, value)
            with patch.object(cp, 'atomic_json', side_effect=save):
                with self.assertRaises(OSError):
                    collection.evaluate(samples()[0], 'test', lambda row: valid(.5))
            self.assertEqual(json.loads((Path(tmp)/'rows/lift_0000.json').read_text())['state'], 'running')


if __name__ == '__main__':
    unittest.main()
