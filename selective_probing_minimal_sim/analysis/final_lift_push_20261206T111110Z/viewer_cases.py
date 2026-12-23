"""Select a native Viewer replay from each observed raw-J category."""
import json
from pathlib import Path

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
PUSH=ROOT/'data_collection/push_saltelli_final_20261206T111110Z'/'episodes/push'
LIFT=(ROOT/'validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift',
      ROOT/'validation/ab_independent_20261124T115800Z/episodes/lift')
PY='/home/rllab/selective_probing_sim/.venv/bin/python'
CATEGORIES=('J=1','J=0','0<J<1','J=null')


def cases(folders):
    found={label:None for label in CATEGORIES}
    present={label:0 for label in CATEGORIES}
    for base in folders:
        for path in sorted(base.glob('*/summary.json')):
            record=json.loads(path.read_text())
            if 'J' not in record:
                continue
            value=record['J']
            label='J=null' if value is None else 'J=0' if value==0 else 'J=1' if value==1 else '0<J<1'
            present[label]+=1
            folder=path.parent
            if (not found[label] and (folder/'trajectory.npz').is_file()
                    and (folder/'scene.xml').is_file() and (folder/'episode_complete.json').is_file()):
                found[label]=dict(sample_id=folder.name,J=value,status=record['status'],
                                  path=str(folder.relative_to(ROOT)),error=record.get('failure_reason') or record.get('error'))
    return dict(cases=found,category_counts_in_search=present)


def main():
    result=dict(lift=cases(LIFT),push=cases((PUSH,)))
    with (OUT/'viewer_cases.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)


if __name__=='__main__':
    main()
