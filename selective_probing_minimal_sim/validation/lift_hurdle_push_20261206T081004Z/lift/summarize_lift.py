"""Analyze frozen paired Lift receipts and plot their outcomes without running physics."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import shlex
import statistics
import sys
from zipfile import ZipFile


RUN_DIR = Path(__file__).resolve().parent
ROOT = RUN_DIR.parents[2]
BASELINE = ROOT / 'validation/ab_independent_20261124T115800Z'
PLOT_PACKAGES = ROOT / 'analysis/task_score_visualization_20261121T061936Z/plot_packages'
VIEWER = ROOT / 'minimal_scene/replay_episode.py'
VIEWER_PY = Path('/home/rllab/selective_probing_sim/.venv/bin/python')

CONDITIONS = ('C0', 'C1', 'C2')
MODELS = ('old', 'new')
MODEL_LABELS = {'old': 'Original MLP', 'new': 'Model B'}
MODEL_COLORS = {'old': '#66758a', 'new': '#116c78'}
ACTION_LABELS = {
    'grip_force_N': 'Grip force (N)',
    'height_ratio': 'Grasp height (h/H)',
    'acceleration_m_s2': 'Lift acceleration (m/s²)',
}
TIE_ATOL = 1e-12
FIGURES = {
    'means': 'lift_01_mean_J.png',
    'distributions': 'lift_02_J_distributions.png',
    'paired_change': 'lift_03_paired_J_change.png',
    'predictions': 'lift_04_point_prediction_vs_actual.png',
    'timing': 'lift_05_selector_time.png',
    'actions': 'lift_06_model_B_selected_actions.png',
    'training': 'lift_07_model_B_training_loss.png',
}


def read_json(path):
    return json.loads(path.read_text())


def optional_json(path):
    try:
        return read_json(path)
    except FileNotFoundError:
        return {}


def jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def csv_rows(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def pair_key(row):
    return row['scenario_id'], row['condition']


def unique_index(rows, key):
    result = {}
    for row in rows:
        value = key(row)
        if value in result:
            raise ValueError(f'Duplicate key {value}')
        result[value] = row
    return result


def derive_score(raw, status, error):
    if raw is not None:
        if math.isfinite(raw) and 0 <= raw <= 1:
            return raw, False, None
        return None, False, 'Non-null J outside the approved [0, 1] range'
    if status == 'numerical_invalid' and 'Observed tetrahedron inversion' in str(error):
        return 0.0, True, None
    return None, False, 'Unapproved null outcome'


def numeric_detail(values):
    return dict(
        n=len(values),
        mean=statistics.mean(values) if values else None,
        sample_sd=statistics.stdev(values) if len(values) > 1 else None,
        median=statistics.median(values) if values else None,
    )


def count_changes(values):
    improved = sum(value > TIE_ATOL for value in values)
    worsened = sum(value < -TIE_ATOL for value in values)
    n = len(values)
    counts = dict(improved=improved, worsened=worsened, tied=n-improved-worsened)
    proportions = {key: count/n if n else None for key, count in counts.items()}
    return dict(**numeric_detail(values), counts=counts, proportions=proportions)


def score_delta(first, second):
    return first - second if first is not None and second is not None else None


def outcome(data_dir, sid, state, result, point, expected):
    raw = result.get('J')
    status = result.get('status')
    error = result.get('error') or None
    score, mapped, policy_error = (None, False, None)
    if state == 'finished':
        score, mapped, policy_error = derive_score(raw, status, error)
    episode = data_dir / 'episodes/lift' / sid
    replayable = False
    if state == 'finished' and result.get('task_executed'):
        summary = optional_json(episode / 'summary.json')
        reported_J = result.get('episode_J', raw)
        if summary and (summary['J'], summary['status']) != (reported_J, status):
            raise ValueError(f'Episode summary differs from finished record for {sid}: {episode}')
        marker = optional_json(episode / 'episode_complete.json')
        if marker and (marker['sample_id'], marker['status']) != (sid, status):
            raise ValueError(f'Episode completion marker differs for {sid}: {episode}')
        replayable = marker.get('replayable') is True
        if raw is not None and (not summary or not replayable):
            raise ValueError(f'Non-null J has no sealed replay for {sid}: {episode}')
    return dict(
        state=state, status=status, raw_J=raw, analysis_J=score, approved_null_to_zero=mapped,
        policy_error=policy_error, task_executed=bool(result.get('task_executed')),
        input_verified=result.get('input_verified'), failure_reason=result.get('failure_reason') or None,
        error=error, error_kind=result.get('error_kind') or None,
        termination_phase=result.get('termination_phase') or None,
        point_prediction=point, selection_expected_prediction=expected,
        episode_path=str(episode) if replayable else None,
    )


def old_outcome(row):
    sid = row['sample_id']
    raw = float(row['original_J']) if row['original_J'] else None
    result = dict(row, J=raw, task_executed=row['task_executed'] == 'True',
                  input_verified=row['input_verified'] == 'True')
    rec = outcome(BASELINE, sid, row['state'], result, float(row['point_prediction']),
                  float(row['selection_expected_prediction']))
    if (rec['analysis_J'], rec['approved_null_to_zero']) != (
        float(row['analysis_J']), row['null_to_zero'] == 'True'
    ):
        raise ValueError(f'Baseline derived policy differs for {sid}')
    return rec


def check_initial_pair(old, new):
    """Recheck the runner's initial-state and configuration invariants on disk."""
    import numpy as np

    old, new = Path(old['episode_path']), Path(new['episode_path'])
    with np.load(old / 'initial_state.npz', allow_pickle=False) as a, np.load(
        new / 'initial_state.npz', allow_pickle=False
    ) as b:
        if a.files != b.files or any(not np.array_equal(a[key], b[key]) for key in a.files):
            return 'initial integration state mismatch'
    if (old / 'calibration.json').read_bytes() != (new / 'calibration.json').read_bytes():
        return 'calibration report mismatch'
    a, b = (read_json(episode / 'configuration.json') for episode in (old, new))
    for config in (a, b):
        config['actions'].pop('lift')
        config.pop('calibration', None)
    if a != b:
        return 'non-action configuration mismatch'
    return None


