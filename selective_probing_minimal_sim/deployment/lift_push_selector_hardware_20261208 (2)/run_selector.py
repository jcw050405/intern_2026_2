"""Run one offline Lift or Push action selection."""
import argparse
import json
from pathlib import Path

from selector_api import CONDITIONS, DEFAULT_SEED, TASKS, select_action


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('An estimate key appears more than once')
    return result


def render_human(result):
    condition = result['condition']
    estimates = result['input_estimates']
    inputs = ', '.join(f'{k}={v:g} {result["property_units"][k]}' for k, v in estimates.items())
    settings = result['settings']
    lines = [
        f'{result["task"].title()} {condition}',
        f'Measured estimates   {inputs or "none"}',
        f'C2 property          {result["c2_property"]}',
        f'Property grid        {result["property_combinations"]} combinations, '
        '10 endpoint-inclusive points per unmeasured property, equal weights',
        'Property bounds',
    ]
    for name, (low, high) in result['property_bounds'].items():
        lines.append(f'  {name:<22} [{low:g}, {high:g}] {result["property_units"][name]}')
    lines.append('Selected action')
    for name, value in result['action_physical'].items():
        unit = result['action_units'][name]
        low, high = result['action_bounds'][name]
        normalized = result['action_normalized'][name]
        qualifier = ' commanded' if name == 'speed_m_s' else ''
        lines.append(f'  {name:<22} {value:.12g} {unit}{qualifier} '
                     f'[{low:g}, {high:g}], normalized {normalized:.12g}')
    lines.append(f'Predicted expected J  {result["predicted_expected_score"]:.12g}')
    if result['model_name'] == 'B':
        lines.extend([
            f'  Mean gate           {result["expected_gate"]:.12g}',
            f'  Mean positive quality  {result["expected_positive_quality"]:.12g}',
        ])
    lines.extend([
        f'  Objective          {result["score_formula"]}',
        f'Model                {result["model_name"]}, {result["model_type"]}, {result["model_version"]}',
        f'Checkpoint           {result["model_path"]} (SHA-256 {result["checkpoint_sha256"]})',
        f'Score version        {result["score_version"]}',
        f'Package version      {result["package_version"]}',
        f'Selector version     {result["selector_version"]}',
        f'Projected Adam       seed {result["seed"]}, {settings["starts"]} starts, '
        f'{settings["updates"]} updates, learning rate {settings["learning_rate"]:g}, '
        f'betas {settings["beta1"]:g}/{settings["beta2"]:g}, epsilon {settings["epsilon"]:g}',
        f'Winning start / step {result["selected_start"]} / {result["selected_step"]}',
        f'Selector time        {result["selector_elapsed_s"]:.6f} s',
        result['evaluation_status'],
    ])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', required=True, choices=TASKS)
    parser.add_argument('--condition', required=True, choices=CONDITIONS)
    parser.add_argument('--estimates', default='{}', help='JSON object with mass in kg, stiffness in N/mm and dimensionless friction')
    parser.add_argument('--seed', type=int, default=DEFAULT_SEED)
    parser.add_argument('--json', action='store_true', help='print JSON instead of the human-readable report')
    parser.add_argument('--json-output', type=Path, help='also save the same result to a new JSON file')
    args = parser.parse_args()
    try:
        estimates = json.loads(args.estimates, object_pairs_hook=unique_object)
        if not isinstance(estimates, dict):
            raise ValueError('--estimates must be a JSON object')
        if args.json_output and args.json_output.exists():
            raise FileExistsError(args.json_output)
        result = select_action(args.task, args.condition, estimates, args.seed)
        payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if args.json_output:
            with args.json_output.open('x', encoding='utf-8') as stream:
                stream.write(payload + '\n')
        print(payload if args.json else render_human(result))
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
