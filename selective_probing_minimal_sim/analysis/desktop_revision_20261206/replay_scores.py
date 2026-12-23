"""Recorded score terms for the audited Lift and Push score versions."""
import csv
import json
import math
from textwrap import wrap

MARGINS = {
    'ea361a15f251d8512afd5c47d15fdda76dafa4231311137b5909e3ecee9b447f': .10,
    '88bd465c406b2de91de7da4c1cc736e84eb6822acd55b3d6fca090578021d7e2': 0.,
}


def display(value, units=''):
    if value is None:
        return 'N/A'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, (float, int)):
        return f'{value:.11g}{units}'
    return str(value)


def metric(row, key):
    value = row.get(key)
    return float(value) if value not in ('', None) else None


def point(row, axes):
    values = [metric(row, f'center_{axis}_m') for axis in axes]
    return None if None in values else values


def coordinates(point_values):
    return None if point_values is None else ', '.join(display(x) for x in point_values) + ' m'


def position_terms(error_mm):
    numerator = 1. + math.exp(-5. / 2.)
    exponent = min(700., (error_mm - 5.) / 2.)
    denominator = 1. + math.exp(exponent)
    return numerator, exponent, denominator, numerator / denominator


class ScoreDisplay:
    def __init__(self, path, vertex_count, table_top=None, times=None, phases=None):
        summary = json.loads((path / 'summary.json').read_text())
        self.task = summary['task']
        provenance = path / 'provenance.json'
        sources = json.loads(provenance.read_text()).get('sources', {}) if provenance.is_file() else {}
        self.margin = MARGINS.get(sources.get('research_spec.py'))
        self.vertex_count = vertex_count
        self.table_top = table_top
        self.baseline = point(summary.get('phase_end', {}).get('settle', {}), 'xy')
        self.target = None if self.baseline is None else [self.baseline[0] + .07, self.baseline[1]]
        self.metrics = []
        metrics_path = path / 'metrics.csv'
        if times is not None and metrics_path.is_file():
            with metrics_path.open() as stream:
                rows = list(csv.DictReader(stream))
            if len(rows) == len(times) and all(
                metric(row, 'time_state_s') == stamp and row['phase'] == phase
                for row, stamp, phase in zip(rows, times, phases)
            ):
                self.metrics = rows
        stored_j = summary.get('J')
        recorded = 'null' if 'J' in summary and stored_j is None else display(stored_j)
        rows = [('FINAL / frozen score', self.task.upper()), ('J stored', recorded)]
        raw = summary.get('raw_score')
        is_scored = stored_j is not None
        self.recomputed = None
        if self.task == 'lift':
            rows += self.lift_rows(summary, is_scored)
        elif self.task == 'push':
            rows += self.push_rows(summary, is_scored)
        if self.recomputed is not None and not math.isclose(self.recomputed, stored_j, rel_tol=1e-12, abs_tol=1e-13):
            raise ValueError(f'Reconstructed score differs from stored J in {path}')
        rows += [('Raw score stored', display(raw)), ('J reconstructed', display(self.recomputed)),
                 ('FINAL / evaluation status', ''),
                 ('Status / last phase', f"{summary.get('status', 'N/A')} / {summary.get('termination_phase', 'N/A')}"),
                 ('Evaluation complete / valid', ' / '.join(display(summary.get(k)) for k in
                                                            ('evaluation_complete', 'score_valid')))]
        for label, key in (('Result', 'engineering_result'), ('Failure', 'failure_reason'), ('Error', 'error')):
            if summary.get(key):
                lines = wrap(str(summary[key]), width=76)
                rows += [(label, lines[0]), *(('', line) for line in lines[1:])]
        self.final_rows = rows
        self.labels, self.values = self.columns(rows)

    @staticmethod
    def columns(rows):
        return tuple('\n'.join(column) for column in zip(*rows))

    @classmethod
    def pages(cls, rows):
        """Keep each column comfortably below MuJoCo's 500-byte overlay limit."""
        page = []
        counts = [0, 0]
        for row in rows:
            widths = [len(value.encode())+1 for value in row]
            if page and max(a+b for a,b in zip(counts,widths)) >= 480:
                yield len(page), cls.columns(page)
                page = []
                counts = [0, 0]
            page.append(row)
            counts = [a+b for a,b in zip(counts,widths)]
        if page:
            yield len(page), cls.columns(page)

    def lift_rows(self, summary, is_scored):
        compression = summary.get('max_compression_fraction')
        r = summary.get('R_hold')
        clipped = None if r is None else min(1., max(0., r))
        delta = exponent = denominator = shape_unclipped = shape = None
        numerator = 1. + math.exp(-.08 / .03)
        if compression is not None and self.margin is not None:
            delta = max(0., compression - self.margin)
            exponent = min(700., (delta - .08) / .03)
            denominator = 1. + math.exp(exponent)
            shape_unclipped = numerator / denominator
            shape = min(1., shape_unclipped)
        if is_scored and clipped is not None and shape is not None:
            self.recomputed = clipped * shape
        observed = summary.get('phase_end', {}).get('done', {})
        return [
            ('Rule', 'J = clip(R_hold,0,1) * Q_shape'),
            ('Threshold / hold window', '0.05 m / 4 s' if self.margin is not None else 'N/A'),
            ('Valid hold / elapsed', f"{display(metric(observed, 'hold_valid_time_s'),' s')} / {display(summary.get('hold_elapsed_s'),' s')}"),
            ('Hold start', display(summary.get('hold_window_start_s'), ' s')),
            ('R_hold raw / clipped', f'{display(r)} / {display(clipped)}'),
            ('Max compression / margin', f'{display(compression)} / {display(self.margin)}'),
            ('delta = max(0,compression-margin)', display(delta)),
            ('Shape r / s / exponent cap', '0.08 / 0.03 / 700' if self.margin is not None else 'N/A'),
            ('Shape exponent / numerator / denominator', ' / '.join(map(display, (exponent, numerator if self.margin is not None else None, denominator)))),
            ('Q_shape raw / clipped / stored',
             ' / '.join(map(display, (shape_unclipped, shape, summary.get('Q_shape'))))),
        ]

    def push_rows(self, summary, is_scored):
        e_m = summary.get('position_error_m')
        e = None if e_m is None else e_m * 1000.
        numerator = exponent = denominator = position = None
        known_formula = self.margin is not None
        if e is not None and known_formula:
            numerator, exponent, denominator, position = position_terms(e)
        fallen = summary.get('fallen')
        multiplier = None if fallen is None else int(not fallen)
        recontact = summary.get('recontact')
        if is_scored and multiplier is not None and position is not None:
            self.recomputed = multiplier * position
        final = summary.get('phase_end', {}).get('done', {}) if e is not None else {}
        evaluated_center = point(final, 'xy')
        error_xy = None
        if evaluated_center is not None and self.target is not None and known_formula:
            error_xy = ', '.join(display(1000.*(actual-target))
                                 for actual,target in zip(evaluated_center,self.target)) + ' mm'
        # A valid observed physical failure is scored by its own branch after a
        # measured release. That branch does not persist a recontact boolean.
        release_gate = None
        if known_formula and summary.get('post_release_s') is not None:
            release_gate = summary['post_release_s'] >= .3 - 1e-12
        return [
            ('Rule', 'J = Fall multiplier * Q_pos; null if evaluation rejected'),
            ('Baseline XY / +X target translation', f"{display(coordinates(self.baseline))} / {'70 mm' if known_formula else 'N/A'}"),
            ('Target XY', display(coordinates(self.target) if known_formula else None)),
            ('Evaluated center XY', display(coordinates(evaluated_center))),
            ('XY error vector', display(error_xy)),
            ('Target XY error e', display(e, ' mm')),
            ('Position r / s / exponent cap', '5 mm / 2 mm / 700' if known_formula else 'N/A'),
            ('Position exponent / numerator / denominator', ' / '.join(map(display, (exponent, numerator, denominator)))),
            ('Q_pos before fall override', display(position)),
            ('Outside pts / all pts', f"{display(metric(final, 'outside_table_vertices'))} / {self.vertex_count}"),
            ('Center z / table top', f"{display(metric(final,'center_z_m'),' m')} / {display(self.table_top,' m')}"),
            ('Fallen / Fall multiplier', f'{display(fallen)} / {display(multiplier)}'),
            ('Release time / no-contact duration', f"{display(summary.get('release_s'),' s')} / {display(summary.get('post_release_s'),' s')}"),
            ('0.3 s release gate / recontact', f'{display(release_gate)} / {display(recontact)}'),
        ]

    def live_rows(self, index):
        row = self.metrics[index] if self.metrics else {}
        rows = [('Recorded frame only', 'diagnostics')]
        if self.task == 'lift':
            rows += [
                ('Envelope height / running compression',
                 f"{display(metric(row,'collision_bottom_m'),' m')} / {display(metric(row,'max_compression_fraction'))}"),
                ('Running valid hold / elapsed',
                 f"{display(metric(row,'hold_valid_time_s'),' s')} / {display(metric(row,'hold_elapsed_s'),' s')}"),
            ]
        elif self.task == 'push':
            center = point(row, 'xy')
            error = math.dist(center, self.target) * 1000. if center and self.target and self.margin is not None else None
            rows += [
                ('Instant XY error / position term',
                 f"{display(error,' mm')} / {display(position_terms(error)[-1] if error is not None else None)}"),
                ('Outside points / robot contacts',
                 f"{display(metric(row,'outside_table_vertices'))} / {display(metric(row,'robot_contacts_current'))}"),
            ]
        return rows
