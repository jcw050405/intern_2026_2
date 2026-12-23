"""Task-subset preparation reusing frozen worker/coordinator and no raw mutation."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import csv,json,sys,shutil,fcntl,time
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]
sys.path.insert(0,str(ROOT/'minimal_scene'))
sys.path.insert(0,str(ROOT/'data_collection/saltelli_20261103T205659/sampler_packages'))
import collect_parallel as p
from saltelli_design import generate_base,assemble_rows
from research_spec import PROPERTY_BOUNDS,ACTION_BOUNDS

def guarded_worker(path,row):
 result=p.execute_worker(path,row)
 path=Path(path)
 with (path/'safety_guard.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  state=json.loads((path/'safety_guard.json').read_text()) if (path/'safety_guard.json').exists() else dict(numerical_failures=[])
  if result.get('status')=='numerical_invalid':
   state['numerical_failures'].append(dict(sample_id=row['sample_id'],error=result.get('error'),phase=result.get('termination_phase')))
   if len(state['numerical_failures'])>=2:p.request_stop(path,'two_numerical_invalid_rows_stop_and_drain')
  p.atomic_json(path/'safety_guard.json',state)
 return result

def prepare(name,rows,mode):
 path=WORK/name
 if path.exists():raise RuntimeError('Existing collection preserved; no automatic resume')
 path.mkdir();(path/'design').mkdir()
 for folder in ('rows','worker_results','row_locks','calibration_locks'):(path/folder).mkdir()
 with (path/'design/samples.jsonl').open('x') as f:
  for row in rows:f.write(json.dumps(row)+'\n')
 before=p.fingerprints()
 shutil.copy2(ROOT/'minimal_scene/config/research_b3_b5.json',path/'base_config.json')
 for rel in before:
  dest=path/'source_frozen'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/rel,dest)
 assert before==p.fingerprints()
 p.atomic_json(path/'design/manifest.json',dict(N=128 if mode=='Saltelli' else None,D=6,tasks=['lift'],rows=len(rows),seed=2026112201,calc_second_order=False,mode=mode,bounds=[*PROPERTY_BOUNDS.tolist(),*map(list,ACTION_BOUNDS['lift'].values())],samples_sha256=p.digest(path/'design/samples.jsonl')))
 p.atomic_json(path/'collection_manifest.json',dict(mode='existing_parallel_worker_task_subset',N=128 if mode=='Saltelli' else None,D=6,planned_total=len(rows),planned_per_task=len(rows),tasks=['lift'],source_fingerprints=before,base_config_sha256=p.digest(path/'base_config.json'),design_fingerprints={f.name:p.digest(f) for f in (path/'design').iterdir()},collection_started=False,score_version='lift_force_3_6N_compression_margin0_20261122',original_records_inherited=False,workers_max=6,worker_threads=1,safety_stop='2 cumulative numerical_invalid rows; drain in-flight; no retry',bounds={'lift':{k:list(v) for k,v in ACTION_BOUNDS['lift'].items()}}))
 return path

def pilot_rows():
 rows=[];bounds=np.vstack([PROPERTY_BOUNDS,list(ACTION_BOUNDS['lift'].values())])
 for mi,m in enumerate([.02,.105,.19]):
  for ki,k in enumerate([.3,1.]):
   force=3. if (mi+ki)%2==0 else 6.
   values=[m,k,.5,force,.7,.1];i=len(rows)
   rows.append(dict(task='lift',sample_id=f'lift_pilot_{i:02d}',row_index=i,base_index=None,matrix='pilot',swap_index=None,seed=2026112200,columns=['mass_kg','keff_N_mm','mu_table',*ACTION_BOUNDS['lift']],values=values,normalized=((np.array(values)-bounds[:,0])/(bounds[:,1]-bounds[:,0])).tolist()))
 return rows

def summarize(path,rows):
 records=[]
 for row in rows:
  ledger=path/'rows'/(row['sample_id']+'.json')
  if not ledger.exists():continue
  lr=json.loads(ledger.read_text())
  if lr['state']!='finished':continue
  res=lr['result'];summary=path/'episodes/lift'/row['sample_id']/'summary.json';s=json.loads(summary.read_text()) if summary.exists() else {}
  records.append(dict(sample_id=row['sample_id'],**dict(zip(row['columns'],row['values'])),J=res['J'],valid_score_row=lr['valid_score_row'],status=res['status'],failure_reason=s.get('failure_reason'),error=s.get('error',res.get('error')),force_settled=s.get('force_settled'),grasp_force_sum_N=s.get('grasp_force_sum_N'),grasp_force_error_N=s.get('grasp_force_error_N'),max_compression_fraction=s.get('max_compression_fraction'),Q_shape=s.get('Q_shape'),R_hold=s.get('R_hold'),wall_seconds=res.get('wall_seconds')))
 p.atomic_json(path/'outcomes.json',records)
 if records:
  with (path/'outcomes.csv').open('x',newline='') as f:
   writer=csv.DictWriter(f,fieldnames=records[0]);writer.writeheader();writer.writerows(records)
 return records

def pilot_checks(records,result):
 checks=dict(all_six_finished=len(records)==6,no_numerical_errors=all(r['status']!='numerical_invalid' for r in records),no_system_errors=result['phase']=='attempts_finished',force_3_and_6_settled=all(any(r['grip_force_N']==f and r['force_settled'] and abs(r['grasp_force_error_N'])<=.05*f for r in records) for f in (3.,6.)),penalty_observed=any(r['Q_shape'] is not None and 0<r['Q_shape']<1 for r in records))
 from research_spec import lift_shape_score,lift_score
 checks['Q_shape_matches']=all(r['Q_shape'] is None or abs(r['Q_shape']-lift_shape_score(r['max_compression_fraction']))<1e-12 for r in records)
 checks['J_matches']=all(r['J'] is None or abs(r['J']-lift_score(r['R_hold'],r['max_compression_fraction']))<1e-12 for r in records)
 checks['all_six_have_valid_scores']=len(records)==6 and all(r['J'] is not None and r.get('valid_score_row') is True for r in records)
 return checks

def main():
 rows=pilot_rows();pilot=prepare('pilot',rows,'pilot')
 print('PILOT START',str(pilot),flush=True)
 result=p.run_coordinator(pilot,rows,workers=2,worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2)
 records=summarize(pilot,rows)
 checks=pilot_checks(records,result)
 p.atomic_json(WORK/'pilot_gate.json',checks)
 print('PILOT GATE',json.dumps(checks),flush=True)
 if not all(checks.values()):
  print('MAIN HELD: pilot gate not passed; original records retained',flush=True);return
 a,b=generate_base(128,2026112201);rows=assemble_rows('lift',a,b,2026112201)
 path=prepare('lift_main',rows,'Saltelli')
 ab=np.stack([a.copy() for _ in range(6)],axis=1)
 for j in range(6):ab[:,j,j]=b[:,j]
 # Freeze the archive before coordinator starts; refresh design fingerprints.
 np.savez_compressed(path/'design/lift.npz',A_unit=a,B_unit=b,AB_unit=ab,X=np.array([r['values'] for r in rows]),columns=np.array(rows[0]['columns']))
 m=json.loads((path/'collection_manifest.json').read_text());m['design_fingerprints']={f.name:p.digest(f) for f in (path/'design').iterdir()};p.atomic_json(path/'collection_manifest.json',m)
 print('LIFT MAIN START seed2026112201 N128 D6 rows1024',flush=True)
 result=p.run_coordinator(path,rows,workers=6,worker_fn=guarded_worker,estimated_episode_bytes=80*1024**2)
 records=summarize(path,rows)
 print('MAIN END',json.dumps(result),'finished',len(records),flush=True)
if __name__=='__main__':main()
