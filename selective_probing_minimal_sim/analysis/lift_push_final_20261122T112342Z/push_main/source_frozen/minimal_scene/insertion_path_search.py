"""Bounded validation-only Insertion height/descent search; no Saltelli launch."""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[_key]='1'
import argparse,concurrent.futures as cf,csv,fcntl,json,multiprocessing as mp,shutil,sys,time,traceback
from pathlib import Path
import collect_parallel as collector
from insertion_search_analysis import analyze_episode
from research_spec import ACTION_BOUNDS

ROOT=Path(__file__).resolve().parent.parent
HEIGHTS=(.5,.7,.9,1.,1.05,1.1,1.2)
SCALES=(1.,.8,.6,.4)
PILOTS=('I01','I05','I13')
LIMIT=12

def candidate_pairs(h,kind):
    if kind=='early':pairs=[(.7,1),(.5,1),(.9,1),(1,1),(1.05,1),(1.1,1),(1.2,1),(.7,.8),(.9,.8),(.7,.6),(.9,.6)]
    elif kind=='return':pairs=[(h,.8),(h,.6),(.7,.8),(.9,.8),(1,.8),(1.05,.8),(1.1,.8),(1.2,.8),(h,.4),(.9,.6),(1,.6)]
    elif kind=='grasp':pairs=[(.9,1),(.7,1),(.5,1),(1,1),(1.05,1),(1.1,1),(1.2,1)]
    else:pairs=[(h,.8),(.7,1),(.9,1),(h,.6),(1,1),(1.05,1),(1.1,1),(1.2,1),(.9,.8),(1,.8),(h,.4)]
    return list(dict.fromkeys([(h,1.),*pairs,*[(x,s) for x in HEIGHTS for s in SCALES]]))

def scale_can_affect(diag):
    phase=str(diag.get('error_phase') or '')
    reason=str(diag.get('reason') or '')
    return phase in ('insert','tilt_return','release','post_release','done') or 'insert' in reason or 'tilt_return' in reason

def next_pair(state):
    history=state['history'];h=state['original']['height_ratio']
    if not history:return h,1.
    last=history[-1]['diagnostic']
    kind=('grasp' if last['category']=='C' else 'early' if not scale_can_affect(last)
          else 'return' if last.get('error_phase') in ('tilt_return','release','post_release') or 'tilt_return' in str(last.get('reason')) or 'release' in str(last.get('reason')) else 'table')
    tried={(r['height'],r['scale']) for r in history}
    # A later descent scale cannot alter an already observed upstream failure.
    ineffective_heights={r['height'] for r in history if r['diagnostic']['category']=='C' or (not r['diagnostic']['score_valid'] and not scale_can_affect(r['diagnostic']))}
    for pair in candidate_pairs(h,kind):
        if pair not in tried and pair[0] not in ineffective_heights:return pair
    return None

def quality(record):
    d=record['diagnostic']
    return (int(d['path_resolved']),int(d['category']=='B' and d['score_valid'] and d['real_grasp']),
            int(d['real_grasp'] and d['real_carry']),int(d['real_grasp']),int(d['score_valid'] and d['category']!='C'),
            int(d['insert_entered']),float(d['J']) if d['J'] is not None else -1.,-record['attempt'])

def row_for(case,h,scale):
    o=case['original'];sid=f"{case['case_id']}_H{round(h*100):03d}_S{round(scale*100):03d}"
    return dict(task='insertion',sample_id=sid,case_id=case['case_id'],row_index=0,seed=2026111206,
        columns=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','tilt_deg'],
        values=[o['mass_kg'],o['keff_N_mm'],o['mu_table'],min(o['grip_force_N'],6.),h,o['tilt_deg']],
        insertion_path_search=dict(mode='height_descent_search',descent_scale=scale),sampling='explicit_bounded_engineering_search_not_saltelli')

