"""Summarize the friction sweep from its original per-step observations."""
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[1]
sys.path.append(str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

CASE_HEIGHTS = (.65, .75)
LEVELS = (.5, .75, 1., 1.5, 2.)


def json_at(path):
    return json.loads(path.read_text())


def summarize(episode):
    pilot = json_at(episode/'friction_pilot.json')
    summary = json_at(episode/'summary.json')
    config = json_at(episode/'configuration.json')
    assert not pilot['other_flex_geoms'] and pilot['rigid_table_solved']==0
    assert pilot['rigid_pad_mu']==[[.5,.5]]
    mu = pilot['mu_object_gripper']
    assert pilot['effective_mu']['distal_flex']==[[mu,mu]]
    table_mu = config['properties']['mu_table']
    assert pilot['effective_mu']['table_flex']==[[table_mu,table_mu]]
    events = [json.loads(line) for line in (episode/'events.jsonl').read_text().splitlines()]
    t0 = next(e['time_s'] for e in events if e['type']=='first_contact')
    table_hit = next((e for e in events if e['type']=='robot_table_contact'),None)
    with (episode/'friction_steps.csv').open(newline='') as f:
        steps = list(csv.DictReader(f))
    at_push = [x for x in steps if x['phase']=='push']
    active = [x for x in at_push if int(x['active_contacts'])]
    last_before_touch = [x for x in steps if x['phase']=='approach'][-1]
    z_before = float(last_before_touch['ee_z_m'])
    actual_z = np.array([float(x['ee_z_m']) for x in at_push])
    z_target = np.array([float(x['target_z_m']) for x in at_push])
    active_fz = np.array([float(x['object_ee_Fz_N']) for x in active])
    push_fz = np.array([float(x['object_ee_Fz_N']) for x in at_push])
    z_drag = np.array([float(x['object_ee_friction_Fz_N']) for x in at_push])
    target_t = t0 + .20
    matched = min(at_push, key=lambda x: abs(float(x['time_s']) - target_t))
    same_time = abs(float(matched['time_s']) - target_t) < .00025
    err = summary.get('position_error_m')
    qpos = (1.+math.exp(-2.5))/(1.+math.exp(min(700.,(err*1000.-5.)/2.))) if err is not None else None
    return dict(episode=episode.name, path=str(episode.relative_to(ROOT)), mu=mu,
                speed_m_s=config['actions']['push']['speed_m_s'], height_H=config['actions']['push']['height_ratio'],
                offset_W=config['actions']['push']['lateral_offset_ratio'], properties=config['properties'],
                effective_mu_table=table_mu, status=summary['status'], J=summary['J'],
                failure_reason=summary.get('failure_reason') or summary.get('error'),
                terminal_phase=summary['termination_phase'], score_position_error_mm=err*1000 if err is not None else None,
                Q_pos=qpos, fallen=summary.get('fallen'),
                displacement_x_mm=summary['actual_displacement_m'][0]*1000 if 'actual_displacement_m' in summary else None,
                ee_drop_mm=1000*float(z_before-actual_z.min()),
                max_abs_ee_z_error_mm=1000*float(np.max(np.abs(actual_z-z_target))),
                minimum_ee_pitch_deg=min(float(x['ee_pitch_deg']) for x in at_push),
                ee_drop_at_200ms_mm=1000*(z_before-float(matched['ee_z_m'])) if same_time else None,
                ee_pitch_at_200ms_deg=float(matched['ee_pitch_deg']) if same_time else None,
                mean_push_Fz_N=float(push_fz.mean()), peak_abs_push_Fz_N=float(np.abs(push_fz).max()),
                mean_push_friction_Fz_N=float(z_drag.mean()),
                down_force_active_fraction=float(np.mean(active_fz<0)),
                first_contact_s=t0, table_hit_relative_s=table_hit['time_s']-t0 if table_hit else None,
                table_contact=table_hit, steps=summary['steps'])


def plot(rows):
    fig, axes = plt.subplots(2,2,figsize=(10.5,7.3),layout='constrained')
    fields = [('J','Valid task score J'),('ee_drop_mm','Wrist drop during Push [mm]'),
              ('minimum_ee_pitch_deg','Minimum actual EE pitch [°]'),('mean_push_Fz_N','Mean object reaction Fz [N]')]
    for ax,(key,label) in zip(axes.flat,fields):
        for height,color in zip(CASE_HEIGHTS,('#a74531','#176486')):
            group=[x for x in rows if x['height_H']==height]
            mu=np.array([x['mu'] for x in group])
            val=[x[key] if x[key] is not None else np.nan for x in group]
            ax.plot(mu,val,marker='o',color=color,label=f'{height:.2f} H')
            for x,y,val_m in zip(mu,val,group):
                if key=='J' and not np.isfinite(y):
                    ax.annotate('table stop' if val_m['table_contact'] else 'J N/A',(x,.02),fontsize=7,
                                rotation=58,color=color,ha='center',va='bottom')
                elif key!='J' and val_m['J'] is None:
                    ax.scatter(x,y,marker='x',s=95,color=color,zorder=4)
        ax.set(xticks=LEVELS,xlabel='Effective object–gripper sliding coefficient',ylabel=label)
        ax.grid(alpha=.22)
        ax.legend(title='Contact height',fontsize=8)
    fig.savefig(RUN/'friction_pilot.png',dpi=170)
    plt.close(fig)


def main():
    paths = list((RUN/'episodes').glob('*/friction_pilot.json'))
    assert len(paths)==len(CASE_HEIGHTS)*len(LEVELS),len(paths)
    rows = sorted((summarize(p.parent) for p in paths),key=lambda x:(x['height_H'],x['mu']))
    (RUN/'results.json').write_text(json.dumps(rows,indent=2,allow_nan=False))
    fields=[k for k in rows[0] if k not in ('properties','table_contact')]
    with (RUN/'results.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    plot(rows)
    for row in rows:
        print(row['height_H'],row['mu'],row['status'],row['J'],round(row['ee_drop_mm'],3),
              round(row['minimum_ee_pitch_deg'],3),round(row['mean_push_Fz_N'],4),row['table_hit_relative_s'])


if __name__=='__main__':
    main()
