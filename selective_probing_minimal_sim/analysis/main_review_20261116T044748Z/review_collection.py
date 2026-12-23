"""Read-only frozen data analysis. No MuJoCo/simulator import or execution.

Run with the simulation venv Python -B from the project root.
Writes new artifacts only beside this script; refuses to overwrite them.
"""
from pathlib import Path
import collections, csv, hashlib, json, platform, shutil, sys, time
import xml.etree.ElementTree as ET
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'data_collection/saltelli_main_20261115T052708Z'
SEED, RESAMPLES = 20261116, 20000
sys.path.insert(0, str(ROOT / 'minimal_scene'))
from collection_monitor import Collection


def write(name, obj):
    with (OUT / name).open('x') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)


def snapshot():
    return {str(p.relative_to(SOURCE)): [p.stat().st_size, p.stat().st_mtime_ns]
            for p in SOURCE.rglob('*') if p.is_file()}


consumed = {}


def read(rel):
    path = SOURCE / rel
    raw = path.read_bytes()
    consumed[str(rel)] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


before = snapshot()
write('collection_metadata_before.json', before)
c = Collection(SOURCE)
status = c.status()
assert not status['coordinator_alive'] and not status['currently_workers']
assert status['runtime']['state'] == 'stopped_by_request'
assert (SOURCE / 'STOP_REQUESTED.json').is_file()
assert not status['counts']['running'] and not status['counts']['interrupted']
write('stopped_collection_status.json', status)
manifest = read('collection_manifest.json')
design = read('design/manifest.json')
assert (design['D'], design['N'], design['calc_second_order']) == (6, 128, False)
assert sha(SOURCE/'design/samples.jsonl') == design['samples_sha256']
for name, h in manifest['design_fingerprints'].items():
    assert sha(SOURCE/'design'/name) == h, name
assert sha(SOURCE/'base_config.json') == manifest['base_config_sha256']
for rel, h in manifest['source_fingerprints'].items():
    assert sha(SOURCE/'source_frozen'/rel) == h, rel
    assert sha(ROOT/rel) == h, ('current code differs', rel)

samples = [json.loads(s) for s in (SOURCE/'design/samples.jsonl').read_text().splitlines()]
assert len(samples) == len({r['sample_id'] for r in samples}) == 3072
for task in ('lift', 'push', 'insertion'):
    rows = [r for r in samples if r['task'] == task]
    assert len(rows) == 1024
    with np.load(SOURCE/'design'/(task+'.npz'), allow_pickle=False) as z:
        a, b, ab, x = [z[k].copy() for k in ('A_unit', 'B_unit', 'AB_unit', 'X')]
        assert a.shape == b.shape == (128, 6) and ab.shape == (128, 6, 6)
        assert np.array_equal(x, np.array([r['values'] for r in rows]))
        assert z['columns'].tolist() == rows[0]['columns']
    bounds = np.array(design[task]['bounds'])
    for index, r in enumerate(rows):
        i, j = divmod(index, 8)
        assert r['sample_id'] == f'{task}_{index:04d}'
        assert r['row_index'] == index and r['base_index'] == i
        assert r['seed'] == design[task]['seed']
        assert r['matrix'] == ('A' if j == 0 else 'B' if j == 7 else 'AB')
        assert r['swap_index'] == (j-1 if 1 <= j <= 6 else None)
        u = (b[i] if j == 7 else a[i]).copy()
        if 1 <= j <= 6:
            u[j-1] = b[i,j-1]
            assert np.array_equal(u, ab[i,j-1])
            assert r['swap_variable'] == r['columns'][j-1]
        assert np.array_equal(u, r['normalized'])
        np.testing.assert_allclose(r['values'], bounds[:,0]+u*(bounds[:,1]-bounds[:,0]), rtol=0, atol=1e-15)

