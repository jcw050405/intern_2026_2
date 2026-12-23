"""Separate exploratory experiment: unchanged physics, property boxes, quota guard."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import argparse, concurrent.futures as cf, fcntl, json, math, multiprocessing as mp
from pathlib import Path
import random, shutil, signal, sys, time, traceback
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'minimal_scene'))
import collect_parallel as collector
from insertion_search_analysis import analyze_episode
SEED=2026111401
COLUMNS=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','tilt_deg']
STOP=False

def quota_snapshot(path):
    try:
        with Path(path).open('rb') as f:
            f.seek(max(0,Path(path).stat().st_size-3000000));lines=f.read().splitlines()
        for line in reversed(lines):
            try:event=json.loads(line)
            except (ValueError,UnicodeError):continue
            rate=event.get('payload',{}).get('rate_limits') or {}
            primary=rate.get('primary') or {}
            if primary.get('window_minutes')!=300:continue
            if primary.get('resets_at',0)<=time.time():return dict(known=False,reason='latest_window_expired')
            used=primary.get('used_percent')
            if not isinstance(used,(int,float)) or not math.isfinite(used):return dict(known=False,reason='invalid_usage')
            return dict(known=True,remaining_percent=100-used,used_percent=used,reset_unix=primary['resets_at'],recorded_at=event.get('timestamp'))
    except OSError as e:return dict(known=False,reason=repr(e))
    return dict(known=False,reason='no_5h_rate_limit_record')

def stop_for_quota(q):return not q.get('known') or q.get('remaining_percent',0)<=20

def box_for_width(w):
    if not 0<w<=1:raise ValueError('Exploratory width must lie in (0,1]')
    return [[.2-.19*w,.2],[.4,.4+.6*w],[1-.9*w,1.]]

def draw_inputs(box,n,seed):
    rng=random.Random(seed)
    return [[rng.uniform(lo,hi) for lo,hi in box] for _ in range(n)]

def summarize(diags):
    n=len(diags);s=sum(d.get('J')==1 for d in diags);good=sum(d.get('J')==1 and d.get('path_resolved') for d in diags)
    valid=sum(d.get('J') is not None for d in diags)
    def wilson(k):
        if not n:return None
        z=1.959963984540054;p=k/n;den=1+z*z/n
        center=(p+z*z/(2*n))/den;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
        return [max(0,center-half),min(1,center+half)]
    return dict(n=n,J1_count=s,normal_J1_count=good,J0_count=sum(d.get('J')==0 for d in diags),null_count=n-valid,
                valid_count=valid,normal_paths=sum(bool(d.get('path_resolved')) for d in diags),
                J1_fraction_all=s/n if n else None,normal_J1_fraction_all=good/n if n else None,
                J1_wilson95=wilson(s),normal_J1_wilson95=wilson(good))

def target_met(s,planned):
    return planned>=40 and s['n']==planned and .4<=s['J1_fraction_all']<=.6 and .4<=s['normal_J1_fraction_all']<=.6 and s['null_count']/planned<=.1

def atomic(path,value):collector.atomic_json(Path(path),value)
def signal_stop(signum,frame):
    global STOP
    STOP=True

def prepared_batch(out,index,phase,width,n):
    b=out/'batches'/f'B{index:03d}_{phase}';b.mkdir(parents=True,exist_ok=False)
    for name in ('design','rows','worker_results','row_locks','calibration_locks','diagnostics'):(b/name).mkdir()
    (b/'calibrations').symlink_to(out/'calibrations',target_is_directory=True)
    shutil.copy2(out/'base_config.json',b/'base_config.json')
    box=box_for_width(width);seed=SEED+index*1009
    samples=draw_inputs(box,n,seed);rows=[]
    for i,physical in enumerate(samples,1):
        rows.append(dict(task='insertion',sample_id=f'B{index:03d}_{i:03d}',row_index=i-1,seed=seed,columns=COLUMNS,
                         values=[*physical,6.,.5,-15.],sampling='independent_uniform_properties_exploration_not_saltelli',
                         insertion_path_search=dict(mode='height_descent_search',descent_scale=.6)))
    with (b/'design/samples.jsonl').open('x') as f:
        for row in rows:f.write(json.dumps(row,allow_nan=False)+'\n')
    manifest=dict(mode='property_probability_validation_not_saltelli',phase=phase,seed=seed,property_bounds=box,
                  source_fingerprints=collector.fingerprints(),base_config_sha256=collector.digest(b/'base_config.json'),
                  design_fingerprints={'samples.jsonl':collector.digest(b/'design/samples.jsonl')},
                  source_frozen_path=str(out/'source_frozen'),driver_sha256=collector.digest(__file__),
                  fixed_action=dict(grip_force_N=6.,height_ratio=.5,tilt_deg=-15.,descent_scale=.6),planned_total=n,
                  workers_max=6,main_collection_started=False)
    atomic(b/'collection_manifest.json',manifest)
    for row in rows:atomic(b/'rows'/(row['sample_id']+'.json'),dict(sample=row,state='pending',valid_score_row=False))
    return b,rows,manifest

def batch_run(out,index,phase,width,n,quota_log,start):
    global STOP
    b,rows,manifest=prepared_batch(out,index,phase,width,n)
    completed=[];running={};next_i=0;stop_reason=None
    with (b/'collector.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with cf.ProcessPoolExecutor(max_workers=6,mp_context=mp.get_context('spawn')) as pool:
            while running or next_i<len(rows):
                q=quota_snapshot(quota_log)
                if stop_for_quota(q):STOP=True;stop_reason=stop_reason or 'quota_at_or_below_20_or_unavailable'
                if (out/'STOP_REQUESTED.json').exists() or STOP:STOP=True;stop_reason=stop_reason or 'stop_requested'
                if shutil.disk_usage(out).free<collector.MIN_FREE_BYTES+1024**3:STOP=True;stop_reason='disk_reserve'
                if STOP and not (out/'STOP_NOTICE.json').exists():
                    atomic(out/'STOP_NOTICE.json',dict(reason=stop_reason,quota=q,requested_unix=time.time(),running=list(running.values()),policy='No new jobs; finish and save active episodes'))
                    print('STOP_NEW_JOBS',stop_reason,q,flush=True)
                while not STOP and len(running)<6 and next_i<len(rows):
                    if stop_for_quota(quota_snapshot(quota_log)):STOP=True;stop_reason='quota_at_or_below_20_or_unavailable';break
                    if collector.digest(__file__)!=manifest['driver_sha256']:raise RuntimeError('Search driver changed during run')
                    collector.verify_frozen(b)
                    row=rows[next_i];next_i+=1;sid=row['sample_id']
                    record=dict(sample=row,state='running',valid_score_row=False,coordinator_pid=os.getpid(),submitted_at_unix=time.time())
                    atomic(b/'rows'/(sid+'.json'),record)
                    running[pool.submit(collector.execute_worker,str(b),row)]=row
                    print('RUN',sid,row['values'],flush=True)
                progress=dict(phase=phase,batch=index,width=width,property_bounds=box_for_width(width),batch_summary=summarize([x['diagnostic'] for x in completed]),
                              batch_planned=n,running_ids=[r['sample_id'] for r in running.values()],pending=n-next_i,
                              quota=q,stopping=STOP,elapsed_seconds=time.monotonic()-start,coordinator_pid=os.getpid())
                atomic(out/'progress.json',progress)
                if not running:break
                done,_=cf.wait(running,timeout=2,return_when=cf.FIRST_COMPLETED)
                for future in done:
                    row=running.pop(future);sid=row['sample_id']
                    try:
                        raw=future.result();result,valid=collector.normalize_result(raw)
                        collector.validate_episode_completion(b,row,result)
                        record=json.loads((b/'rows'/(sid+'.json')).read_text());record.update(state='finished',valid_score_row=valid,result=result)
                        atomic(b/'rows'/(sid+'.json'),record)
                        d=analyze_episode(b/'episodes/insertion'/sid,result)
                        atomic(b/'diagnostics'/(sid+'.json'),d)
                        item=dict(batch=index,phase=phase,width=width,sample=row,result=result,diagnostic=d)
                        completed.append(item)
                        with (out/'trial_results.jsonl').open('a') as f:f.write(json.dumps(item,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
                        print('RESULT',sid,d['status'],d['J'],d['category'],flush=True)
                        if result.get('input_verified') is False or result.get('error_kind') in ('integrity','data_integrity','unexpected_error','unexpected_programming_error'):
                            STOP=True;stop_reason='system_or_integrity_error'
                    except Exception:
                        STOP=True;stop_reason='system_or_integrity_error'
                        atomic(b/(sid+'_system_error.json'),dict(sample=row,traceback=traceback.format_exc()))
    result=dict(batch=index,phase=phase,width=width,property_bounds=box_for_width(width),seed=SEED+index*1009,
                planned=n,completed=len(completed),summary=summarize([x['diagnostic'] for x in completed]),
                stopped=STOP,stop_reason=stop_reason,batch_path=str(b))
    atomic(b/'batch_summary.json',result)
    return result

def run(out,quota_log):
    out=out.resolve()
    if (out/'experiment_manifest.json').exists():raise RuntimeError('Never overwrite or implicitly resume an existing experiment')
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,signal_stop)
    with (out/'coordinator.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        start=time.monotonic();source=collector.fingerprints()
        for name in source:
            dst=out/'source_frozen'/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dst)
        shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',out/'base_config.json')
        (out/'calibrations').mkdir();(out/'batches').mkdir()
        atomic(out/'experiment_manifest.json',dict(seed=SEED,source_fingerprints=source,driver_sha256=collector.digest(__file__),
            started_unix=time.time(),coordinator_pid=os.getpid(),quota_log=str(quota_log),quota_stop_remaining_percent=20,
            property_envelope=[[.01,.2],[.4,1.],[.1,1.]],exploratory_only=True,global_research_bounds_changed=False,
            algorithm='Scalar nested property boxes anchored at (0.200kg,0.4N/mm,1.0), independent uniform coordinates; 12 discovery, then 40 fresh confirmation samples; bisection on full-denominator normal J=1 fraction',
            acceptance='Fresh confirmation n=40, all-trial J=1 and normal-path J=1 both 40-60%, null<=10%; finite-sample estimate, not a guarantee',
            workers=6,main_collection_started=False))
        history=[];width=.5;low=0.;high=1.;index=0;found=None
        while not STOP:
            if stop_for_quota(quota_snapshot(quota_log)):break
            index+=1;r=batch_run(out,index,'discovery',width,12,quota_log,start);history.append(r)
            atomic(out/'batch_history.json',history)
            if STOP:break
            rate=r['summary']['normal_J1_fraction_all']
            if rate is not None and 1/3<=rate<=2/3:
                index+=1;c=batch_run(out,index,'confirmation',width,40,quota_log,start);history.append(c)
                atomic(out/'batch_history.json',history)
                if STOP:break
                if target_met(c['summary'],40):found=c;break
                rate=c['summary']['normal_J1_fraction_all']
            if rate is None:break
            if rate<.5:high=min(high,width)
            else:low=max(low,width)
            width=(low+high)/2
            if not 1e-6<width<1:break
        all_diags=[]
        f=out/'trial_results.jsonl'
        if f.exists():all_diags=[json.loads(x)['diagnostic'] for x in f.read_text().splitlines()]
        summary=dict(goal_found=found is not None,selected_confirmation=found,batches=len(history),completed_episodes=len(all_diags),
                     aggregate=summarize(all_diags),wall_seconds=time.monotonic()-start,quota=quota_snapshot(quota_log),stopped=STOP,
                     main_collection_started=False,results_path=str(out))
        atomic(out/'final_summary.json',summary)
        atomic(out/'progress.json',dict(phase='finished',**summary))
        print('FINAL',json.dumps(summary),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--quota-log',type=Path,required=True);args=p.parse_args()
    run(args.output,args.quota_log)
if __name__=='__main__':main()
