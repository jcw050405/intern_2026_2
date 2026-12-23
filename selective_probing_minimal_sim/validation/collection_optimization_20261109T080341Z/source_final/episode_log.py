"""Task-independent local artifacts. An existing run directory is never reused."""
import csv
import gzip
import hashlib
import io
import json
import time
import zipfile
from pathlib import Path
import numpy as np


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class _GzipTextWriter(io.TextIOWrapper):
    """Text stream owning its raw output; deterministic gzip header."""
    def __init__(self,path):
        self.raw_output=Path(path).open('xb')
        compressed=gzip.GzipFile(filename='',mode='wb',fileobj=self.raw_output,compresslevel=3,mtime=0)
        super().__init__(compressed,encoding='utf-8',newline='\n')

    def close(self):
        try:super().close()
        finally:self.raw_output.close()


def open_contacts(path):
    """Read contact JSONL from an episode or explicit legacy/plain/gzip path."""
    path=Path(path)
    if path.is_dir():
        compressed=path/'contacts.jsonl.gz'
        path=compressed if compressed.exists() else path/'contacts.jsonl'
    return gzip.open(path,'rt',encoding='utf-8') if path.suffix=='.gz' else path.open(encoding='utf-8')


class EpisodeLog:
    def __init__(self, path):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=False)
        self.events=(self.path/'events.jsonl').open('x',encoding='utf-8')
        self.metrics=(self.path/'metrics.csv').open('x',newline='');self.writer=None
        self.contacts=_GzipTextWriter(self.path/'contacts.jsonl.gz')
        self.arrays=[]
        self.record_write_wall_seconds=0.

    def write_json(self,name,value):
        with (self.path/name).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False)

    def event(self,value):
        self.events.write(json.dumps(value,allow_nan=False)+'\n');self.events.flush()

    def frame(self,row,arrays,contacts=()):
        start=time.perf_counter()
        if self.writer is None:self.writer=csv.DictWriter(self.metrics,list(row));self.writer.writeheader()
        self.writer.writerow(row)
        self.arrays.append({k:np.asarray(v).copy() for k,v in arrays.items()})
        for contact in contacts:self.contacts.write(json.dumps(contact,allow_nan=False,separators=(',',':'))+'\n')
        self.record_write_wall_seconds+=time.perf_counter()-start

    def close(self,summary):
        start=time.perf_counter()
        for f in [self.events,self.metrics,self.contacts]:f.close()
        if self.arrays:
            # Standard NPZ with the same keys, values, dtypes and frame order.
            # Stack one field at a time instead of holding all stacked copies.
            with zipfile.ZipFile(self.path/'trajectory.npz','x',compression=zipfile.ZIP_DEFLATED,allowZip64=True) as archive:
                for key in self.arrays[0]:
                    values=np.asarray([x[key] for x in self.arrays])
                    with archive.open(key+'.npy','w',force_zip64=True) as stream:
                        np.lib.format.write_array(stream,values,allow_pickle=True)
        summary['storage']=dict(contact_format='gzip JSONL; lossless float64 JSON representation',
            contact_compression_level=3,record_write_wall_seconds=self.record_write_wall_seconds,
            close_wall_seconds=time.perf_counter()-start,
            contact_bytes=(self.path/'contacts.jsonl.gz').stat().st_size,
            trajectory_bytes=(self.path/'trajectory.npz').stat().st_size if self.arrays else 0)
        self.write_json('summary.json',summary)

