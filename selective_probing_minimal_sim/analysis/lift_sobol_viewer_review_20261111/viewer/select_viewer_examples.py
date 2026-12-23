"""Read existing artifacts only; write new review outputs beside this script.

No integration, viewer, calibration, research/source edits, or existing-data writes.
"""
import csv
import json
from pathlib import Path
import shlex
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from minimal_scene.collection_monitor import Collection
import numpy as np
import mujoco

OUT = Path(__file__).resolve().parent
COLLECTION = ROOT / 'data_collection/saltelli_main_20261109T151700Z'
SEED = 20261111
rng = np.random.default_rng(SEED)
c = Collection(COLLECTION)
rejected = []
tie = {sid: float(rng.random()) for sid in sorted(c.by_id)}


def tokens(sid):
    r = c.records[sid]['result']
    return {(k, str(r.get(k))) for k in ('status', 'error_kind', 'termination_phase', 'failure_reason')}


def choose(pool, n, categories=False, force_lowest=False):
    remaining, selected, seen = list(pool), [], set()
    decisions = {}
    while len(selected) < n:
        if force_lowest:
            lowest = min(c.records[s]['result']['J'] for s in remaining)
            eligible = [s for s in remaining if c.records[s]['result']['J'] == lowest]
        else:
            eligible = remaining
        def criteria(sid):
            x = np.array(c.by_id[sid]['normalized'])
            distance = (min(float(np.linalg.norm(x-np.array(c.by_id[s]['normalized']))) for s in selected)
                        if selected else float(np.linalg.norm(x-.5)))
            new = tokens(sid)-seen
            # Prioritize different status/error kinds, then phase/reason; use all
            # six original unit-cube coordinates for continuous maximin diversity.
            novelty = sum({'status': 4, 'error_kind': 2, 'termination_phase': 1, 'failure_reason': 1}[k]
                          for k, v in new) if categories else 0
            return novelty, distance, tie[sid]
        sid = max(eligible, key=criteria)
        rank = criteria(sid)
        remaining.remove(sid)
        try:
            episode = c.verify_replay(sid)
            config = json.loads((COLLECTION/'inputs'/f'{sid}.json').read_text())
            action = json.loads((episode/'action.json').read_text())
            summary = json.loads((episode/'summary.json').read_text())
            s = c.by_id[sid]
            values = dict(zip(s['columns'], s['values']))
            assert all(config['properties'][k] == values[k] for k in s['columns'][:3])
            assert config['actions'][s['task']] == action['action']
            assert all(action['action'][k] == values[k] for k in s['columns'][3:])
            assert summary['task'] == s['task']
            assert summary['status'] == c.records[sid]['result']['status']
            assert summary['J'] == c.records[sid]['result']['episode_J']
            tree = ET.parse(episode/'scene.xml').getroot()
            compiler = tree.find('compiler')
            meshdir = Path(compiler.get('meshdir', '.')) if compiler is not None else Path('.')
            if not meshdir.is_absolute():
                meshdir = episode/meshdir
            assets = [meshdir/item.attrib['file'] for item in tree.findall('./asset/mesh') if 'file' in item.attrib]
            assert all(p.is_file() for p in assets)
            # Compile the saved XML to verify referenced assets and array shapes.
            # Never allocate MjData or call mj_step/mj_forward.
            model = mujoco.MjModel.from_xml_path(str(episode/'scene.xml'))
            with np.load(episode/'trajectory.npz', allow_pickle=False) as a:
                assert a['qpos'].shape[1] == model.nq
                assert a['qvel'].shape[1] == model.nv
                assert a['ctrl'].shape[1] == model.nu
                assert a['vertices'].shape[1] == model.nflexvert
                phases = list(dict.fromkeys(str(v) for v in a['phase']))
                frames = len(a['time_s'])
            verification = dict(collection_verify_replay='PASS', marker_sha256_sizes='PASS', trajectory_crc_dimensions_finite='PASS',
                                input_action_summary_agreement='PASS', mesh_assets_present=len(assets), saved_model_compilation='PASS',
                                trajectory_model_shapes='PASS', frames=frames, phases=phases,
                                model_nq=model.nq, model_nv=model.nv, model_nu=model.nu, model_nflexvert=model.nflexvert)
        except Exception as exc:
            rejected.append(dict(sample_id=sid, reason=f'{type(exc).__name__}: {exc}',
                                 files_present={name:(c.episode(sid)/name).is_file() for name in
                                                ('episode_complete.json','scene.xml','summary.json','trajectory.npz','action.json')}))
            if force_lowest:
                raise RuntimeError('An actual lowest-J candidate is unreplayable; cannot silently substitute') from exc
            continue
        selected.append(sid)
        decisions[sid] = dict(selection_step=len(selected), new_categories=sorted(tokens(sid)-seen),
                              category_novelty=rank[0], normalized_distance=rank[1], verification=verification)
        seen |= tokens(sid)
    return selected, decisions


