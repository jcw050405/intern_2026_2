"""Coordinator/design tests; no native physics or calibration episodes."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

import collect_parallel as p


def fake_worker(collection, row):
    time.sleep(.02)
    return dict(status='completed', J=0., numerically_valid=True,
                evaluation_complete=True, score_valid=True, input_verified=True,
                worker_pid=__import__('os').getpid())


class ParallelTests(unittest.TestCase):
    def make_collection(self, path, count=6):
        path=Path(path)
        (path/'rows').mkdir();(path/'worker_results').mkdir()
        rows=[dict(task='lift',sample_id=f'lift_{i:04d}',row_index=i,
                   columns=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','acceleration_m_s2'],
                   values=[.08,.5,.5,1.,.6,.1]) for i in range(count)]
        (path/'collection_manifest.json').write_text(json.dumps(dict(source_fingerprints=p.fingerprints())))
        return rows

    def test_parallel_ledger_has_no_duplicate_ids_and_resume_is_idle(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp)
            report=p.run_coordinator(tmp, rows, workers=2, worker_fn=fake_worker,
                                     estimated_episode_bytes=1)
            self.assertEqual(report['counts']['finished'],6)
            self.assertEqual(report['counts']['valid'],6)
            self.assertEqual(len(list((Path(tmp)/'rows').glob('*.json'))),6)
            again=p.run_coordinator(tmp, rows, workers=2, worker_fn=fake_worker,
                                    estimated_episode_bytes=1)
            self.assertEqual(again['submitted_this_run'],0)

    def test_partial_running_row_is_preserved_and_never_reexecuted(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,1);path=Path(tmp)
            record=dict(sample=rows[0],state='running',valid_score_row=False)
            (path/'rows/lift_0000.json').write_text(json.dumps(record))
            report=p.run_coordinator(tmp, rows, workers=1, worker_fn=fake_worker,
                                     estimated_episode_bytes=1)
            self.assertEqual(report['counts']['interrupted'],1)
            self.assertEqual(report['submitted_this_run'],0)
            self.assertFalse(report['sobol_ready'])

    def test_failed_score_is_missing_not_zero(self):
        result,valid=p.normalize_result(dict(status='physical_stop',J=None))
        self.assertFalse(valid);self.assertIsNone(result['J'])
        result,valid=p.normalize_result(dict(status='completed_physical_failure',J=0.,
             numerically_valid=True,evaluation_complete=True,score_valid=True,input_verified=True))
        self.assertTrue(valid);self.assertEqual(result['J'],0.)

    def test_cache_lock_serializes_identical_property_calibration(self):
        import concurrent.futures
        with tempfile.TemporaryDirectory() as tmp:
            count=[]
            def write_cal(object_name, stiffness, output, mass_kg):
                count.append(1);Path(output).mkdir();time.sleep(.03)
                (Path(output)/'calibration.json').write_text(json.dumps(dict(status='virtual_calibrated')))
            with patch('collect_parallel.calibration_call',side_effect=write_cal):
                with concurrent.futures.ThreadPoolExecutor(2) as pool:
                    futures=[pool.submit(p.ensure_calibration,Path(tmp),'key',dict(object='squishy',mass_kg=.08,keff_N_mm=.5)) for _ in range(2)]
                    for f in futures:f.result()
            self.assertEqual(len(count),1)

    def test_interrupted_cache_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);(path/'calibrations/key').mkdir(parents=True)
            with patch('collect_parallel.calibration_call') as called:
                result=p.ensure_calibration(path,'key',dict(object='squishy',mass_kg=.08,keff_N_mm=.5))
            self.assertEqual(result['status'],'interrupted_calibration');called.assert_not_called()

    def test_remap_preserves_ids_and_normalized_saltelli_structure(self):
        source=Path(__file__).resolve().parents[1]/'data_collection/saltelli_20261103T205659/design'
        with tempfile.TemporaryDirectory() as tmp:
            rows=p.remap_design(source,Path(tmp)/'design')
            original=[json.loads(line) for line in (source/'samples.jsonl').read_text().splitlines()]
            self.assertEqual(len(rows),3072)
            for old,new in zip(original,rows):
                self.assertEqual(old['sample_id'],new['sample_id'])
                self.assertEqual(old['normalized'],new['normalized'])
                np.testing.assert_array_equal(old['values'][:3],new['values'][:3])
            from collect_preliminary import validate_design
            self.assertEqual(len(validate_design(Path(tmp)/'design')),3072)

if __name__=='__main__':unittest.main()
