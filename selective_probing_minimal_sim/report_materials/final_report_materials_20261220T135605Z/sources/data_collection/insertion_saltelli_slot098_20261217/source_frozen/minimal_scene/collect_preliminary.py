"""Preliminary collection: attempt every frozen row, never impute missing J.

Uses the unchanged EpisodeExecutor/calibration/Task runner. This entrypoint never
generates a design. A system or integrity failure stops the entire collection.
"""
import argparse
import csv
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time
import traceback

import numpy as np
from collect_saltelli import Collection, EpisodeExecutor, ROOT, TASKS, atomic_json, digest
from research_spec import PROPERTY_BOUNDS, ACTION_BOUNDS

MIN_FREE_BYTES = 10 * 1024**3


class SystemCollectionError(RuntimeError):
    """Storage, environment, interrupted output, or integrity failure."""


def is_ik(result):
    return result.get('status') == 'execution_error' and (result.get('error_kind') == 'ik' or bool(re.search(r'\bIK\b', result.get('error') or '')))


def validate_result(result):
    status = result.get('status')
    if status in ['interrupted_episode', 'interrupted_calibration', 'started', None]:
        raise SystemCollectionError('Incomplete/malformed output retained: ' + str(result))
    error = result.get('error') or ''
    if result.get('error_kind') in ['unexpected_programming_error','unexpected_error']:
        raise SystemCollectionError('Unexpected error retained: ' + error)
    if re.match(r'^(OSError|IOError|FileNotFoundError|PermissionError|MemoryError|ImportError|ModuleNotFoundError|JSONDecodeError)\(', error):
        raise SystemCollectionError(error)
    if result.get('input_verified') is False:
        raise SystemCollectionError('Compiled episode inputs do not match frozen sample')


class PreliminaryCollection(Collection):
    def __init__(self, path, rows):
        super().__init__(path, rows)
        expected = {r['sample_id']: r for r in rows}
        for sid, record in self.results.items():
            if record.get('sample') != expected[sid] or record.get('state') not in ['running', 'finished']:
                raise SystemCollectionError('Stored sample/state mismatch: ' + sid)
            if record['state'] == 'finished':
                validate_result(record['result'])
                j = record['result'].get('J')
                if record.get('valid_score_row'):
                    if j is None or not math.isfinite(j) or not 0 <= j <= 1 + 1e-12:
                        raise SystemCollectionError('Stored valid J is corrupt: ' + sid)
                elif j is not None:
                    raise SystemCollectionError('Stored invalid row has a score: ' + sid)

    def checkpoint(self, phase):
        progress = super().checkpoint(phase)
        for task in TASKS:
            stored = [r for r in self.results.values() if r['sample']['task'] == task and r['state'] == 'finished']
            count = progress['counts'][task]
            valid = [r['result']['J'] for r in stored if r['valid_score_row']]
            ik = sum(is_ik(r['result']) for r in stored)
            numerical = sum(r['result']['status'] == 'numerical_invalid' for r in stored)
            count.update(zero_J=sum(j == 0 for j in valid), ik_errors=ik,
                         other_errors=len(stored)-len(valid)-ik-numerical,
                         other_execution_errors=sum(r['result']['status']=='execution_error' and not is_ik(r['result']) for r in stored),
                         remaining=count['planned']-len(stored))
        keys = ['planned','finished_rows','task_runs','valid','zero_J','ik_errors',
                'numerical_invalid','other_errors','other_execution_errors','calibration_failures','remaining']
        progress['totals'] = {k:sum(c[k] for c in progress['counts'].values()) for k in keys}
        progress.update(attempts_complete=progress['totals']['remaining'] == 0,
                        dataset_status='preliminary; adoption pending quality review',
                        numerical_and_ik_errors_are_missing_scores=True)
        atomic_json(self.path/'progress.json', progress)
        return progress

    def evaluate(self, row, stage, executor):
        sid = row['sample_id']
        if self.results.get(sid, {}).get('state') == 'finished':
            return self.results[sid]
        self.current_sample_id = sid
        running = dict(sample=row,state='running',phase=stage,valid_score_row=False)
        atomic_json(self.path/'rows'/(sid+'.json'),running)
        self.results[sid] = running
        start = time.monotonic()
        # Unexpected Python/OS exceptions propagate; they are not row physics failures.
        result = executor(row)
        validate_result(result)
        valid = bool(result.get('status') in ['completed','completed_physical_failure']
                     and result.get('numerically_valid') is True
                     and result.get('evaluation_complete') is True
                     and result.get('score_valid') is True
                     and result.get('input_verified') is True
                     and result.get('J') is not None and math.isfinite(result['J'])
                     and 0 <= result['J'] <= 1 + 1e-12)
        result['episode_J'] = result.get('J')
        if not valid:
            result['J'] = None
        result.update(wall_seconds=time.monotonic()-start,
                      ended_at_unix=time.time(),
                      source_fingerprints=json.loads((self.path/'collection_manifest.json').read_text())['source_fingerprints']
                      if (self.path/'collection_manifest.json').exists() else {},
                      configuration_sha256=digest(result['config_path']) if result.get('config_path') else None,
                      error_kind=result.get('error_kind') or ('ik' if is_ik(result) else 'numerical' if result['status']=='numerical_invalid'
                      else 'other' if not valid else None))
        finished = dict(sample=row,state='finished',phase=stage,result=result,valid_score_row=valid)
        atomic_json(self.path/'rows'/(sid+'.json'),finished)
        self.results[sid] = finished
        self.checkpoint(stage)
        print(json.dumps(dict(sample_id=sid,status=result['status'],J=result['J'],
                              wall_seconds=result['wall_seconds'])),flush=True)
        return finished

    def run(self, executor):
        self.main_started = True
        self.checkpoint('preliminary')
        for row in self.rows:
            self.evaluate(row,'preliminary',executor)
        return self.checkpoint('complete_attempts')


