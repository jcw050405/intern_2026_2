"""Final score factors from archived episode metadata."""
import json
import math

LIFT_MARGINS = {
    'ea361a15f251d8512afd5c47d15fdda76dafa4231311137b5909e3ecee9b447f': .10,
    '88bd465c406b2de91de7da4c1cc736e84eb6822acd55b3d6fca090578021d7e2': 0.,
}
PUSH_SCORE_VERSIONS = {*LIFT_MARGINS,
    '24ea5974237402a2e25d2cae354b5e6a4100c00fb602458ea04d4fe2ad2fb',
}

ACTION_DISPLAY = {
    'lift': (
        ('grip_force_N', 'Grip normal force sum [N]', 4),
        ('height_ratio', 'Grasp height [H]', 5),
        ('acceleration_m_s2', 'Lift acceleration [m/s²]', 4),
    ),
    'push': (
        ('speed_m_s', 'Commanded Push speed [m/s]', 5),
        ('height_ratio', 'Contact height [H]', 5),
        ('lateral_offset_ratio', 'Lateral offset [W]', 5),
    ),
}


def recorded_inputs(path, task):
    """Read the six episode inputs once and retain missing values as N/A."""
    if task not in ACTION_DISPLAY:
        return (), ()

    def read(name):
        file = path / name
        return json.loads(file.read_text()) if file.is_file() else {}

    config = read('configuration.json')
    action = {**read('action.json').get('action', {}),
              **config.get('actions', {}).get(task, {})}
    scene = read('scene_config.json')
    calibration = read('calibration.json')
    props = {key: value for key, value in config.get('properties', {}).items()
             if value is not None}
    props.setdefault('mass_kg', scene.get('block_mass_kg'))
    props.setdefault('keff_N_mm', calibration.get('target_keff_N_mm'))
    props.setdefault('mu_table', scene.get('mu_table'))
    actions = tuple((label,action.get(key),dec) for key,label,dec in ACTION_DISPLAY[task])
    properties = (
        ('Object mass [kg]', props['mass_kg'], 6),
        ('Target stiffness [N/mm]', props['keff_N_mm'], 6),
        ('Table friction', props['mu_table'], 6),
    )
    return actions, properties


def score_terms(path, summary):
    """Use logged factors or the score formula identified by its source hash."""
    path = path / 'provenance.json'
    sources = json.loads(path.read_text()).get('sources', {}) if path.is_file() else {}
    spec = sources.get('research_spec.py')
    task = summary['task']
    if task == 'lift':
        hold = summary.get('R_hold')
        hold = None if hold is None else min(1.,max(0.,hold))
        shape = summary.get('Q_shape')
        if shape is None and spec in LIFT_MARGINS and summary.get('max_compression_fraction') is not None:
            delta = max(0.,summary['max_compression_fraction']-LIFT_MARGINS[spec])
            exponent = min(700.,(delta-.08)/.03)
            shape = min(1.,(1.+math.exp(-.08/.03))/(1.+math.exp(exponent)))
        return (('R_hold', hold, 4), ('Q_shape', shape, 4))
    if task == 'push':
        position = summary.get('Q_pos')
        if position is None and spec in PUSH_SCORE_VERSIONS and summary.get('position_error_m') is not None:
            exponent = min(700.,(1000.*summary['position_error_m']-5.)/2.)
            position = (1.+math.exp(-2.5))/(1.+math.exp(exponent))
        fallen = summary.get('fallen')
        multiplier = None if fallen is None else int(not fallen)
        return (('Q_pos', position, 4), ('Fall multiplier', multiplier, 0))
    if task == 'insertion' and summary.get('score_version') == 'fixed_initial_end_edges_min_depth_v1':
        outside = summary.get('fully_out')
        multiplier = None if outside is None else int(not outside)
        return (('Q_depth', summary.get('Q_depth'), 4), ('Q_shape', summary.get('Q_shape'), 4),
                ('Fully-out multiplier', multiplier, 0))
    return ()


def display_text(task,time_s,J,terms,inputs=((),())):
    def show(value,decimals):
        return 'N/A' if value is None or not math.isfinite(value) else f'{value:.{decimals}f}'

    lines = [f'TASK: {task.upper()}',f'Time: {time_s:.3f} s',f'J: {show(J,4)}']
    lines.extend(f'{name}: {show(value,decimals)}' for name,value,decimals in terms)
    for group in inputs:
        if group:
            lines.append('')
            lines.extend(f'{name}: {show(value,decimals)}' for name,value,decimals in group)
    return '\n'.join(lines)
