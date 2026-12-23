"""Read-only checks of recorded experiments; additive CSV/JSON reports only."""
from pathlib import Path
import csv,json,sys,xml.etree.ElementTree as ET
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
PARENT=ROOT/'validation/insertion_action_search_20261114T135757Z'
sys.path.insert(0,str(ROOT/'minimal_scene'))
import collect_parallel as engine

def main():
 if not (P/'final_summary.json').exists():raise SystemExit('Still running; no final export made')
 s=json.loads((P/'final_summary.json').read_text());m=json.loads((P/'experiment_manifest.json').read_text());panels=json.loads((P/'property_panels.json').read_text())
 rr=[json.loads(x) for x in (PARENT/'trial_results.jsonl').read_text().splitlines()]+[json.loads(x) for x in (P/'trial_results.jsonl').read_text().splitlines()]
 assert len(rr)<=72 and len({r['sample']['sample_id'] for r in rr})==len(rr)==s['cumulative_executions']
 assert engine.fingerprints()==m['source_fingerprints']
 assert engine.digest(P/'height_search.py')==m['driver_sha256']
 assert engine.digest(PARENT/'action_search.py')==m['orchestration_library_sha256']
 old_manifest=json.loads((PARENT/'experiment_manifest.json').read_text())
 assert m['source_fingerprints']==old_manifest['source_fingerprints']
 old=ROOT/'validation/insertion_property_probability_search_20261114T035712Z/search_runner.py'
 assert engine.digest(old)==old_manifest['helper_source_sha256']
 verify=[];positives=[];exports=[]
 for r in rr:
  row=r['sample'];d=r['diagnostic'];path=Path(r['collection_path']);e=Path(d['episode_path'])
  pid=row['property_panel_id'];panel=panels['confirmation_panel'] if pid.startswith('H') else panels['comparison_panel']
  assert row['values'][:3]==panel[int(pid[1:])-1], 'Common physical input mismatch'
  for v,(lo,hi) in zip(row['values'][:3],panels['envelope']):assert lo<=v<=hi
  assert len(row['columns'])==6 and row['columns'][3:]==['grip_force_N','height_ratio','tilt_deg']
  engine.verify_frozen(path);engine.validate_episode_completion(path,row,r['result'])
  if (e/'action.json').exists():
   a=json.loads((e/'action.json').read_text())['action'];assert list(a.values())==row['values'][3:]
   cfg=json.loads((e/'configuration.json').read_text());assert cfg['insertion_path_search']==row['insertion_path_search']
   root=ET.parse(e/'scene.xml').getroot();geoms={g.get('name'):g for g in root.findall('.//geom')}
   assert float(geoms['research_table'].get('friction').split()[0])==row['values'][2]
   assert geoms['research_table'].get('priority')=='1'
   for name in ['link7_collision_0','link7_collision_1','link8_collision_0','link8_collision_1']:
    assert float(geoms[name].get('friction').split()[0])==.5 and geoms[name].get('priority')=='1'
   assert not root.findall('contact/pair')
  pose=d.get('pose',{});zyx=pose.get('final_zyx_deg') or [None,None,None];depth=d.get('final_depth',{})
  rowout=dict(id=row['sample_id'],candidate=r['candidate_id'],stage=r['stage'],panel=pid,mass_g=1000*row['values'][0],target_keff_N_mm=row['values'][1],mu_table=row['values'][2],force_N=row['values'][3],height_H=row['values'][4],tilt_deg=row['values'][5],common_descent_scale=row['insertion_path_search']['descent_scale'],status=d['status'],J='null' if d['J'] is None else d['J'],evaluated_depth_m=depth.get('evaluated_m'),observed_left_depth_m=depth.get('left_m'),observed_right_depth_m=depth.get('right_m'),final_yaw_deg=zyx[0],final_pitch_deg=zyx[1],final_roll_deg=zyx[2],max_rotation_deg=pose.get('max_sampled_rotation_deg'),normal_path=d['path_resolved'],real_grasp=d['real_grasp'],real_carry=d['real_carry'],error_kind=d.get('error_kind'),error_phase=d.get('error_phase'),wall_seconds=r['result'].get('wall_seconds'),episode_path=str(e))
  exports.append(rowout)
  if d['J']==1:positives.append(rowout)
 with (P/'all_trials.csv').open('x',newline='') as f:
  if exports:
   w=csv.DictWriter(f,fieldnames=list(exports[0]));w.writeheader();w.writerows(exports)
 with (P/'J1_depth_pose.json').open('x') as f:json.dump(positives,f,indent=2)
 audit=dict(verified_records=len(rr),task_episodes_started=sum(bool(r['result'].get('task_executed')) for r in rr),calibration_pre_episode_failures=sum(not bool(r['result'].get('task_executed')) for r in rr),input_panels_match=True,unchanged_core_source=True,friction_preserved=True,completion_checks_passed=True,shared_calibration_cache_hits=sum(r['result'].get('cache_hit') is True for r in rr),cache_misses=sum(r['result'].get('cache_hit') is False for r in rr),system_error_files=[f.name for f in P.glob('*system_error.json')],J1_record_count=len(positives))
 with (P/'verification.json').open('x') as f:json.dump(audit,f,indent=2)
 print(json.dumps(audit,indent=2));print('FINAL_SUMMARY',json.dumps(s,ensure_ascii=False))
if __name__=='__main__':main()
