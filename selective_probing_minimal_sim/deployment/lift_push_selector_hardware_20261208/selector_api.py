"""NumPy inference and C0/C1/C2 selection for the final Lift and Push models."""
import json
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import numpy as np

from _lift_push_core import selector as base
from _lift_push_core.mlp import MLP

ROOT = Path(__file__).resolve().parent
DEFAULT_SEED = 20261124
TASKS = ('lift', 'push')
CONDITIONS = ('C0', 'C1', 'C2')
SETTINGS = base.OptimizerSettings()
BOUNDS = {
    'lift': [[.01,.2],[.3,1.],[.1,1.],[.3,6.],[.55,1.],[.05,.20]],
    'push': [[.01,.2],[.3,1.],[.1,1.],[.05,2.],[.55,.90],[-.15,.15]],
}
UNITS = {
    'lift': ['kg', 'N/mm', 'dimensionless', 'N', 'H ratio', 'm/s^2'],
    'push': ['kg', 'N/mm', 'dimensionless', 'm/s', 'H ratio', 'W ratio'],
}
ARCHITECTURES = {'M0': (6,64,32,1), 'A': (6,64,32,1), 'B': (6,32,16,1)}
MODEL_TYPES = {'M0': 'single-output MSE MLP', 'A': 'single-output soft-BCE MLP', 'B': 'Hurdle MLP'}
CORE_HASHES = {
    '_lift_push_core/selector.py': '45059e200e58d00e89c3766028922193352b39af01b76ef890da71651038b0fc',
    '_lift_push_core/mlp.py': '23dad68cb10d37b9945b077d45cc877cd75c6371fdc6710d6b907e51b2179b5e',
}


def read_record(value):
    result = value if isinstance(value, dict) else json.loads(Path(value).read_text(encoding='utf-8'))
    if not isinstance(result, dict):
        raise ValueError('Expected a JSON object')
    return result


def input_gradient(network, normalized):
    """Per-sample derivative of the original tanh/sigmoid MLP."""
    activations = network.forward(normalized)
    prediction = activations[-1]
    delta = prediction*(1-prediction)
    for layer in reversed(range(len(network.weights))):
        delta = delta @ network.weights[layer].T
        if layer:
            delta *= 1-activations[layer]**2
    return prediction[:, 0], delta


class FrozenCheckpoint(base.FrozenModel):
    """Load the comparison NPZ format and retain the original transforms."""
    def __init__(self, task, checkpoint, normalization):
        if task not in TASKS:
            raise ValueError('Expected task lift or push')
        self.task = task
        self.checkpoint = Path(checkpoint)
        self.normalization = read_record(normalization)
        self.bounds = np.array(BOUNDS[task], dtype=float)
        self.bounds.setflags(write=False)
        self.columns = base.EXPECTED_COLUMNS[task]
        self.units = UNITS[task]
        accepted_units = [self.units]
        if task == 'push':
            accepted_units.append([*self.units[:3], 'm/s command', *self.units[4:]])
        if (self.normalization.get('columns') != self.columns
                or self.normalization.get('units') not in accepted_units
                or not np.array_equal(self.normalization.get('bounds'), self.bounds)
                or self.normalization.get('formula') != '(physical_input-low)/(high-low)'):
            raise ValueError(f'Unexpected physical columns, bounds, units or normalization for {task}')

        with np.load(self.checkpoint, allow_pickle=False) as archive:
            self.name = str(archive['name'])
            self.architecture = ARCHITECTURES.get(self.name)
            if (self.architecture is None or tuple(archive['sizes']) != self.architecture
                    or not np.array_equal(archive['bounds'], self.bounds)
                    or archive['columns'].tolist() != self.columns):
                raise ValueError(f'Unexpected checkpoint architecture or physical inputs for {task}')
            self.networks = {}
            for branch in (('gate', 'quality') if self.name == 'B' else ('score',)):
                network = MLP(self.architecture, seed=20262124)
                for index, parameter in enumerate(network.parameters()):
                    saved = archive[f'{branch}_p{index}']
                    if (saved.shape != parameter.shape or saved.dtype != np.float64
                            or not np.isfinite(saved).all()):
                        raise ValueError(f'Invalid {branch} parameters in checkpoint')
                    parameter[...] = saved
                    parameter.setflags(write=False)
                self.networks[branch] = network

    def score_input_gradient(self, normalized):
        normalized = base._matrix(normalized, 6, 'Normalized MLP inputs')
        if self.name != 'B':
            return input_gradient(self.networks['score'], normalized)
        gate, grad_gate = input_gradient(self.networks['gate'], normalized)
        quality, grad_quality = input_gradient(self.networks['quality'], normalized)
        return gate*quality, quality[:, None]*grad_gate + gate[:, None]*grad_quality


