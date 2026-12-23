"""Run one approved Push correction pilot using frozen models and scoring."""
import argparse
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
FROZEN = ROOT / 'data_collection/push_saltelli_final_20261206T111110Z/source_frozen/minimal_scene'
sys.path.append(str(FROZEN))

import push_action_spec
import research_spec
from episode_log import sha256
from push_step_diagnostics import PushStepDiagnostics
from research_tasks import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    research_spec.validate_action = push_action_spec.validate_action
    research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
    observer = PushStepDiagnostics()
    summary = run('push', args.output, args.config, push_step_observer=observer)
    diagnostics = observer.summarize(config, summary)
    travel = config['execution']['push_command_distance_m']
    diagnostics['planned_push_steps'] = math.ceil(
        travel / (diagnostics['commanded_speed_m_s'] * diagnostics['dt_s']))
    diagnostics['action_validator_sha256'] = sha256(push_action_spec.__file__)
    diagnostics['score_provider_sha256'] = sha256(research_spec.__file__)
    with (args.output / 'push_step_diagnostics.json').open('x') as f:
        json.dump(diagnostics, f, indent=2, allow_nan=False)
    print(json.dumps({k: summary.get(k) for k in
                      ('status', 'failure_reason', 'error', 'termination_phase', 'J', 'wall_seconds')}), flush=True)
    return int(summary['status'] == 'execution_error')


if __name__ == '__main__':
    raise SystemExit(main())
