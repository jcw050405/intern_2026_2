"""Run or reconcile the explicitly authorized frozen Push-only design."""
import argparse
import json
from pathlib import Path

import push_action_spec
import research_spec

# The executor validates its frozen action before starting the episode.
research_spec.validate_action = push_action_spec.validate_action
research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
import collect_parallel as collector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, action='store_true')
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[2]
    manifest = collector.verify_frozen(path)
    design = path / 'design/samples.jsonl'
    rows = [json.loads(line) for line in design.read_text().splitlines()]
    assert manifest['tasks'] == ['push'] and manifest['planned_total'] == 1024
    assert manifest['calibration_reuse_sha256'] == collector.digest(path / 'calibration_reuse.json')
    assert all(row['task'] == 'push' and row['sample_id'] == f'push_{index:04d}' and row['seed'] == 2026112204
               for index, row in enumerate(rows)) and len(rows) == 1024
    print(f'Push collection started or resumed: {path}', flush=True)
    result = collector.run_coordinator(path, rows, workers=6, estimated_episode_bytes=80*1024**2)
    print(json.dumps(result, allow_nan=False), flush=True)
    return int(result['phase'] != 'attempts_finished' or result['counts']['finished'] != 1024)


if __name__ == '__main__':
    raise SystemExit(main())