csv_scores = {r['sample_id']: r for r in csv.DictReader((SOURCE/'results.csv').open())}
records, exported = [], []
for r in samples:
    sid, task = r['sample_id'], r['task']
    if c.records[sid]['state'] != 'finished':
        assert task == 'insertion' and c.records[sid]['state'] == 'pending'
        continue
    ledger = read(f'rows/{sid}.json')
    receipt = read(f'worker_results/{sid}.json')
    cfg = read(f'inputs/{sid}.json')
    ep = Path('episodes')/task/sid
    summary, action = read(ep/'summary.json'), read(ep/'action.json')
    marker = read(ep/'episode_complete.json')
    cal = read(ep/'calibration.json')
    result = ledger['result']
    assert ledger['sample'] == receipt['sample'] == r
    assert receipt['source_fingerprints'] == manifest['source_fingerprints']
    assert result['J'] == summary['J'] == receipt['result']['J']
    assert summary['status'] == result['status'] == marker['status']
    assert marker['sample_id'] == sid and marker['task'] == task
    assert marker['files']['summary.json']['sha256'] == consumed[str(ep/'summary.json')]
    assert result['input_verified'] is True
    assert cal['status'] == 'virtual_calibrated'
    assert cal['keff_N_mm'] == result['calibrated_keff_N_mm']
    assert cal['target_keff_N_mm'] == r['values'][1]
    for key, value in zip(r['columns'][:3],r['values'][:3]):
        assert cfg['properties'][key] == value
    for key, value in zip(r['columns'][3:],r['values'][3:]):
        assert cfg['actions'][task][key] == action['action'][key] == value
    j = result['J']
    assert (csv_scores[sid]['J'] == '' if j is None else float(csv_scores[sid]['J']) == j)
    if j is not None:
        assert ledger['valid_score_row'] is True and 0 <= j <= 1 and np.isfinite(j)
        assert all(result[k] is True for k in ('numerically_valid','evaluation_complete','score_valid','input_verified'))
        assert all(summary[k] is True for k in ('numerically_valid','evaluation_complete','score_valid'))
    else:
        assert ledger['valid_score_row'] is False
    if task == 'insertion':
        assert cfg['execution']['insertion_lift_m'] == .078
        assert cfg['execution']['insertion_descent_scale'] == summary['requested_descent_scale'] == .6
        if 'insertion_descent' in summary:
            plan = summary['insertion_descent']
            assert plan['requested_scale'] == .6
            assert plan['commanded_signed_descent_m'] == plan['baseline_signed_descent_m']*.6
    records.append(dict(sample=r,result=result,summary=summary,episode=ep))
    exported.append(dict(sample_id=sid, task=task, **dict(zip(r['columns'],r['values'])),
        actual_keff_N_mm=cal['keff_N_mm'], J=j, status=result['status'], error_kind=result.get('error_kind'),
        failure_reason=result.get('failure_reason'), phase=result.get('termination_phase'),
        episode_path=str(SOURCE/ep)))
write('all_finished_inputs_results.json', exported)

# Exact structured Lift scores, including every zero; no imputation/substitution.
lift = [r for r in records if r['sample']['task'] == 'lift']
assert len(lift) == 1024 and all(r['result']['J'] is not None for r in lift)
y = np.array([r['result']['J'] for r in lift])
center = float(y.mean())
blocks = (y-center).reshape(128,8)
a, b, ab = blocks[:,0], blocks[:,7], blocks[:,1:7]
var = float(np.var(np.r_[a,b], ddof=0))
assert var > 0
s1 = np.mean(b[:,None]*(ab-a[:,None]), axis=0)/var
st = .5*np.mean((a[:,None]-ab)**2, axis=0)/var
for j in range(6):
    assert np.isclose(s1[j],sum(float(bb)*(float(z)-float(aa)) for aa,bb,z in zip(a,b,ab[:,j]))/128/var)
    assert np.isclose(st[j],sum((float(aa)-float(z))**2 for aa,z in zip(a,ab[:,j]))/256/var)
rng = np.random.default_rng(SEED)
indices = rng.integers(0,128,size=(RESAMPLES,128))
av,bv,abv = a[indices], b[indices], ab[indices]
vars_ = np.var(np.concatenate((av,bv),axis=1),axis=1,ddof=0)
assert np.all(vars_>0)
boot_s1 = np.mean(bv[:,:,None]*(abv-av[:,:,None]),axis=1)/vars_[:,None]
boot_st = .5*np.mean((av[:,:,None]-abv)**2,axis=1)/vars_[:,None]
s1lo,s1hi = np.quantile(boot_s1,[.025,.975],axis=0)
stlo,sthi = np.quantile(boot_st,[.025,.975],axis=0)
columns = lift[0]['sample']['columns']
estimates = [dict(variable=k,S1=float(s1[j]),S1_CI95=[float(s1lo[j]),float(s1hi[j])],
    ST=float(st[j]),ST_CI95=[float(stlo[j]),float(sthi[j])]) for j,k in enumerate(columns)]
