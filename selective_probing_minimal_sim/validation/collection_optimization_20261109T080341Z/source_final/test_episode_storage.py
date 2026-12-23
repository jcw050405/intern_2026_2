"""Lossless contact storage contracts; no physics execution."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import episode_log


class EpisodeStorageTests(unittest.TestCase):
    def test_compressed_contacts_preserve_all_fields_and_float_values(self):
        contacts=[dict(time_force_s=.1,local_force_N=[1.2345678901234567,-1e-250,1e250],
                       vertices=[1,2],note='압력',nested={'flag':True,'missing':None})]
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'episode';log=episode_log.EpisodeLog(out)
            qpos=np.array([1.,2.]);log.frame({'time_s':.1},{'qpos':qpos},contacts)
            qpos[:]=999
            log.close({'status':'completed','wall_seconds':1.})
            self.assertTrue((out/'contacts.jsonl.gz').exists())
            self.assertFalse((out/'contacts.jsonl').exists())
            with gzip.open(out/'contacts.jsonl.gz','rt',encoding='utf-8') as stream:
                self.assertEqual([json.loads(line) for line in stream],contacts)
            with np.load(out/'trajectory.npz',allow_pickle=False) as data:
                np.testing.assert_array_equal(data['qpos'],[[1.,2.]])
            summary=json.loads((out/'summary.json').read_text())
            self.assertEqual(summary['wall_seconds'],1.)
            self.assertGreaterEqual(summary['storage']['record_write_wall_seconds'],0.)
            self.assertGreaterEqual(summary['storage']['close_wall_seconds'],0.)

    def test_contact_reader_accepts_old_plain_and_new_gzip(self):
        record={'force':1.2345678901234567}
        with tempfile.TemporaryDirectory() as tmp:
            old=Path(tmp)/'old';old.mkdir();(old/'contacts.jsonl').write_text(json.dumps(record)+'\n')
            with episode_log.open_contacts(old) as stream:self.assertEqual(json.loads(stream.readline()),record)
            new=Path(tmp)/'new';log=episode_log.EpisodeLog(new)
            log.frame({'time_s':0.},{'qpos':np.zeros(2)},[record]);log.close({'status':'completed'})
            with episode_log.open_contacts(new) as stream:self.assertEqual(json.loads(stream.readline()),record)
            with episode_log.open_contacts(new/'contacts.jsonl.gz') as stream:self.assertEqual(json.loads(stream.readline()),record)

    def test_gzip_stream_is_deterministic_and_existing_episode_is_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            streams=[]
            for name in ['one','two']:
                out=Path(tmp)/name;log=episode_log.EpisodeLog(out)
                log.frame({'time_s':0.},{'qpos':np.zeros(2)},[{'force':.12345678901234567}])
                log.close({'status':'completed'});streams.append((out/'contacts.jsonl.gz').read_bytes())
                with self.assertRaises(FileExistsError):episode_log.EpisodeLog(out)
            self.assertEqual(streams[0],streams[1])


if __name__=='__main__':unittest.main()
