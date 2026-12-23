"""Small synthetic ledger tests: no simulator, physics, or viewer is imported."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('collection_monitor', Path(__file__).with_name('collection_monitor.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ('design','rows','worker_results','inputs'):
            (self.root/name).mkdir()
        self.samples = [dict(sample_id=f'lift_{i:04}', task='lift', columns=['mass_kg','keff_N_mm','mu_table','force_N','height_ratio','acceleration_m_s2'], values=[.1,.7,.4,1.,.8,.1]) for i in range(3)]
        self.write('collection_manifest.json', dict(source_fingerprints={'x':'frozen'}, planned_total=3))
        (self.root/'design/samples.jsonl').write_text(''.join(json.dumps(s)+'\n' for s in self.samples))

    def write(self, name, data):
        p = self.root/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))

    def finish(self, j=0):
        sample = self.samples[0]
        raw = dict(status='completed', J=j, numerically_valid=True, evaluation_complete=True, score_valid=True, input_verified=True, ended_at_unix=123., episode_complete='episodes/lift/lift_0000/episode_complete.json')
        result = dict(raw, episode_J=j)
        self.write('rows/lift_0000.json', dict(sample=sample, state='finished', result=result, valid_score_row=True))
        self.write('worker_results/lift_0000.json', dict(sample=sample,result=raw, source_fingerprints={'x':'frozen'}))
        ep = self.root/'episodes/lift/lift_0000'
        ep.mkdir(parents=True)
        (ep/'scene.xml').write_text('<mujoco/>')
        (ep/'summary.json').write_text('{}')
        return ep

    def marker(self, ep):
        self.write('episodes/lift/lift_0000/episode_complete.json', dict(sample_id='lift_0000', task='lift', status='completed', replayable=True, files={name:dict(sha256=m.sha256(ep/name),size_bytes=(ep/name).stat().st_size) for name in ('scene.xml','summary.json','trajectory.npz')}))

    def trajectory(self, ep, bad=False):
        import numpy as np
        np.savez(ep/'trajectory.npz', qpos=np.zeros((2,3)), qvel=np.zeros((2,3)), ctrl=np.zeros((2,1)), vertices=np.zeros((2,4,3)), time_s=np.array([0.,1.]), phase=np.array(['a'] if bad else ['a','b']))

    def test_finished_only_counts_and_no_array_loading(self):
        self.finish()
        self.write('rows/lift_0001.json', dict(sample=self.samples[1],state='running', result={'J':None}))
        with patch.object(m, 'validate_trajectory', side_effect=AssertionError('must not read trajectories')):
            c=m.Collection(self.root)
            self.assertEqual(c.counts(), dict(planned=3,finished=1,running=1,pending=1,interrupted=0,errors=0,validJ=1,zeroJ=1,nullJ=0))
            self.assertIsNone(c.row('lift_0002')['J'])
            self.assertEqual(len(c.select(state='finished')),1)
            self.assertEqual(c.row('lift_0000')['finished_at_unix'],123.)
            c.status()

    def test_summary_alone_never_complete_and_partial_json_survives(self):
        self.write('episodes/lift/lift_0001/summary.json', {'status':'completed','J':1})
        (self.root/'rows/lift_0002.json').write_text('{')
        c=m.Collection(self.root)
        self.assertEqual(c.counts()['pending'],3)
        self.assertTrue(c.warnings)
        with self.assertRaisesRegex(ValueError,'finished ledger'):
            c.verify_replay('lift_0001')

    def test_replay_requires_receipt_marker_and_matches_bytes(self):
        ep=self.finish()
        self.trajectory(ep)
        c=m.Collection(self.root)
        with self.assertRaisesRegex(ValueError,'marker missing'):
            c.verify_replay('lift_0000')
        self.marker(ep)
        self.assertEqual(c.verify_replay('lift_0000'),ep)
        (ep/'summary.json').write_text('{"changed":true}')
        with self.assertRaisesRegex(ValueError,'marker mismatch'):
            c.verify_replay('lift_0000')

    def test_replay_checks_dimensions_and_receipt_source(self):
        ep=self.finish()
        self.trajectory(ep,bad=True)
        self.marker(ep)
        with self.assertRaisesRegex(ValueError,'frame count'):
            m.Collection(self.root).verify_replay('lift_0000')
        self.write('worker_results/lift_0000.json',dict(sample=self.samples[0],result={},source_fingerprints={'x':'wrong'}))
        with self.assertRaisesRegex(ValueError,'input/source'):
            m.Collection(self.root).verify_replay('lift_0000')

    def test_json_cli_and_replay_subprocess_read_only(self):
        ep=self.finish()
        self.trajectory(ep)
        self.marker(ep)
        before={str(p):m.sha256(p) for p in self.root.rglob('*') if p.is_file()}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(['--collection',str(self.root),'status','--json']),0)
        self.assertEqual(json.loads(out.getvalue())['counts']['finished'],1)
        with patch.object(m.subprocess,'run') as run:
            self.assertEqual(m.main(['--collection',str(self.root),'replay','lift_0000']),0)
            command=run.call_args.args[0]
            self.assertEqual(command[:2],[m.sys.executable,'-B'])
            self.assertEqual(command[-1],str(ep))
        self.assertEqual(before,{str(p):m.sha256(p) for p in self.root.rglob('*') if p.is_file()})

    def test_worker_identity_and_failure_categories(self):
        import os
        ticks=Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')',1)[1].split()[19]
        self.write('worker_status/lift_0000.json', dict(worker_pid=os.getpid(),worker_start_ticks=ticks,phase='episode'))
        worker=m.Collection(self.root).status()['currently_workers'][0]
        self.assertTrue(worker['process_alive'])
        self.assertEqual(m.classify_failure(dict(status='geometry_blocked')),'safety_stop')
        self.assertEqual(m.classify_failure(dict(status='completed',input_verified=False)),'data_integrity')

    def test_replay_refuses_foreign_marker_identity(self):
        ep=self.finish()
        self.trajectory(ep)
        self.marker(ep)
        p=ep/'episode_complete.json'
        marker=json.loads(p.read_text())
        marker['sample_id']='lift_0001'
        p.write_text(json.dumps(marker))
        with self.assertRaisesRegex(ValueError,'identity/status mismatch'):
            m.Collection(self.root).verify_replay('lift_0000')

    def test_resume_rate_excludes_prior_run_completions(self):
        self.finish()
        p=self.root/'rows/lift_0000.json'
        record=json.loads(p.read_text())
        record['result']['ended_at_unix']=950.
        p.write_text(json.dumps(record))
        self.write('collection_manifest.json',dict(source_fingerprints={'x':'frozen'},planned_total=3,first_started_at_unix=900.))
        self.write('runtime.json',dict(started_at_unix=990.))
        with patch.object(m.time,'time',return_value=1000.):
            status=m.Collection(self.root).status()
        self.assertIsNone(status['recent_finished_per_hour'])
        self.assertEqual(status['elapsed_seconds'],100.)
        self.assertEqual(status['run_elapsed_seconds'],10.)
        record['result']['ended_at_unix']=995.
        p.write_text(json.dumps(record))
        with patch.object(m.time,'time',return_value=1000.):
            self.assertEqual(m.Collection(self.root).status()['recent_finished_per_hour'],360.)

    def test_worker_error_integrity_and_storage_classification(self):
        for message in ('Completion integrity mismatch', 'Missing replay assets for completed episode', 'Source/config fingerprint changed', 'Frozen input changed'):
            self.assertEqual(m.classify_failure(dict(status='worker_error',error=message)),'data_integrity')
        self.assertEqual(m.classify_failure(dict(status='worker_error',error='OSError(28, No space left on device)')),'data_storage')
        self.assertEqual(m.classify_failure(dict(status='worker_error',error='RuntimeError: unknown bug')),'system_or_interruption')

    def test_crc_corruption_refused(self):
        ep=self.finish()
        self.trajectory(ep)
        data=bytearray((ep/'trajectory.npz').read_bytes())
        import zipfile
        with zipfile.ZipFile(ep/'trajectory.npz') as archive:
            offset=archive.infolist()[0].header_offset
        name_len=int.from_bytes(data[offset+26:offset+28],'little')
        extra_len=int.from_bytes(data[offset+28:offset+30],'little')
        data[offset+30+name_len+extra_len+10] ^= 1
        (ep/'trajectory.npz').write_bytes(data)
        self.marker(ep)
        with self.assertRaises((ValueError,zipfile.BadZipFile)):
            m.Collection(self.root).verify_replay('lift_0000')


if __name__=='__main__':
    unittest.main()
