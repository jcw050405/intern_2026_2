"""Prepare a separate current-domain Saltelli design; run only with explicit --run.

One coordinator owns the ledger. Workers write independent episode directories
and durable receipts; full-row failures stay missing, never imputed as zero.
"""
import argparse
import concurrent.futures as cf
import csv
import fcntl
import hashlib
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import resource
import signal
import sys
import time
import traceback

# Set before importing NumPy/MuJoCo in spawned workers as well as coordinator.
for _name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'

import numpy as np
from collect_saltelli import EpisodeExecutor, ROOT, atomic_json, digest
from research_spec import PROPERTY_BOUNDS, ACTION_BOUNDS,validate_fixed_stiffness_probe
from saltelli_design import TASKS, assemble_rows
from push_outcomes import approved_outcome

MIN_FREE_BYTES=10*1024**3
_HASH_CACHE={}


def process_start_ticks(pid):
    """Linux process identity, robust to spaces/parentheses in comm."""
    try:return int(Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19])
    except (OSError,ValueError,IndexError):return None


def request_stop(path, reason='explicit_control_request'):
    atomic_json(Path(path)/'STOP_REQUESTED.json',dict(requested_at_unix=time.time(),requested_by_pid=os.getpid(),reason=reason))


_TERMINAL_STATUSES={'completed','completed_physical_failure','calibration_failed','numerical_invalid','execution_error','physical_stop'}


def write_episode_completion(path, row, result):
    """Seal only known terminal outcomes after executor has closed its outputs."""
    if result.get('status') not in _TERMINAL_STATUSES:return None
    path=Path(path);episode=path/'episodes'/row['task']/row['sample_id']
    episode.mkdir(parents=True,exist_ok=True)
    files={};missing=[]
    for name in ('scene.xml','summary.json','trajectory.npz', *(['push_step_diagnostics.json'] if row['task']=='push' else [])):
        file=episode/name
        if file.is_file():files[name]=dict(sha256=digest(file),size_bytes=file.stat().st_size)
        else:missing.append(name)
    if 'push_step_diagnostics.json' in missing or (missing and result['status'] in ('completed','completed_physical_failure')):
        raise RuntimeError('Missing replay assets for completed episode: '+', '.join(missing))
    marker=episode/'episode_complete.json'
    atomic_json(marker,dict(sample_id=row['sample_id'],task=row['task'],status=result['status'],
        ended_at_unix=result.get('ended_at_unix',time.time()),replayable=not missing,missing_files=missing,files=files))
    return str(marker.relative_to(path))


def validate_episode_completion(path, row, result):
    """Hash sealed outputs once on resume, never trust status or a marker alone."""
    path=Path(path);reference=result.get('episode_complete')
    if result.get('status') not in _TERMINAL_STATUSES:
        if reference:raise RuntimeError('Completion integrity: nonterminal result has a marker')
        return
    expected=Path('episodes')/row['task']/row['sample_id']/'episode_complete.json'
    try:
        if reference!=str(expected):raise ValueError('missing or foreign marker reference')
        marker=json.loads((path/expected).read_text())
        for key,value in [('sample_id',row['sample_id']),('task',row['task']),('status',result['status']),('ended_at_unix',result['ended_at_unix'])]:
            if marker.get(key)!=value:raise ValueError('marker/result mismatch: '+key)
        files={};missing=[]
        for name in ('scene.xml','summary.json','trajectory.npz', *(['push_step_diagnostics.json'] if row['task']=='push' else [])):
            asset=(path/expected).parent/name
            if asset.is_file():files[name]=dict(sha256=digest(asset),size_bytes=asset.stat().st_size)
            else:missing.append(name)
        if marker.get('files')!=files or marker.get('missing_files')!=missing or marker.get('replayable') is not (not missing):
            raise ValueError('sealed files/hash/size mismatch')
        if 'push_step_diagnostics.json' in missing or (missing and result['status'] in ('completed','completed_physical_failure')):
            raise ValueError('completed episode lacks replay assets')
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise RuntimeError('Completion integrity: '+str(exc)) from exc