class PreliminaryExecutor(EpisodeExecutor):
    def __init__(self,path):
        super().__init__(path)
        self.frozen_fingerprints=json.loads((self.path/'collection_manifest.json').read_text())['source_fingerprints']

    def __call__(self, row):
        if shutil.disk_usage(self.path).free < MIN_FREE_BYTES:
            raise OSError(28,'Less than 10 GiB free; stop before next sample')
        if fingerprints()!=self.frozen_fingerprints:
            raise SystemCollectionError('Code/config changed during collection')
        result = super().__call__(row)
        if fingerprints()!=self.frozen_fingerprints:
            raise SystemCollectionError('Code/config changed during sample; output retained, not accepted')
        result['log_path'] = str(self.path/'logs'/(row['sample_id']+'.log')) if result.get('task_executed') else str(self.path/'collector.log')
        if result.get('episode_path'):
            summaryfile = Path(result['episode_path'])/'summary.json'
            if summaryfile.exists():
                summary = json.loads(summaryfile.read_text())
                result.update(traceback=summary.get('traceback'),
                              score_observation_time_s=summary.get('score_observation_time_s'))
        return result


def source_files():
    return sorted([*ROOT.glob('*.py'),*ROOT.joinpath('config').glob('*.json'),
                   ROOT.parent/'robot_models/mujoco_menagerie/agilex_piper/piper.xml',
                   *[p for p in (ROOT.parent/'robot_models/mujoco_menagerie/agilex_piper/assets').rglob('*') if p.is_file()]])


def fingerprints():
    return {str(p.relative_to(ROOT.parent)):digest(p) for p in source_files()}


def inherited_record(record, source, rowfile, manifest):
    record=json.loads(json.dumps(record))
    record['result'].setdefault('source_fingerprints',manifest['source_fingerprints'])
    record['inherited_from']=dict(collection=str(source.resolve()),row_path=str(rowfile.resolve()),
                                  row_sha256=digest(rowfile),
                                  manifest_sha256=digest(source/'collection_manifest.json'))
    return record