def check_design(current, original):
    sid = current['sample_id']
    columns = current['columns']
    if (
        sid != original['sample_id']
        or current['property_stratum'] != original['stratum']
        or current['values'][:3] != [float(original[name]) for name in columns[:3]]
        or current['estimates'] != json.loads(original['estimates'])
        or current['c2_property'] != original['c2_property']
        or current['selector_seed'] != int(original['selector_seed'])
        or columns[3:] != original['action_columns'].split(';')
    ):
        raise ValueError(f'Paired design differs from baseline for {sid}')


def read_paired_rows():
    design_path = RUN_DIR / 'design/samples.jsonl'
    baseline_path = BASELINE / 'evaluation_results.csv'
    manifest = read_json(RUN_DIR / 'collection_manifest.json')
    for path, expected_hash in (
        (baseline_path, manifest['baseline_results_sha256']),
        (design_path, manifest['design_fingerprints'][design_path.name]),
    ):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
            raise ValueError(f'Frozen analysis input has changed: {path}')
    design = jsonl(design_path)
    originals = [row for row in csv_rows(baseline_path) if row['task'] == 'lift']
    baseline = unique_index(originals, pair_key)
    scenarios = {r['scenario_id'] for r in design}
    expected = {(sid, c) for sid in scenarios for c in CONDITIONS}
    if (
        len(scenarios) != 98 or len(design) != 294 or len(baseline) != 294
        or set(unique_index(design, pair_key)) != expected or set(baseline) != expected
    ):
        raise ValueError('Baseline and new design must share 98 Lift scenarios across C0, C1, and C2')
    unique_index(design, lambda row: row['sample_id'])

    rows = []
    for current in design:
        sid = current['sample_id']
        original = baseline[pair_key(current)]
        check_design(current, original)
        old = old_outcome(original)
        record = optional_json(RUN_DIR / 'rows' / f'{sid}.json')
        if record and record['sample'] != current:
            raise ValueError(f'Sealed result sample differs from the design for {sid}')
        new = outcome(
            RUN_DIR, sid, record.get('state', 'pending'), record.get('result', {}),
            current['point_prediction'], current['selection_expected_prediction'],
        )
        pair_integrity_error = None
        if new['analysis_J'] is not None:
            pair_integrity_error = (
                check_initial_pair(old, new) if new['episode_path'] and new['input_verified']
                else 'missing replayable episode or unverified inputs'
            )
        delta = (
            score_delta(new['analysis_J'], old['analysis_J'])
            if pair_integrity_error is None else None
        )
        rows.append(dict(
            task='lift', scenario_id=current['scenario_id'], condition=current['condition'],
            sample_id=sid, stratum=current['property_stratum'],
            **dict(zip(current['columns'][:3], current['values'][:3])),
            old_model_hash=original['model_hash'], new_model_hash=current['model_hash'],
            old_action={name: float(original[f'action_{i}'])
                        for i, name in enumerate(current['columns'][3:], 1)},
            new_action=current['selected_action'],
            new_point_gate=current['point_gate'], new_point_quality=current['point_quality'],
            old=old, new=new, new_minus_old_J=delta, pair_integrity_error=pair_integrity_error,
        ))
    return rows