class ActionSelector(base.ActionSelector):
    """Load a packaged task once and select actions for measured inputs."""
    def __init__(self, task):
        if task not in TASKS:
            raise ValueError('Expected task lift or push')
        bundle = read_record(ROOT/'bundle_info.json')
        record = bundle['models'][task]
        hashes = CORE_HASHES | record['sha256'] | {'c2_selection.json': bundle['c2_selection_sha256']}
        for relative, digest in hashes.items():
            if base.sha256(ROOT/relative) != digest:
                raise ValueError(f'Artifact SHA-256 mismatch for {relative}')
        self._initialize(
            task, ROOT/record['checkpoint'], ROOT/record['normalization'],
            read_record(ROOT/'c2_selection.json')[task], record, bundle['package_version'],
        )

    def _initialize(self, task, checkpoint, normalization, c2, version, package_version):
        self.frozen = FrozenCheckpoint(task, checkpoint, normalization)
        self.c2_record = read_record(c2)
        self.c2_property = self.c2_record.get('selected_C2_property')
        if self.c2_property not in base.PROPERTIES or (task == 'lift' and self.c2_property != 'mass_kg'):
            raise ValueError(f'Invalid C2 property for {task}')
        if 'name' in version and version['name'] != self.frozen.name:
            raise ValueError(f'Checkpoint model family disagrees with metadata for {task}')
        self.model_version = version['model_version']
        self.checkpoint_sha256 = version['checkpoint_sha256']
        self.package_version = package_version
        self.settings = SETTINGS

    def select(self, condition, estimates=None, seed=DEFAULT_SEED):
        frozen = self.frozen
        try:
            objective, grid = self.objective(condition, estimates)
        except (TypeError, OverflowError) as error:
            raise ValueError('Measured properties must be finite numeric values in physical units') from error

        start = perf_counter()
        optimization = base.multistart_adam(objective, seed, self.settings)
        elapsed = perf_counter() - start
        normalized = np.array(optimization['action'])
        physical = frozen.denormalize_actions(normalized[None, :])[0]
        names, units = frozen.columns, frozen.units
        known = [name for name in base.PROPERTIES if name in (estimates or {})]
        result = dict(
            task=frozen.task, condition=condition, input_estimates={key: float(estimates[key]) for key in known},
            known_properties=known, c2_property=self.c2_property, c2_selection=self.c2_record,
            property_units=dict(zip(names[:3], units[:3])), property_bounds=dict(zip(names[:3], frozen.bounds[:3].tolist())),
            property_combinations=len(grid), grid=dict(points_per_unknown=10, endpoints_included=True,
                weighting='equal discrete mean', prior='independent uniform over each unmeasured property bound'),
            action_normalized=dict(zip(names[3:], normalized.tolist())),
            action_physical=dict(zip(names[3:], physical.tolist())),
            action_units=dict(zip(names[3:], units[3:])), action_bounds=dict(zip(names[3:], frozen.bounds[3:].tolist())),
            predicted_expected_score=optimization['score'], actual_task_score=None,
            selected_start=optimization['selected_start'], selected_step=optimization['selected_step'],
            seed=int(seed), settings=asdict(self.settings),
            selection_rule='Highest score among all visited points, with ties resolved by earliest start and step',
            model_name=frozen.name, model_type=MODEL_TYPES[frozen.name], model_version=self.model_version,
            architecture=list(frozen.architecture), score_version=frozen.normalization.get('data_score_version'),
            model_path=frozen.checkpoint.name, checkpoint_sha256=self.checkpoint_sha256,
            package_version=self.package_version, selector_version='projected_adam_20261117T112513Z',
            source_hashes=CORE_HASHES.copy(), normalization=frozen.normalization, selector_elapsed_s=elapsed,
            evaluation_status='Offline prediction of expected simulation task score J',
        )
        if frozen.name == 'B':
            inputs = np.column_stack((objective.properties, np.broadcast_to(normalized, (len(grid), 3))))
            gates = frozen.networks['gate'].predict(inputs)
            qualities = frozen.networks['quality'].predict(inputs)
            result.update(
                expected_gate=float(gates.mean()),
                expected_positive_quality=float(qualities.mean()),
                score_formula='mean(gate * positive_quality) over the property grid',
            )
        else:
            result['score_formula'] = 'mean(predicted J) over the property grid'
        if frozen.task == 'push':
            result['speed_semantics'] = 'commanded Push speed'
        return result


class _CandidateSelector(ActionSelector):
    def __init__(self, task, checkpoint, normalization, c2):
        checkpoint = Path(checkpoint)
        version = dict(model_version=checkpoint.stem, checkpoint_sha256=base.sha256(checkpoint))
        self._initialize(task, checkpoint, normalization, c2, version, None)


def select_action(task, condition, estimates=None, seed=DEFAULT_SEED):
    """Select using the packaged model. Estimates use kg, N/mm and dimensionless μ."""
    return ActionSelector(task).select(condition, estimates, seed)


def select_from_checkpoint(task, condition, estimates=None, *, checkpoint, normalization, c2, seed=DEFAULT_SEED):
    """Evaluate a comparison-format candidate without loading a deployed bundle."""
    return _CandidateSelector(task, checkpoint, normalization, c2).select(condition, estimates, seed)
