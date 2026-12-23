"""Re-run only the four approved corrected Push episodes with read-only telemetry."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PRIOR = ROOT / 'validation/push_trajectory_correction_20261207'
FROZEN = ROOT / 'data_collection/push_saltelli_final_20261206T111110Z/source_frozen/minimal_scene'
# Use the corrected runner and its frozen physics dependencies first.
sys.path[:0] = [str(PRIOR / 'source'), str(FROZEN)]
sys.path.append(str(ROOT / 'minimal_scene'))

from contact_telemetry import StepContactRecorder
from research_tasks import run
import push_action_spec
import research_spec

CASES = ('grid_v005_h075', 'grid_v010_h075', 'grid_v020_h075', 'grid_v020_h065')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=CASES)
    args = parser.parse_args()
    config = PRIOR / 'configs' / f'{args.case}.json'
    previous = PRIOR / 'episodes' / args.case
    output = Path(__file__).resolve().parent / 'episodes' / args.case
    research_spec.validate_action = push_action_spec.validate_action
    research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
    recorder = StepContactRecorder({'lateral_align', 'approach', 'push', 'release', 'post_release'})
    result = run('push', output, config, push_step_observer=recorder)
    recorder.write(output / 'contact_steps.npz')
    original = json.loads((previous / 'summary.json').read_text())
    for name in ('scene.xml', 'configuration.json', 'calibration.json'):
        assert hashlib.sha256((previous / name).read_bytes()).digest() == hashlib.sha256((output / name).read_bytes()).digest(), name
    for field in ('status', 'J', 'steps', 'termination_phase'):
        assert result[field] == original[field], (field, result[field], original[field])
    print(args.case, result['status'], result['J'], result['steps'], len(recorder.states), flush=True)


if __name__ == '__main__':
    main()