def outcome_stats(rows):
    finished = [r for r in rows if r['state'] == 'finished']
    defined = [r['analysis_J'] for r in finished if r['analysis_J'] is not None]
    raw = [r['raw_J'] for r in finished if r['raw_J'] is not None]
    nulls = [r for r in finished if r['raw_J'] is None]
    physical_failures = [
        r for r in finished if r['status'] in ('completed_physical_failure', 'physical_stop')
    ]
    numerical_failures = [r for r in finished if r['status'] == 'numerical_invalid']
    counts = dict(
        planned=len(rows), finished=len(finished), defined=len(defined), raw_defined=len(raw),
        missing_analysis=len(rows)-len(defined), task_executed=sum(r['task_executed'] for r in finished),
        states=dict(Counter(r['state'] for r in rows)),
        statuses=dict(Counter(r['status'] or 'unrecorded' for r in finished)),
        raw_null=len(nulls), approved_null_to_zero=sum(r['approved_null_to_zero'] for r in finished),
        unapproved_null=sum(not r['approved_null_to_zero'] for r in nulls),
        observed_J0=sum(value == 0 for value in raw), analysis_J0=sum(value == 0 for value in defined),
        physical_failures=len(physical_failures),
        physical_failure_reasons=dict(Counter(r['failure_reason'] or 'unrecorded' for r in physical_failures)),
        numerical_failures=len(numerical_failures),
        mesh_inversion_failures=sum(r['approved_null_to_zero'] for r in numerical_failures),
        nulls_by_status=dict(Counter(r['status'] or 'unrecorded' for r in nulls)),
        unapproved_null_details=[dict(status=r['status'], reason=r['failure_reason'],
                                      error=r['error'], error_kind=r['error_kind']) for r in nulls
                                 if not r['approved_null_to_zero']],
    )
    scores = numeric_detail(defined)
    return dict(**counts, mean_J=scores['mean'], sample_sd_J=scores['sample_sd'],
                raw_mean_J=numeric_detail(raw)['mean'])


def prediction_metrics(rows):
    errors = [r['point_prediction'] - r['analysis_J'] for r in rows if r['analysis_J'] is not None]
    if not errors:
        return dict(n=0, MAE=None, RMSE=None, bias=None)
    return dict(n=len(errors), MAE=statistics.mean(map(abs, errors)),
                RMSE=math.sqrt(statistics.mean(error**2 for error in errors)),
                bias=statistics.mean(errors))


def condition_analysis(rows):
    conditions = {}
    predictions = {}
    for c in CONDITIONS:
        group = [r for r in rows if r['condition'] == c]
        matched = [r for r in group if r['new_minus_old_J'] is not None]
        paired = count_changes([r['new_minus_old_J'] for r in matched])
        for model in MODELS:
            paired[f'{model}_J'] = numeric_detail([r[model]['analysis_J'] for r in matched])
        conditions[c] = dict(
            old=outcome_stats([r['old'] for r in group]),
            new=outcome_stats([r['new'] for r in group]),
            paired_old_to_new=paired,
        )
        predictions[c] = {
            model: dict(
                all_defined=prediction_metrics([r[model] for r in group]),
                matched_old_new=prediction_metrics([r[model] for r in matched]),
                observed_raw_only=prediction_metrics([r[model] for r in group if r[model]['raw_J'] is not None]),
            ) for model in MODELS
        }
    return conditions, predictions


