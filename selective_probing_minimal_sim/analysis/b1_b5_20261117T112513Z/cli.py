"""JSON command interface; no side effects, simulation or hardware commands."""
import argparse
import json
from selector import ActionSelector, PROPERTIES


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task',choices=('lift','push'),required=True)
    p.add_argument('--condition',choices=('C0','C1','C2'),required=True)
    p.add_argument('--estimates',default='{}',help='JSON object; mass_kg, keff_N_mm, mu_table in physical units')
    p.add_argument('--c2-property',choices=PROPERTIES,default=None)
    p.add_argument('--seed',type=int,default=20261117)
    p.add_argument('--trace',action='store_true',help='Include all 51 x 8 optimizer iterates')
    a=p.parse_args()
    try:
        result=ActionSelector(a.task,c2_property=a.c2_property).select(a.condition,json.loads(a.estimates),a.seed)
    except (ValueError,TypeError) as e:
        p.error(str(e))
    if not a.trace:
        result.pop('optimizer_trace')
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':main()