def _worker_status(path, row, started, phase, **extra):
    target=Path(path)/'worker_status';target.mkdir(exist_ok=True)
    atomic_json(target/(row['sample_id']+'.json'),dict(sample_id=row['sample_id'],worker_pid=os.getpid(),
        worker_start_ticks=process_start_ticks(os.getpid()),started_at_unix=started,phase=phase,**extra))


def fingerprints():
    """Stat-checked hashes: cache file contents only while identity is unchanged."""
    from collect_preliminary import source_files
    result={}
    for p in source_files():
        s=p.stat();identity=(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        old=_HASH_CACHE.get(p)
        if old is None or old[0]!=identity:_HASH_CACHE[p]=(identity,digest(p))
        result[str(p.relative_to(ROOT.parent))]=_HASH_CACHE[p][1]
    return result


def remap_design(original, destination):
    """Reuse original normalized A/B/AB and IDs, never old physical action values."""
    original=Path(original).resolve();destination=Path(destination).resolve()
    if destination==original:raise ValueError('New design must have a separate path')
    old_manifest=json.loads((original/'manifest.json').read_text())
    if digest(original/'samples.jsonl')!=old_manifest['samples_sha256']:raise ValueError('Original sample hash mismatch')
    old_rows=[json.loads(line) for line in (original/'samples.jsonl').read_text().splitlines()]
    if len(old_rows)!=3072:raise ValueError('Original design must contain 3072 rows')
    destination.mkdir(parents=True,exist_ok=False);all_rows=[];manifest={}
    for task in TASKS:
        src=original/(task+'.npz')
        if digest(src)!=old_manifest[task]['npz_sha256']:raise ValueError('Original archive hash mismatch')
        with np.load(src,allow_pickle=False) as a:
            au=a['A_unit'].copy();bu=a['B_unit'].copy();abu=a['AB_unit'].copy()
            old=[r for r in old_rows if r['task']==task]
            if au.shape!=(128,6) or bu.shape!=(128,6) or abu.shape!=(128,6,6):raise ValueError('Original A/B/AB shape mismatch')
            if len(old)!=1024 or not np.array_equal(a['X'],np.array([r['values'] for r in old])):raise ValueError('Original archive/sample mismatch')
            rows=assemble_rows(task,au,bu,old_manifest[task]['seed'])
            for before,after in zip(old,rows):
                for key in ('task','sample_id','row_index','base_index','matrix','swap_index','swap_variable','seed','columns','normalized'):
                    if before[key]!=after[key]:raise ValueError('Original structured row mismatch: '+key)
            expected=np.stack([au.copy() for _ in range(6)],axis=1)
            for j in range(6):expected[:,j,j]=bu[:,j]
            if not np.array_equal(abu,expected):raise ValueError('Original AB exchange mismatch')
        dst=destination/(task+'.npz')
        np.savez_compressed(dst,A_unit=au,B_unit=bu,AB_unit=abu,X=np.array([r['values'] for r in rows]),columns=np.array(rows[0]['columns']))
        manifest[task]=dict(seed=old_manifest[task]['seed'],rows=1024,columns=rows[0]['columns'],
             bounds=[*PROPERTY_BOUNDS.tolist(),*map(list,ACTION_BOUNDS[task].values())],npz_sha256=digest(dst))
        with (destination/(task+'.csv')).open('x',newline='') as stream:
            fields=['sample_id','row_index','base_index','matrix','swap_index','swap_variable','seed',*rows[0]['columns']]
            writer=csv.DictWriter(stream,fields);writer.writeheader()
            for row in rows:writer.writerow({**{k:row[k] for k in fields if k in row},**dict(zip(row['columns'],row['values']))})
        all_rows.extend(rows)
    with (destination/'samples.jsonl').open('x') as stream:
        for row in all_rows:stream.write(json.dumps(row,allow_nan=False)+'\n')
    manifest.update(N=128,D=6,calc_second_order=False,order='per base row: A,AB_0..AB_5,B; AB_i=A with column i from B',
                    distribution='independent uniform input coordinates',generator='explicit remapping of original frozen normalized A/B/AB',
                    original_design=str(original),original_samples_sha256=old_manifest['samples_sha256'],
                    samples_sha256=digest(destination/'samples.jsonl'))
    atomic_json(destination/'manifest.json',manifest)
    return all_rows


def verify_frozen(path):
    path=Path(path);m=json.loads((path/'collection_manifest.json').read_text())
    if m['source_fingerprints']!=fingerprints():raise RuntimeError('Source/config fingerprint changed; mixed-version execution prohibited')
    for name,h in m.get('design_fingerprints',{}).items():
        if digest(path/'design'/name)!=h:raise RuntimeError('Frozen design changed: '+name)
    if m.get('base_config_sha256') and digest(path/'base_config.json')!=m['base_config_sha256']:raise RuntimeError('Frozen base config changed')
    return m


def prepare(path, original):
    path=Path(path).resolve();original=Path(original).resolve()
    path.mkdir(parents=True,exist_ok=True)
    manifest=path/'collection_manifest.json'
    if manifest.exists():
        verify_frozen(path)
    else:
        unexpected=[p.name for p in path.iterdir() if p.name not in ('collector.lock','workers.lock')]
        if unexpected:raise RuntimeError('Partial/unrelated preparation preserved; choose a new output path: '+str(unexpected))
        before=fingerprints();rows=remap_design(original,path/'design')
        shutil.copy2(ROOT/'config/research_b3_b5.json',path/'base_config.json')
        frozen=path/'source_frozen'
        for name in before:
            src=ROOT.parent/name;dst=frozen/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        if before!=fingerprints():raise RuntimeError('Source changed during preparation; output preserved')
        m=dict(mode='parallel_coordinator_v1',N=128,D=6,planned_total=3072,planned_per_task=1024,
               source_fingerprints=before,base_config_sha256=digest(path/'base_config.json'),
               design_fingerprints={p.name:digest(p) for p in (path/'design').iterdir() if p.is_file()},
               original_design=str(original),workers_max=6,worker_threads=1,collection_started=False,
               execution_requires_explicit_run=True,score_version='fixed_initial_end_edges_min_depth_v1',
               cache_policy='exact mass/stiffness key + frozen full-source/base identity; per-key flock; incomplete caches never overwritten',
               resume_policy='reconcile durable worker receipts; preserve interrupted output without automatic duplicate execution',
               bounds={t:{k:list(v) for k,v in ACTION_BOUNDS[t].items()} for t in TASKS})
        atomic_json(manifest,m)
        for name in ('rows','worker_results','row_locks','calibration_locks'):(path/name).mkdir()
    from collect_preliminary import validate_design
    return validate_design(path/'design')


def calibration_call(object_name, stiffness, output, mass_kg,exploratory=False):
    from material_calibration import calibrate
    kwargs={'mass_kg':mass_kg}
    if exploratory:kwargs['exploratory']=True
    return calibrate(object_name,stiffness,output,**kwargs)


def ensure_calibration(path, key, cache_spec):
    """Only the key's first worker calibrates. Other workers reuse its result."""
    path=Path(path);locks=path/'calibration_locks';locks.mkdir(exist_ok=True)
    cache=path/'calibrations'/key;report=cache/'calibration.json'
    identity=path/'calibrations'/(key+'.identity.json')
    with (locks/(key+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        cache.parent.mkdir(exist_ok=True)
        if cache.exists():
            if not report.exists():return dict(status='interrupted_calibration',J=None,error='Incomplete calibration retained; no automatic retry',task_executed=False)
            if not identity.exists() or json.loads(identity.read_text())!=cache_spec:raise RuntimeError('Calibration identity mismatch')
            expected=json.loads((path/'calibration_reuse.json').read_text())['reused_reports'].get(key)
            if expected is None or digest(report)!=expected['source_report_sha256']:
                raise RuntimeError('Reused calibration report integrity mismatch: '+key)
            return dict(status='cached',cache_hit=True,calibration_path=str(report))
        if identity.exists() and json.loads(identity.read_text())!=cache_spec:raise RuntimeError('Calibration identity changed')
        raise RuntimeError('Sealed Push calibration report is missing: '+key)


def normalize_result(result):
    result=dict(result)
    j=result.get('J')
    valid=bool(result.get('status') in ('completed','completed_physical_failure')
        and result.get('numerically_valid') is True and result.get('evaluation_complete') is True
        and result.get('score_valid') is True and result.get('input_verified') is True
        and j is not None and math.isfinite(j) and 0<=j<=1+1e-12)
    result['episode_J']=j
    if not valid:result['J']=None
    return result,valid


def calibration_identity(path, row):
    """Return the exact key and frozen identity used by workers for cache setup."""
    path=Path(path);manifest=verify_frozen(path)
    from research_spec import object_profile
    import mujoco
    base=json.loads((path/'base_config.json').read_text());values=dict(zip(row['columns'],row['values']))
    legacy_spec=dict(object=base['object'],dimensions=object_profile(base['object'])['dimensions_xyz_m'],mass_kg=values['mass_kg'],keff_N_mm=values['keff_N_mm'],
                     calibration_source=digest(ROOT/'material_calibration.py'),mujoco=mujoco.__version__)
    action={k:values[k] for k in row['columns'][3:]}
    if validate_fixed_stiffness_probe(row['task'],values,action,row.get('fixed_stiffness_probe'),row.get('insertion_path_search',{}).get('descent_scale',1.)):
        legacy_spec['fixed_stiffness_probe']=True
    key=hashlib.sha256(json.dumps(legacy_spec,sort_keys=True).encode()).hexdigest()
    identity=dict(**legacy_spec,frozen_source_sha256=hashlib.sha256(json.dumps(manifest['source_fingerprints'],sort_keys=True).encode()).hexdigest(),
                  base_config_sha256=manifest['base_config_sha256'])
    return key,identity


def _execute_worker_impl(path, row):
    """An independent row lease plus shared orphan-worker barrier covers physics."""
    path=Path(path);sid=row['sample_id'];start=time.monotonic();started=time.time()
    with (path/'workers.lock').open('a') as worker_lease,(path/'row_locks'/(sid+'.lock')).open('a') as row_lease:
        fcntl.flock(worker_lease,fcntl.LOCK_SH);fcntl.flock(row_lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        manifest=verify_frozen(path)
        ledger=path/'rows'/(sid+'.json')
        if ledger.exists():
            scheduled=json.loads(ledger.read_text())
            if scheduled.get('state')!='running':raise RuntimeError('Row is no longer scheduled; stale worker must not run')
            if scheduled.get('coordinator_pid',os.getppid())!=os.getppid():raise RuntimeError('Coordinator exited; stale worker must not run')
        receipt=path/'worker_results'/(sid+'.json')
        if receipt.exists():
            saved=json.loads(receipt.read_text())
            if saved['sample']!=row or saved.get('source_fingerprints')!=manifest['source_fingerprints']:raise RuntimeError('Worker receipt belongs to a different input/source')
            validate_episode_completion(path,row,saved['result'])
            return saved['result']
        try:
            _worker_status(path,row,started,'cache')
            key,identity=calibration_identity(path,row)
            cache=ensure_calibration(path,key,identity)
            if cache['status']=='interrupted_calibration':result=cache
            else:
                _worker_status(path,row,started,'episode')
                result=EpisodeExecutor(path)(row)
        except BaseException as exc:
            _worker_status(path,row,started,'error',ended_at_unix=time.time(),error=repr(exc))
            raise
        if verify_frozen(path)['source_fingerprints']!=manifest['source_fingerprints']:raise RuntimeError('Source changed during row')
        result.update(ended_at_unix=time.time(),wall_seconds=time.monotonic()-start,worker_pid=os.getpid(),cache_hit=cache.get('cache_hit'),
                      calibration_wall_seconds=cache.get('calibration_wall_seconds',0.),
                      worker_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      children_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                      thread_environment={name:os.environ[name] for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')})
        marker=write_episode_completion(path,row,result)
        if marker is not None:result['episode_complete']=marker
        atomic_json(receipt,dict(sample=row,result=result,source_fingerprints=manifest['source_fingerprints']))
        _worker_status(path,row,started,'finished',ended_at_unix=result['ended_at_unix'])
        return result


def execute_worker(path, row):
    """Report errors from leases, verification, hashing and receipt writes too."""
    started=time.time()
    try:return _execute_worker_impl(path,row)
    except BaseException as exc:
        _worker_status(path,row,started,'error',ended_at_unix=time.time(),error=repr(exc))
        raise


def _checkpoint(path, rows, records, phase, submitted):
    counts=dict(planned=len(rows),pending=0,running=0,finished=0,interrupted=0,valid=0,failed=0)
    for row in rows:
        r=records.get(row['sample_id']);state=r.get('state') if r else 'pending'
        counts[state]+=1
        if state=='finished':counts['valid' if r['valid_score_row'] else 'failed']+=1
    ready=counts['valid']==len(rows)
    report=dict(phase=phase,counts=counts,sobol_ready=ready,mlp_dataset_complete=ready,
                submitted_this_run=submitted,unscored_rows_are_missing_never_zero=True)
    atomic_json(path/'progress.json',report)
    tmp=path/'results.csv.tmp'
    with tmp.open('w',newline='') as stream:
        fields=['sample_id','task','state','status','J','valid_score_row','wall_seconds','worker_pid','ended_at_unix','error']
        writer=csv.DictWriter(stream,fields);writer.writeheader()
        for row in rows:
            r=records.get(row['sample_id'],{});result=r.get('result',{})
            writer.writerow(dict(sample_id=row['sample_id'],task=row['task'],state=r.get('state','pending'),status=result.get('status'),
                J=result.get('J'),valid_score_row=r.get('valid_score_row',False),wall_seconds=result.get('wall_seconds'),worker_pid=result.get('worker_pid'),ended_at_unix=result.get('ended_at_unix'),error=result.get('error')))
        stream.flush();os.fsync(stream.fileno())
    os.replace(tmp,path/'results.csv');return report


def _run_coordinator(path, rows, workers=6, limit=None, worker_fn=execute_worker, estimated_episode_bytes=64*1024**2, heartbeat=None):
    """Coordinator lock must be held by caller. No running row is silently rerun."""
    path=Path(path)
    if not 1<=workers<=6:raise ValueError('Worker count must be between 1 and 6')
    if limit is not None and limit<1:raise ValueError('Limit must be positive')
    if estimated_episode_bytes<1:raise ValueError('Positive disk estimate required')
    verify_frozen(path)
    # A dead coordinator can leave workers alive. Refuse overlap until they exit.
    with (path/'workers.lock').open('a') as barrier:
        try:fcntl.flock(barrier,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('Previous workers still active; wait for their exit before resume')
    records={};expected={r['sample_id']:r for r in rows}
    if len(expected)!=len(rows):raise ValueError('Duplicate sample IDs')
    for file in (path/'rows').glob('*.json'):
        if heartbeat:heartbeat('reconciling')
        r=json.loads(file.read_text());sid=file.stem
        if sid not in expected or r['sample']!=expected[sid]:raise RuntimeError('Foreign/mutated ledger row')
        if r['state'] not in ('pending','running','interrupted','finished'):raise RuntimeError('Invalid ledger state')
        if r['state']=='finished':
            normalized,valid=normalize_result(r['result'])
            if r.get('valid_score_row') is not valid or normalized.get('J')!=r['result'].get('J'):
                raise RuntimeError('Corrupt finished score/validity flags')
            receipt=path/'worker_results'/(sid+'.json')
            if receipt.exists():
                saved=json.loads(receipt.read_text())
                expected_fingerprints=json.loads((path/'collection_manifest.json').read_text())['source_fingerprints']
                if saved['sample']!=r['sample'] or saved.get('source_fingerprints')!=expected_fingerprints:
                    raise RuntimeError('Finished receipt fingerprint/input mismatch')
                if worker_fn is execute_worker:validate_episode_completion(path,r['sample'],saved['result'])
                expected_result,expected_valid=normalize_result(saved['result'])
                if expected_result!=r['result'] or expected_valid!=valid:raise RuntimeError('Finished ledger does not match durable receipt')
            elif worker_fn is execute_worker:
                raise RuntimeError('Finished row is missing its durable worker receipt')
        if r['state'] in ('running','interrupted'):
            receipt=path/'worker_results'/(sid+'.json')
            if receipt.exists():
                saved=json.loads(receipt.read_text())
                if saved['sample']!=r['sample'] or saved.get('source_fingerprints')!=json.loads((path/'collection_manifest.json').read_text())['source_fingerprints']:raise RuntimeError('Receipt fingerprint/input mismatch')
                if worker_fn is execute_worker:validate_episode_completion(path,r['sample'],saved['result'])
                result,valid=normalize_result(saved['result'])
                state='interrupted' if result['status'] in ('interrupted_calibration','interrupted_episode') else 'finished'
                r.update(state=state,result=result,valid_score_row=valid,recovered_from_receipt=True,ended_at_unix=result.get('ended_at_unix',time.time()))
            else:
                # A worker exception can already carry the original traceback.
                # Preserve it across resume rather than replacing it with a
                # generic interruption message.
                r.update(state='interrupted',valid_score_row=False)
                r.setdefault('result',dict(status='interrupted',J=None,error='No durable completion receipt; raw output preserved; explicit recovery required'))
                r.setdefault('interruption',dict(reason='No durable completion receipt; explicit recovery required',recorded_at_unix=time.time()))
            atomic_json(file,r)
        records[sid]=r
    for sid,record in records.items():
        if record['state']=='finished' and not approved_outcome(record['result'],valid_score=record['valid_score_row']):
            print('COLLECTION HALTED: review unexpected outcome for '+sid,flush=True)
            return _checkpoint(path,rows,records,'halted_system_error',0)
        if record['state']=='interrupted' and record['result']['status'] in ('interrupted_calibration','interrupted_episode','worker_error'):
            print('COLLECTION HALTED: review interrupted worker for '+sid,flush=True)
            return _checkpoint(path,rows,records,'halted_system_error',0)
    pending=[r for r in rows if records.get(r['sample_id'],{}).get('state','pending')=='pending']
    if limit is not None:pending=pending[:limit]
    required=MIN_FREE_BYTES+max(1,len(pending))*estimated_episode_bytes
    if pending and shutil.disk_usage(path).free<required:raise OSError(28,f'Projected outputs + 10GiB reserve require {required} free bytes')
    if pending:
        manifest=json.loads((path/'collection_manifest.json').read_text())
        manifest['collection_started']=True
        manifest.setdefault('first_started_at_unix',time.time())
        atomic_json(path/'collection_manifest.json',manifest)
    submitted=0;phase='complete' if not pending else 'running';iterator=iter(pending);futures={};stop=False
    context=mp.get_context('spawn')
    with cf.ProcessPoolExecutor(max_workers=workers,mp_context=context) as pool:
        def submit_next():
            nonlocal submitted
            if stop or (path/'STOP_REQUESTED.json').exists():return False
            try:row=next(iterator)
            except StopIteration:return False
            verify_frozen(path)
            if shutil.disk_usage(path).free<MIN_FREE_BYTES+workers*estimated_episode_bytes:raise OSError(28,'Insufficient output reserve; stop before next row')
            sid=row['sample_id'];record=dict(sample=row,state='running',valid_score_row=False,submitted_at_unix=time.time(),coordinator_pid=os.getpid())
            atomic_json(path/'rows'/(sid+'.json'),record);records[sid]=record
            futures[pool.submit(worker_fn,str(path),row)]=row;submitted+=1;return True
        try:
            for _ in range(min(workers,len(pending))):submit_next()
            _checkpoint(path,rows,records,phase,submitted)
            while futures:
                if heartbeat:heartbeat('draining' if (path/'STOP_REQUESTED.json').exists() else 'running')
                done,_=cf.wait(futures,timeout=1,return_when=cf.FIRST_COMPLETED)
                if not done:continue
                for future in done:
                    row=futures.pop(future);sid=row['sample_id']
                    try:raw=future.result()
                    except Exception as exc:
                        raw=dict(status='worker_error',J=None,error=repr(exc),traceback=traceback.format_exc());stop=True
                    raw.setdefault('ended_at_unix',time.time())
                    result,valid=normalize_result(raw)
                    # No receipt exists when a worker raises before returning.
                    # Keep that row interrupted so remaining pending IDs can
                    # safely resume without pretending it is a finished row.
                    state='interrupted' if result.get('status') in ('worker_error','interrupted_calibration','interrupted_episode') else 'finished'
                    records[sid].update(state=state,result=result,valid_score_row=valid,ended_at_unix=result['ended_at_unix'])
                    atomic_json(path/'rows'/(sid+'.json'),records[sid]);_checkpoint(path,rows,records,'running',submitted)
                    if not approved_outcome(result,valid_score=valid):
                        print('COLLECTION HALTED: unexpected outcome for '+sid+': '+str(result.get('status'))+' '+str(result.get('failure_reason') or result.get('error')),flush=True)
                        stop=True
                # Inspect all completions before scheduling replacements: a fatal
                # result in the same batch must prevent every new submission.
                if not stop:
                    for _ in done:
                        if not submit_next():break
            phase='halted_system_error' if stop else 'stopped_by_request' if (path/'STOP_REQUESTED.json').exists() else ('limited' if any(records.get(row['sample_id'],{}).get('state','pending')=='pending' for row in rows) else 'attempts_finished')
        except BaseException:
            # Stop scheduling and drain already submitted workers. Their durable
            # receipts allow resume even if a second signal terminates parent.
            _checkpoint(path,rows,records,'interrupted_coordinator',submitted)
            raise
    return _checkpoint(path,rows,records,phase,submitted)


def run_coordinator(path, rows, workers=6, limit=None, worker_fn=execute_worker, estimated_episode_bytes=64*1024**2):
    """Own the exclusive coordinator lock for the entire scheduling lifetime."""
    path=Path(path)
    with (path/'collector.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        runtime=dict(pid=os.getpid(),start_ticks=process_start_ticks(os.getpid()),started_at_unix=time.time(),workers=workers)
        last=[0.]
        def heartbeat(state, force=False):
            now=time.time()
            if force or now-last[0]>=5:
                runtime.update(state=state,heartbeat_at_unix=now)
                atomic_json(path/'runtime.json',runtime);last[0]=now
        previous={}
        if __import__('threading').current_thread() is __import__('threading').main_thread():
            for sig in (signal.SIGTERM,signal.SIGINT):
                previous[sig]=signal.getsignal(sig)
                signal.signal(sig,lambda number,frame:request_stop(path,'signal_'+str(number)))
        heartbeat('starting',True)
        try:
            result=_run_coordinator(path,rows,workers,limit,worker_fn,estimated_episode_bytes,heartbeat)
            runtime['ended_at_unix']=time.time();heartbeat(result['phase'],True)
            return result
        except BaseException as exc:
            runtime.update(ended_at_unix=time.time(),error=repr(exc));heartbeat('interrupted_coordinator',True)
            raise
        finally:
            for sig,handler in previous.items():signal.signal(sig,handler)


prepare_collection=prepare


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--original-design',type=Path,required=True)
    p.add_argument('--workers',type=int,default=6);p.add_argument('--run',action='store_true');p.add_argument('--limit',type=int)
    p.add_argument('--estimated-episode-mib',type=float,default=64.)
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    with (out/'collector.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        rows=prepare(out,args.original_design)
        if not args.run:
            print(json.dumps(dict(status='prepared_only',planned_rows=len(rows),workers=args.workers,collection_started=False,output=str(out))));return 0
    result=run_coordinator(out,rows,args.workers,args.limit,estimated_episode_bytes=int(args.estimated_episode_mib*1024**2))
    print(json.dumps(result));return 0 if result['sobol_ready'] else 2

if __name__=='__main__':raise SystemExit(main())
