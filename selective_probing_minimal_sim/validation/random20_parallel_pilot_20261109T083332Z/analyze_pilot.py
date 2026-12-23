from pathlib import Path
import csv,json,statistics,collections,shutil,math
root=Path(__file__).resolve().parents[2];out=Path(__file__).resolve().parent
rows=[json.loads(line) for line in (out/'design/samples.jsonl').read_text().splitlines()]
timing=json.loads((out/'timing.json').read_text());full=[]
size=lambda path:sum(p.stat().st_size for p in path.rglob('*') if p.is_file()) if path.exists() else 0
for row in rows:
 sid=row['sample_id'];path=out/'rows'/(sid+'.json');stored=json.loads(path.read_text()) if path.exists() else {};r=stored.get('result',{});task=row['task']
 ep=out/'episodes'/task/sid;sp=ep/'summary.json';s=json.loads(sp.read_text()) if sp.exists() else {}
 values=dict(zip(row['columns'],row['values']));reason=r.get('failure_reason') or s.get('failure_reason') or '';kind=r.get('error_kind')
 item=dict(task=task,sample_id=sid,**values,mass_g=values['mass_kg']*1000,calibrated_keff_N_mm=r.get('calibrated_keff_N_mm'),
  state=stored.get('state','pending'),status=r.get('status','not_started'),J=r.get('J'),valid_score=stored.get('valid_score_row',False),wall_seconds=r.get('wall_seconds'),
  task_summary_wall_seconds=s.get('wall_seconds'),simulated_seconds=s.get('simulated_seconds'),calibration_wall_seconds=r.get('calibration_wall_seconds'),cache_hit=r.get('cache_hit'),
  worker_pid=r.get('worker_pid'),worker_peak_rss_kib=r.get('worker_peak_rss_kib'),children_peak_rss_kib=r.get('children_peak_rss_kib'),episode_bytes=size(ep),
  ik_error=kind=='ik',numerical_error=r.get('status')=='numerical_invalid' or kind=='numerical',collision_stop=r.get('status')=='geometry_blocked' or reason.startswith('geometry_blocked') or reason=='robot_environment_contact',
  system_error=stored.get('state')=='interrupted' or r.get('status') in ['worker_error','interrupted_calibration','interrupted_episode'] or kind in ['unexpected_error','unexpected_programming_error'],
  failure_reason=reason or None,error=r.get('error'),episode_path=str(ep.relative_to(root)) if ep.exists() else None,
  max_applied_penetration_m=s.get('max_applied_penetration_m'),min_volume_ratio=s.get('min_observed_volume_ratio'))
 full.append(item)
(out/'pilot_results.json').write_text(json.dumps(full,indent=2))
fields=list(dict.fromkeys(k for row in full for k in row))
with (out/'pilot_results.csv').open('w',newline='') as f:
 writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(full)
resource_rows=[json.loads(line) for line in (out/'resources.jsonl').read_text().splitlines()]
workers=collections.defaultdict(list)
for row in full:
 if row['worker_pid'] is not None:workers[row['worker_pid']].append(row)
worker_stats={str(pid):dict(attempts=len(items),ids=[r['sample_id'] for r in items],busy_wall_seconds=sum(r['wall_seconds'] for r in items),peak_parent_rss_kib=max(r['worker_peak_rss_kib'] or 0 for r in items),peak_children_rss_kib=max(r['children_peak_rss_kib'] or 0 for r in items)) for pid,items in workers.items()}
task_stats={}
for task in ['lift','push','insertion']:
 rs=[r for r in full if r['task']==task];ws=[r['wall_seconds'] for r in rs if r['wall_seconds'] is not None];ts=[r['task_summary_wall_seconds'] for r in rs if r['task_summary_wall_seconds'] is not None]
 task_stats[task]=dict(planned=len(rs),finished=sum(r['state']=='finished' for r in rs),valid=sum(r['valid_score'] for r in rs),states=dict(collections.Counter(r['status'] for r in rs)),
  mean_row_wall_seconds=statistics.mean(ws) if ws else None,mean_task_summary_wall_seconds=statistics.mean(ts) if ts else None,
  mean_calibration_wall_seconds=statistics.mean(r['calibration_wall_seconds'] or 0 for r in rs),mean_episode_bytes=statistics.mean(r['episode_bytes'] for r in rs),episode_bytes=sum(r['episode_bytes'] for r in rs))
finished=sum(r['state']=='finished' for r in full);busy=sum(r['wall_seconds'] or 0 for r in full);elapsed=timing['wall_seconds'];util=busy/(6*elapsed)
cal_sum=sum(r['calibration_wall_seconds'] or 0 for r in full)
# Per-row measured times already include six-worker contention, not serial CPU cost.
# Weight Tasks equally for main design; expected cache misses are512/1024 per Task.
row_work=1024*sum(s['mean_row_wall_seconds'] or 0 for s in task_stats.values())
cal_work=512*sum(s['mean_calibration_wall_seconds'] for s in task_stats.values())
naive_main=3072*elapsed/finished if finished else None
steady_main=(row_work-cal_work)/6 if finished==20 else None
same_tail=(row_work-cal_work)/(6*util) if finished==20 and util else None
calbytes=size(out/'calibrations');totalbytes=size(out);episodebytes=sum(r['episode_bytes'] for r in full)
expected_episode_bytes=1024*sum(s['mean_episode_bytes'] for s in task_stats.values())
expected_cal_bytes=1536*calbytes/max(1,sum(r['cache_hit'] is False for r in full))
report=dict(seed=20261109,workers_requested=6,unique_worker_pids=len(workers),finished=finished,planned=20,valid_scores=sum(r['valid_score'] for r in full),
 statuses=dict(collections.Counter(r['status'] for r in full)),errors={k:sum(r[k] for r in full) for k in ['ik_error','numerical_error','collision_stop','system_error']},
 total_wall_seconds=elapsed,attempts_per_hour=finished/elapsed*3600,aggregate_worker_busy_seconds=busy,average_active_workers=busy/elapsed,worker_occupancy_fraction=util,
 cache_hits=sum(r['cache_hit'] is True for r in full),cache_misses=sum(r['cache_hit'] is False for r in full),calibration_work_seconds=cal_sum,
 task_stats=task_stats,worker_stats=worker_stats,episode_total_bytes=episodebytes,mean_episode_bytes=episodebytes/max(1,finished),pilot_total_bytes=totalbytes,calibration_bytes=calbytes,
 peak_sum_rss_bytes=max(r['rss_sum_bytes'] for r in resource_rows),peak_sum_pss_bytes=max(r['pss_sum_bytes'] for r in resource_rows),monitor_interval_s=1,
 disk_free_bytes=shutil.disk_usage(root).free,
 estimates=dict(naive_pilot_rate_hours=naive_main/3600 if naive_main else None,balanced_tasks_half_calibration_misses_ideal_occupancy_hours=steady_main/3600 if steady_main else None,
  balanced_tasks_half_calibration_misses_pilot_occupancy_hours=same_tail/3600 if same_tail else None,
  episode_gib=expected_episode_bytes/1024**3,calibration_gib=expected_cal_bytes/1024**3,total_main_output_gib=(expected_episode_bytes+expected_cal_bytes)/1024**3,
  caveat='Expected time to ATTEMPT rows, not guarantee3072 validJ. Pilot all20cal misses; Saltelli has1536unique keys. Six-worker measured row walls include contention. Small pilot task mix and tail effects limit extrapolation; no reruns imputed.'))
(out/'analysis.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
