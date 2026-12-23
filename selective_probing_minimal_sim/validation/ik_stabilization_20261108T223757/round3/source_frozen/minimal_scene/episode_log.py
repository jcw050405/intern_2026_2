"""Task-independent local artifacts. An existing run directory is never reused."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class EpisodeLog:
    def __init__(self, path):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=False)
        self.events=(self.path/'events.jsonl').open('x',encoding='utf-8')
        self.metrics=(self.path/'metrics.csv').open('x',newline='');self.writer=None
        self.contacts=(self.path/'contacts.jsonl').open('x',encoding='utf-8')
        self.arrays=[]

    def write_json(self,name,value):
        with (self.path/name).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False)

    def event(self,value):
        self.events.write(json.dumps(value,allow_nan=False)+'\n');self.events.flush()

    def frame(self,row,arrays,contacts=()):
        if self.writer is None:self.writer=csv.DictWriter(self.metrics,list(row));self.writer.writeheader()
        self.writer.writerow(row)
        self.arrays.append({k:np.asarray(v).copy() for k,v in arrays.items()})
        for contact in contacts:self.contacts.write(json.dumps(contact,allow_nan=False)+'\n')

    def close(self,summary):
        for f in [self.events,self.metrics,self.contacts]:f.close()
        if self.arrays:
            np.savez_compressed(self.path/'trajectory.npz',**{k:np.asarray([x[k] for x in self.arrays]) for k in self.arrays[0]})
        self.write_json('summary.json',summary)