def prepare(out,previous):
    assert not (out/'collection_manifest.json').exists(),'Never overwrite or implicitly resume a search'
    cases={}
    with (previous/'inputs.csv').open() as f:
        for r in csv.DictReader(f):
            sid=r.pop('sample_id');original={k:float(v) for k,v in r.items()}
            old=json.loads((previous/'rows'/(sid+'.json')).read_text())
            cases[sid]=dict(case_id=sid,original=original,original_J=old['result'].get('J'),original_status=old['result']['status'],history=[],terminal=False)
    assert list(cases)==[f'I{i:02d}' for i in range(1,21)]
    for name in ['design','rows','worker_results','row_locks','calibration_locks','diagnostics']:(out/name).mkdir()
    shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',out/'base_config.json')
    source=collector.fingerprints()
    for name in source:
        p=out/'source_frozen'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,p)
    universe=[]
    for case in cases.values():
        for h in HEIGHTS:
            for scale in SCALES:
                row=row_for(case,h,scale);row['row_index']=len(universe);universe.append(row)
    with (out/'design/samples.jsonl').open('x') as f:
        for row in universe:f.write(json.dumps(row)+'\n')
    collector.atomic_json(out/'collection_manifest.json',dict(mode='bounded_adaptive_validation_not_saltelli',
        source_fingerprints=source,base_config_sha256=collector.digest(out/'base_config.json'),
        design_fingerprints={'samples.jsonl':collector.digest(out/'design/samples.jsonl')},
        original_collection=str(previous),cases=20,max_attempts_per_case=LIMIT,max_executed_episodes=20*LIMIT,
        possible_input_universe=len(universe),universe_is_not_an_execution_plan=True,workers_max=6,worker_threads=1,
        height_candidates=HEIGHTS,descent_scales=SCALES,pilot_case_ids=PILOTS,
        global_insertion_bounds={k:list(v) for k,v in ACTION_BOUNDS['insertion'].items()},
        stop_policy='first A path-resolved, or B evaluated real-grasp physical failure; C never solves path',
        main_collection_started=False,not_part_of_main_dataset=True))
    collector.atomic_json(out/'original_cases.json',cases)
    return cases,{r['sample_id']:r for r in universe}

def progress(out,cases,running,start,expanded):
    history=[r for c in cases.values() for r in c['history']]
    best={cid:max(c['history'],key=quality)['row']['sample_id'] for cid,c in cases.items() if c['history']}
    collector.atomic_json(out/'search_progress.json',dict(phase='all_cases' if expanded else 'pilot_cases',
        elapsed_seconds=time.monotonic()-start,cases_planned=20,cases_terminal=sum(c['terminal'] for c in cases.values()),
        attempts_finished=len(history),attempts_running=len(running),max_attempts_per_case=LIMIT,
        valid_scores=sum(r['diagnostic']['score_valid'] for r in history),normal_paths=sum(any(r['diagnostic']['path_resolved'] for r in c['history']) for c in cases.values()),
        running={cid:row['sample_id'] for row,cid in running.values()},best_per_case=best,
        attempts_per_case={cid:len(c['history']) for cid,c in cases.items()}))
    collector.atomic_json(out/'search_state.json',cases)

