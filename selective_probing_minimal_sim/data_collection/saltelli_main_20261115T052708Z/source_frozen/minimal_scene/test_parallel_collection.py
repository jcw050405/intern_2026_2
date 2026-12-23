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


def raising_worker(collection, row):
    raise RuntimeError('intentional worker fault')


def stop_worker(collection, row):
    p.request_stop(collection)
    time.sleep(.1)
    return fake_worker(collection,row)


def unverified_worker(collection, row):
    result=fake_worker(collection,row);result['input_verified']=False
    return result


class ParallelTests(unittest.TestCase):
    def make_collection(self, path, count=6):
        path=Path(path)
        (path/'rows').mkdir();(path/'worker_results').mkdir()
        rows=[dict(task='lift',sample_id=f'lift_{i:04d}',row_index=i,
                   columns=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','acceleration_m_s2'],
                   values=[.08,.5,.5,1.,.6,.1]) for i in range(count)]
        (path/'collection_manifest.json').write_text(json.dumps(dict(source_fingerprints=p.fingerprints())))
        return rows

    def test_stop_request_prevents_submission_and_runtime_finishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,3);path=Path(tmp)
            p.request_stop(path)
            result=p.run_coordinator(path,rows,workers=2,worker_fn=fake_worker,estimated_episode_bytes=1)
            self.assertEqual(result['phase'],'stopped_by_request')
            self.assertEqual(result['submitted_this_run'],0)
            runtime=json.loads((path/'runtime.json').read_text())
            self.assertEqual(runtime['state'],'stopped_by_request')
            self.assertGreater(runtime['ended_at_unix'],runtime['started_at_unix'])

    def test_completion_marker_requires_terminal_status_and_hashes_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);row=dict(task='lift',sample_id='one')
            episode=path/'episodes/lift/one';episode.mkdir(parents=True)
            for name in ('scene.xml','summary.json','trajectory.npz'):
                (episode/name).write_bytes(b'content')
            self.assertIsNone(p.write_episode_completion(path,row,dict(status='started')))
            reference=p.write_episode_completion(path,row,dict(status='completed'))
            marker=json.loads((path/reference).read_text())
            self.assertTrue(marker['replayable'])
            self.assertEqual(marker['files']['trajectory.npz']['sha256'],p.digest(episode/'trajectory.npz'))
            self.assertEqual(marker['files']['trajectory.npz']['size_bytes'],7)

    def test_completed_episode_cannot_seal_missing_replay_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError,'Missing replay assets'):
                p.write_episode_completion(Path(tmp),dict(task='lift',sample_id='x'),dict(status='completed'))

    def test_stop_drains_only_already_running_workers(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,6);path=Path(tmp)
            result=p.run_coordinator(path,rows,workers=2,worker_fn=stop_worker,estimated_episode_bytes=1)
            self.assertEqual(result['phase'],'stopped_by_request')
            self.assertEqual(result['submitted_this_run'],2)
            self.assertEqual(result['counts']['finished'],2)
            self.assertEqual(result['counts']['pending'],4)

    def test_control_identity_rejects_reused_pid(self):
        import collection_control as control
        with patch.object(control,'process_start_ticks',return_value=99):
            self.assertFalse(control.runtime_identity_matches('/tmp',dict(pid=123,start_ticks=98)))

    def test_detached_launch_uses_frozen_original_and_startup_identity(self):
        import collection_control as control
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);original=path/'original';original.mkdir()
            (original/'manifest.json').write_text('{}')
            (path/'collection_manifest.json').write_text('{}')
            manifest=dict(original_design=str(original))
            child=Mock(pid=123);child.poll.return_value=None
            runtime=dict(pid=123,start_ticks=99,state='starting')
            with patch.object(control,'verify_frozen',return_value=manifest),patch.object(control,'subprocess') as subprocess_mock,patch.object(control,'read_runtime',return_value=runtime),patch.object(control,'runtime_identity_matches',side_effect=[False,True]):
                subprocess_mock.Popen.return_value=child
                result=control.launch(path)
                args,kwargs=subprocess_mock.Popen.call_args
                self.assertIn(str(original),args[0])
                self.assertTrue(kwargs['start_new_session'])
                self.assertTrue(kwargs['close_fds'])
                self.assertEqual(result['pid'],123)
                self.assertTrue(result['stable_pid'])

    def test_resume_clears_stop_only_after_verifying_frozen_collection(self):
        import collection_control as control
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);(path/'collection_manifest.json').write_text('{}')
            p.request_stop(path)
            with patch.object(control,'verify_frozen',side_effect=RuntimeError('changed')):
                with self.assertRaisesRegex(RuntimeError,'changed'):
                    control.launch(path,resume=True)
            self.assertTrue((path/'STOP_REQUESTED.json').exists())

    def test_worker_verification_error_publishes_error_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);(path/'row_locks').mkdir()
            row=dict(task='lift',sample_id='x')
            with patch.object(p,'verify_frozen',side_effect=RuntimeError('fingerprint changed')):
                with self.assertRaisesRegex(RuntimeError,'fingerprint changed'):
                    p.execute_worker(path,row)
            status=json.loads((path/'worker_status/x.json').read_text())
            self.assertEqual(status['phase'],'error')
            self.assertGreaterEqual(status['ended_at_unix'],status['started_at_unix'])
            self.assertFalse((path/'worker_results/x.json').exists())

    def test_worker_receipt_references_sealed_outputs_without_running_physics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);rows=self.make_collection(path,1);row=rows[0]
            (path/'row_locks').mkdir()
            def save_episode(row):
                episode=path/'episodes'/row['task']/row['sample_id'];episode.mkdir(parents=True)
                for name in ('scene.xml','summary.json','trajectory.npz'):
                    (episode/name).write_bytes(b'closed output')
                return fake_worker(path,row)
            with patch.object(p,'calibration_identity',return_value=('key',{})),patch.object(p,'ensure_calibration',return_value=dict(status='cached',cache_hit=True)),patch.object(p,'EpisodeExecutor',return_value=save_episode):
                result=p.execute_worker(path,row)
            receipt=json.loads((path/'worker_results'/(row['sample_id']+'.json')).read_text())
            self.assertEqual(result,receipt['result'])
            self.assertTrue((path/result['episode_complete']).is_file())
            status=json.loads((path/'worker_status'/(row['sample_id']+'.json')).read_text())
            self.assertEqual(status['phase'],'finished')
            self.assertEqual(status['ended_at_unix'],result['ended_at_unix'])

    def test_completion_validation_rejects_modified_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);row=dict(task='lift',sample_id='one')
            episode=path/'episodes/lift/one';episode.mkdir(parents=True)
            for name in ('scene.xml','summary.json','trajectory.npz'):
                (episode/name).write_bytes(b'saved')
            result=dict(status='completed',ended_at_unix=time.time())
            result['episode_complete']=p.write_episode_completion(path,row,result)
            p.validate_episode_completion(path,row,result)
            (episode/'trajectory.npz').write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError,'Completion integrity'):
                p.validate_episode_completion(path,row,result)

    def test_unverified_input_stops_new_submissions_and_keeps_score_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,3)
            report=p.run_coordinator(tmp,rows,workers=1,worker_fn=unverified_worker,estimated_episode_bytes=1)
            self.assertEqual(report['phase'],'halted_system_error')
            self.assertEqual(report['submitted_this_run'],1)
            self.assertEqual(report['counts']['pending'],2)
            row=json.loads((Path(tmp)/'rows/lift_0000.json').read_text())
            self.assertIsNone(row['result']['J'])
            self.assertEqual(row['result']['episode_J'],0.)

    def test_fatal_completion_batch_never_submits_replacement(self):
        import concurrent.futures as cf
        class ImmediatePool:
            def __init__(self,**kwargs):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def submit(self,fn,path,row):
                future=cf.Future()
                if row['row_index']==1:future.set_exception(RuntimeError('fatal second completion'))
                else:future.set_result(fake_worker(path,row))
                return future
        def ordered_wait(futures,**kwargs):
            return sorted(futures,key=lambda future:futures[future]['row_index']),set()
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,5)
            with patch.object(p.cf,'ProcessPoolExecutor',ImmediatePool),patch.object(p.cf,'wait',side_effect=ordered_wait):
                report=p.run_coordinator(tmp,rows,workers=2,worker_fn=fake_worker,estimated_episode_bytes=1)
            self.assertEqual(report['phase'],'halted_system_error')
            self.assertEqual(report['submitted_this_run'],2)
            self.assertEqual(report['counts']['pending'],3)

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

    def test_unexpected_calibration_error_propagates_despite_saved_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            def fail_cal(object_name, stiffness, output, mass_kg):
                Path(output).mkdir()
                (Path(output)/'calibration.json').write_text(json.dumps(dict(status='calibration_failed',error_kind='unexpected_error')))
                raise RuntimeError('programming failure')
            with patch('collect_parallel.calibration_call',side_effect=fail_cal):
                with self.assertRaisesRegex(RuntimeError,'programming failure'):
                    p.ensure_calibration(Path(tmp),'key',dict(object='squishy',mass_kg=.08,keff_N_mm=.5))

    def test_corrupt_finished_validity_is_rejected_on_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,1);path=Path(tmp)
            record=dict(sample=rows[0],state='finished',valid_score_row=True,
                        result=dict(status='completed',J=2.,numerically_valid=True,
                                    evaluation_complete=True,score_valid=True,input_verified=True))
            (path/'rows/lift_0000.json').write_text(json.dumps(record))
            with self.assertRaisesRegex(RuntimeError,'Corrupt finished'):
                p.run_coordinator(path,rows,workers=1,worker_fn=fake_worker,estimated_episode_bytes=1)

    def test_limit_leaves_pending_and_marks_started(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,3);path=Path(tmp)
            result=p.run_coordinator(path,rows,workers=1,limit=1,worker_fn=fake_worker,estimated_episode_bytes=1)
            self.assertEqual(result['phase'],'limited')
            self.assertEqual(result['counts']['pending'],2)
            self.assertTrue(json.loads((path/'collection_manifest.json').read_text())['collection_started'])

    def test_coordinator_lock_blocks_another_coordinator(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,1);path=Path(tmp)
            with (path/'collector.lock').open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):
                    p.run_coordinator(path,rows,workers=1,worker_fn=fake_worker,estimated_episode_bytes=1)

    def test_orphan_worker_lease_blocks_resume(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,1);path=Path(tmp)
            with (path/'workers.lock').open('a') as lease:
                fcntl.flock(lease,fcntl.LOCK_SH)
                with self.assertRaisesRegex(RuntimeError,'Previous workers still active'):
                    p.run_coordinator(path,rows,workers=1,worker_fn=fake_worker,estimated_episode_bytes=1)

    def test_durable_receipt_recovers_without_duplicate_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,1);path=Path(tmp)
            record=dict(sample=rows[0],state='running',valid_score_row=False)
            (path/'rows/lift_0000.json').write_text(json.dumps(record))
            raw=dict(status='completed',J=0.,numerically_valid=True,evaluation_complete=True,score_valid=True,input_verified=True)
            (path/'worker_results/lift_0000.json').write_text(json.dumps(dict(sample=rows[0],result=raw,source_fingerprints=p.fingerprints())))
            result=p.run_coordinator(path,rows,workers=1,worker_fn=fake_worker,estimated_episode_bytes=1)
            self.assertEqual(result['submitted_this_run'],0)
            self.assertEqual(result['counts']['valid'],1)
            self.assertTrue(json.loads((path/'rows/lift_0000.json').read_text())['recovered_from_receipt'])

    def test_worker_exception_stays_interrupted_and_pending_rows_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=self.make_collection(tmp,2);path=Path(tmp)
            first=p.run_coordinator(path,rows,workers=1,worker_fn=raising_worker,estimated_episode_bytes=1)
            self.assertEqual(first['phase'],'halted_system_error')
            self.assertEqual(first['counts']['interrupted'],1)
            self.assertEqual(first['counts']['pending'],1)
            file=path/'rows/lift_0000.json'
            failed=json.loads(file.read_text())
            self.assertEqual(failed['state'],'interrupted')
            self.assertIn('intentional worker fault',failed['result']['error'])
            original_traceback=failed['result']['traceback']
            resumed=p.run_coordinator(path,rows,workers=1,worker_fn=fake_worker,estimated_episode_bytes=1)
            self.assertEqual(resumed['submitted_this_run'],1)
            self.assertEqual(resumed['counts']['interrupted'],1)
            self.assertEqual(resumed['counts']['valid'],1)
            preserved=json.loads(file.read_text())
            self.assertIn('intentional worker fault',preserved['result']['error'])
            self.assertEqual(preserved['result']['traceback'],original_traceback)

    def test_remap_preserves_ids_and_normalized_saltelli_structure(self):
        source=Path(__file__).resolve().parents[1]/'data_collection/saltelli_20261103T205659/design'
        with tempfile.TemporaryDirectory() as tmp:
            rows=p.remap_design(source,Path(tmp)/'design')
            original=[json.loads(line) for line in (source/'samples.jsonl').read_text().splitlines()]
            self.assertEqual(len(rows),3072)
            for old,new in zip(original,rows):
                self.assertEqual(old['sample_id'],new['sample_id'])
                self.assertEqual(old['normalized'],new['normalized'])
                bounds=np.array([*p.PROPERTY_BOUNDS.tolist(),*p.ACTION_BOUNDS[new['task']].values()])
                expected=bounds[:,0]+np.array(old['normalized'])*(bounds[:,1]-bounds[:,0])
                np.testing.assert_array_equal(new['values'],expected)
            from collect_preliminary import validate_design
            self.assertEqual(len(validate_design(Path(tmp)/'design')),3072)

if __name__=='__main__':unittest.main()