def triple_analysis(rows):
    lookup = unique_index(rows, pair_key)
    scenario_rows = []
    for sid in sorted({r['scenario_id'] for r in rows}):
        trio = {c: lookup[sid, c] for c in CONDITIONS}
        complete = all(r['new_minus_old_J'] is not None for r in trio.values())
        record = dict(scenario_id=sid, stratum=trio['C0']['stratum'],
                      in_common_complete_triple=complete)
        for c, row in trio.items():
            record[f'{c}_sample_id'] = row['sample_id']
            record[f'{c}_new_minus_old_J'] = row['new_minus_old_J']
        for model in MODELS:
            scores = {c: row[model]['analysis_J'] for c, row in trio.items()}
            record.update({f'{model}_{c}_J': score for c, score in scores.items()})
            for first, second in (('C2', 'C0'), ('C1', 'C2'), ('C1', 'C0')):
                record[f'{model}_{first}_minus_{second}'] = (
                    scores[first] - scores[second] if complete else None
                )
        scenario_rows.append(record)

    complete_rows = [r for r in scenario_rows if r['in_common_complete_triple']]
    triples = dict(n=len(complete_rows), scenario_ids=[r['scenario_id'] for r in complete_rows])
    for model in MODELS:
        comparisons = {
            f'{a}-{b}': count_changes([r[f'{model}_{a}_minus_{b}'] for r in complete_rows])
            for a, b in (('C2', 'C0'), ('C1', 'C2'), ('C1', 'C0'))
        }
        num, denom = comparisons['C2-C0']['mean'], comparisons['C1-C0']['mean']
        ratio = num / denom if denom is not None and abs(denom) > TIE_ATOL else None
        triples[model] = dict(
            mean_J={c: numeric_detail([r[f'{model}_{c}_J'] for r in complete_rows])['mean']
                    for c in CONDITIONS},
            comparisons=comparisons, retention_ratio=ratio,
        )
    return scenario_rows, triples


def timing_analysis(rows):
    times = jsonl(RUN_DIR / 'selection_timing.jsonl')
    by_id = unique_index(times, lambda r: r['sample_id'])
    if set(by_id) != {r['sample_id'] for r in rows}:
        raise ValueError('Selector timings do not exactly match the Lift design')
    grouped = {c: {'old': [], 'new': []} for c in CONDITIONS}
    for row in rows:
        c = row['condition']
        rec = by_id[row['sample_id']]
        if rec['condition'] != c or rec['c0_cached_for_other_scenarios'] != (c == 'C0'):
            raise ValueError(f'Unexpected selector timing identity for {row["sample_id"]}')
        for model, key in (('old', 'previous_s'), ('new', 'new_s')):
            elapsed = rec[key]
            if not math.isfinite(elapsed) or elapsed <= 0:
                raise ValueError(f'Invalid selector time for {row["sample_id"]}')
            grouped[c][model].append(elapsed)
    if any(len(set(grouped['C0'][model])) != 1 for model in MODELS):
        raise ValueError('C0 must be one cached timing per model')
    measured = {
        c: {model: grouped[c][model][:1] if c == 'C0' else grouped[c][model] for model in MODELS}
        for c in CONDITIONS
    }
    timing = {}
    for c, group in measured.items():
        paired_changes = [current - old for old, current in zip(group['old'], group['new'])]
        timing[c] = dict(
            logged_scenarios=len(grouped[c]['old']), unique_paired_measurements=len(group['old']),
            old=numeric_detail(group['old']), new=numeric_detail(group['new']),
            paired_new_minus_old_s=numeric_detail(paired_changes),
        )
    return timing, measured


def verified_episode(folder):
    folder = Path(folder)
    marker = read_json(folder / 'episode_complete.json')
    if not marker['replayable']:
        raise ValueError(f'Completion marker declares the episode unreplayable: {folder}')
    for name in ('scene.xml', 'summary.json', 'trajectory.npz'):
        file = folder / name
        seal = marker['files'][name]
        with file.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != seal['sha256'] or file.stat().st_size != seal['size_bytes']:
            raise ValueError(f'Replay file differs from its completion marker: {file}')
    with ZipFile(folder / 'trajectory.npz') as replay:
        if not {'time_s.npy', 'qpos.npy', 'qvel.npy', 'ctrl.npy', 'vertices.npy', 'phase.npy'}.issubset(replay.namelist()):
            raise ValueError(f'Recorded trajectory is missing fields required by the viewer: {folder}')
    return str(folder)


