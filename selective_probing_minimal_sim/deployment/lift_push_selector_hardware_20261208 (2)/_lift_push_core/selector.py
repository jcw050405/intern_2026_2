"""Frozen A-stage score models and C0/C1/C2 projected Adam action selection.

No simulator, sensor, ROS or training imports. Public estimate units are kg,
N/mm and dimensionless. Estimates are externally supplied, not oracle inputs.
"""
from dataclasses import asdict, dataclass
import hashlib
from itertools import product
import json
from numbers import Real
from pathlib import Path
import types
import numpy as np

DEFAULT_ARTIFACTS = Path(__file__).resolve().parents[1]/'a1_a4_20261117T103914Z'
PROPERTIES = ('mass_kg','keff_N_mm','mu_table')
EXPECTED_COLUMNS = {
    'lift': [*PROPERTIES,'grip_force_N','height_ratio','acceleration_m_s2'],
    'push': [*PROPERTIES,'speed_m_s','height_ratio','lateral_offset_ratio'],
}
EXPECTED_BOUNDS = {
    'lift': [[.01,.2],[.3,1.],[.1,1.],[.3,3.],[.55,1.],[.05,.20]],
    'push': [[.01,.2],[.3,1.],[.1,1.],[.01,.05],[.55,.90],[-.15,.15]],
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _matrix(value, columns, name):
    array = np.asarray(value,dtype=float)
    if array.ndim != 2 or array.shape[1] != columns or not len(array) or not np.isfinite(array).all():
        raise ValueError(f'{name} must be a finite nonempty N x {columns} array')
    return array


def property_grid(condition, estimates, bounds, c2_property):
    """Return physical property combinations; extra/missing keys are rejected.

    Endpoint-inclusive equal-weight discrete quadrature is an explicit initial
    implementation choice. It is not exactly the continuous-uniform integral.
    """
    if condition not in ('C0','C1','C2') or c2_property not in PROPERTIES:
        raise ValueError('Expected C0/C1/C2 and one of the three C2 properties')
    if estimates is None:
        estimates = {}
    if not isinstance(estimates,dict):
        raise ValueError('Pass a dictionary of externally estimated properties')
    expected = set() if condition == 'C0' else set(PROPERTIES) if condition == 'C1' else {c2_property}
    if set(estimates) != expected:
        raise ValueError(f'{condition} accepts exactly these estimate keys: {sorted(expected)}')
    bounds = np.asarray(bounds,dtype=float)
    if bounds.shape != (3,2) or not np.isfinite(bounds).all() or np.any(bounds[:,1] <= bounds[:,0]):
        raise ValueError('Expected finite ordered property bounds')
    axes = []
    for j,key in enumerate(PROPERTIES):
        if key in estimates:
            value = estimates[key]
            if isinstance(value,(bool,np.bool_)) or not isinstance(value,Real) or not np.isfinite(value) or not bounds[j,0] <= value <= bounds[j,1]:
                raise ValueError(f'{key} estimate must be numeric in {bounds[j].tolist()} (physical units)')
            axes.append([float(value)])
        else:
            axes.append(np.linspace(*bounds[j],10,endpoint=True))
    return np.array(list(product(*axes)),dtype=float)


class FrozenModel:
    """Reuse the original MLP forward implementation, expose an input derivative."""
    def __init__(self, task, artifacts_dir=DEFAULT_ARTIFACTS):
        if task not in EXPECTED_COLUMNS:
            raise ValueError('Only Lift and Push are authorized')
        folder = Path(artifacts_dir).resolve()
        manifest = json.loads((folder/'artifact_manifest.json').read_text())
        names = ['mlp.py',f'{task}_model.npz',f'{task}_normalization.json','c2_selection.json']
        self.source_hashes = {}
        for name in names:
            digest = sha256(folder/name)
            if digest != manifest[name]['sha256']:
                raise ValueError(f'A-stage artifact hash mismatch: {name}')
            self.source_hashes[name] = digest
        # exec the existing trusted module without creating __pycache__ in A.
        module = types.ModuleType('_frozen_a_stage_mlp')
        exec(compile((folder/'mlp.py').read_bytes(),str(folder/'mlp.py'),'exec'),module.__dict__)
        self.model,self.bounds,self.columns = module.MLP.load(folder/f'{task}_model.npz')
        self.normalization = json.loads((folder/f'{task}_normalization.json').read_text())
        with np.load(folder/f'{task}_model.npz',allow_pickle=False) as z:
            metadata = json.loads(str(z['metadata']))
        if metadata != dict(hidden='tanh',output='sigmoid',target='continuous J',normalization='(x-low)/(high-low)'):
            raise ValueError('Unsupported MLP activation/normalization metadata')
        if self.columns != EXPECTED_COLUMNS[task] or self.normalization['columns'] != self.columns:
            raise ValueError('Unexpected input column order')
        if self.normalization['formula'] != '(physical_input-low)/(high-low)':
            raise ValueError('Unexpected normalization formula')
        if not np.array_equal(self.bounds,EXPECTED_BOUNDS[task]) or not np.array_equal(self.bounds,self.normalization['bounds']):
            raise ValueError('Saved model bounds disagree with approved normalization')
        if self.model.sizes != (6,64,32,1):
            raise ValueError('Unexpected A-stage architecture')
        self.task,self.artifacts_dir = task,folder
        self.c2_record = json.loads((folder/'c2_selection.json').read_text())[task]
        self.default_c2 = self.c2_record['selected_C2_property']
        self.bounds.setflags(write=False)
        for parameter in self.model.parameters():
            parameter.setflags(write=False)

    def normalize(self, physical):
        x = _matrix(physical,6,'Physical MLP inputs')
        if np.any(x < self.bounds[:,0]) or np.any(x > self.bounds[:,1]):
            raise ValueError('Physical MLP input outside approved bounds; mass is in kg')
        return (x-self.bounds[:,0])/(self.bounds[:,1]-self.bounds[:,0])

    def normalize_properties(self, physical):
        x = _matrix(physical,3,'Physical properties')
        b = self.bounds[:3]
        if np.any(x < b[:,0]) or np.any(x > b[:,1]):
            raise ValueError('Physical properties outside approved bounds')
        return (x-b[:,0])/(b[:,1]-b[:,0])

    def denormalize_actions(self, normalized):
        u = _matrix(normalized,3,'Normalized actions')
        if np.any(u < 0) or np.any(u > 1):
            raise ValueError('Normalized actions must lie in [0,1]')
        return self.bounds[3:,0]+u*(self.bounds[3:,1]-self.bounds[3:,0])

    def score_input_gradient(self, normalized):
        x = _matrix(normalized,6,'Normalized MLP inputs')
        activations = self.model.forward(x)
        pred = activations[-1]
        delta = pred*(1-pred)
        # Per-row dJ/dx. No weight gradients, optimizer or parameter mutation.
        for layer in reversed(range(len(self.model.weights))):
            delta = delta @ self.model.weights[layer].T
            if layer:
                delta *= 1-activations[layer]**2
        return pred[:,0],delta


class ExpectedScore:
    """Use the identical fixed property combinations for all candidate actions."""
    def __init__(self, model, physical_properties):
        self.model = model
        self.properties = model.normalize_properties(physical_properties)
        self.properties.setflags(write=False)

    def __call__(self, actions):
        actions = _matrix(actions,3,'Normalized actions')
        if np.any(actions < 0) or np.any(actions > 1):
            raise ValueError('Actions outside [0,1]')
        na,nt = len(actions),len(self.properties)
        x = np.concatenate((np.tile(self.properties,(na,1)),np.repeat(actions,nt,axis=0)),axis=1)
        pred,grad = self.model.score_input_gradient(x)
        return pred.reshape(na,nt).mean(axis=1),grad[:,3:].reshape(na,nt,3).mean(axis=1)


@dataclass(frozen=True)
class OptimizerSettings:
    starts: int = 8
    updates: int = 50
    learning_rate: float = .03
    beta1: float = .9
    beta2: float = .999
    epsilon: float = 1e-8

    def __post_init__(self):
        for name in ('starts','updates'):
            value = getattr(self,name)
            if isinstance(value,bool) or not isinstance(value,int) or value < 1:
                raise ValueError(f'{name} must be a positive integer')
        for name in ('learning_rate','epsilon'):
            value = getattr(self,name)
            if not np.isfinite(value) or value <= 0:
                raise ValueError(f'{name} must be finite and positive')
        if not 0 <= self.beta1 < 1 or not 0 <= self.beta2 < 1:
            raise ValueError('Adam betas must be in [0,1)')


def starting_points(seed, settings):
    if isinstance(seed,bool) or not isinstance(seed,(int,np.integer)) or seed < 0:
        raise ValueError('Seed must be a nonnegative integer')
    return np.random.default_rng(seed).uniform(0,1,(settings.starts,3))


def multistart_adam(objective, seed, settings=OptimizerSettings()):
    actions = starting_points(seed,settings)
    mom,velocity = np.zeros_like(actions),np.zeros_like(actions)
    action_history,score_history = [],[]
    for step in range(settings.updates+1):
        scores,gradient = objective(actions)
        if scores.shape != (settings.starts,) or gradient.shape != actions.shape or not np.isfinite(scores).all() or not np.isfinite(gradient).all():
            raise ValueError('Objective must return finite independent scores and action gradients')
        action_history.append(actions.copy())
        score_history.append(scores.copy())
        if step == settings.updates:
            break
        mom = settings.beta1*mom+(1-settings.beta1)*gradient
        velocity = settings.beta2*velocity+(1-settings.beta2)*gradient**2
        corrected_mom = mom/(1-settings.beta1**(step+1))
        corrected_velocity = velocity/(1-settings.beta2**(step+1))
        # PLUS: ascent of expected score, with immediate projection each update.
        actions = np.clip(actions+settings.learning_rate*corrected_mom/(np.sqrt(corrected_velocity)+settings.epsilon),0,1)
    action_history,score_history = np.array(action_history),np.array(score_history)
    best_steps = np.argmax(score_history,axis=0)
    best_scores = score_history[best_steps,np.arange(settings.starts)]
    winner = int(np.argmax(best_scores))
    best_step = int(best_steps[winner])
    return dict(action=action_history[best_step,winner].tolist(),score=float(best_scores[winner]),
        selected_start=winner,selected_step=best_step,
        initial_actions=action_history[0].tolist(),
        per_start=[dict(start=i,initial_score=float(score_history[0,i]),
            final_score=float(score_history[-1,i]),best_score=float(best_scores[i]),
            best_step=int(best_steps[i]),initial_action=action_history[0,i].tolist(),
            final_action=action_history[-1,i].tolist(),best_action=action_history[best_steps[i],i].tolist())
            for i in range(settings.starts)],
        score_history=score_history.tolist(),action_history=action_history.tolist())


class ActionSelector:
    """Reusable, sensor-independent callable API for externally estimated inputs."""
    def __init__(self, task, artifacts_dir=DEFAULT_ARTIFACTS, c2_property=None,
                 settings=OptimizerSettings()):
        self.frozen = FrozenModel(task,artifacts_dir)
        self.settings = settings
        self.c2_property = c2_property if c2_property is not None else self.frozen.default_c2
        if self.c2_property not in PROPERTIES:
            raise ValueError('C2 must be one of the three physical properties')

    def objective(self, condition, estimates=None):
        grid = property_grid(condition,estimates,self.frozen.bounds[:3],self.c2_property)
        return ExpectedScore(self.frozen,grid),grid

    def select(self, condition, estimates=None, seed=20261117):
        objective,grid = self.objective(condition,estimates)
        result = multistart_adam(objective,seed,self.settings)
        normalized = np.array(result['action'])
        physical = self.frozen.denormalize_actions(normalized[None,:])[0]
        known = [] if condition == 'C0' else list(PROPERTIES) if condition == 'C1' else [self.c2_property]
        return dict(task=self.frozen.task,condition=condition,
            input_estimates={k:float(estimates[k]) for k in known},known_properties=known,
            estimate_source='externally supplied probing estimates; no sensor implementation in this module' if known else 'no measured property input',
            property_units=dict(zip(PROPERTIES,self.frozen.normalization['units'][:3])),
            property_combinations=len(grid),grid=dict(points_per_unknown=10,endpoints_included=True,
                weighting='equal discrete mean',spacing_physical=((self.frozen.bounds[:3,1]-self.frozen.bounds[:3,0])/9).tolist()),
            c2_property=self.c2_property,c2_matches_A_stage=self.c2_property == self.frozen.default_c2,
            c2_uncertainty=(self.frozen.c2_record['uncertainty'] if self.c2_property == self.frozen.default_c2
                else f'Explicit C2 property override; no Sobol dominance claim for {self.c2_property}. A-stage default remains {self.frozen.default_c2}.'),
            action_normalized=dict(zip(self.frozen.columns[3:],normalized.tolist())),
            action_physical=dict(zip(self.frozen.columns[3:],physical.tolist())),
            action_units=dict(zip(self.frozen.columns[3:],self.frozen.normalization['units'][3:])),
            predicted_expected_score=result['score'],settings=asdict(self.settings),seed=int(seed),
            selection_rule=f'best visited point per start (steps 0..{self.settings.updates}), then highest among starts; first-start/first-step ties',
            model_path=str(self.frozen.artifacts_dir/f'{self.frozen.task}_model.npz'),
            source_hashes=self.frozen.source_hashes,normalization=self.frozen.normalization,
            optimizer_trace=result,actual_task_score=None,
            evaluation_status='MLP objective optimization only; no MuJoCo or hardware evaluation')