def validate_inherited(path):
    """Inherited scores retain their original version; source records are immutable."""
    path=Path(path);manifest=json.loads((path/'collection_manifest.json').read_text())
    for sid, origin in manifest.get('inherited_completed',{}).items():
        rowfile=Path(origin['row_path']);source=Path(origin['collection'])
        if digest(rowfile)!=origin['row_sha256'] or digest(source/'collection_manifest.json')!=origin['manifest_sha256']:
            raise SystemCollectionError('Inherited source changed: '+sid)
        record=json.loads(rowfile.read_text());oldmanifest=json.loads((source/'collection_manifest.json').read_text())
        expected=inherited_record(record,source,rowfile,oldmanifest)
        if json.loads((path/'rows'/(sid+'.json')).read_text())!=expected:
            raise SystemCollectionError('Inherited result changed: '+sid)


def inherit_completed(path, source, rows):
    """Explicitly carry finished attempts only; partial attempts remain in the old version."""
    path=Path(path).resolve();source=Path(source).resolve()
    if path==source:raise SystemCollectionError('Inheritance requires a separate collection')
    manifestfile=path/'collection_manifest.json';manifest=json.loads(manifestfile.read_text())
    if 'inherited_completed' in manifest:
        if manifest.get('inheritance_source')!=str(source):raise SystemCollectionError('Inheritance source changed')
        validate_inherited(path);return
    if any((path/'rows').glob('*.json')):raise SystemCollectionError('Import requires an empty collection')
    oldmanifest=json.loads((source/'collection_manifest.json').read_text())
    old=PreliminaryCollection(source,rows)  # Read and validate, never checkpoint the source.
    records={}
    for sid, record in old.results.items():
        if record['state']=='finished':
            rowfile=source/'rows'/(sid+'.json')
            records[sid]=inherited_record(record,source,rowfile,oldmanifest)
    for sid, record in records.items():atomic_json(path/'rows'/(sid+'.json'),record)
    manifest.update(inheritance_source=str(source),
                    inherited_completed={sid:r['inherited_from'] for sid,r in records.items()},
                    input_mapping='Original IDs/values/order; inherited finished attempts retain original source version; unfinished attempts execute in new version')
    atomic_json(manifestfile,manifest)
    validate_inherited(path)