def viewer_examples(rows, scenario_rows):
    examples = {}
    lookup = unique_index(rows, pair_key)

    def add(label, selected, order=('old', 'new'), **extra):
        if not selected:
            examples[label] = None
            return
        episodes = {}
        for row in selected:
            for model in order:
                rec = row[model]
                key = f'{model}_{row["condition"]}'
                episodes[key] = dict(
                    sample_id=row['sample_id'], path=verified_episode(rec['episode_path']),
                    raw_J=rec['raw_J'], analysis_J=rec['analysis_J'],
                    status=rec['status'], failure_reason=rec['failure_reason'],
                )
        command = [str(VIEWER_PY), '-B', str(VIEWER), *(ep['path'] for ep in episodes.values())]
        examples[label] = dict(scenario_id=selected[0]['scenario_id'], episodes=episodes,
                               viewer_command=shlex.join(command), **extra)

    matched_replays = [
        r for r in rows if r['new_minus_old_J'] is not None and all(r[m]['episode_path'] for m in MODELS)
    ]
    for label, sign in (('improved', 1), ('worse', -1)):
        candidates = [r for r in matched_replays if sign*r['new_minus_old_J'] > TIE_ATOL]
        # Prefer directly observed scores when comparing visible changes.
        selected = max(
            candidates, default=None,
            key=lambda r: (all(r[m]['raw_J'] is not None for m in MODELS), sign*r['new_minus_old_J']),
        )
        add(label, [selected] if selected else [],
            **({'new_minus_old_J': selected['new_minus_old_J']} if selected else {}))

    advantages = []
    for scenario in scenario_rows:
        sid = scenario['scenario_id']
        c0, c2 = lookup[sid, 'C0'], lookup[sid, 'C2']
        # An illustrative C2–C0 comparison needs these four replays, even when C1 is missing.
        if any(r['new_minus_old_J'] is None or not all(r[m]['episode_path'] for m in MODELS)
               for r in (c0, c2)):
            continue
        advantage = c2['new']['analysis_J'] - c0['new']['analysis_J']
        if advantage > TIE_ATOL:
            observed = all(r[m]['raw_J'] is not None for r in (c0, c2) for m in MODELS)
            advantages.append((observed, advantage, sid))
    best = max(advantages, default=None)
    if best:
        _, advantage, sid = best
        c0, c2 = lookup[sid, 'C0'], lookup[sid, 'C2']
        add('C2_above_C0', [c0, c2], old_C2_minus_C0_J=c2['old']['analysis_J'] - c0['old']['analysis_J'],
            new_C2_minus_C0_J=advantage)
    else:
        add('C2_above_C0', [])

    new_zeros = [r for r in rows if r['new']['raw_J'] == 0 and r['new']['episode_path']]
    if new_zeros:
        selected = max(new_zeros, key=lambda r: (r['new_minus_old_J'] is not None, r['old']['analysis_J']))
        order = MODELS if selected['new_minus_old_J'] is not None and selected['old']['episode_path'] else ('new',)
        add('observed_J0', [selected], order, observed_in='new')
    else:
        # Prefer reporting a new-model zero, but do not invent one when only the original has it.
        old_zeros = [r for r in rows if r['old']['raw_J'] == 0 and r['old']['episode_path']]
        selected = min(old_zeros, default=None, key=lambda r: (r['condition'], r['scenario_id']))
        order = MODELS if selected and selected['new']['episode_path'] else ('old',)
        add('observed_J0', [selected] if selected else [], order, observed_in='old')
    return examples


def write_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def csv_pair(row):
    fields = {
        key: value for key, value in row.items()
        if key not in ('old', 'new', 'old_action', 'new_action')
    }
    for model in MODELS:
        fields.update({f'{model}_{key}': val for key, val in row[model].items()})
        fields.update({f'{model}_{key}': val for key, val in row[f'{model}_action'].items()})
    return fields


