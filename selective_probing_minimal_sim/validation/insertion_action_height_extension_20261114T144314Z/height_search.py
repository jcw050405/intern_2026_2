"""Reallocate unused budget to high grasps; same physics and common property panel."""
from pathlib import Path
import json,sys,shutil,time,signal,fcntl,concurrent.futures as cf,multiprocessing as mp,argparse
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
PARENT=ROOT/'validation/insertion_action_search_20261114T135757Z'
sys.path.insert(0,str(PARENT))
import action_search as app
from research_spec import validate_insertion_path_search

def main():
 p=argparse.ArgumentParser();p.add_argument('--quota-log',type=Path,required=True);args=p.parse_args()
 if not (PARENT/'final_summary.json').exists():raise RuntimeError('Parent must finish active episodes before extension')
 if (OUT/'experiment_manifest.json').exists():raise RuntimeError('No overwrite or implicit resume')
 old=json.loads((PARENT/'final_summary.json').read_text());prior=[json.loads(x) for x in (PARENT/'trial_results.jsonl').read_text().splitlines()]
 assert len(prior)==old['actual_executions'] and len(prior)<=36
 assert not list(PARENT.glob('*system_error.json')), 'Unexpected parent system error must be investigated first'
 assert app.engine.fingerprints()==json.loads((PARENT/'experiment_manifest.json').read_text())['source_fingerprints']
 app.OUT=OUT
 for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,app.stop_signal)
 with (OUT/'coordinator.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);start=time.monotonic();source=app.engine.fingerprints()
  for name in ('candidates',):(OUT/name).mkdir()
  for name in ('calibrations','calibration_locks'):(OUT/name).symlink_to(PARENT/name,target_is_directory=True)
  shutil.copy2(PARENT/'base_config.json',OUT/'base_config.json');shutil.copy2(PARENT/'property_panels.json',OUT/'property_panels.json')
  for name in source:
   target=OUT/'source_frozen'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,target)
  panels=json.loads((OUT/'property_panels.json').read_text());panel=panels['comparison_panel'][:6];hold=panels['confirmation_panel']
  cs=[app.candidate('C07',6.,1.0,-15.,.8),app.candidate('C08',4.5,1.1,15.,.8)]
  for c in cs:validate_insertion_path_search('insertion',dict(grip_force_N=c['force'],height_ratio=c['height'],tilt_deg=c['tilt']),dict(mode='height_descent_search',descent_scale=c['scale']))
  app.atomic(OUT/'experiment_manifest.json',dict(mode='height_expansion_budget_reallocation',prior_collection=str(PARENT),prior_completed=len(prior),cumulative_budget=72,
   source_fingerprints=source,driver_sha256=app.engine.digest(__file__),orchestration_library_sha256=app.engine.digest(PARENT/'action_search.py'),workers=6,
   property_bounds=app.BOUNDS,comparison_panel='Exact unchanged P01-P06 from parent full-domain independent uniforms',
   plan='Two high grasps x same6, optionally one midpoint/high grasp x6, then fresh24 or18 if >=2 J1 per6; cumulative<=72',
   initial_candidates=cs,experimental_height_bounds=[.5,1.2],global_research_ranges_unchanged=True,friction_code_modified=False,main_collection_started=False,started_unix=time.time(),coordinator_pid=__import__('os').getpid()))
  results=[];chosen=None;reason='unpromising_after_height_expansion';nconfirm=0
  def stats():
   return {c['id']:[r['diagnostic'] for r in prior+results if r['candidate_id']==c['id'] and r['stage']!='confirmation_24' and not r['stage'].startswith('fresh_confirmation')] for c in [*old_candidate_objects,*cs]}
  old_candidate_objects=[r['candidate'] for r in old['candidates']]
  def execute(pool,jobs,name):
   assert len(prior)+len(results)+len(jobs)<=72,'Cumulative budget must not exceed72'
   app.stage(pool,jobs,name,args.quota_log,results,start)
  with cf.ProcessPoolExecutor(max_workers=6,mp_context=mp.get_context('spawn')) as pool:
   cols={c['id']:app.prepare_collection(OUT/'candidates'/c['id'],c,panel,'P') for c in cs}
   execute(pool,[cols[c['id']][i] for i in range(6) for c in cs],'height_expansion12')
   if not app.STOP:
    ds=stats();all_cs=[*old_candidate_objects,*cs]
    band=[c for c in all_cs if len(ds[c['id']])==6 and 2<=app.rates(ds[c['id']])['J1_count']<=4 and app.rates(ds[c['id']])['normal_J1_count']>=1]
    if band:
     chosen=min(band,key=lambda c:(abs(app.rates(ds[c['id']])['J1_all']-.5),-app.rates(ds[c['id']])['evaluation_rate']));nconfirm=24
    else:
     if any(app.rates(ds[c['id']])['J1_count'] for c in cs):c=app.candidate('C09',5.25,1.05,0.,.8)
     else:c=app.candidate('C09',6.,1.2,-15.,.8)
     validate_insertion_path_search('insertion',dict(grip_force_N=c['force'],height_ratio=c['height'],tilt_deg=c['tilt']),dict(mode='height_descent_search',descent_scale=c['scale']))
     cs.append(c);app.atomic(OUT/'candidate_history.json',cs)
     execute(pool,app.prepare_collection(OUT/'candidates'/c['id'],c,panel,'P'),'height_or_midpoint6')
     if not app.STOP:
      ds=stats();eligible=[c for c in [*old_candidate_objects,*cs] if len(ds[c['id']])==6 and app.rates(ds[c['id']])['J1_count']>=2 and app.rates(ds[c['id']])['normal_J1_count']>=1]
      if eligible:chosen=min(eligible,key=lambda c:(abs(app.rates(ds[c['id']])['J1_all']-.5),-app.rates(ds[c['id']])['evaluation_rate']));nconfirm=18
   if chosen and not app.STOP:
    app.atomic(OUT/'confirmation_selection.json',dict(candidate=chosen,count=nconfirm,seed=app.SEED+1,criterion='Closest all-trial J1 frequency to .5 with >=2 J1 and >=1 real-path J1 on common6'))
    execute(pool,app.prepare_collection(OUT/'confirmation',chosen,hold[:nconfirm],'H'),f'fresh_confirmation{nconfirm}');reason='bounded_confirmation_finished'
  app.atomic(OUT/'candidate_history.json',cs);all_results=prior+results
  records=[]
  for c in [*old_candidate_objects,*cs]:
   ds=[r['diagnostic'] for r in all_results if r['candidate_id']==c['id'] and r['sample']['property_panel_id'].startswith('P')]
   records.append(dict(candidate=c,common6=app.rates(ds)))
  confirmation=[r['diagnostic'] for r in results if r['stage'].startswith('fresh_confirmation')];s=app.rates(confirmation)
  goal=bool(nconfirm and len(confirmation)==nconfirm and .4<=s['J1_all']<=.6 and .4<=s['normal_J1_fraction_all']<=.6)
  errors={}
  for r in all_results:
   d=r['diagnostic']
   if d['J'] is None:
    k=str(d.get('error_kind'))+' / '+str(d.get('error_phase'))+' / '+str(d.get('reason'));errors[k]=errors.get(k,0)+1
  final=dict(prior_collection=str(PARENT),prior_executions=len(prior),additional_executions=len(results),cumulative_executions=len(all_results),cumulative_budget=72,
   extension_wall_seconds=time.monotonic()-start,total_simulation_collection_wall_seconds=old['wall_seconds']+time.monotonic()-start,
   stop_reason='quota_or_explicit_or_system_stop' if app.STOP else reason,candidates=records,confirmation_candidate=chosen,confirmation_planned=nconfirm,confirmation=s,
   goal_observed_on_fresh_properties=goal,errors=errors,quota=app.quota_snapshot(args.quota_log),source_unchanged=app.engine.fingerprints()==source,
   global_research_ranges_unchanged=True,friction_unchanged=True,main_collection_started=False)
  assert len(all_results)<=72
  app.atomic(OUT/'final_summary.json',final);app.atomic(OUT/'progress.json',dict(stage='finished',**final));print('FINAL',json.dumps(final),flush=True)
if __name__=='__main__':main()