groups = []
for task, mode, label in [('push','low','Push low J'), ('push','null','Push null J'),
                          ('insertion','zero','Insertion valid J=0'), ('insertion','null','Insertion null J')]:
    all_ids = [s for s in c.by_id if c.by_id[s]['task'] == task]
    if mode == 'null':
        pool = [s for s in all_ids if c.records[s].get('state') == 'finished' and c.records[s]['result']['J'] is None]
    else:
        valid = [s for s in all_ids if c.records[s].get('valid_score_row') is True]
        zero = [s for s in valid if c.records[s]['result']['J'] == 0]
        assert mode != 'low' or not zero, 'Push zero-J exists: change group to zero-J selection'
        pool = valid if mode == 'low' else zero
    prior_rejections = len(rejected)
    ids, decisions = choose(pool, 5, categories=mode != 'low', force_lowest=mode == 'low')
    for rejection in rejected[prior_rejections:]:
        rejection['group'] = label
    entries = []
    for sid in ids:
        info = c.show(sid)
        entries.append(dict(sample_id=sid, episode_path=str(c.episode(sid)), sample=info['sample'],
                            result=info['ledger']['result'], config=info['config'], action=info['action'],
                            summary=info['summary'], **decisions[sid]))
    groups.append(dict(key=f'{task}_{mode}_j', label=label, candidate_count=len(pool),
                       rejected_candidate_count=len(rejected)-prior_rejections, entries=entries))

payload = dict(seed=SEED, collection=str(COLLECTION), scope='read-only existing data; no viewer launched; XML compilation only, no physics',
               method='Exact lowest five Push valid J (ties use maximin); other groups greedy unseen status/error/phase/reason category novelty then 6-D normalized farthest point; initial distance from unit-cube center; seeded ties.',
               limitations='Selection is for qualitative review, not a representative sample or a physical-validity certification. Mesh files exist and compile; their historical content is not authenticated by episode marker.',
               counts={t:c.counts(t) for t in ('push','insertion')}, warnings=c.warnings,
               rejection_count=len(rejected), rejected_candidates=rejected, groups=groups)
(OUT/'viewer_selection.json').write_text(json.dumps(payload, indent=2)+'\n')
flat = []
for group in groups:
    for e in group['entries']:
        p = dict(zip(e['sample']['columns'], e['sample']['values']))
        r = e['result']
        flat.append(dict(group=group['label'], sample_id=e['sample_id'], mass_g=p['mass_kg']*1000,
                         target_keff_N_mm=p['keff_N_mm'], actual_keff_N_mm=r['calibrated_keff_N_mm'], mu_table=p['mu_table'],
                         action_columns=e['sample']['columns'][3:], action_tuple=e['sample']['values'][3:],
                         status=r['status'], J=r['J'], failure_reason=r.get('failure_reason'),
                         error_kind=r.get('error_kind'), error=r.get('error'), termination_phase=r.get('termination_phase'),
                         valid_score_row=c.records[e['sample_id']]['valid_score_row'],
                         episode_path=e['episode_path'], verification=e['verification']))
(OUT/'selected_rows.json').write_text(json.dumps(flat, indent=2)+'\n')
fields = ['group','sample_id','J','status','error_kind','failure_reason','termination_phase','mass_kg','target_keff_N_mm','actual_keff_N_mm','mu_table','actions','normalized','selection_reason','episode_path','replay_check']
with (OUT/'viewer_selection.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    for group in groups:
        for e in group['entries']:
            r=e['result']; s=e['sample']; p=dict(zip(s['columns'],s['values']))
            reason=('actual lowest five valid Push J; exact ascending rank' if group['key']=='push_low_j' else
                    f"category novelty {e['category_novelty']}; normalized farthest-point distance {e['normalized_distance']:.8g}; newly covered {e['new_categories']}")
            writer.writerow(dict(group=group['label'],sample_id=e['sample_id'],J=r['J'],status=r['status'],error_kind=r.get('error_kind'),failure_reason=r.get('failure_reason'),termination_phase=r.get('termination_phase'),mass_kg=p['mass_kg'],target_keff_N_mm=p['keff_N_mm'],actual_keff_N_mm=r.get('calibrated_keff_N_mm'),mu_table=p['mu_table'],actions=json.dumps(e['action']['action']),normalized=json.dumps(s['normalized']),selection_reason=reason,episode_path=e['episode_path'],replay_check='PASS'))
commands=['#!/usr/bin/env bash','set -euo pipefail', '# Manually invoke: bash viewer_commands.sh push_low_j (or another case below).', '# Each saved episode is a separate replay process. Close window to advance; Space pauses, R restarts.', 'case "${1:-}" in']
for group in groups:
    commands += [f"  {group['key']})", '    '+shlex.quote('/home/rllab/selective_probing_sim/.venv/bin/python')+' -B '+shlex.quote(str(ROOT/'minimal_scene/replay_episode.py'))+' \\']
    for i,e in enumerate(group['entries']):
        commands.append('      '+shlex.quote(e['episode_path'])+(' \\' if i<4 else ''))
    commands.append('    ;;')
commands += ['  *) echo "Usage: $0 {push_low_j|push_null_j|insertion_zero_j|insertion_null_j}" >&2; exit 2 ;;','esac']
(OUT/'viewer_commands.sh').write_text('\n'.join(commands)+'\n')
for group in groups:
    print(group['label'],[(e['sample_id'],e['result']['J'],e['result']['status'],e['result']['termination_phase'],e['result'].get('failure_reason')) for e in group['entries']])
print('rejections',rejected)
