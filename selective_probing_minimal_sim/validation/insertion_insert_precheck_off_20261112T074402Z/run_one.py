from pathlib import Path
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
import json,shutil,sys,time
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
sys.path.insert(0,str(ROOT/'minimal_scene'))
import collect_parallel as collector
from research_spec import ACTION_BOUNDS

def main():
 assert not (OUT/'collection_manifest.json').exists(),'Never rerun or overwrite this one-episode validation'
 for name in ['design','rows','worker_results','row_locks','calibration_locks']:(OUT/name).mkdir()
 shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',OUT/'base_config.json')
 fingerprints=collector.fingerprints()
 for name in fingerprints:
  p=OUT/'source_frozen'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,p)
 row=dict(task='insertion',sample_id='I01',row_index=0,seed=2026111201,
  columns=['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS['insertion']],values=[.08,.5,.5,5.,.7,10.],sampling='explicit_user_representative_no_random_draw')
 (OUT/'design/samples.jsonl').write_text(json.dumps(row)+'\n')
 manifest=dict(mode='restricted_joint_insertion_single_validation_not_saltelli',planned_total=1,planned_per_task=dict(lift=0,push=0,insertion=1),
  workers_max=1,worker_threads=1,source_fingerprints=fingerprints,base_config_sha256=collector.digest(OUT/'base_config.json'),
  design_fingerprints={'samples.jsonl':collector.digest(OUT/'design/samples.jsonl')},collection_started=False,not_part_of_main_dataset=True,
  fixed_joint_commands_rad={'joint1':0.,'joint4':0.},position_joints=[2,3,5],tilt_joint=6,grasp_loss_checks=False,
  seed_metadata_only=2026111201)
 collector.atomic_json(OUT/'collection_manifest.json',manifest);collector._checkpoint(OUT,[row],{},'single_validation_prepared',0)
 start=time.monotonic();started=time.time()
 try:print(json.dumps(collector.run_coordinator(OUT,[row],workers=1,estimated_episode_bytes=128*1024**2)),flush=True)
 finally:collector.atomic_json(OUT/'timing.json',dict(start_unix=started,end_unix=time.time(),wall_seconds=time.monotonic()-start,episodes_requested=1))
if __name__=='__main__':main()
