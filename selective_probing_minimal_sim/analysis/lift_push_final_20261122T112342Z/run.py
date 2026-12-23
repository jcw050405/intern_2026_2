"""Final authorized task-subset collection; reuse existing simulator and durable workers."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import csv,json,sys,shutil,fcntl,math,time
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]
sys.path.insert(0,str(ROOT/'minimal_scene'));sys.path.insert(0,str(ROOT/'data_collection/saltelli_20261103T205659/sampler_packages'))
import collect_parallel as p
from research_spec import PROPERTY_BOUNDS,ACTION_BOUNDS,lift_shape_score,lift_score
from saltelli_design import generate_base,assemble_rows
OLD=ROOT/'data_collection/saltelli_main_20261115T052708Z'

def approved_zero(result):
 if result.get('J') is not None:return True
 if result.get('status')=='numerical_invalid' and 'Observed tetrahedron inversion' in (result.get('error') or ''):return True
 return result.get('status')=='physical_stop' and result.get('failure_reason') in ('robot_environment_contact','release_not_observed')

def guarded_worker(path,row):
 path=Path(path);manifest=json.loads((path/'collection_manifest.json').read_text())
 if p.digest(WORK/'run.py')!=manifest['launcher_sha256']:raise RuntimeError('Launcher changed during execution')
 result=p.execute_worker(path,row)
 with (path/'safety_guard.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  state=json.loads((path/'safety_guard.json').read_text()) if (path/'safety_guard.json').exists() else dict(finished=0,numerical_total=0,consecutive_numerical=0,events=[])
  numerical=result.get('status')=='numerical_invalid';state['finished']+=1;state['numerical_total']+=int(numerical);state['consecutive_numerical']=state['consecutive_numerical']+1 if numerical else 0
  state['events'].append(dict(sample_id=row['sample_id'],status=result.get('status'),error=result.get('error'),time=time.time()))
  reason=None
  if not approved_zero(result):reason='unapproved_null_type_or_execution_failure'
  if manifest['mode']=='pilot' and state['numerical_total']>=2:reason='pilot_two_numerical_failures'
  if manifest['mode']=='Saltelli' and state['consecutive_numerical']>=3:reason='three_consecutive_numerical_failures'
  if reason:p.request_stop(path,reason);state['stop_reason']=reason
  p.atomic_json(path/'safety_guard.json',state)
 return result

def prepare(name,task,rows,mode):
 path=WORK/name;path.mkdir(exist_ok=False);(path/'design').mkdir()
 for folder in ['rows','worker_results','row_locks','calibration_locks']:(path/folder).mkdir()
 with (path/'design/samples.jsonl').open('x') as f:
  for r in rows:f.write(json.dumps(r)+'\n')
 before=p.fingerprints();shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',path/'base_config.json')
 for rel in before:
  dest=path/'source_frozen'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/rel,dest)
 assert before==p.fingerprints()
 p.atomic_json(path/'design/manifest.json',dict(N=128 if mode=='Saltelli' else None,D=6,rows=len(rows),task=task,seed=rows[0]['seed'],calc_second_order=False,mode=mode,bounds=[*PROPERTY_BOUNDS.tolist(),*map(list,ACTION_BOUNDS[task].values())],samples_sha256=p.digest(path/'design/samples.jsonl')))
 p.atomic_json(path/'collection_manifest.json',dict(mode=mode,N=128 if mode=='Saltelli' else None,D=6,planned_total=len(rows),tasks=[task],source_fingerprints=before,base_config_sha256=p.digest(path/'base_config.json'),design_fingerprints={f.name:p.digest(f) for f in (path/'design').iterdir()},launcher_sha256=p.digest(WORK/'run.py'),collection_started=False,score_version='lift_force_0p3_6N_margin0__push_unchanged_20261122',worker_threads=1,guard='pilot 2 cumulative numerical; main 3 consecutive numerical; unknown null immediate; drain all in-flight',bounds={task:{k:list(v) for k,v in ACTION_BOUNDS[task].items()}}))
 return path

def make_pilots():
 rows=[];bounds=np.vstack([PROPERTY_BOUNDS,list(ACTION_BOUNDS['lift'].values())])
 configs=[(.02,.3,.3),(.02,1.,6.),(.105,.3,6.),(.105,1.,.3),(.19,.3,3.),(.19,1.,6.)]
 for i,(mass,k,force) in enumerate(configs):
  values=[mass,k,.5,force,.7,.1]
  rows.append(dict(task='lift',sample_id=f'lift_pilot_{i:02d}',row_index=i,base_index=None,matrix='pilot',swap_index=None,seed=2026112202,columns=['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS['lift']],values=values,normalized=((np.array(values)-bounds[:,0])/(bounds[:,1]-bounds[:,0])).tolist()))
 return rows

def summarize(path,rows):
 out=[]
 for row in rows:
  f=path/'rows'/(row['sample_id']+'.json')
  if not f.exists():continue
  rec=json.loads(f.read_text())
  if rec['state']!='finished':continue
  result=rec['result'];sf=path/'episodes'/row['task']/row['sample_id']/'summary.json';summary=json.loads(sf.read_text()) if sf.exists() else {}
  allowed=approved_zero(result);raw=result['J'];j=raw if raw is not None else 0. if allowed else None
  out.append(dict(task=row['task'],sample_id=row['sample_id'],base_index=row['base_index'],matrix=row['matrix'],swap_index=row['swap_index'],**dict(zip(row['columns'],row['values'])),original_J=raw,original_null=raw is None,J_derived=j,null_to_zero=raw is None and allowed,valid_score_row=rec['valid_score_row'],status=result['status'],error=result.get('error'),failure_reason=result.get('failure_reason'),force_settled=summary.get('force_settled'),grasp_force_sum_N=summary.get('grasp_force_sum_N'),max_compression_fraction=summary.get('max_compression_fraction'),Q_shape=summary.get('Q_shape'),R_hold=summary.get('R_hold')))
 with (path/'derived_scores.csv').open('x',newline='') as f:
  if out:w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
 p.atomic_json(path/'derived_scores.json',out)
 return out

def pilot_gate(records,result):
 numerical=sum(r['status']=='numerical_invalid' for r in records)
 valid=[r for r in records if r['valid_score_row']]
 checks=dict(all_six_finished=len(records)==6,completed_without_system_error=result['phase']=='attempts_finished',not_repeated_numerical=numerical<2,no_unapproved_null=all(r['J_derived'] is not None for r in records),force_6N_established=any(r['grip_force_N']==6 and r['force_settled'] for r in records),low_force_command_recorded=any(r['grip_force_N']==.3 and r['grasp_force_sum_N'] is not None for r in records),shape_penalty_observed=any(r['Q_shape'] is not None and 0<r['Q_shape']<1 for r in valid),shape_arithmetic_matches=all(abs(r['Q_shape']-lift_shape_score(r['max_compression_fraction']))<1e-12 for r in valid),score_matches=all(abs(r['original_J']-lift_score(r['R_hold'],r['max_compression_fraction']))<1e-12 for r in valid))
 return dict(checks=checks,passed=all(checks.values()),numerical_count=numerical,policy='latest user approval allows isolated mesh inversion as derived0; never treated as valid deformation')

def cleanup_replay():
 # Only old Lift/Push trajectories; preserve all Insertion data, CSV/JSON/contact records.
 candidates=[];protected={}
 for task in ['lift','push']:
  for f in sorted((OLD/'episodes'/task).glob('*/trajectory.npz')):
   assert not f.is_symlink() and f.is_file() and f.stat().st_nlink==1
   marker=json.loads((f.parent/'episode_complete.json').read_text());summary=json.loads((f.parent/'summary.json').read_text());entry=marker['files']['trajectory.npz']
   assert f.stat().st_size==entry['size_bytes'] and marker['sample_id']==f.parent.name and marker['task']==task
   candidates.append(dict(path=str(f.relative_to(ROOT)),bytes=f.stat().st_size,allocated=f.stat().st_blocks*512,recorded_sha256=entry['sha256'],mtime_ns=f.stat().st_mtime_ns))
   for g in [f.parent/'summary.json',f.parent/'episode_complete.json',OLD/'rows'/(f.parent.name+'.json'),OLD/'worker_results'/(f.parent.name+'.json')]:protected[str(g)]=p.digest(g)
 assert len(candidates)==2048
 free=shutil.disk_usage(WORK).free
 report=dict(scope='only old Lift/Push trajectory.npz; Insertion preserved',authorization='2026-11-22 user explicit replay-file cleanup',files=candidates,logical_bytes=sum(r['bytes'] for r in candidates),allocated_bytes=sum(r['allocated'] for r in candidates),free_before=free,analysis_note='Score/parameter/seed/model/numeric analysis inputs preserved. Full replay and old preflight requiring trajectory file stat/hash will no longer run. Original receipt/episode_complete retained unchanged and still document historical assets.',state='planned')
 p.atomic_json(WORK/'cleanup_manifest.json',report)
 for rec in candidates:
  f=ROOT/rec['path'];s=f.stat();assert s.st_size==rec['bytes'] and s.st_mtime_ns==rec['mtime_ns'];f.unlink()
 for filename,h in protected.items():assert p.digest(Path(filename))==h
 report.update(state='completed',free_after=shutil.disk_usage(WORK).free,protected_record_hashes_unchanged=len(protected),remaining_candidate_files=sum((ROOT/r['path']).exists() for r in candidates));p.atomic_json(WORK/'cleanup_manifest.json',report)
 print('CLEANUP',len(candidates),'files',report['allocated_bytes']/2**30,'GiB',flush=True)

def main():
 rows=make_pilots();path=prepare('pilot','lift',rows,'pilot');print('PILOT START',str(path),flush=True)
 result=p.run_coordinator(path,rows,workers=2,worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2);records=summarize(path,rows);gate=pilot_gate(records,result);p.atomic_json(WORK/'pilot_gate.json',gate);print('PILOT GATE',json.dumps(gate),flush=True)
 if not gate['passed']:print('MAIN HELD; cleanup not performed because main cannot start',flush=True);return
 cleanup_replay()
 for task,seed in [('lift',2026112203),('push',2026112204)]:
  a,b=generate_base(128,seed);rows=assemble_rows(task,a,b,seed);path=prepare(task+'_main',task,rows,'Saltelli')
  ab=np.stack([a.copy() for _ in range(6)],axis=1)
  for j in range(6):ab[:,j,j]=b[:,j]
  np.savez_compressed(path/'design'/(task+'.npz'),A_unit=a,B_unit=b,AB_unit=ab,X=np.array([r['values'] for r in rows]),columns=np.array(rows[0]['columns']))
  m=json.loads((path/'collection_manifest.json').read_text());m['design_fingerprints']={f.name:p.digest(f) for f in (path/'design').iterdir()};p.atomic_json(path/'collection_manifest.json',m)
  print('MAIN START',task,seed,flush=True);result=p.run_coordinator(path,rows,workers=6,worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2);records=summarize(path,rows);print('MAIN END',task,json.dumps(result),flush=True)
if __name__=='__main__':main()
