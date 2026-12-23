"""Versioned interface to the unchanged B-stage optimizer.

Only the artifact directory and approved Lift force normalization are updated.
The C2 default comes from this directory's new-data Sobol selection record.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = ROOT/'analysis/b1_b5_20261117T112513Z/selector.py'
expected = json.loads((OUT/'protected_inputs.json').read_text())[str(SOURCE.relative_to(ROOT))]
if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != expected:
    raise ValueError('Frozen B-stage source changed')
base = types.ModuleType('_reused_b_selector')
base.__file__ = str(SOURCE)
sys.modules[base.__name__] = base
exec(compile(SOURCE.read_bytes(),str(SOURCE),'exec'),base.__dict__)
# Runtime version configuration only; the frozen B source is never rewritten.
base.EXPECTED_BOUNDS['lift'] = [[.01,.2],[.3,1.],[.1,1.],[.3,6.],[.55,1.],[.05,.20]]


class ActionSelector(base.ActionSelector):
    def __init__(self,task,c2_property=None,settings=base.OptimizerSettings()):
        super().__init__(task,artifacts_dir=OUT,c2_property=c2_property,settings=settings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task',required=True,choices=['lift','push'])
    parser.add_argument('--condition',required=True,choices=['C0','C1','C2'])
    parser.add_argument('--estimates',default='{}',help='JSON mapping; mass in kg, stiffness N/mm')
    parser.add_argument('--seed',type=int,default=20261124)
    parser.add_argument('--c2-property',choices=base.PROPERTIES)
    args = parser.parse_args()
    result = ActionSelector(args.task,args.c2_property).select(args.condition,json.loads(args.estimates),args.seed)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