rank = np.argsort(-st[:3])
sobol = dict(collection=str(SOURCE),D=6,N=128,calc_second_order=False,valid_scores=1024,
    bootstrap_seed=SEED,bootstrap_resamples=RESAMPLES,design_seed=design['lift']['seed'],
    estimator_S1='Saltelli: mean(Y_B*(Y_AB_i-Y_A))/var(concat(Y_A,Y_B),ddof=0)',
    estimator_ST='Jansen: mean((Y_A-Y_AB_i)^2)/(2*var(concat(Y_A,Y_B),ddof=0))',
    centering='All 1024 scores centered by their observed mean once before both estimation and resampling; shared scaling cancels.',
    CI_method='Pointwise percentile 95% bootstrap of 128 complete A/AB_0..AB_5/B blocks, 20000 draws; no index clipping.',
    uncertainty_note='Finite-design bootstrap approximation, not simultaneous coverage or real-world validity; negative S1 estimates allowed.',
    estimates=estimates,property_ST_rank=[columns[j] for j in rank],C2_property=columns[rank[0]],
    property_top1_bootstrap_fraction={columns[j]:float(np.mean(np.argmax(boot_st[:,:3],axis=1)==j)) for j in range(3)},
    score_counts=dict(one=int(sum(y==1)),zero=int(sum(y==0)),partial=int(sum((y>0)&(y<1)))),
    software=dict(python=platform.python_version(),numpy=np.__version__))
write('lift_sobol.json',sobol)
with (OUT/'lift_sobol.csv').open('x',newline='') as f:
    w=csv.writer(f);w.writerow(['variable','S1','S1_low95','S1_high95','ST','ST_low95','ST_high95'])
    for v in estimates:w.writerow([v['variable'],v['S1'],*v['S1_CI95'],v['ST'],*v['ST_CI95']])
with (OUT/'lift_inputs_scores.csv').open('x',newline='') as f:
    data=[r for r in exported if r['task']=='lift'];w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
np.savez_compressed(OUT/'lift_bootstrap.npz',Y=y,S1=s1,ST=st,S1_bootstrap=boot_s1,ST_bootstrap=boot_st,bootstrap_block_indices=indices)


def error_class(rec):
    r=rec['result'];reason=r.get('failure_reason') or ''
    if r.get('status')=='execution_error' and (r.get('error_kind')=='ik' or 'IK' in (r.get('error') or '')):return 'IK'
    if r.get('status')=='numerical_invalid':return 'numerical_invalid'
    if reason in ('robot_environment_contact','release_not_observed'):return reason
    return 'other'


push_null = [r for r in records if r['sample']['task']=='push' and r['result']['J'] is None]
errors={}
for kind in ('IK','numerical_invalid','robot_environment_contact','release_not_observed','other'):
    chosen=[r for r in push_null if error_class(r)==kind]
    errors[kind]=dict(count=len(chosen),phases=dict(collections.Counter(r['result'].get('termination_phase') for r in chosen)),
        reasons=dict(collections.Counter(r['result'].get('failure_reason') or r['result'].get('error') or 'unknown' for r in chosen)),
        sample_ids=[r['sample']['sample_id'] for r in chosen])
write('push_null_classification.json',errors)
null_ids={r['sample']['sample_id'] for r in push_null}
push_samples=[s for s in samples if s['task']=='push']
write('push_missing_block_structure.json',dict(missing=len(null_ids),
    fully_valid_base_blocks=sum(all(s['sample_id'] not in null_ids for s in push_samples[i:i+8]) for i in range(0,1024,8)),
    affected_base_blocks=sum(any(s['sample_id'] in null_ids for s in push_samples[i:i+8]) for i in range(0,1024,8)),
    sobol_computed=False))


def category(rec):
    j=rec['result']['J']
    return 'null' if j is None else 'one' if j==1 else 'zero' if j==0 else 'partial'


def diverse(candidates):
    if not candidates:return []
    u=np.array([r['sample']['normalized'] for r in candidates])
    centroid=u.mean(axis=0)
    first=int(np.argmax(np.sum((u-centroid)**2,axis=1)))
    order=[first]
    distances=np.sum((u-u[first])**2,axis=1)
    distances[first]=-np.inf
    while len(order)<len(candidates):
        j=int(np.argmax(distances))
        order.append(j)
        distances=np.minimum(distances,np.sum((u-u[j])**2,axis=1))
        distances[order]=-np.inf
    return [candidates[i] for i in order]