def validate_design(path):
    rows = [json.loads(s) for s in (path/'samples.jsonl').read_text().splitlines()]
    if len(rows) != 3072 or len({r['sample_id'] for r in rows}) != 3072:
        raise SystemCollectionError('Expected exactly 3072 unique frozen samples')
    index = 0
    for task in TASKS:
        names = ['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS[task]]
        bounds = np.vstack([PROPERTY_BOUNDS,list(ACTION_BOUNDS[task].values())])
        for i in range(1024):
            row = rows[index];index += 1
            if row['task'] != task or row['sample_id'] != f'{task}_{i:04d}' or row['row_index'] != i or row['columns'] != names:
                raise SystemCollectionError('Sample order/ID/column mismatch')
            if row['base_index']!=i//8 or row['seed']!=20261103+TASKS.index(task):
                raise SystemCollectionError('Base index/seed mismatch')
            x = np.asarray(row['values']);u = np.asarray(row['normalized'])
            if not np.isfinite(x).all() or not np.all((x >= bounds[:,0]) & (x <= bounds[:,1])):
                raise SystemCollectionError('Sample outside approved bounds')
            if not np.allclose(x,bounds[:,0]+u*(bounds[:,1]-bounds[:,0]),rtol=0,atol=1e-14):
                raise SystemCollectionError('Normalized sample mismatch')
        taskrows = rows[index-1024:index]
        with np.load(path/(task+'.npz'),allow_pickle=False) as archive:
            if archive['columns'].tolist()!=names or not np.array_equal(archive['X'],np.array([r['values'] for r in taskrows])):
                raise SystemCollectionError('Archived X/columns mismatch')
            if archive['A_unit'].shape!=(128,6) or archive['B_unit'].shape!=(128,6) or archive['AB_unit'].shape!=(128,6,6):
                raise SystemCollectionError('Archived A/B/AB dimensions mismatch')
            for base in range(128):
                if taskrows[8*base]['normalized']!=archive['A_unit'][base].tolist() or taskrows[8*base+7]['normalized']!=archive['B_unit'][base].tolist():
                    raise SystemCollectionError('Archived base rows mismatch')
                for j in range(6):
                    expected=archive['A_unit'][base].copy();expected[j]=archive['B_unit'][base,j]
                    if not np.array_equal(archive['AB_unit'][base,j],expected):
                        raise SystemCollectionError('Archived AB exchange mismatch')
        for base in range(128):
            block = taskrows[8*base:8*(base+1)]
            if [r['matrix'] for r in block] != ['A',*['AB']*6,'B']:
                raise SystemCollectionError('A/AB/B order mismatch')
            for j in range(6):
                expected = list(block[0]['values']);expected[j] = block[7]['values'][j]
                if block[j+1]['values'] != expected or block[j+1]['swap_index'] != j or block[j+1]['swap_variable'] != names[j]:
                    raise SystemCollectionError('Exchange row mismatch')
    return rows


def prepare(path, original):
    path = Path(path).resolve();original = Path(original).resolve()
    manifestfile = path/'collection_manifest.json'
    if manifestfile.exists():
        manifest = json.loads(manifestfile.read_text())
        if manifest.get('mode') != 'preliminary_continue_errors' or manifest['source_fingerprints'] != fingerprints():
            raise SystemCollectionError('Code/config changed: refuse mixed-version resume')
        if digest(path/'base_config.json') != manifest['base_config_sha256']:
            raise SystemCollectionError('Frozen base configuration changed')
        for name,h in manifest['design_fingerprints'].items():
            if digest(path/'design'/name) != h:
                raise SystemCollectionError('Frozen design file changed: ' + name)
    else:
        rows = validate_design(original/'design')
        old = json.loads((original/'collection_manifest.json').read_text())
        for name,h in old['design_fingerprints'].items():
            if digest(original/'design'/name) != h:
                raise SystemCollectionError('Original design hash mismatch')
        if (path/'design').exists() or (path/'rows').exists():
            raise SystemCollectionError('Partial initialization retained; no overwrite')
        shutil.copytree(original/'design',path/'design')
        shutil.copy2(original/'base_config.json',path/'base_config.json')
        frozen = path/'source_frozen';frozen.mkdir()
        for p in source_files():
            dest = frozen/p.relative_to(ROOT.parent);dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,dest)
        manifest = dict(mode='preliminary_continue_errors',N=128,D=6,calc_second_order=False,
            planned_per_task=1024,planned_total=3072,original_collection=str(original),
            source_fingerprints=fingerprints(),base_config_sha256=digest(path/'base_config.json'),
            design_fingerprints={p.name:digest(p) for p in (path/'design').iterdir() if p.is_file()},
            input_mapping='Identical original IDs/values/order; no old episode or score imported',
            error_policy='Continue recorded per-row failures with J=null; stop system/integrity failures',
            adoption_status='Preliminary only; no training or direct Sobol with missing J',
            minimum_free_bytes=MIN_FREE_BYTES,headless=True)
        atomic_json(manifestfile,manifest)
    validate_inherited(path)
    return validate_design(path/'design')


