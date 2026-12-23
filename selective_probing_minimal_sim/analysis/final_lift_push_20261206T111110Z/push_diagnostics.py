"""Publish a joined score-component and command-tracking table without editing episodes."""
import csv
import json
import math
from pathlib import Path
from statistics import mean, median
import sys

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
COLLECTION=ROOT/'data_collection/push_saltelli_final_20261206T111110Z'
sys.path.insert(0,str(COLLECTION/'source_frozen/minimal_scene'))
from research_spec import push_score


def read(path):
    return json.loads(path.read_text())


def component_row(row):
    ep=COLLECTION/'episodes/push'/row['sample_id']
    raw=read(ep/'summary.json')
    obs=read(ep/'push_step_diagnostics.json')
    error=raw.get('position_error_m')
    fallen=raw.get('fallen')
    position=push_score(error,False) if error is not None else None
    if raw['J'] is not None:
        assert fallen is not None and error is not None
        assert math.isclose(raw['J'],push_score(error,fallen),abs_tol=1e-14)
    x=dict(sample_id=row['sample_id'],base_index=row['base_index'],matrix=row['matrix'],
           **dict(zip(row['columns'],row['values'])),
           status=raw['status'],failure_reason=raw.get('failure_reason'),raw_J=raw['J'],
           raw_null=raw['J'] is None,physical_failure=raw['status'] in ('physical_stop','completed_physical_failure'),
           numerical_failure=raw['status']=='numerical_invalid',target_x_mm=70.,
           final_error_mm=None if error is None else 1000*error,
           Q_pos=position,position_r_mm=5.,position_s_mm=2.,fallen=fallen,
           fall_multiplier=None if fallen is None else int(not fallen),
           release_time_s=raw.get('release_s'),no_contact_s=raw.get('post_release_s'),
           pre_evaluation_recontacts=raw.get('pre_evaluation_recontacts'))
    assert x['speed_m_s']==obs['commanded_speed_m_s']
    for key in ('dt_s','planned_push_steps','observed_push_steps','finite_push_steps','push_duration_s',
                'mean_wrist_vx_m_s','max_wrist_speed_m_s','max_wrist_tracking_error_m','mean_object_vx_m_s'):
        x[key]=obs[key]
    return x


def tracking(rows):
    usable=[r for r in rows if r['max_wrist_speed_m_s'] is not None]
    result=dict(episodes=len(rows),with_push_steps=len(usable))
    for name,select in [('all',lambda s:True),('0.05_to_0.15',lambda s:s<=.15),('1.50_to_2.00',lambda s:s>=1.5)]:
        group=[r for r in usable if select(r['speed_m_s'])]
        result[name]=dict(n=len(group))
        for key in ('speed_m_s','max_wrist_speed_m_s','mean_wrist_vx_m_s','max_wrist_tracking_error_m'):
            values=[r[key] for r in group]
            if values:
                result[name][key]=dict(min=min(values),median=median(values),max=max(values))
    return result


def main():
    rows=[json.loads(line) for line in (COLLECTION/'design/samples.jsonl').read_text().splitlines()]
    assert len(rows)==1024
    joined=[component_row(row) for row in rows]
    with (OUT/'push_score_and_tracking.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(joined[0]))
        writer.writeheader()
        writer.writerows(joined)
    with (OUT/'push_tracking_summary.json').open('x') as f:
        json.dump(tracking(joined),f,indent=2,allow_nan=False)


if __name__=='__main__':
    main()
