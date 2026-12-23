"""Stop at the user's empirical frequency goal; never conceal invalid episodes."""
import json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'minimal_scene'))
from collect_parallel import atomic_json

def user_goal_met(batch):
 s=batch.get('summary',{})
 return (batch.get('phase')=='confirmation' and batch.get('planned',0)>=40 and s.get('n')==batch['planned']
         and .4<=s.get('J1_fraction_all',-1)<=.6 and .4<=s.get('normal_J1_fraction_all',-1)<=.6)

def run(out):
 while not (out/'final_summary.json').exists():
  for p in sorted(out.glob('batches/*/batch_summary.json')):
   try:b=json.loads(p.read_text())
   except (OSError,ValueError):continue
   if user_goal_met(b):
    atomic_json(out/'user_goal_result.json',dict(empirical_goal_met=True,confirmation=b,independent_of_discovery=True,
       denominator='All 40 planned trials including null/errors; normal grasp/carry required for physical success',
       caveat='Report null/error rate separately; no claim of stable complete research dataset or guaranteed true probability',
       recorded_unix=time.time()))
    if not (out/'STOP_REQUESTED.json').exists():atomic_json(out/'STOP_REQUESTED.json',dict(reason='user_empirical_50_percent_goal_met',requested_unix=time.time()))
    return
  time.sleep(.1)
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
