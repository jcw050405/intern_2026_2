"""Explicit detached start/resume and cooperative stop for a frozen collection."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from collect_parallel import atomic_json, process_start_ticks, request_stop, verify_frozen


def runtime_identity_matches(collection, runtime):
    """A PID is active only if birth time AND intended command both match."""
    try:
        pid=int(runtime['pid']);ticks=int(runtime['start_ticks'])
        if process_start_ticks(pid)!=ticks:return False
        args=Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        args=[os.fsdecode(arg) for arg in args if arg]
        script=str(Path(__file__).with_name('collect_parallel.py').resolve())
        if script not in args:return False
        index=args.index('--output')
        return Path(args[index+1]).resolve()==Path(collection).resolve()
    except (OSError,KeyError,ValueError,IndexError,TypeError):return False


def read_runtime(collection):
    try:return json.loads((Path(collection)/'runtime.json').read_text())
    except FileNotFoundError:return {}


def assert_inactive(collection):
    collection=Path(collection)
    runtime=read_runtime(collection)
    if runtime_identity_matches(collection,runtime):raise RuntimeError('Collector process is already active')
    # Locks are authoritative even while a new process has not published runtime,
    # and the shared worker lease prevents overlap with orphaned workers.
    for filename in ('collector.lock','workers.lock'):
        with (collection/filename).open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RuntimeError('Collection still active: '+filename) from None


def launch(collection, workers=6, resume=False, limit=None, estimated_episode_mib=64., startup_timeout=15.):
    collection=Path(collection).resolve()
    if not 1<=workers<=6:raise ValueError('Worker count must be between 1 and 6')
    if limit is not None and limit<1:raise ValueError('Limit must be positive')
    if not estimated_episode_mib>0:raise ValueError('Positive disk estimate required')
    if not (collection/'collection_manifest.json').is_file():raise RuntimeError('Prepare collection first; no frozen manifest exists')
    with (collection/'launcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert_inactive(collection)
        manifest=verify_frozen(collection)
        original=Path(manifest['original_design']).resolve()
        if not (original/'manifest.json').is_file():raise RuntimeError('Original design manifest is missing')
        stop=collection/'STOP_REQUESTED.json'
        if stop.exists():
            if not resume:raise RuntimeError('Stop request retained; use resume to explicitly clear it')
            stop.unlink()
        command=[sys.executable,'-B',str(Path(__file__).with_name('collect_parallel.py').resolve()),
                 '--output',str(collection),'--original-design',str(original),'--workers',str(workers),
                 '--estimated-episode-mib',str(estimated_episode_mib),'--run']
        if limit is not None:command.extend(['--limit',str(limit)])
        with (collection/'collector.log').open('ab',buffering=0) as log:
            child=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                                   start_new_session=True,close_fds=True,cwd=str(Path(__file__).resolve().parent.parent))
        deadline=time.monotonic()+startup_timeout
        while time.monotonic()<deadline:
            runtime=read_runtime(collection)
            if runtime.get('pid')==child.pid and runtime.get('start_ticks') is not None:
                # A rapidly finished child may already be gone; runtime is written
                # only after the child acquired the exclusive coordinator lease.
                if runtime_identity_matches(collection,runtime) or (child.poll() is not None and runtime.get('ended_at_unix')):
                    report=dict(action='resumed' if resume else 'started',pid=child.pid,
                                start_ticks=runtime['start_ticks'],stable_pid=True,collection=str(collection),
                                state=runtime['state'],log=str(collection/'collector.log'))
                    atomic_json(collection/'last_launch.json',dict(**report,launched_at_unix=time.time()))
                    return report
            code=child.poll()
            if code is not None:raise RuntimeError(f'Collector exited before startup confirmation ({code}); inspect {collection/"collector.log"}')
            time.sleep(.1)
        raise RuntimeError(f'Collector startup not confirmed; inspect {collection/"collector.log"} and runtime.json before retrying')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('start','resume','stop','status'))
    parser.add_argument('--collection',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--limit',type=int)
    parser.add_argument('--estimated-episode-mib',type=float,default=64.)
    args=parser.parse_args();collection=args.collection.resolve()
    if args.action in ('start','resume'):
        report=launch(collection,args.workers,args.action=='resume',args.limit,args.estimated_episode_mib)
    elif args.action=='stop':
        if not (collection/'collection_manifest.json').is_file():raise RuntimeError('Unknown collection')
        request_stop(collection)
        report=dict(action='stop_requested',collection=str(collection),runtime=read_runtime(collection))
    else:
        runtime=read_runtime(collection)
        report=dict(collection=str(collection),active=runtime_identity_matches(collection,runtime),runtime=runtime,
                    stop_requested=(collection/'STOP_REQUESTED.json').exists())
    print(json.dumps(report));return 0


if __name__=='__main__':raise SystemExit(main())
