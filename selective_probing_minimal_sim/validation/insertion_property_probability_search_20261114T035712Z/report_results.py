"""Read-only result verification; additive report files only. No simulation calls."""
from pathlib import Path
import collections,csv,json,math,sys,time
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parents[1]/'minimal_scene'))
import collect_parallel as collector
from search_runner import summarize
from goal_watch import user_goal_met

def main():
 if not (P/'final_summary.json').exists():raise SystemExit('Search still active; no final report generated')
 final=json.loads((P/'final_summary.json').read_text())
 manifest=json.loads((P/'experiment_manifest.json').read_text())
 assert collector.fingerprints()==manifest['source_fingerprints'],'Core source/config changed'
 trials=[json.loads(x) for x in (P/'trial_results.jsonl').read_text().splitlines()]
 assert len({x['sample']['sample_id'] for x in trials})==len(trials),'Duplicate trial IDs'
 history=json.loads((P/'batch_history.json').read_text())
 confirmed=[b for b in history if user_goal_met(b)]
 selected=confirmed[0] if confirmed else min((b for b in history if b['phase']=='confirmation' and b['completed']==b['planned']),key=lambda b:abs(b['summary']['J1_fraction_all']-.5),default=None)
 records=[];evidence={}
 if selected:
  records=[r for r in trials if r['batch']==selected['batch']]
  batch=Path(selected['batch_path']);collector.verify_frozen(batch)
  planned=[json.loads(s) for s in (batch/'design/samples.jsonl').read_text().splitlines()]
  assert len(records)==len(planned)==40
  assert {x['sample']['sample_id'] for x in records}=={x['sample_id'] for x in planned}
  source_rows={x['sample_id']:x for x in planned}
  for r in records:
   row=r['sample'];assert row==source_rows[row['sample_id']]
   assert row['values'][3:]==[6.,.5,-15.]
   assert row['insertion_path_search']['descent_scale']==.6
   for v,(lo,hi) in zip(row['values'][:3],selected['property_bounds']):assert lo<=v<=hi
   collector.validate_episode_completion(batch,row,r['result'])
   if r['diagnostic']['score_valid']:assert r['result']['input_verified'] is True
  s=summarize([r['diagnostic'] for r in records]);assert s==selected['summary']
  errors=collections.Counter(str(r['diagnostic'].get('error_kind'))+' / '+str(r['diagnostic'].get('error_phase'))+' / '+str(r['diagnostic'].get('reason')) for r in records if r['diagnostic']['J'] is None)
  positives=[r for r in records if r['diagnostic']['J']==1]
  evidence=dict(property_bounds=selected['property_bounds'],confirmation_seed=selected['seed'],n=40,summary=s,
       J1_fraction_valid=s['J1_count']/s['valid_count'] if s['valid_count'] else None,
       partial_J_count=s['valid_count']-s['J1_count']-s['J0_count'],errors=dict(errors),
       J1_examples=[r['diagnostic']['episode_path'] for r in positives[:3]],
       max_sampled_rotation_deg_J1=max((r['diagnostic']['pose'].get('max_sampled_rotation_deg') or 0 for r in positives),default=None),
       max_relative_slip_m_J1=max((r['diagnostic']['grip'].get('max_relative_slip_m') or 0 for r in positives),default=None),
       all_input_and_completion_checks_passed=True,batch_path=str(batch))
 report=dict(user_frequency_goal_met=bool(confirmed),auxiliary_low_error_goal_met=final['goal_found'],
       frequency_denominator='All 40 inputs including null, never assigning null to zero',
       result_is_conditional_on_fixed_action=dict(grip_force_N=6,height_ratio=.5,tilt_deg=-15,descent_scale=.6),
       selected_confirmation=evidence,total_episodes=len(trials),wall_seconds=final['wall_seconds'],final_quota=final['quota'],
       source_unchanged=True,global_research_bounds_changed=False,main_collection_started=False,verified_unix=time.time())
 with (P/'report_summary.json').open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
 fields=['id','batch','phase','mass_g','target_keff_N_mm','mu_table','grip_force_N','height_H','tilt_deg','J','status','category','normal_path','error_kind','episode_path']
 with (P/'all_trials.csv').open('x',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for r in trials:
   row=r['sample'];v=row['values'];d=r['diagnostic']
   w.writerow(dict(id=row['sample_id'],batch=r['batch'],phase=r['phase'],mass_g=1000*v[0],target_keff_N_mm=v[1],mu_table=v[2],grip_force_N=v[3],height_H=v[4],tilt_deg=v[5],J=d['J'],status=d['status'],category=d['category'],normal_path=d['path_resolved'],error_kind=d.get('error_kind'),episode_path=d['episode_path']))
 print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
