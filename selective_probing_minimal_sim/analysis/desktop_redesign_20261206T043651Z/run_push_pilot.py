"""One independent attempt at an explicitly authorized simulated Push speed."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'lift_push_final_20261122T112342Z' / 'push_main'
sys.path.insert(0, str(ROOT / 'pilot_source' / 'minimal_scene'))
from research_tasks import run
from research_spec import validate_action

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('speed', type=int, choices=(3, 5, 7))
parser.add_argument('--preflight', action='store_true')
args = parser.parse_args()
row = json.loads((BASE / 'rows' / 'push_0480.json').read_text())
result = row['result']
source = Path(result['config_path'])
calibration = Path(result['calibration_path'])
config = json.loads(source.read_text())
config['actions']['push']['speed_m_s'] = args.speed
validate_action('push', config['actions']['push'])
dt = config['execution']['timestep_s']
distance = config['execution']['push_command_distance_m']
steps = round(distance / args.speed / dt)
if args.preflight:
    print(f'{args.speed} m/s: {steps} steps, {1000*dt*args.speed:.3f} mm per step, '
          f'{1000*steps*dt*args.speed:.3f} mm nominal final increment')
    raise SystemExit(0)

out = ROOT / f'push_{args.speed}m_s'
with out.with_suffix('.attempt.json').open('x') as stream:
    json.dump(dict(seed=row['sample']['seed'], seed_role='baseline design row provenance; runner uses no RNG',
                   source_sample=row['sample']['sample_id'], baseline_config=str(source),
                   baseline_config_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                   calibration=str(calibration),
                   calibration_sha256=hashlib.sha256(calibration.read_bytes()).hexdigest(),
                   requested_speed_m_s=args.speed, nominal_push_steps=steps), stream, indent=2)
cfg = out.with_suffix('.config.json')
with cfg.open('x') as stream:
    json.dump(config, stream, indent=2)
summary = run('push', out, config=cfg, calibration=calibration, force_definition='sum')
print({key: summary.get(key) for key in ('status', 'J', 'termination_phase', 'engineering_result', 'error')})
