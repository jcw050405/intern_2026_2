"""Reproducible aggregation; preserves raw benchmark records."""
from pathlib import Path
import hashlib
import json
import math
import statistics

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
rows = []
util = [json.loads(x) for x in (HERE/'utilization.jsonl').read_text().splitlines()]
for label in ['cpu313_w1_clean','cpu313_w2_clean','cpu313_w4','cpu313_w6']:
    d = json.loads((HERE/label/'aggregate.json').read_text())
    timeline = d if 'start_unix' in d else json.loads((HERE/f'{label}_launcher.json').read_text())
    samples = [x for x in util if timeline['start_unix'] <= x['unix_time'] <= timeline['end_unix']]
    csv_hashes = [hashlib.sha256(Path(x['summary']['csv']).read_bytes()).hexdigest() for x in d['results']]
    row = {k:d[k] for k in ['workers','episodes','total_wall_s','steps_per_s','episodes_per_s','sim_time_per_wall','process_cpu_s']}
    row.update(label=label, mean_episode_s=statistics.mean(x['episode_total_s'] for x in d['results']),
               mean_generation_s=statistics.mean(x['generation_s'] for x in d['results']),
               mean_pre_loop_s=statistics.mean(x['pre_loop_s'] for x in d['results']),
               identical_csv=len(set(csv_hashes))==1,
               mean_system_cpu_busy_percent=statistics.mean(x['cpu_busy_percent'] for x in samples if x['cpu_busy_percent'] is not None) if samples else None,
               utilization_samples=len(samples), estimated_4572_seconds=4572/d['episodes_per_s'])
    rows.append(row)
for row in rows:
    row['speedup_vs_one'] = row['episodes_per_s']/rows[0]['episodes_per_s']
    row['parallel_efficiency'] = row['speedup_vs_one']/row['workers']
reference = np.load(HERE/'cpu313_reference/episode_000/replay.npz')
comparisons = {}
for label in ['cpu316_replay','gpu0_parity']:
    path=HERE/label/'trace.npz'
    if not path.exists(): continue
    d=np.load(path)
    if d['qpos'].shape != reference['qpos'].shape: continue
    v=d['vertices']; rv=reference['vertices']
    comparisons[label] = {
        'finite': bool(np.isfinite(v).all() and np.isfinite(d['qpos']).all()),
        'final_center_mm':(v[-1].mean(axis=0)*1000).tolist(),
        'final_widths_mm':(np.ptp(v[-1],axis=0)*1000).tolist(),
        'min_width_y_mm':float(np.ptp(v[:,:,1],axis=1).min()*1000),
        'max_penetration_mm':float(-np.nanmin(d['min_dist'])*1000),
        'min_vertex_height_above_table_mm':float((v[:,:,2].min()-.35)*1000),
        'peak_contact_count':int(d['ncon'].max()),
        'max_arm_qpos_error_rad':float(np.max(np.abs(d['qpos'][:,:6]-reference['qpos'][:,:6]))),
        'max_gripper_qpos_error_mm':float(np.max(np.abs(d['qpos'][:,6:8]-reference['qpos'][:,6:8]))*1000),
        'max_vertex_error_mm':float(np.max(np.linalg.norm(v-rv,axis=2))*1000),
        'final_center_error_mm':float(np.linalg.norm(v[-1].mean(axis=0)-rv[-1].mean(axis=0))*1000),
    }
original=json.loads((HERE/'original_hashes.json').read_text())
changed=[name for name,digest in original.items() if not (PROJECT/name).exists() or hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()!=digest]
gpu=[]
for label in ['gpu0_parity','gpu0_batch1_warm','gpu0_batch6_warm','gpu0_batch32','dual_gpu0_batch32','dual_gpu1_batch32']:
    p=HERE/label/'report.json'
    if not p.exists():continue
    d=json.loads(p.read_text());t=d['timings']
    samples=[x for x in util if t['start_unix']<=x['unix_time']<=t['end_unix']]
    per_device={}
    for device in [0,1]:
        parsed=[]
        for x in samples:
            for line in x['gpu_csv'].splitlines():
                fields=line.split(',')
                if len(fields)==5 and int(fields[0])==device:
                    parsed.append([float(y) for y in fields[1:]])
        if parsed:
            per_device[str(device)]={'mean_gpu_util_percent':statistics.mean(x[0] for x in parsed),
                                      'peak_gpu_util_percent':max(x[0] for x in parsed),
                                      'peak_total_vram_mib':max(x[1] for x in parsed)}
    gpu.append({'label':label,'batch':d['args']['batch'],'status':d['status'],
                'loop_includes_observation':d['args']['parity'],
                'steps_per_s':d.get('steps_per_s'),'episodes_per_s':d.get('episodes_per_s'),
                'full_process_body_s':t['end_unix']-t['start_unix'],
                'physics_s':t.get('physics_s',t.get('physics_with_observation_s')),
                'all_final_qpos_finite':bool(np.isfinite(d.get('final_qpos_all',[])).all()),
                'overflow_nonzero_worlds':sum(x!=0 for x in d.get('overflow',[])),
                'device_utilization_including_desktop':per_device,
                'estimated_4572_physics_seconds':4572/d['episodes_per_s'] if d.get('episodes_per_s') else None})
all_csv_hashes={hashlib.sha256(Path(x['summary']['csv']).read_bytes()).hexdigest()
                for row in rows for x in json.loads((HERE/row['label']/'aggregate.json').read_text())['results']}
warnings_by_log={p.name:p.read_text().count('RuntimeWarning') for p in HERE.glob('*.log') if 'RuntimeWarning' in p.read_text()}
result={'cpu':rows,'gpu':gpu,'comparisons':comparisons,'all_cpu_csvs_identical':len(all_csv_hashes)==1,
        'runtime_warning_logs':warnings_by_log,'original_files_checked':len(original),'original_files_changed':changed,
        'caveat':'4572 extrapolation applies only to identical 3.5-second developmental compression episodes, not final Lift/Push/Insertion.'}
(HERE/'analysis.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
