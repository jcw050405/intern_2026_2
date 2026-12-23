from pathlib import Path
import json,sys,time,hashlib,shutil,contextlib,traceback
import numpy as np
sys.path.insert(0,str(Path.cwd()/'minimal_scene'))
import research_tasks as rt
from episode_log import EpisodeLog
from collect_preliminary import fingerprints
root=Path.cwd();out=Path('/tmp/ik_stab_out').read_text().strip();out=Path(out)/'round2'
current=json.loads(rt.DEFAULT_CONFIG.read_text());cal=json.loads(Path('validation/insertion_lift60_20261108T221351/calibration_provenance.json').read_text());cal['push_rep']={'source':str((root/'validation/failure_evaluation_20261103T201659/calibration_132g75/calibration.json').resolve())}
fp=fingerprints();(out/'source_frozen').mkdir()
for name in fp:
 p=root/name;q=out/'source_frozen'/name;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
original_observer=rt.InsertionObserver;original_event=EpisodeLog.event
active={'phase':'setup'};audit={}
class AuditedInsertionObserver(original_observer):
 def state(self,d):
  state=super().state(d);phase=active['phase'];v=self.s.flexvert_xpos
  z=float(v[:,2].min());clear=z-float(self.m.flex_radius[0])-self.fixture['mouth_world_m'][2]
  r=audit.setdefault(phase,dict(observation_calls=0,min_node_z_world_m=z,min_collision_envelope_above_wall_top_m=clear,wall_contact_observations=0,first_wall_contact_s=None,min_wrist_z_m=float(self.s.xpos[self.wrist,2])))
  r['observation_calls']+=1;r['min_node_z_world_m']=min(r['min_node_z_world_m'],z);r['min_collision_envelope_above_wall_top_m']=min(r['min_collision_envelope_above_wall_top_m'],clear);r['min_wrist_z_m']=min(r['min_wrist_z_m'],float(self.s.xpos[self.wrist,2]))
  if state['insertion_wall_left_contacts'] or state['insertion_wall_right_contacts']:
   r['wall_contact_observations']+=1
   if r['first_wall_contact_s'] is None:r['first_wall_contact_s']=float(d.time)
  return state

def audit_event(self,event):
 if event.get('type')=='phase_enter':active['phase']=event['phase']
 return original_event(self,event)
rt.InsertionObserver=AuditedInsertionObserver;EpisodeLog.event=audit_event
cases=[('REP_I60','insertion',.08,.5,1.,{'grip_force_N':3.,'height_ratio':.8,'tilt_deg':5.},'representative'),
 ('I60_P01','lift',.2,.4,.1,{'grip_force_N':.3,'height_ratio':.3,'acceleration_m_s2':.2},'m200_k04'),
 ('I60_P02','lift',.01,1.,1.,{'grip_force_N':2.,'height_ratio':.7,'acceleration_m_s2':.05},'m010_k10'),
 ('I60_P03','push',.2,.4,1.,{'speed_m_s':.01,'height_ratio':.2,'lateral_offset_ratio':.15},'m200_k04'),
 ('I60_P04','push',.01,1.,.1,{'speed_m_s':.05,'height_ratio':.8,'lateral_offset_ratio':-.15},'m010_k10'),
 ('I60_P05','insertion',.2,.4,1.,{'grip_force_N':.3,'height_ratio':.5,'tilt_deg':-10.},'m200_k04'),
 ('I60_P06','insertion',.01,1.,.1,{'grip_force_N':3.,'height_ratio':.9,'tilt_deg':10.},'m010_k10'),
 ('I60_P07','insertion',.2,1.,1.,{'grip_force_N':3.,'height_ratio':.5,'tilt_deg':0.},'m200_k10'),
 ('REP_LIFT','lift',.08,.5,1.,{'grip_force_N':2.,'height_ratio':.55,'acceleration_m_s2':.1},'representative'),
 ('REP_PUSH','push',.13275,.5,1.,{'speed_m_s':.02,'height_ratio':.55,'lateral_offset_ratio':.1},'push_rep')]
order=['I60_P01','REP_I60','I60_P05','I60_P06','I60_P07','I60_P02','REP_LIFT']
cases=sorted([c for c in cases if c[0] in order],key=lambda c:order.index(c[0]))
manifest=dict(source_fingerprints=fp,headless=True,collection_started=False,insertion_relative_lift_m=.06,slot_ratio=.95,planned_task_attempts=7,calibrations_reused=cal,cases=[dict(id=i,task=t,mass_kg=m,keff_N_mm=k,mu_table=mu,action=a) for i,t,m,k,mu,a,key in cases],audit_note='Read-only observer: actual post-step vertices on every advance plus extra observations; conservative whole-object vertical clearance minus flex radius relative to wall top. No additional physics steps.')
(out/'manifest.json').write_text(json.dumps(manifest,indent=2));results={}
for ID,task,mass,k,mu,action,key in cases:
 audit={};active['phase']='setup';cfg=json.loads(json.dumps(current));cfg['properties']=dict(mass_kg=mass,keff_N_mm=k,mu_table=mu);cfg['actions'][task]=action;cfg['calibration']=cal[key]['source'];cfg['execution']['timestep_s']=.00025 if task=='insertion' else .0005
 assert cfg['execution']['insertion_lift_m']==.06 and cfg['initial_pose']['arm_qpos_rad']==[0]*6 and cfg['fixture']['width_ratio']==.95
 cf=out/'inputs'/(ID+'.json');cf.write_text(json.dumps(cfg,indent=2));print('START',ID,task,flush=True);start=time.monotonic()
 with (out/'logs'/(ID+'.log')).open('x') as stream,contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
  s=rt.run(task,out/ID,cf)
 (out/'audits'/(ID+'.json')).write_text(json.dumps(audit,indent=2))
 results[ID]={k:s.get(k) for k in ['task','status','J','score_valid','error','error_kind','failure_reason','termination_phase','simulated_seconds','warning_counters','max_applied_penetration_m']};results[ID]['wall_seconds']=time.monotonic()-start
 (out/'results.json').write_text(json.dumps(results,indent=2));print('END',ID,json.dumps(results[ID]),flush=True)
 if s.get('error_kind')=='unexpected_programming_error':raise RuntimeError('Unexpected programming error; preserved, not masked')
 if ID=='I60_P01' and not s.get('score_valid'):print('P01_SAFETY_GATE_STOP_REMAINING_RETESTS',flush=True);break
protected=json.loads((out.parent/'protected_before.json').read_text());assert all((root/p).stat().st_size==v[0] and (root/p).stat().st_mtime_ns==v[1] for p,v in protected.items())
assert fp==fingerprints(),'Source changed during validation'
print('FINALIZED_ATTEMPTS',len(results),'PROTECTED_UNCHANGED',len(protected),flush=True)
