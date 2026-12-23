"""Bounded CRN action search; unchanged approved engine, physics, friction and score."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import concurrent.futures as cf,fcntl,json,multiprocessing as mp,random,shutil,signal,sys,time,traceback
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
OLD=ROOT/'validation/insertion_property_probability_search_20261114T035712Z'
sys.path.insert(0,str(ROOT/'minimal_scene'));sys.path.insert(0,str(OLD))
import collect_parallel as engine
from insertion_search_analysis import analyze_episode
from search_runner import quota_snapshot,stop_for_quota,summarize
STOP=False;SEED=2026111403
BOUNDS=[(.01,.2),(.4,1.),(.1,1.)]
COLUMNS=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','tilt_deg']

def rates(ds):
 s=summarize(ds);n=s['n'];v=s['valid_count'];s.update(J1_all=s['J1_fraction_all'],J1_valid=s['J1_count']/v if v else None,
   null_rate=s['null_count']/n if n else None,J0_rate=s['J0_count']/n if n else None,
   partial_count=v-s['J1_count']-s['J0_count'],partial_rate=(v-s['J1_count']-s['J0_count'])/n if n else None,
   evaluation_rate=v/n if n else None)
 return s

def property_samples(n,seed):
 r=random.Random(seed);return [[r.uniform(a,b) for a,b in BOUNDS] for _ in range(n)]
def candidate(cid,force,height,tilt,scale):return dict(id=cid,force=force,height=height,tilt=tilt,scale=scale)
def initial_candidates():return [candidate('C01',6.,.5,-15.,.6),candidate('C02',6.,.7,0.,.6),candidate('C03',4.5,.9,0.,.6),candidate('C04',3.,.7,15.,.6)]
def merit(c,stats):
 s=rates(stats[c['id']]);return (s['normal_J1_fraction_all'] or 0,s['J1_all'] or 0,s['evaluation_rate'] or 0)
def adaptive_candidates(cs,stats):
 best=max(cs,key=lambda c:merit(c,stats));s=rates(stats[best['id']]);h=min(1.0,max(.9,best['height']+.2))
 # Both shorter and longer common paths are tested; neither is a fourth action.
 return [candidate('C05',best['force'],h,0.,.8),candidate('C06',best['force'],best['height'],0. if best['tilt'] else -15.,.4)]
def choose_extensions(cs,stats):
 best=max(cs,key=lambda c:merit(c,stats));others=[c for c in cs if c['id']!=best['id']]
 near=min(others,key=lambda c:(abs((rates(stats[c['id']])['J1_all'] or 0)-.5),-(rates(stats[c['id']])['evaluation_rate'] or 0)))
 return [best['id'],near['id']]
def choose_confirmation(cs,stats):
 eligible=[c for c in cs if len(stats[c['id']])==12 and rates(stats[c['id']])['J1_count']>=3 and rates(stats[c['id']])['normal_J1_count']>=1]
 return min(eligible,key=lambda c:(abs(rates(stats[c['id']])['J1_all']-.5),-rates(stats[c['id']])['evaluation_rate'])) if eligible else None

def atomic(p,x):engine.atomic_json(p,x)
def stop_signal(sig,frame):
 global STOP
 STOP=True

def prepare_collection(path,c,props,label):
 path.mkdir(parents=True,exist_ok=False)
 for n in ('design','rows','worker_results','row_locks','diagnostics'):(path/n).mkdir()
 for n in ('calibrations','calibration_locks'):(path/n).symlink_to(OUT/n,target_is_directory=True)
 shutil.copy2(OUT/'base_config.json',path/'base_config.json')
 rows=[]
 for i,p in enumerate(props,1):
  sid=f"{c['id']}_{label}{i:02d}"
  row=dict(task='insertion',sample_id=sid,row_index=i-1,seed=SEED+(1 if label=='H' else 0),columns=COLUMNS,
    values=[*p,c['force'],c['height'],c['tilt']],property_panel_id=f'{label}{i:02d}',candidate_id=c['id'],
    insertion_path_search=dict(mode='height_descent_search',descent_scale=c['scale']),sampling='full_envelope_independent_uniform_shared_panel_not_saltelli')
  rows.append(row)
 with (path/'design/samples.jsonl').open('x') as f:
  for r in rows:f.write(json.dumps(r)+'\n')
 atomic(path/'collection_manifest.json',dict(mode='bounded_action_search_validation',candidate=c,
   source_fingerprints=engine.fingerprints(),source_frozen_path=str(OUT/'source_frozen'),
   base_config_sha256=engine.digest(path/'base_config.json'),design_fingerprints={'samples.jsonl':engine.digest(path/'design/samples.jsonl')},
   planned_total=len(rows),global_property_bounds=BOUNDS,global_research_ranges_unchanged=True,main_collection_started=False))
 for r in rows:atomic(path/'rows'/(r['sample_id']+'.json'),dict(sample=r,state='pending',valid_score_row=False))
 return [(path,r) for r in rows]

def guard(quota_log):
 global STOP
 q=quota_snapshot(quota_log)
 if stop_for_quota(q) or (OUT/'STOP_REQUESTED.json').exists() or shutil.disk_usage(OUT).free<engine.MIN_FREE_BYTES+1024**3:STOP=True
 if STOP and not (OUT/'STOP_NOTICE.json').exists():atomic(OUT/'STOP_NOTICE.json',dict(quota=q,time_unix=time.time(),policy='No new jobs; finish and save active episodes'))
 return q

def stage(pool,jobs,stage_name,quota_log,results,start):
 global STOP
 futures={};idx=0
 with (OUT/'trial_results.jsonl').open('a') as journal:
  while idx<len(jobs) or futures:
   q=guard(quota_log)
   while not STOP and len(futures)<6 and idx<len(jobs):
    if len(results)+len(futures)>=72:STOP=True;break
    if stop_for_quota(quota_snapshot(quota_log)):STOP=True;break
    path,row=jobs[idx];idx+=1;sid=row['sample_id']
    if any(r['sample']['sample_id']==sid for r in results):raise RuntimeError('Duplicate actual input execution prohibited')
    engine.verify_frozen(path)
    atomic(path/'rows'/(sid+'.json'),dict(sample=row,state='running',coordinator_pid=os.getpid(),submitted_at_unix=time.time(),valid_score_row=False))
    futures[pool.submit(engine.execute_worker,str(path),row)]=(path,row)
    print('RUN',sid,row['values'],row['insertion_path_search'],flush=True)
   stats={}
   for r in results:stats.setdefault(r['candidate_id'],[]).append(r['diagnostic'])
   atomic(OUT/'progress.json',dict(stage=stage_name,finished=len(results),max_executions=72,running=[r['sample_id'] for p,r in futures.values()],
      remaining_in_stage=len(jobs)-idx,quota=q,stopping=STOP,elapsed_seconds=time.monotonic()-start,candidates={k:rates(v) for k,v in stats.items()},coordinator_pid=os.getpid()))
   if not futures:break
   done,_=cf.wait(futures,timeout=2,return_when=cf.FIRST_COMPLETED)
   for f in done:
    path,row=futures.pop(f);sid=row['sample_id']
    try:
     raw=f.result();result,valid=engine.normalize_result(raw);engine.validate_episode_completion(path,row,result)
     rec=json.loads((path/'rows'/(sid+'.json')).read_text());rec.update(state='finished',result=result,valid_score_row=valid);atomic(path/'rows'/(sid+'.json'),rec)
     d=analyze_episode(path/'episodes/insertion'/sid,result);atomic(path/'diagnostics'/(sid+'.json'),d)
     item=dict(stage=stage_name,candidate_id=row['candidate_id'],sample=row,result=result,diagnostic=d,collection_path=str(path))
     results.append(item);journal.write(json.dumps(item,allow_nan=False)+'\n');journal.flush();os.fsync(journal.fileno())
     print('RESULT',sid,d['status'],d['J'],d['category'],d.get('reason'),flush=True)
     if result.get('input_verified') is False or result.get('error_kind') in ('unexpected_programming_error','unexpected_error','integrity','data_integrity'):STOP=True
    except Exception:
     STOP=True;atomic(OUT/(sid+'_system_error.json'),dict(traceback=traceback.format_exc(),sample=row))
  if STOP:atomic(OUT/'stage_stop.json',dict(stage=stage_name,unfinished_not_started=len(jobs)-idx,actual_completed=len(results)))

def main():
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--quota-log',type=Path,required=True);args=parser.parse_args()
 if (OUT/'experiment_manifest.json').exists():raise RuntimeError('No overwrite or implicit restart')
 for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,stop_signal)
 with (OUT/'coordinator.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);start=time.monotonic();source=engine.fingerprints()
  for n in ('calibrations','calibration_locks','candidates'):(OUT/n).mkdir()
  shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',OUT/'base_config.json')
  for name in source:
   target=OUT/'source_frozen'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,target)
  panel=property_samples(12,SEED);hold=property_samples(24,SEED+1)
  atomic(OUT/'property_panels.json',dict(envelope=BOUNDS,distribution='Three independent uniform coordinates; no rejection or post-selection',comparison_seed=SEED,comparison_panel=panel,confirmation_seed=SEED+1,confirmation_panel=hold))
  atomic(OUT/'experiment_manifest.json',dict(mode='full_property_envelope_action_search_not_saltelli',source_fingerprints=source,
    driver_sha256=engine.digest(__file__),helper_source_sha256=engine.digest(OLD/'search_runner.py'),maximum_executions=72,workers=6,
    design='Four candidates x shared first6; two adaptive candidates x same6; top2 extend to same12; best near50 candidate fresh24, if >=3 J1 in12',
    stopping='budget exhausted or unpromising after48 or quota remaining<=20 or system/integrity error',
    global_property_bounds=BOUNDS,global_research_ranges_unchanged=True,friction_code_modified=False,main_collection_started=False,started_unix=time.time(),coordinator_pid=os.getpid()))
  cs=initial_candidates();collections={c['id']:prepare_collection(OUT/'candidates'/c['id'],c,panel,'P') for c in cs};results=[];chosen=None;reason='bounded_budget_finished'
  with cf.ProcessPoolExecutor(max_workers=6,mp_context=mp.get_context('spawn')) as pool:
   jobs=[collections[c['id']][i] for i in range(6) for c in cs];stage(pool,jobs,'initial_24',args.quota_log,results,start)
   if not STOP:
    stats={c['id']:[r['diagnostic'] for r in results if r['candidate_id']==c['id']] for c in cs}
    extra=adaptive_candidates(cs,stats)
    for c in extra:collections[c['id']]=prepare_collection(OUT/'candidates'/c['id'],c,panel,'P')
    cs+=extra;atomic(OUT/'candidate_history.json',cs)
    stage(pool,[collections[c['id']][i] for i in range(6) for c in extra],'adaptive_12',args.quota_log,results,start)
   if not STOP:
    stats={c['id']:[r['diagnostic'] for r in results if r['candidate_id']==c['id']] for c in cs}
    ids=choose_extensions(cs,stats);atomic(OUT/'extension_selection.json',dict(candidate_ids=ids,based_on_shared_panel='P01-P06'))
    stage(pool,[collections[cid][i] for i in range(6,12) for cid in ids],'extend_12',args.quota_log,results,start)
   if not STOP:
    stats={c['id']:[r['diagnostic'] for r in results if r['candidate_id']==c['id']] for c in cs};chosen=choose_confirmation(cs,stats)
    atomic(OUT/'confirmation_selection.json',dict(candidate=chosen,criterion='Nearest all-trial J1 fraction to .5 among completed12 with >=3 J1 and real-path J1; ties higher evaluation rate'))
    if chosen:
     jobs=prepare_collection(OUT/'confirmation',chosen,hold,'H');stage(pool,jobs,'confirmation_24',args.quota_log,results,start)
    else:reason='no_promising_candidate_after48_confirmation_skipped'
  atomic(OUT/'candidate_history.json',cs)
  records=[]
  for c in cs:
   rr=[r for r in results if r['candidate_id']==c['id'] and r['stage']!='confirmation_24'];base=[r for r in rr if r['sample']['property_panel_id'] in {f'P{i:02d}' for i in range(1,7)}]
   records.append(dict(candidate=c,common6=rates([r['diagnostic'] for r in base]),exploratory=rates([r['diagnostic'] for r in rr])))
  confirm=[r for r in results if r['stage']=='confirmation_24'];s=rates([r['diagnostic'] for r in confirm])
  goal=bool(len(confirm)==24 and .4<=s['J1_all']<=.6 and .4<=s['normal_J1_fraction_all']<=.6)
  errors={}
  for r in results:
   if r['diagnostic']['J'] is None:
    key=str(r['diagnostic'].get('error_kind'))+' / '+str(r['diagnostic'].get('error_phase'))+' / '+str(r['diagnostic'].get('reason'));errors[key]=errors.get(key,0)+1
  final=dict(actual_executions=len(results),max_executions=72,wall_seconds=time.monotonic()-start,stop_reason='quota_or_explicit_or_system_stop' if STOP else reason,
    candidates=records,confirmation_candidate=chosen,confirmation=s,goal_observed_on_fresh24=goal,
    score_definition_unchanged=True,friction_unchanged=True,source_unchanged=engine.fingerprints()==source,errors=errors,quota=quota_snapshot(args.quota_log),main_collection_started=False,
    note='Observed frequencies, not proof of success over every point in the full property envelope')
  atomic(OUT/'final_summary.json',final);atomic(OUT/'progress.json',dict(stage='finished',**final));print('FINAL',json.dumps(final),flush=True)
if __name__=='__main__':main()
