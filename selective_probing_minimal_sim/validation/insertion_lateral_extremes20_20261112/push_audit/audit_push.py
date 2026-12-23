"""Read-only audit of existing main Push valid rows; no simulation or analysis."""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'data_collection/saltelli_main_20261109T151700Z'
OUT = Path(__file__).with_name('audit.json')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


manifest = read(RUN / 'collection_manifest.json')
source_names = ['research_tasks.py', 'push_observation.py', 'sim_observation.py', 'episode_log.py']
source_hashes = {name: sha(RUN / 'source_frozen/minimal_scene' / name) for name in source_names}
assert all(manifest['source_fingerprints']['minimal_scene/' + name] == value for name, value in source_hashes.items())
rows = [r for r in csv.DictReader((RUN / 'results.csv').open()) if r['task'] == 'push' and r['valid_score_row'] == 'True']
assert len(rows) == 748 and len({r['sample_id'] for r in rows}) == 748
audits = []
for i, result in enumerate(rows):
    p = RUN / 'episodes/push' / result['sample_id']
    summary = read(p / 'summary.json')
    config = read(p / 'configuration.json')
    provenance = read(p / 'provenance.json')
    complete = read(p / 'episode_complete.json')
    events = [json.loads(line) for line in (p / 'events.jsonl').read_text().splitlines()]
    metrics_rows = 0
    max_robot_table_contacts = 0
    current_push_tool_rows = 0
    positive_force_push_rows = 0
    both_push_rows = 0
    max_push_normal_N = 0.
    numerical_metric_issues = []
    phases = set()
    for row in csv.DictReader((p / 'metrics.csv').open()):
        metrics_rows += 1
        phases.add(row['phase'])
        max_robot_table_contacts = max(max_robot_table_contacts, int(row['robot_table_contacts_current']))
        for key, value in row.items():
            if key in ('phase', 'force_definition') or value == '':
                continue
            if not math.isfinite(float(value)):
                numerical_metric_issues.append([metrics_rows, key, value])
        if int(row['warning_total']) or int(row['inverted_tetrahedra']) or float(row['volume_ratio_min']) <= 0:
            numerical_metric_issues.append([metrics_rows, 'warning/inversion/nonpositive_volume'])
        if row['phase'] == 'push':
            contact = int(row['tool_contacts_current']) > 0
            positive = float(row['tool_applied_normal_sum_N'] or 0.) > 0 and int(row['tool_applied_contacts'] or 0) > 0
            current_push_tool_rows += contact
            positive_force_push_rows += positive
            both_push_rows += contact and positive
            max_push_normal_N = max(max_push_normal_N, float(row['tool_applied_normal_sum_N'] or 0.))
    bad_events = [e for e in events if e.get('type') in ('error', 'physical_stop', 'numerical_invalid', 'execution_error') or 'robot_environment_contact' in json.dumps(e)]
    criteria = dict(
        completed=result['state'] == 'finished' and result['status'] == summary['status'] == complete['status'] == 'completed',
        evaluated=summary['evaluation_complete'] is True and summary['score_valid'] is True and summary['engineering_result'] == 'evaluated' and 'done' in phases,
        no_robot_table_collision_at_every_integration_step=summary['status'] == 'completed' and max_robot_table_contacts == 0 and not bad_events,
        actual_push_contact=current_push_tool_rows > 0 and positive_force_push_rows > 0 and both_push_rows > 0 and any(e.get('type') == 'first_contact' for e in events),
        no_ik_or_numerical_error=summary['numerically_valid'] is True and not numerical_metric_issues and not bad_events and not result['error'] and not any(summary.get('warning_counters', [])) and not (p / 'numerical_diagnostics.json').exists(),
        source_provenance=all(provenance['sources'].get(name) == value for name, value in source_hashes.items()),
        preserved_summary_hash=complete['files']['summary.json']['sha256'] == sha(p / 'summary.json'),
        score_matches=summary['J'] == float(result['J']),
    )
    audits.append(dict(sample_id=result['sample_id'], passed=all(criteria.values()), criteria=criteria,
        height_ratio=config['actions']['push']['height_ratio'], height_mm_45mm=config['actions']['push']['height_ratio'] * 45,
        properties=config['properties'], action=config['actions']['push'], status=summary['status'], J=summary['J'],
        metrics_rows=metrics_rows, max_robot_table_contacts_current=max_robot_table_contacts,
        current_push_tool_rows=current_push_tool_rows, positive_force_push_rows=positive_force_push_rows,
        simultaneous_current_and_applied_push_rows=both_push_rows, max_push_tool_normal_N=max_push_normal_N,
        numerical_metric_issues=numerical_metric_issues, bad_events=bad_events,
        summary_sha256=sha(p / 'summary.json'), metrics_sha256=sha(p / 'metrics.csv'),
        events_sha256=sha(p / 'events.jsonl'), source_provenance_sha256=sha(p / 'provenance.json')))
    if (i + 1) % 100 == 0:
        print(f'audited {i + 1}/748', flush=True)
passing = [a for a in audits if a['passed']]
minimum = min(passing, key=lambda a: a['height_ratio']) if passing else None
document = dict(run=str(RUN), scope='748 existing valid-score Push rows only',
    audit_source_hashes=source_hashes, valid_rows=len(rows), passing_rows=len(passing),
    rejected_rows=[a['sample_id'] for a in audits if not a['passed']], minimum_height_passing=minimum,
    evidence_limits=[
        'Robot-table current collision geometry is checked after every 0.5 ms integration step by the provenance-matched frozen controller; any dist<=0 non-excluded tool/robot-table contact causes immediate recording and bounded unscored termination. Completed status plus metrics/events establishes no detected robot-table collision throughout those discrete steps.',
        'Metrics/contact archives are normally saved every 10 ms; metrics current geometry refers to t, applied force to t-dt. Both positive tool applied normal and current tool contact are required in push phase; no continuous-time or real-world collision-free guarantee is claimed.',
        'contacts.jsonl.gz contains only flex contacts, so cannot independently exclude rigid gripper-table collision. Tool aggregate metrics are computed directly from those flex applied contact records; archives are not rescanned.',
        'Global max_applied_penetration_m includes expected soft object-table/object-tool contact and cannot be interpreted as gripper-table penetration.',
    ], episodes=audits)
with OUT.open('x') as stream:
    json.dump(document, stream, indent=2, allow_nan=False)
print(json.dumps({k: document[k] for k in ('valid_rows', 'passing_rows', 'rejected_rows', 'minimum_height_passing')}, indent=2))