selected,groups,skipped=[],{},[]
for task in ('lift','push','insertion'):
    groups[task]={}
    for group in ('one','zero','partial','null'):
        candidates=[r for r in records if r['sample']['task']==task and category(r)==group]
        ordered=diverse(candidates)
        if group=='null':
            # Cover different observed failure mechanisms before remaining geometry diversity.
            buckets=collections.defaultdict(list)
            for r in ordered:
                label=error_class(r)
                if label=='other':label=r['result'].get('failure_reason') or 'other'
                buckets[label].append(r)
            representatives=[v[0] for v in buckets.values()]
            ordered=representatives+[r for r in ordered if all(r is not x for x in representatives)]
        picked=[]
        for rec in ordered:
            sid=rec['sample']['sample_id']
            try:
                ep=c.verify_replay(sid)
                xml=ET.parse(ep/'scene.xml').getroot()
                compiler=xml.find('compiler');meshdir=compiler.get('meshdir','') if compiler is not None else ''
                for mesh in xml.findall('.//mesh'):
                    if mesh.get('file'):
                        asset=Path(mesh.get('file'))
                        if not asset.is_absolute():asset=ep/meshdir/asset
                        assert asset.is_file(), str(asset)
                with np.load(ep/'trajectory.npz',allow_pickle=False) as z:
                    frames=len(z['time_s']);last=float(z['time_s'][-1])
            except Exception as exc:
                skipped.append(dict(sample_id=sid,reason=repr(exc)));continue
            result=rec['result'];inp=dict(zip(rec['sample']['columns'],rec['sample']['values']))
            entry=dict(task=task,category=group,sample_id=sid,**inp,J=result['J'],status=result['status'],
                error_type=((result.get('failure_reason') or 'other') if error_class(rec)=='other' else error_class(rec)) if result['J'] is None else result.get('failure_reason'),
                error_message=result.get('error'),phase=result.get('termination_phase'),
                actual_keff_N_mm=result['calibrated_keff_N_mm'],episode_path=str(ep),
                episode_relative_path=str(rec['episode']),frames=frames,last_simulation_time_s=last,
                replay_verified=True)
            selected.append(entry);picked.append(sid)
            if len(picked)==3:break
        groups[task][group]=dict(available=len(candidates),selected=picked)
write('viewer_selection.json',dict(groups=groups,episodes=selected,skipped=skipped,
    selection_method='Greedy farthest-point diversity in original normalized six inputs; null groups cover distinct mechanisms first; all chosen assets hash/CRC/array/XML mesh paths verified.'))
with (OUT/'viewer_commands.sh').open('x') as f:
    f.write('#!/usr/bin/env bash\ncd /home/rllab/selective_probing_minimal_sim\n')
    f.write('PY=/home/rllab/selective_probing_sim/.venv/bin/python\n')
    f.write('EP=data_collection/saltelli_main_20261115T052708Z/episodes\n')
    for task,g in groups.items():
        for group,data in g.items():
            f.write(f'\n# {task}: {group}; total available {data["available"]}\n')
            if data['selected']:
                paths=' '.join(f'"$EP/{task}/{sid}"' for sid in data['selected'])
                f.write(f'"$PY" -B minimal_scene/replay_episode.py {paths}\n')
            else:f.write('# 해당 없음\n')

for rel,name in [('collection_manifest.json','source_collection_manifest.json'),('design/manifest.json','source_design_manifest.json'),
                 ('design/samples.jsonl','source_samples.jsonl'),('design/lift.npz','source_lift_design.npz')]:
    shutil.copyfile(SOURCE/rel,OUT/name)
write('consumed_input_sha256.json',consumed)
after=snapshot()
assert before==after,'Source collection metadata changed during read-only analysis'
write('analysis_verification.json',dict(collection_files_unchanged=len(before),collection_metadata_unchanged=True,
    finished_rows_input_summary_receipt_validated=len(records),all_3072_design_rows_verified=True,
    lift_scores=1024,viewer_selected=len(selected),viewer_skipped=skipped,no_mujoco_import_or_simulation=True,
    source_and_config_fingerprints_match=True,bootstrap_seed=SEED,finished_at_unix=time.time()))
print(json.dumps(dict(sobol=sobol,push_errors=errors,viewer_groups=groups),ensure_ascii=False,indent=2))
