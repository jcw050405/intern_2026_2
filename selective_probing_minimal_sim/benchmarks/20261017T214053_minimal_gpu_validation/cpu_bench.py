"""Isolated, bounded benchmark of unchanged historical development episodes."""
import argparse
import concurrent.futures as cf
import contextlib
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import resource
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent


def isolated_source(destination):
    destination.mkdir(parents=True, exist_ok=False)
    source = destination / 'minimal_scene'
    shutil.copytree(PROJECT / 'minimal_scene', source,
                    ignore=shutil.ignore_patterns('results', '__pycache__'))
    (destination / 'robot_models').symlink_to(PROJECT / 'robot_models', target_is_directory=True)
    return source


def episode(job):
    group, index, trace = job
    start = time.perf_counter()
    source = isolated_source(HERE / group / f'episode_{index:03d}')
    copy_s = time.perf_counter() - start
    sys.path.insert(0, str(source))
    import mujoco
    import numpy as np
    import piper_integration_probe as probe
    import build_piper_scene as builder
    # A fresh subprocess per episode avoids imported-module paths leaking between jobs.
    output = source / 'results' / 'trace.csv'
    generation = []
    original_build = probe.build_scene
    def timed_build(*args, **kwargs):
        t = time.perf_counter()
        result = original_build(*args, **kwargs)
        generation.append(time.perf_counter() - t)
        return result
    probe.build_scene = timed_build
    controls, states, vertices, distances, contacts, sim_times = [], [], [], [], [], []
    initial = {}
    step_cpu_s = 0.0
    original_step = mujoco.mj_step
    if trace:
        def traced_step(model, data):
            nonlocal step_cpu_s
            if not initial:
                initial.update(qpos=data.qpos.copy(), qvel=data.qvel.copy(),
                               act=data.act.copy(), ctrl=data.ctrl.copy(), time=float(data.time))
            controls.append(data.ctrl.copy())
            t = time.perf_counter()
            original_step(model, data)
            step_cpu_s += time.perf_counter() - t
            if len(controls) % 10 == 0:
                states.append(data.qpos.copy())
                vertices.append(data.flexvert_xpos.copy())
                distances.append(min([c.dist for c in data.contact], default=float('nan')))
                contacts.append(data.ncon)
                sim_times.append(data.time)
            initial['warning_number'] = data.warning.number.copy()
        mujoco.mj_step = traced_step
    cpu_start = resource.getrusage(resource.RUSAGE_SELF)
    t = time.perf_counter()
    with (source.parent / 'episode.log').open('w') as log, contextlib.redirect_stdout(log):
        summary = probe.run(PROJECT / 'robot_models/mujoco_menagerie/agilex_piper',
                            source / 'config/piper_visual_demo.json', output, view=False)
    elapsed = time.perf_counter() - t
    cpu_end = resource.getrusage(resource.RUSAGE_SELF)
    result = {'index': index, 'mujoco': mujoco.__version__, 'python': sys.version,
              'copy_s': copy_s, 'episode_total_s': elapsed, 'generation_s': sum(generation),
              'pre_loop_s': elapsed - summary['wall_seconds'],
              'process_cpu_s': cpu_end.ru_utime + cpu_end.ru_stime - cpu_start.ru_utime - cpu_start.ru_stime,
              'maxrss_kib': cpu_end.ru_maxrss, 'summary': summary,
              'csv_bytes': output.stat().st_size, 'traced': trace}
    if trace:
        save_start = time.perf_counter()
        np.savez(source.parent / 'replay.npz', controls=np.array(controls),
                 qpos=np.array(states), vertices=np.array(vertices),
                 min_dist=np.array(distances), ncon=np.array(contacts), sample_time=np.array(sim_times),
                 initial_qpos=initial['qpos'], initial_qvel=initial['qvel'], initial_act=initial['act'],
                 warning_number=initial['warning_number'])
        result.update(step_calls_s=step_cpu_s, diagnostic_npz_save_s=time.perf_counter()-save_start)
    (source.parent / 'metrics.json').write_text(json.dumps(result, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--label', required=True)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--episodes', type=int, default=12)
    parser.add_argument('--trace', action='store_true')
    args = parser.parse_args()
    group = args.label
    (HERE / group).mkdir(exist_ok=False)
    start_unix = time.time()
    t = time.perf_counter()
    # maxtasksperchild=1 deliberately charges process/import overhead to end-to-end throughput.
    with mp.get_context('spawn').Pool(args.workers, maxtasksperchild=1) as pool:
        results = pool.map(episode, [(group, i, args.trace) for i in range(args.episodes)], chunksize=1)
    total = time.perf_counter()-t
    steps = round(sum(r['summary']['simulated_seconds'] / .001 for r in results))
    report = {'label': group, 'workers': args.workers, 'episodes': args.episodes,
              'start_unix': start_unix, 'end_unix': time.time(),
              'total_wall_s': total, 'aggregate_steps': steps, 'steps_per_s': steps/total,
              'episodes_per_s': args.episodes/total, 'sim_time_per_wall': steps*.001/total,
              'process_cpu_s': sum(r['process_cpu_s'] for r in results), 'results': results}
    (HERE / group / 'aggregate.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({k:v for k,v in report.items() if k != 'results'}), flush=True)


if __name__ == '__main__':
    main()
