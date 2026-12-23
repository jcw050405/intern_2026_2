"""Read-only collection ledger inspection and verified recorded replay (no physics)."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

TASKS = ('lift', 'push', 'insertion')
PROJECT = Path(__file__).resolve().parent.parent
UNITS = {'mass_kg': 'kg', 'keff_N_mm': 'N/mm', 'mu_table': 'dimensionless',
         'grip_force_N': 'N', 'grasp_force_N': 'N', 'height_ratio': 'H',
         'lift_accel_m_s2': 'm/s²', 'push_speed_m_s': 'm/s',
         'lateral_offset_ratio': 'W', 'tilt_deg': 'deg'}


def read_json(path, warnings=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        if warnings is not None:
            warnings.append(f'{path}: {exc}')
        return None


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def process_alive(record):
    """PID alone is insufficient because Linux reuses it."""
    try:
        pid = int(record.get('pid', record.get('worker_pid')))
        fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return fields[0] != 'Z' and str(fields[19]) == str(record.get('start_ticks', record.get('worker_start_ticks')))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False


def completed_at(record):
    for key in ('finished_at_unix', 'completed_at_unix', 'ended_at_unix'):
        value = record.get(key, record.get('result', {}).get(key))
        if isinstance(value, (int, float)) and math.isfinite(value):
            return value
    return None


class Collection:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.warnings = []
        self.manifest = read_json(self.path / 'collection_manifest.json')
        if not isinstance(self.manifest, dict):
            raise ValueError('Collection manifest is missing or invalid')
        self.samples = []
        with (self.path / 'design/samples.jsonl').open() as stream:
            for line in stream:
                if line.strip():
                    self.samples.append(json.loads(line))
        self.by_id = {s['sample_id']: s for s in self.samples}
        if len(self.by_id) != len(self.samples):
            raise ValueError('Duplicate sample IDs')
        self.records = {}
        for sample in self.samples:
            sid = sample['sample_id']
            if Path(sid).name != sid or sample['task'] not in TASKS:
                raise ValueError('Unsafe sample ID or unsupported task')
            file = self.path / 'rows' / (sid + '.json')
            record = read_json(file, self.warnings) if file.exists() else None
            if record is not None and (not isinstance(record, dict) or record.get('sample') != sample):
                self.warnings.append(f'{sid}: ledger/sample mismatch')
                record = None
            self.records[sid] = record or {'sample': sample, 'state': 'pending', 'snapshot_unavailable': file.exists()}

    def episode(self, sid):
        return self.path / 'episodes' / self.by_id[sid]['task'] / sid

    def counts(self, task=None):
        out = dict(planned=0, finished=0, running=0, pending=0, interrupted=0,
                   errors=0, validJ=0, zeroJ=0, nullJ=0)
        for sid, r in self.records.items():
            if task and self.by_id[sid]['task'] != task:
                continue
            out['planned'] += 1
            state = r.get('state', 'pending')
            if state in out:
                out[state] += 1
            if state != 'finished':
                if state == 'interrupted':
                    out['errors'] += 1
                continue
            result = r.get('result', {})
            j = result.get('J')
            if r.get('valid_score_row') is True and isinstance(j, (int, float)) and math.isfinite(j):
                out['validJ'] += 1
            if j is None:
                out['nullJ'] += 1
            elif j == 0:
                out['zeroJ'] += 1
            if result.get('error') or result.get('status') not in ('completed', 'completed_physical_failure'):
                out['errors'] += 1
        return out

    def status(self):
        now = time.time()
        runtime = read_json(self.path / 'runtime.json', self.warnings) or {}
        workers = []
        for file in sorted((self.path / 'worker_status').glob('*.json')):
            worker = read_json(file, self.warnings)
            if worker and not worker.get('ended_at_unix') and worker.get('phase') not in ('finished', 'interrupted', 'failed'):
                workers.append(dict(worker, process_alive=process_alive(worker)))
        timestamps = sorted(t for r in self.records.values() if r.get('state') == 'finished'
                            for t in [completed_at(r)] if t is not None)
        recent = [t for t in timestamps if now - 3600 <= t <= now]
        start = runtime.get('started_at_unix', self.manifest.get('first_started_at_unix'))
        overall_start = self.manifest.get('first_started_at_unix', start)
        rate_start = max(now - 3600, start) if isinstance(start, (int, float)) else now - 3600
        recent = [t for t in recent if t >= rate_start]
        span = now - rate_start
        rate = len(recent) * 3600 / span if recent and span > 0 else None
        counts = self.counts()
        disk = shutil.disk_usage(self.path)
        return dict(collection=str(self.path), counts=counts, tasks={t: self.counts(t) for t in TASKS},
                    manifest_planned=self.manifest.get('planned_total'), runtime=runtime,
                    coordinator_alive=process_alive(runtime), currently_workers=workers,
                    elapsed_seconds=max(0, now-overall_start) if isinstance(overall_start, (int, float)) else None,
                    run_elapsed_seconds=max(0, now-start) if isinstance(start, (int,float)) else None,
                    recent_finished_per_hour=rate, recent_window_seconds=max(0, span),
                    eta_seconds=(counts['planned']-counts['finished'])*3600/rate if rate else None,
                    disk=dict(total_bytes=disk.total, used_bytes=disk.used, free_bytes=disk.free),
                    error_categories=self.error_categories(),
                    eta_caveat='Attempt throughput estimate from recent finished rows; early task mix may not represent remaining tasks.',
                    warnings=self.warnings, note='Valid J does not prove physical accuracy. Null means unknown, never zero.')

    def error_categories(self):
        categories = {}
        for record in self.records.values():
            result = record.get('result', {})
            if record.get('state') not in ('finished', 'interrupted'):
                continue
            category = classify_failure(result)
            if category:
                categories[category] = categories.get(category, 0) + 1
        return categories

    def row(self, sid):
        sample = self.by_id[sid]
        record = self.records[sid]
        result = record.get('result', {})
        values = dict(zip(sample['columns'], sample['values']))
        return dict(sample_id=sid, task=sample['task'], state=record.get('state'),
                    status=result.get('status'), J=result.get('J'), valid_score_row=record.get('valid_score_row', False),
                    mass_g=values.get('mass_kg') * 1000 if values.get('mass_kg') is not None else None,
                    target_keff_N_mm=values.get('keff_N_mm'), actual_keff_N_mm=result.get('calibrated_keff_N_mm'),
                    mu_table=values.get('mu_table'), actions={k: dict(value=values[k], unit=unit(k)) for k in sample['columns'][3:]},
                    wall_seconds=result.get('wall_seconds'), finished_at_unix=completed_at(record),
                    running_elapsed_seconds=max(0, time.time()-record['submitted_at_unix']) if record.get('state') == 'running' and isinstance(record.get('submitted_at_unix'), (int,float)) else None,
                    episode_path=str(self.episode(sid)), snapshot_unavailable=record.get('snapshot_unavailable', False))

    def select(self, task=None, state=None, sid=None, recent=False, limit=None):
        rows = [self.row(s) for s in self.by_id if (not task or self.by_id[s]['task'] == task) and (not sid or s == sid)]
        if state:
            rows = [r for r in rows if (r['status'] == 'completed' if state == 'completed' else
                    r['state'] == 'finished' and not r['valid_score_row'] if state == 'failed' else r['state'] == state)]
        if recent:
            rows.sort(key=lambda r: (r['finished_at_unix'] or -1, r['sample_id']), reverse=True)
        return rows[:limit] if limit else rows

    def show(self, sid):
        episode = self.episode(sid)
        result = self.records[sid].get('result', {})
        return dict(**self.row(sid), sample=self.by_id[sid], ledger=self.records[sid],
                    config=read_json(self.path / 'inputs' / (sid+'.json')),
                    action=read_json(episode / 'action.json'), summary=read_json(episode / 'summary.json'),
                    scene_config=read_json(episode / 'scene_config.json'),
                    actual_properties_and_model={k: v for k, v in result.items() if k.startswith('actual_') or k in ('young_pa','mass_verification','dt','calibrated_keff_N_mm')},
                    failure_classification={k: result.get(k) for k in ('status','error_kind','failure_reason','error','termination_phase')},
                    worker=read_json(self.path/'worker_status'/(sid+'.json')),
                    classified_failure=classify_failure(result),
                    simulated_seconds=result.get('simulated_seconds'), trajectory_present=(episode/'trajectory.npz').is_file())

    def verify_replay(self, sid):
        record = self.records[sid]
        if record.get('state') != 'finished':
            raise ValueError(f'{sid}: replay requires a finished ledger row')
        receipt = read_json(self.path/'worker_results'/(sid+'.json'))
        if not isinstance(receipt, dict) or receipt.get('sample') != self.by_id[sid] or receipt.get('source_fingerprints') != self.manifest.get('source_fingerprints'):
            raise ValueError(f'{sid}: durable receipt input/source mismatch or missing')
        result = dict(receipt.get('result', {}))
        j = result.get('J')
        valid = (result.get('status') in ('completed','completed_physical_failure') and
                 all(result.get(k) is True for k in ('numerically_valid','evaluation_complete','score_valid','input_verified')) and
                 isinstance(j, (int,float)) and math.isfinite(j) and 0 <= j <= 1+1e-12)
        result['episode_J'] = j
        if not valid:
            result['J'] = None
        if result != record.get('result') or valid != record.get('valid_score_row'):
            raise ValueError(f'{sid}: ledger/receipt result mismatch')
        episode = self.episode(sid)
        marker = read_json(episode/'episode_complete.json')
        if not isinstance(marker, dict) or not isinstance(marker.get('files'), dict):
            raise ValueError(f'{sid}: durable episode completion marker missing')
        if marker.get('sample_id') != sid or marker.get('task') != self.by_id[sid]['task'] or marker.get('status') != result.get('status'):
            raise ValueError(f'{sid}: completion marker identity/status mismatch')
        if result.get('episode_complete') != str((episode/'episode_complete.json').relative_to(self.path)):
            raise ValueError(f'{sid}: receipt completion marker path mismatch')
        if marker.get('replayable') is False:
            raise ValueError(f'{sid}: episode explicitly marked non-replayable')
        for name in ('scene.xml','summary.json','trajectory.npz'):
            path = episode/name
            info = marker['files'].get(name, {})
            if not path.is_file() or info.get('size_bytes', info.get('size')) != path.stat().st_size or info.get('sha256') != sha256(path):
                raise ValueError(f'{sid}: completion marker mismatch: {name}')
        validate_trajectory(episode/'trajectory.npz')
        return episode


def classify_failure(result):
    status = result.get('status', '')
    kind = result.get('error_kind', '') or ''
    reason = str(result.get('failure_reason', ''))
    error_text = str(result.get('error', '')).lower()
    if any(text in error_text for text in ('integrity', 'fingerprint', 'frozen input', 'missing replay assets')):
        return 'data_integrity'
    if any(text in error_text for text in ('errno 28', 'no space left on device', 'disk quota exceeded')):
        return 'data_storage'
    if status == 'completed_physical_failure':
        return 'evaluated_physical_failure'
    if status == 'calibration_failed' or kind == 'calibration':
        return 'calibration_failure'
    if status == 'numerical_invalid' or 'numerical' in kind:
        return 'numerical'
    if 'integrity' in kind or 'integrity' in reason:
        return 'data_integrity'
    if 'ik' in kind.lower() or 'ik' in reason.lower():
        return 'IK'
    if result.get('input_verified') is False:
        return 'data_integrity'
    if status in ('physical_stop', 'geometry_blocked'):
        return 'safety_stop'
    if status in ('worker_error','interrupted','interrupted_calibration','interrupted_episode') or 'unexpected' in kind:
        return 'system_or_interruption'
    if status == 'execution_error':
        return 'execution_error'
    return None


def unit(name):
    if name in UNITS:
        return UNITS[name]
    for suffix, value in (('_N','N'),('_m_s2','m/s²'),('_m_s','m/s'),('_deg','deg')):
        if name.endswith(suffix):
            return value
    return 'ratio' if 'ratio' in name else 'unknown (see configuration)'


def validate_trajectory(path):
    """Only replay reads arrays; inspect every ZIP member's CRC before NumPy."""
    import numpy as np
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError('Corrupt trajectory member: '+bad)
    with np.load(path, allow_pickle=False) as arrays:
        required = ('qpos','qvel','ctrl','vertices','time_s','phase')
        if any(key not in arrays for key in required):
            raise ValueError('Trajectory missing required arrays')
        data = {key: arrays[key] for key in required}
        times = data['time_s']
        if times.ndim != 1 or not len(times) or not np.isfinite(times).all() or np.any(np.diff(times) < 0):
            raise ValueError('Invalid trajectory time/frame count')
        for key, array in data.items():
            if array.ndim == 0 or array.shape[0] != len(times):
                raise ValueError('Inconsistent trajectory frame count: '+key)
            if key in ('qpos','qvel','ctrl') and array.ndim != 2:
                raise ValueError('Invalid trajectory dimensions: '+key)
            if key == 'vertices' and (array.ndim != 3 or array.shape[2] != 3):
                raise ValueError('Invalid vertices dimensions')
            if key == 'phase' and (array.ndim != 1 or array.dtype.kind not in 'US'):
                raise ValueError('Invalid phase dimensions/type')
            if key != 'phase' and (array.dtype.kind not in 'fiu' or not np.isfinite(array).all()):
                raise ValueError('Nonfinite/non-numeric trajectory: '+key)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--collection', type=Path)
    p.add_argument('--json', action='store_true')
    sub = p.add_subparsers(dest='command', required=True)
    for name in ('status','list','show','replay'):
        q = sub.add_parser(name)
        q.add_argument('--json', action='store_true', default=argparse.SUPPRESS)
        if name in ('list','replay'):
            q.add_argument('--task', choices=TASKS)
        if name == 'list':
            q.add_argument('--state', choices=('pending','running','completed','failed','finished','interrupted'))
            q.add_argument('--id', dest='sid'); q.add_argument('--recent', action='store_true')
            q.add_argument('--limit', type=int, default=20)
        if name == 'show':
            q.add_argument('sid')
        if name == 'replay':
            q.add_argument('ids', nargs='*'); q.add_argument('--latest', type=int, default=1)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        path = args.collection
        if path is None:
            pointer = PROJECT/'data_collection/LATEST_MAIN_COLLECTION'
            path = Path(pointer.read_text().strip())
            if not path.is_absolute():
                path = PROJECT/path
        collection = Collection(path)
        if args.command == 'status':
            output = collection.status()
        elif args.command == 'list':
            if args.limit < 1:
                raise ValueError('--limit must be positive')
            output = collection.select(args.task, args.state, args.sid, args.recent, args.limit)
        elif args.command == 'show':
            output = collection.show(args.sid)
        else:
            if args.latest < 1 or (args.ids and args.task) or (not args.ids and not args.task):
                raise ValueError('Use replay SID [SID...] or replay --task TASK --latest N')
            ids = args.ids or [r['sample_id'] for r in collection.select(args.task, 'finished', recent=True, limit=args.latest)]
            if not ids:
                raise ValueError('No finished episodes available')
            # Verify the entire queue before opening a viewer.
            episodes = [collection.verify_replay(sid) for sid in ids]
            print('Recorded replay only; extra CPU/RAM is used for validation and viewer. Close window to advance.', file=sys.stderr)
            for episode in episodes:
                subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('replay_episode.py')), str(episode)], check=True)
            return 0
        if args.json:
            print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
        elif args.command == 'list':
            for row in output:
                actions = ', '.join(f'{k}={v["value"]:g}{v["unit"]}' for k,v in row['actions'].items())
                print(f'{row["sample_id"]} {row["state"]}/{row["status"]} m={row["mass_g"]}g k(target/actual)={row["target_keff_N_mm"]}/{row["actual_keff_N_mm"]}N/mm mu={row["mu_table"]} {actions} J={row["J"]} wall={row["wall_seconds"]}s {row["episode_path"]}')
        else:
            print(json.dumps(output, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, ImportError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print(f'collection_monitor: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