def draw_figures(output, rows, summary, measured, training, normalization):
    sys.path.append(str(PLOT_PACKAGES))
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator
    import numpy as np

    plt.rcParams.update({
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.titleweight': 'bold', 'axes.labelcolor': '#233448',
        'text.color': '#233448', 'xtick.color': '#233448', 'ytick.color': '#233448',
        'figure.dpi': 155, 'axes.axisbelow': True,
    })
    conditions = summary['conditions']
    by_condition = {c: [r for r in rows if r['condition'] == c] for c in CONDITIONS}
    handles = [
        Line2D([0], [0], color=MODEL_COLORS[m], linewidth=3, label=MODEL_LABELS[m]) for m in MODELS
    ]

    def save(fig, name, title):
        fig.suptitle(title, fontsize=15, fontweight='bold')
        fig.savefig(output / FIGURES[name], facecolor='white')
        plt.close(fig)

    def cond_axes(**kwargs):
        return plt.subplots(1, 3, figsize=(11, 4.15), layout='constrained', **kwargs)

    def missing(ax, message='No defined scores'):
        ax.text(0.5, 0.38, message, ha='center', va='center', transform=ax.transAxes,
                color='#5e6d7d', fontsize=9)

    # Keep the published original means in view even after a partial guard stop.
    fig, ax = plt.subplots(figsize=(7.7, 4.65), layout='constrained')
    for index, model in enumerate(MODELS):
        offset = (-0.19, 0.19)[index]
        for position, c in enumerate(CONDITIONS):
            group = conditions[c][model]
            x = position + offset
            y = group['mean_J']
            if y is None:
                ax.text(x, 0.025, 'n=0', ha='center', fontsize=8)
                continue
            ax.bar(x, y, 0.33, color=MODEL_COLORS[model], zorder=2)
            sd = group['sample_sd_J']
            if sd is not None:
                ax.errorbar(x, y, yerr=sd, fmt='none', color='#27364a', capsize=4, linewidth=1)
            ax.text(x, y + (sd or 0) + 0.023, f'{y:.3f}\nn={group["defined"]}', ha='center',
                    va='bottom', fontsize=8, linespacing=1.1)
    ax.set(xticks=range(3), xticklabels=CONDITIONS, ylabel='Mean analysis J', ylim=(0, 1.31),
           xlabel='Oracle information condition')
    ax.set_yticks(np.arange(0, 1.21, 0.2))
    ax.grid(axis='y', color='#e2e7ec')
    fig.legend(handles=handles, loc='outside lower center', frameon=False, ncols=2,
               title='Bars show all defined rows · whiskers show sample SD')
    save(fig, 'means', 'Lift mean score by model and condition')

    fig, axes = cond_axes(sharex=True, sharey=True)
    bins = np.linspace(0, 1, 21)
    for ax, c in zip(axes, CONDITIONS):
        for model in MODELS:
            defined = [r[model]['analysis_J'] for r in by_condition[c] if r[model]['analysis_J'] is not None]
            if defined:
                ax.hist(defined, bins=bins, histtype='step', linewidth=2, color=MODEL_COLORS[model])
        ax.set(title=c, xlabel='Analysis J', xlim=(-0.02, 1.02))
        ax.grid(axis='y', color='#e2e7ec')
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        if not conditions[c]['new']['defined']:
            missing(ax, 'No defined Model B scores')
    axes[0].set_ylabel('Scenario count per bin')
    fig.legend(handles=handles, loc='outside lower center', ncols=2, frameon=False)
    save(fig, 'distributions', 'Lift score distributions')

    fig, axes = cond_axes(sharey=True)
    for ax, c in zip(axes, CONDITIONS):
        changes = sorted(r['new_minus_old_J'] for r in by_condition[c] if r['new_minus_old_J'] is not None)
        ranks = np.arange(1, len(changes) + 1)
        counts = conditions[c]['paired_old_to_new']['counts']
        ax.axhline(0, color='#637387', lw=1)
        for mask, color in (
            (np.array(changes) > TIE_ATOL, '#167878'),
            (np.array(changes) < -TIE_ATOL, '#b45438'),
            (np.abs(changes) <= TIE_ATOL, '#8591a0'),
        ):
            ax.scatter(ranks[mask], np.array(changes)[mask], color=color, s=16, zorder=3)
        ax.set(title=c, xlabel='Matched scenarios sorted by change', xlim=(0, max(2, len(changes)+1)))
        ax.grid(axis='y', color='#e2e7ec')
        if changes:
            ax.text(0.04, 0.94,
                    f'{counts["improved"]} improved · {counts["worsened"]} worsened · {counts["tied"]} tied',
                    fontsize=8, transform=ax.transAxes, va='top')
        else:
            missing(ax, 'No matched scores')
    axes[0].set_ylabel('Model B J − original J')
    save(fig, 'paired_change', 'Scenario-paired change in Lift score')

    fig, axes = cond_axes(sharex=True, sharey=True)
    for ax, c in zip(axes, CONDITIONS):
        ax.plot([0, 1], [0, 1], '--', c='#9ea7b1', lw=1)
        for model in MODELS:
            available = [r[model] for r in by_condition[c] if r[model]['analysis_J'] is not None]
            for mapped, marker in ((False, 'o'), (True, 'x')):
                group = [r for r in available if r['approved_null_to_zero'] == mapped]
                ax.scatter([r['analysis_J'] for r in group], [r['point_prediction'] for r in group],
                           s=21 if mapped else 15, marker=marker, color=MODEL_COLORS[model],
                           alpha=0.9 if mapped else 0.52, linewidths=1.2 if mapped else 0,
                           clip_on=False)
        ax.set(title=c, xlabel='Measured or derived J', xlim=(-0.025, 1.025), ylim=(-0.025, 1.025))
        ax.set_aspect('equal', adjustable='box')
        ax.grid(color='#edf0f3')
        if not conditions[c]['new']['defined']:
            missing(ax, 'No defined Model B scores')
    axes[0].set_ylabel('Point prediction at actual inputs')
    symbol = Line2D([0], [0], marker='x', linestyle='none', color='#27364a',
                    label='Approved inversion mapped to zero')
    fig.legend(handles=handles+[symbol], loc='outside lower center', ncols=3, frameon=False)
    save(fig, 'predictions', 'Lift point predictions and simulation scores')

    fig, ax = plt.subplots(figsize=(8.5, 4.75), layout='constrained')
    for i, c in enumerate(CONDITIONS):
        for old, new in zip(measured[c]['old'], measured[c]['new']):
            ax.plot([i-0.17, i+0.17], [1000*old, 1000*new], color='#aeb8c3', alpha=0.25, lw=0.75)
        for j, model in enumerate(MODELS):
            group = [1000*t for t in measured[c][model]]
            x = i + (-0.17, 0.17)[j]
            ax.scatter([x]*len(group), group, s=15, color=MODEL_COLORS[model], alpha=0.4, linewidths=0)
            ax.scatter([x], [statistics.median(group)], marker='_', s=270,
                       linewidths=3, color=MODEL_COLORS[model], zorder=5)
    ax.set(yscale='log', ylabel='Selector wall time (ms, log scale)', xticks=range(3),
           xticklabels=['C0\n1 cached selection', 'C1\n98 paired selections', 'C2\n98 paired selections'],
           xlim=(-0.6, 2.6))
    ax.grid(axis='y', color='#e2e7ec')
    ax.legend(handles=handles, title='Horizontal marks show the medians', frameon=False)
    save(fig, 'timing', 'Lift selector timing by condition')

    fig, axes = plt.subplots(3, 3, figsize=(11, 7.5), layout='constrained')
    action_bounds = dict(zip(normalization['columns'], normalization['bounds']))
    for idx, (action, label) in enumerate(ACTION_LABELS.items()):
        lo, hi = action_bounds[action]
        action_bins = np.linspace(lo, hi, 16)
        for col, c in enumerate(CONDITIONS):
            ax = axes[idx, col]
            group = [r['new_action'][action] for r in by_condition[c]]
            ax.hist(group, bins=action_bins, color=MODEL_COLORS['new'], alpha=0.85)
            ax.set(xlim=(lo-(hi-lo)*0.015, hi+(hi-lo)*0.015), ylim=(0, 105), xlabel=label,
                   xticks=np.linspace(lo, hi, 4))
            ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
            ax.grid(axis='y', color='#e2e7ec')
            if idx == 0:
                ax.set_title(c if c != 'C0' else 'C0 · one action reused')
            if col == 0:
                ax.set_ylabel('Scenario count')
            else:
                ax.tick_params(labelleft=False)
    save(fig, 'actions', 'Model B actions selected for all 98 Lift scenarios')

    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.9), layout='constrained')
    for ax, branch, label in zip(axes, ('gate', 'quality'), ('Gate', 'Conditional quality')):
        data = training['branches'][branch]
        history = data['history']
        if data['validation_rows'] is not None or any(row['validation_loss'] is not None for row in history):
            raise ValueError('The final-fit training plot expects training loss only')
        epochs, losses = ([row[key] for row in history] for key in ('epoch', 'train_loss'))
        ax.plot(epochs, losses, color=MODEL_COLORS['new'], lw=2)
        ax.scatter([epochs[-1]], [losses[-1]], color=MODEL_COLORS['new'], s=25)
        ax.set(title=f'{label} · {data["train_rows"]:,} rows', xlabel='Epoch',
               ylabel='Training loss (binary cross-entropy)')
        ax.grid(color='#edf0f3')
    save(fig, 'training', 'Model B final-refit training loss')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=RUN_DIR)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    rows = read_paired_rows()
    scenarios, triples = triple_analysis(rows)
    conditions, predictions = condition_analysis(rows)
    timing, measured = timing_analysis(rows)
    states = Counter(r['new']['state'] for r in rows)
    progress = optional_json(RUN_DIR / 'progress.json')
    stop = optional_json(RUN_DIR / 'STOP_REQUESTED.json') or None
    halt = optional_json(RUN_DIR / 'evaluation_guard.json').get('_halt')
    integrity_errors = {r['sample_id']: r['pair_integrity_error'] for r in rows if r['pair_integrity_error']}
    phase = progress.get('phase', 'unreported')
    defined = sum(data['new']['defined'] for data in conditions.values())
    training = read_json(RUN_DIR / 'final_training.json')
    summary = dict(
        run=dict(
            phase=phase, planned=len(rows), finished=states['finished'], pending=states['pending'],
            running=states['running'], interrupted=states['interrupted'], defined=defined,
            complete=phase == 'attempts_finished' and states['finished'] == len(rows)
                     and defined == len(rows) and not stop and not halt and not integrity_errors,
            stop=stop, guard_halt=halt, pair_integrity_errors=integrity_errors,
            old_results=str(BASELINE / 'evaluation_results.csv'),
            new_results=str(RUN_DIR / 'rows'),
        ),
        analysis_definitions=dict(
            score_policy='Only raw null with numerical_invalid and observed tetrahedron inversion maps to derived 0.',
            tie_absolute_tolerance=TIE_ATOL,
            pair_definition='Same scenario, condition and sample ID with defined scores and aligned initial inputs.',
            sample_SD_ddof=1,
            complete_triple_definition='Identical scenario set with all three conditions paired across both models.',
            retention_ratio='Mean(C2-C0) / Mean(C1-C0) on the common complete triples. '
                            'The ratio is missing when the denominator is within the tie tolerance of zero.',
            prediction_error='Point prediction at actual scenario properties and selected action minus analysis J.',
            selector_timing_unit='seconds',
        ),
        conditions=conditions, complete_triples=triples, point_prediction=predictions,
        selector_timing=timing, viewer_examples=viewer_examples(rows, scenarios),
        final_training=dict(
            validation_rows=None,
            branches={branch: dict(epochs=record['epochs_run'], training_rows=record['train_rows'],
                                   final_train_loss=record['history'][-1]['train_loss'])
                      for branch, record in training['branches'].items()},
        ),
        figures={key: f'figures/{name}' for key, name in FIGURES.items()},
    )

    figure_dir = output / 'figures'
    figure_dir.mkdir(parents=True, exist_ok=True)
    draw_figures(figure_dir, rows, summary, measured, training, read_json(RUN_DIR / 'normalization.json'))
    write_csv(output / 'lift_paired_rows.csv', [csv_pair(row) for row in rows])
    write_csv(output / 'lift_scenario_comparisons.csv', scenarios)
    (output / 'lift_summary.json').write_text(json.dumps(summary, allow_nan=False, indent=2) + '\n')
    print(f'{output / "lift_summary.json"} · {states["finished"]}/{len(rows)} finished, '
          f'{triples["n"]} common triples · {phase}')


if __name__ == '__main__':
    main()
