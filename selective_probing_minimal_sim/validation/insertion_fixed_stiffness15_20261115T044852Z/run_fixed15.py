"""Exactly five fixed stiffness levels by three actions; no Saltelli collection."""
from pathlib import Path
import sys,json,shutil,fcntl,signal,time,argparse,concurrent.futures as cf,multiprocessing as mp
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
sys.path.insert(0,str(ROOT/'validation/insertion_action_search_20261114T135757Z'))
import action_search as app
from research_spec import validate_fixed_stiffness_probe,PROPERTY_BOUNDS

def main():
 a=argparse.ArgumentParser();a.add_argument('--quota-log',type=Path,required=True);args=a.parse_args()
 if (P/'collection_manifest.json').exists():raise RuntimeError('Existing experiment preserved; no implicit restart')
 app.OUT=P
 for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,app.stop_signal)
 with (P/'coordinator.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);start=time.monotonic()
  for name in ['design','rows','worker_results','row_locks','calibration_locks','calibrations','diagnostics']:(P/name).mkdir()
  shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',P/'base_config.json')
  source=app.engine.fingerprints()
  for name in source:
   f=P/'source_frozen'/name;f.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,f)
  levels=(.4,.3,.2,.1,.05);actions=((6.,.5,-15.),(4.5,.7,0.),(3.,.9,15.));rows=[]
  for ki,k in enumerate(levels,1):
   for ai,action in enumerate(actions,1):
    row=dict(task='insertion',sample_id=f'K{ki}_A{ai}',row_index=len(rows),seed=2026111501,
      columns=app.COLUMNS,values=[.18,k,.9,*action],candidate_id=f'A{ai}',property_panel_id=f'K{ki}',
      stiffness_level=f'K{ki}',sampling='fixed_stiffness_5x3_full_factorial_not_saltelli',
      fixed_stiffness_probe={'mode':'fixed_keff_15cases_v1'},insertion_path_search={'mode':'height_descent_search','descent_scale':.6})
    validate_fixed_stiffness_probe('insertion',dict(zip(app.COLUMNS,row['values'])),dict(zip(app.COLUMNS[3:],action)),row['fixed_stiffness_probe'],.6)
    rows.append(row)
  assert len(rows)==15 and len({r['sample_id'] for r in rows})==15
  with (P/'design/samples.jsonl').open('x') as f:
   for row in rows:f.write(json.dumps(row)+'\n')
  app.atomic(P/'collection_manifest.json',dict(mode='fixed_stiffness15_validation_only',source_fingerprints=source,
   base_config_sha256=app.engine.digest(P/'base_config.json'),design_fingerprints={'samples.jsonl':app.engine.digest(P/'design/samples.jsonl')},
   planned_total=15,stiffness_levels_N_mm=levels,actions=actions,mass_kg=.18,mu_table=.9,common_descent_scale=.6,
   formal_property_bounds_unchanged=PROPERTY_BOUNDS.tolist(),workers_max=6,worker_threads=1,calibration_protocol_unchanged=True,
   global_research_bounds_changed=False,main_collection_started=False,started_unix=time.time(),coordinator_pid=__import__('os').getpid()))
  for row in rows:app.atomic(P/'rows'/(row['sample_id']+'.json'),dict(sample=row,state='pending',valid_score_row=False))
  results=[]
  with cf.ProcessPoolExecutor(max_workers=6,mp_context=mp.get_context('spawn')) as pool:
   app.stage(pool,[(P,row) for row in rows],'fixed_stiffness15',args.quota_log,results,start)
  matrix=[]
  for ki,k in enumerate(levels,1):
   group=[r for r in results if r['sample']['stiffness_level']==f'K{ki}'];actual={r['result'].get('calibrated_keff_N_mm') for r in group if r['result'].get('calibrated_keff_N_mm') is not None}
   assert len(actual)<=1,'All three actions must share the same calibrated material'
   matrix.append(dict(level=f'K{ki}',target_keff_N_mm=k,actual_calibrated_keff_N_mm=next(iter(actual)) if actual else None,
    actions={r['candidate_id']:dict(J=r['diagnostic']['J'],status=r['diagnostic']['status'],error_kind=r['diagnostic'].get('error_kind'),phase=r['diagnostic'].get('error_phase'),reason=r['diagnostic'].get('reason'),episode_path=r['diagnostic']['episode_path'],task_executed=r['result'].get('task_executed')) for r in group}))
  app.atomic(P/'final_summary.json',dict(planned=15,finished=len(results),task_episodes_started=sum(bool(r['result'].get('task_executed')) for r in results),
    wall_seconds=time.monotonic()-start,stopped=app.STOP,matrix=matrix,quota=app.quota_snapshot(args.quota_log),source_unchanged=app.engine.fingerprints()==source,
    formal_stiffness_bounds=PROPERTY_BOUNDS[1].tolist(),main_collection_started=False))
  app.atomic(P/'progress.json',dict(stage='finished',finished=len(results),planned=15,wall_seconds=time.monotonic()-start))
  print('FINISHED',json.dumps(matrix),flush=True)
if __name__=='__main__':main()