def quality_report(collection):
    report = dict(stage='complete_attempts' if all(r.get('state')=='finished' for r in collection.results.values())
                  and len(collection.results)==len(collection.rows) else 'incomplete',tasks={})
    for task in TASKS:
        planned = [r for r in collection.rows if r['task']==task]
        stored = [collection.results[r['sample_id']] for r in planned
                  if collection.results.get(r['sample_id'],{}).get('state')=='finished']
        valid = [r['result']['J'] for r in stored if r['valid_score_row']]
        ik = sum(is_ik(r['result']) for r in stored)
        numerical = sum(r['result']['status']=='numerical_invalid' for r in stored)
        item = dict(planned=len(planned),finished=len(stored),valid=len(valid),
                    valid_fraction=len(valid)/len(planned),zero_J=sum(j==0 for j in valid),
                    ik_errors=ik,numerical_invalid=numerical,
                    other_errors=len(stored)-len(valid)-ik-numerical,
                    other_execution_errors=sum(r['result']['status']=='execution_error' and not is_ik(r['result']) for r in stored),
                    calibration_failures=sum(not r['result'].get('task_executed') for r in stored),
                    direct_sobol_ready=len(valid)==len(planned),
                    score_mean=float(np.mean(valid)) if valid else None,
                    score_std_population=float(np.std(valid)) if valid else None,
                    score_min=min(valid) if valid else None,score_max=max(valid) if valid else None,
                    zero_fraction_among_valid=sum(j==0 for j in valid)/len(valid) if valid else None,
                    histogram_0_to_1_10_bins=np.histogram(valid,bins=np.linspace(0,1,11))[0].tolist(),
                    input_bin_error_distribution={})
        bounds = np.vstack([PROPERTY_BOUNDS,list(ACTION_BOUNDS[task].values())])
        for i,name in enumerate(planned[0]['columns']):
            bins=[]
            for b in range(4):
                records=[r for r in stored if min(3,int(r['sample']['normalized'][i]*4))==b]
                bins.append(dict(lower=float(bounds[i,0]+(bounds[i,1]-bounds[i,0])*b/4),
                                 upper=float(bounds[i,0]+(bounds[i,1]-bounds[i,0])*(b+1)/4),
                                 finished=len(records),valid=sum(r['valid_score_row'] for r in records),
                                 ik_errors=sum(is_ik(r['result']) for r in records),
                                 numerical_invalid=sum(r['result']['status']=='numerical_invalid' for r in records),
                                 other_errors=sum(not r['valid_score_row'] and not is_ik(r['result']) and r['result']['status']!='numerical_invalid' for r in records)))
            item['input_bin_error_distribution'][name]=bins
        report['tasks'][task]=item
    report['recommendation_category']=1 if report['stage']=='complete_attempts' and all(v['direct_sobol_ready'] for v in report['tasks'].values()) else 2
    report['interpretation']='Missing J cannot be deleted, replaced, or imputed for standard direct Sobol. Histograms use valid J only; error-bin associations are descriptive, not causal. Category 1 still requires physical-quality review.'
    atomic_json(collection.path/'quality_report.json',report)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--check-only',action='store_true')
    parser.add_argument('--inherit-completed',type=Path,
                        help='Import finished attempts with original provenance into a separate version; never import running attempts')
    args=parser.parse_args();path=args.output.resolve();path.mkdir(parents=True,exist_ok=True)
    with (path/'collector.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        collection=None
        try:
            if shutil.disk_usage(path).free < MIN_FREE_BYTES:
                raise OSError(28,'Insufficient free disk space')
            rows=prepare(path,args.original)
            if args.inherit_completed:inherit_completed(path,args.inherit_completed,rows)
            collection=PreliminaryCollection(path,rows)
            if args.check_only:
                progress=collection.checkpoint('prepared' if not collection.results else 'resume_checked')
            else:
                progress=collection.run(PreliminaryExecutor(path))
                quality_report(collection)
            print(json.dumps(progress),flush=True)
            return 0
        except BaseException as exc:
            if collection is not None:
                collection.checkpoint('interrupted' if isinstance(exc,KeyboardInterrupt) else 'halted_system_error')
                quality_report(collection)
            with (path/'system_errors.jsonl').open('a') as stream:
                stream.write(json.dumps(dict(error=repr(exc),traceback=traceback.format_exc(),
                    sample_id=getattr(collection,'current_sample_id',None),time_unix=time.time()))+'\n')
            raise


if __name__=='__main__':raise SystemExit(main())
