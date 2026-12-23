"""Execute only the user's twenty explicit Insertion conditions, not Saltelli."""
from pathlib import Path
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
import csv,json,shutil,sys,time
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'minimal_scene'))
import collect_parallel as collector
from research_spec import ACTION_BOUNDS,validate_action
SEED=2026111220 # Provenance only: no random draws for explicit conditions.
CASES=[(200,.4,.1,3,.50),(200,.4,1.,7,.90),(200,1.,.1,7,.50),(200,1.,1.,3,.90),
       (10,.4,.1,7,.90),(10,.4,1.,3,.50),(10,1.,.1,3,.90),(10,1.,1.,7,.50),
       (200,.4,1.,7,.50),(10,1.,.1,7,.90)]
def main():
 assert not (OUT/'collection_manifest.json').exists(),'New validation only; never overwrite a run'
 rows=[]
 for case,values in enumerate(CASES,1):
  for angle in [-15.,15.]:
   mass,k,mu,force,height=values; sid=f'I{len(rows)+1:02d}'
   v=[mass/1000,k,mu,force,height,angle]
   validate_action('insertion',dict(zip(ACTION_BOUNDS['insertion'],v[3:])))
   rows.append(dict(task='insertion',sample_id=sid,row_index=len(rows),case=case,seed=SEED,
    columns=['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS['insertion']],values=v,
    sampling='explicit_user_conditions_no_random_draws'))
 for name in ['design','rows','worker_results','row_locks','calibration_locks']:(OUT/name).mkdir(exist_ok=False)
 shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',OUT/'base_config.json')
 fingerprints=collector.fingerprints()
 for name in fingerprints:
  dest=OUT/'source_frozen'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
 with (OUT/'design/samples.jsonl').open('x') as f:
  for row in rows:f.write(json.dumps(row,allow_nan=False)+'\n')
 with (OUT/'inputs.csv').open('x',newline='') as f:
  writer=csv.writer(f);writer.writerow(['sample_id',*rows[0]['columns']]);writer.writerows([[r['sample_id'],*r['values']] for r in rows])
 manifest=dict(mode='insertion_restricted_joints_return_explicit20_not_saltelli',seed=SEED,
  planned_total=20,planned_per_task=dict(lift=0,push=0,insertion=20),workers_max=6,worker_threads=1,
  source_fingerprints=fingerprints,base_config_sha256=collector.digest(OUT/'base_config.json'),
  design_fingerprints={p.name:collector.digest(p) for p in (OUT/'design').iterdir()},
  bounds={t:{k:list(v) for k,v in b.items()} for t,b in ACTION_BOUNDS.items()},
  tilt_joint=6,tilt_convention='model Joint6; return to zero after insert',
  fixed_joint_commands_rad={'joint1':0.,'joint4':0.},position_joints=[2,3,5],joint6_return_target_rad=0.,
  grasp_loss_stops=False,insert_tool_fixture_prediction_blocks=False,
  collection_started=False,not_part_of_main_dataset=True,
  existing_main_collection='data_collection/saltelli_main_20261109T151700Z',
  original_main_data_preserved=True)
 collector.atomic_json(OUT/'collection_manifest.json',manifest)
 collector._checkpoint(OUT,rows,{},'validation_prepared',0)
 start=time.monotonic();started=time.time()
 try:
  result=collector.run_coordinator(OUT,rows,workers=6,estimated_episode_bytes=128*1024**2)
  print(json.dumps(result),flush=True)
 finally:
  collector.atomic_json(OUT/'timing.json',dict(start_unix=started,end_unix=time.time(),wall_seconds=time.monotonic()-start,workers=6,planned=20))
if __name__=='__main__':main()
