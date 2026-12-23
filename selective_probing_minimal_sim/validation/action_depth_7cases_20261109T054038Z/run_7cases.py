from pathlib import Path
import contextlib,hashlib,json,shutil,sys,time,traceback
import numpy as np
root=Path(__file__).resolve().parents[2]
out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'minimal_scene'))
import research_tasks as rt
from collect_preliminary import fingerprints
cases=[
 ('P01','lift',.2,.4,.1,dict(grip_force_N=.3,height_ratio=.4,acceleration_m_s2=.2),'m200_k04'),
 ('P02','lift',.01,1.,1.,dict(grip_force_N=2.,height_ratio=.8,acceleration_m_s2=.05),'m010_k10'),
 ('P03','push',.2,.4,1.,dict(speed_m_s=.01,height_ratio=.4,lateral_offset_ratio=.15),'m200_k04'),
 ('P04','push',.01,1.,.1,dict(speed_m_s=.05,height_ratio=.8,lateral_offset_ratio=-.15),'m010_k10'),
 ('P05','insertion',.2,.4,1.,dict(grip_force_N=.3,height_ratio=.5,tilt_deg=-10.),'m200_k04'),
 ('P06','insertion',.01,1.,.1,dict(grip_force_N=3.,height_ratio=.9,tilt_deg=10.),'m010_k10'),
 ('P07','insertion',.2,1.,1.,dict(grip_force_N=3.,height_ratio=.5,tilt_deg=0.),'m200_k10')]
base=json.loads(rt.DEFAULT_CONFIG.read_text())
cal=json.loads((root/'validation/insertion_lift60_20261108T221351/calibration_provenance.json').read_text())
fp=fingerprints()
for folder in ['inputs','logs','source_frozen']:(out/folder).mkdir()
for name in fp:
 p=root/name;q=out/'source_frozen'/name;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
protected={}
for area in ['data_collection','validation']:
 for p in (root/area).rglob('*'):
  if p.is_file() and not p.is_relative_to(out):
   s=p.stat();protected[str(p.relative_to(root))]=[s.st_size,s.st_mtime_ns]
(out/'protected_before.json').write_text(json.dumps(protected))
manifest=dict(planned_task_attempts=7,headless=True,collection_started=False,source_fingerprints=fp,
 score_version='fixed_initial_end_edges_min_depth_v1',calibrations_reused=cal,
 cases=[dict(id=i,task=t,properties=dict(mass_kg=m,keff_N_mm=k,mu_table=mu),action=a) for i,t,m,k,mu,a,key in cases])
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
results={}
for ID,task,mass,k,mu,action,key in cases:
 cfg=json.loads(json.dumps(base));cfg['properties']=dict(mass_kg=mass,keff_N_mm=k,mu_table=mu)
 cfg['actions'][task]=action;cfg['calibration']=cal[key]['source']
 cfg['execution']['timestep_s']=.00025 if task=='insertion' else .0005
 cf=out/'inputs'/(ID+'.json');cf.write_text(json.dumps(cfg,indent=2))
 print('START',ID,task,flush=True);start=time.monotonic()
 try:
  with (out/'logs'/(ID+'.log')).open('x') as stream,contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
   s=rt.run(task,out/ID,cf)
 except Exception as exc:
  # Preserve launcher exceptions explicitly; never replace an undefined J with zero.
  s=dict(task=task,status='launcher_error',J=None,error=repr(exc),traceback=traceback.format_exc())
  (out/'logs'/(ID+'_launcher_error.json')).write_text(json.dumps(s,indent=2))
 results[ID]={key:s.get(key) for key in ['task','status','J','score_valid','error','error_kind','failure_reason','termination_phase','simulated_seconds','evaluated_depth_m','evaluated_left_depth_m','evaluated_right_depth_m','legacy_inside_leading_depth_m','score_version','evaluated_object_rotation_rad','max_applied_penetration_m']}
 results[ID]['wall_seconds']=time.monotonic()-start
 (out/'results.json').write_text(json.dumps(results,indent=2))
 print('END',ID,json.dumps(results[ID]),flush=True)
changed=[p for p,stat in protected.items() if not (root/p).is_file() or [(root/p).stat().st_size,(root/p).stat().st_mtime_ns]!=stat]
verification=dict(task_attempts=len(results),protected_files=len(protected),changed_protected_files=changed,
 source_fingerprints_unchanged=fp==fingerprints(),collection_started=False)
for ID,*_ in cases:
 ep=out/ID
 if (ep/'summary.json').exists():
  s=json.loads((ep/'summary.json').read_text());a=np.load(ep/'trajectory.npz',allow_pickle=False)
  verification[ID]=dict(status=s['status'],J=s.get('J'),initial_arm_qpos=a['qpos'][0,:6].tolist(),
   initial_arm_ctrl=a['ctrl'][0,:6].tolist(),initial_qvel_max=float(np.abs(a['qvel'][0]).max()),frames=len(a['time_s']),
   required_replay_files_present=all((ep/f).exists() for f in ['summary.json','scene.xml','trajectory.npz']))
  if (ep/'insertion_endpoints.json').exists():
   ends=json.loads((ep/'insertion_endpoints.json').read_text());v=a['vertices'][-1];mouth=ends['mouth_world_m']
   dl=mouth[2]-float(v[ends['left_vertex_ids'],2].max());dr=mouth[2]-float(v[ends['right_vertex_ids'],2].max())
   verification[ID].update(stored_left_vertex_ids=ends['left_vertex_ids'],stored_right_vertex_ids=ends['right_vertex_ids'],
    final_effective_depth_from_saved_vertices_m=min(dl,dr),evaluated_depth_matches_saved_vertices=abs(s['evaluated_depth_m']-min(dl,dr))<1e-12)
(out/'verification.json').write_text(json.dumps(verification,indent=2))
print('FINISHED',json.dumps(verification),flush=True)