def finish(out,cases,elapsed):
    results=[]
    for cid,c in cases.items():
        best=max(c['history'],key=quality);d=best['diagnostic'];row=best['row']
        results.append(dict(case_id=cid,original_J=c['original_J'],original_status=c['original_status'],
            original_inputs=c['original'],selected_id=row['sample_id'],new_force_N=row['values'][3],height_ratio=best['height'],descent_scale=best['scale'],
            attempts=len(c['history']),terminal_reason=c.get('terminal_reason'),diagnostic=d))
    collector.atomic_json(out/'selected_results.json',results)
    fields=['case_id','original_J','selected_id','new_force_N','height_ratio','descent_scale','attempts','category','status','J','real_grasp','real_carry','insert_entered','path_resolved','commanded_descent_mm','actual_insert_descent_mm','error_kind','reason','episode_path']
    with (out/'selected_results.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in results:
            d=r['diagnostic'];w.writerow({**{k:r[k] for k in fields if k in r},**{k:d.get(k) for k in fields if k in d},
                'commanded_descent_mm':None if d['descent'].get('commanded_signed_descent_m') is None else -1000*d['descent']['commanded_signed_descent_m'],
                'actual_insert_descent_mm':None if d['descent'].get('actual_insert_signed_descent_m') is None else -1000*d['descent']['actual_insert_signed_descent_m']})
    summary=dict(cases=20,elapsed_seconds=elapsed,total_task_episodes=sum(len(c['history']) for c in cases.values()),
        max_attempts_per_case=max(len(c['history']) for c in cases.values()),categories={k:sum(r['diagnostic']['category']==k for r in results) for k in 'ABCD'},
        selected_valid_J=sum(r['diagnostic']['score_valid'] for r in results),normal_path_resolved=sum(r['diagnostic']['path_resolved'] for r in results),
        previously_null_now_normal_path=sum(r['original_J'] is None and r['diagnostic']['path_resolved'] for r in results),
        previously_null_now_valid_real_grasp=sum(r['original_J'] is None and r['diagnostic']['score_valid'] and r['diagnostic']['real_grasp'] for r in results),
        positive_J_real_path=[r['case_id'] for r in results if r['diagnostic']['path_resolved'] and r['diagnostic']['J']>0],
        J1_real_path=[r['case_id'] for r in results if r['diagnostic']['path_resolved'] and r['diagnostic']['J']==1],
        source_config_design_match=True,main_collection_started=False)
    collector.atomic_json(out/'final_summary.json',summary)
    command=['#!/usr/bin/env bash','set -euo pipefail','case "${1:-}" in']
    import shlex
    for r in results:
        old=Path(json.loads((out/'collection_manifest.json').read_text())['original_collection'])/'episodes/insertion'/r['case_id']
        new=Path(r['diagnostic']['episode_path'])
        args=[sys.executable,'-B',str(ROOT/'minimal_scene/replay_episode.py'),str(old),str(new)]
        command.extend([f"  {r['case_id']}) "+shlex.join(args)+' ;;'])
    command.extend(['  *) echo "Use I01..I20" >&2; exit 2 ;;','esac'])
    (out/'compare_viewer.sh').write_text('\n'.join(command)+'\n')
    print(json.dumps(summary),flush=True)

def run(out,previous):
    out.mkdir(exist_ok=True)
    with (out/'collector.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cases,universe=prepare(out,previous);start=time.monotonic();expanded=False;futures={};records={};stop=False
        collector.atomic_json(out/'timing.json',dict(start_unix=time.time(),workers=6))
        context=mp.get_context('spawn')
        with cf.ProcessPoolExecutor(max_workers=6,mp_context=context) as pool:
            while True:
                if not expanded and all(cases[c]['terminal'] or len(cases[c]['history'])>=2 for c in PILOTS):
                    expanded=True;collector.atomic_json(out/'pilot_validation.json',dict(pilot_cases=PILOTS,verified=True,
                        conditions='distinct candidates, worker input verification and diagnostics completed; no system errors',
                        attempts={c:len(cases[c]['history']) for c in PILOTS}))
                active={cid for row,cid in futures.values()}
                allowed=list(cases) if expanded else list(PILOTS)
                if not stop:
                    for cid in sorted(allowed,key=lambda c:(len(cases[c]['history']),c)):
                        if len(futures)>=6:break
                        c=cases[cid]
                        if c['terminal'] or cid in active:continue
                        if len(c['history'])>=LIMIT:c.update(terminal=True,terminal_reason='candidate_budget_exhausted');continue
                        pair=next_pair(c)
                        if pair is None:c.update(terminal=True,terminal_reason='no_new_relevant_candidate');continue
                        candidate=row_for(c,*pair);row=universe[candidate['sample_id']]
                        collector.verify_frozen(out)
                        if shutil.disk_usage(out).free<collector.MIN_FREE_BYTES+6*128*1024**2:raise OSError('Insufficient disk reserve')
                        record=dict(sample=row,state='running',valid_score_row=False,submitted_at_unix=time.time(),coordinator_pid=os.getpid())
                        collector.atomic_json(out/'rows'/(row['sample_id']+'.json'),record);records[row['sample_id']]=record
                        futures[pool.submit(collector.execute_worker,str(out),row)]=(row,cid)
                        print('RUN',cid,row['sample_id'],row['values'],row['insertion_path_search'],flush=True)
                progress(out,cases,futures,start,expanded)
                if not futures:
                    if stop:raise RuntimeError('Stopped after system/integrity failure; raw records preserved')
                    if all(c['terminal'] for c in cases.values()):break
                    continue
                done,_=cf.wait(futures,timeout=10,return_when=cf.FIRST_COMPLETED)
                for future in done:
                    row,cid=futures.pop(future);c=cases[cid];sid=row['sample_id']
                    try:raw=future.result()
                    except Exception as exc:
                        collector.atomic_json(out/'system_error.json',dict(sample_id=sid,error=repr(exc),traceback=traceback.format_exc()));stop=True;continue
                    result,valid=collector.normalize_result(raw)
                    records[sid].update(state='finished',valid_score_row=valid,result=result,ended_at_unix=result.get('ended_at_unix',time.time()))
                    collector.atomic_json(out/'rows'/(sid+'.json'),records[sid])
                    if result.get('input_verified') is False or result.get('error_kind') in ('unexpected_programming_error','unexpected_error','integrity','data_integrity'):
                        stop=True;collector.atomic_json(out/'system_error.json',dict(sample_id=sid,result=result));continue
                    diag=analyze_episode(out/'episodes/insertion'/sid,result)
                    collector.atomic_json(out/'diagnostics'/(sid+'.json'),diag)
                    c['history'].append(dict(attempt=len(c['history'])+1,height=row['values'][4],scale=row['insertion_path_search']['descent_scale'],row=row,diagnostic=diag))
                    if diag['path_resolved']:c.update(terminal=True,terminal_reason='normal_grasp_carry_insert_evaluated')
                    elif diag['category']=='B' and diag['score_valid'] and diag['real_grasp']:c.update(terminal=True,terminal_reason='valid_physical_failure_not_insertion_success')
                    elif len(c['history'])>=LIMIT:c.update(terminal=True,terminal_reason='candidate_budget_exhausted')
                    print('RESULT',sid,diag['category'],diag['status'],diag['J'],diag.get('reason'),flush=True)
        progress(out,cases,{},start,True);finish(out,cases,time.monotonic()-start)
        collector.atomic_json(out/'timing.json',dict(end_unix=time.time(),wall_seconds=time.monotonic()-start,workers=6))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--previous',type=Path,required=True)
    a=p.parse_args();run(a.output.resolve(),a.previous.resolve())
if __name__=='__main__':main()
