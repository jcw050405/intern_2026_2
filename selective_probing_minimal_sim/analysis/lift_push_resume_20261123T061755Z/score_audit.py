"""Read recorded trajectories and metrics only; never step native physics."""
from pathlib import Path
import json,csv,xml.etree.ElementTree as ET
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1];COL=ROOT/'analysis/lift_push_final_20261122T112342Z/lift_main'
records=[]
for sid in ['lift_0017','lift_0200','lift_0278']:
 e=COL/'episodes/lift'/sid;s=json.loads((e/'summary.json').read_text());metrics=list(csv.DictReader((e/'metrics.csv').open()));cfg=json.loads((e/'scene_config.json').read_text())['piper_scene_development_only'];top=cfg['table_center_m'][2]+cfg['table_halfsize_m'][2];radius=.0003
 tree=ET.parse(e/'scene.xml');flexcomp=tree.find('.//flexcomp');assert flexcomp is not None;contact=flexcomp.find('contact');radius=float(contact.get('radius')) if contact is not None and contact.get('radius') else float(flexcomp.get('radius','.0003'))
 with np.load(e/'trajectory.npz') as z:
  t=z['time_s'];height=z['vertices'][:,:,2].min(1)-top-radius;start=s['target_reached_s'];sampled_good=float(np.sum(np.diff(t)*((t[:-1]>=start)&(t[:-1]<start+4)&(height[:-1]>=.05))))
  assert abs(sampled_good-s['R_hold']*4)<.03
  final_xyz_min=z['vertices'][-1].min(0).tolist();final_xyz_max=z['vertices'][-1].max(0).tolist()
 np.testing.assert_allclose(float(metrics[-1]['hold_valid_time_s'])/4,s['R_hold'],rtol=0,atol=1e-12)
 np.testing.assert_allclose(min(1,s['R_hold'])*s['Q_shape'],s['J'],rtol=0,atol=1e-12)
 peak=next(r for r in metrics if float(r['max_compression_fraction'])>=s['max_compression_fraction']-1e-12)
 records.append(dict(sample_id=sid,J=s['J'],R_hold=s['R_hold'],Q_shape=s['Q_shape'],height_window_start_s=start,height_window_end_s=start+4,exact_good_time_s=s['R_hold']*4,recorded_frame_approx_good_time_s=sampled_good,failure_time_s=s['failure_time_s'],failure_reason=s['failure_reason'],epsilon_max=s['max_compression_fraction'],epsilon_peak_seen_s=float(peak['time_state_s']),epsilon_peak_phase=peak['phase'],final_bottom_m=s['final_bottom_m'],maximum_recorded_bottom_m=float(height.max()),final_vertex_bounds_world=[final_xyz_min,final_xyz_max],table_center=cfg['table_center_m'],table_halfsize=cfg['table_halfsize_m']))
(WORK/'score_audit.json').write_text(json.dumps(dict(cases=records,arithmetic_consistent=True,frame_timing_approximation='trajectory is sampled at about10ms, R_hold is integrated at0.5ms; cumulative metric agrees exactly',no_simulation=True),indent=2)+'\n');print(json.dumps(records,indent=2))
