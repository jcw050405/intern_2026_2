from pathlib import Path
import os
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[name]='1'
import concurrent.futures as cf,multiprocessing as mp,json,time,resource,sys
import numpy as np,mujoco
root=Path(__file__).resolve().parents[2];out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'minimal_scene'))
from insertion_observation import InsertionObserver
from episode_log import EpisodeLog
reference=root/'validation/action_depth_7cases_20261109T054038Z/P06'

def worker(job):
 group,index,steps=job;start=time.monotonic();ep=out/group/('worker_'+str(index));ep.parent.mkdir(exist_ok=True)
 m=mujoco.MjModel.from_xml_path(str(reference/'scene.xml'));d=mujoco.MjData(m)
 with np.load(reference/'trajectory.npz',allow_pickle=False) as a:
  d.qpos[:]=a['qpos'][0];d.qvel[:]=a['qvel'][0];d.ctrl[:]=a['ctrl'][0]
 mujoco.mj_forward(m,d)
 fixture=json.loads((reference/'action.json').read_text())['fixture'];obs=InsertionObserver(m,d,fixture);log=EpisodeLog(ep)
 for i in range(steps):
  mujoco.mj_step(m,d)
  if not np.isfinite(d.qpos).all() or not np.isfinite(d.qvel).all() or d.warning.number.sum():raise RuntimeError('Invalid benchmark integration')
  state=obs.state(d)
  if state['robot_table_contacts'] or state['robot_fixture_contacts']:raise RuntimeError('Environment contact in benchmark')
  if (i+1)%40==0:
   row,arrays,contacts=obs.detailed(d,state,'benchmark_settle')
   if row['inverted_tetrahedra']:raise RuntimeError('Invalid benchmark material')
   log.frame(row,arrays,contacts)
 log.close(dict(status='engineering_throughput_only',J=None,steps=steps,not_a_research_task=True))
 result=dict(worker=index,pid=os.getpid(),steps=steps,simulated_seconds=d.time,wall_seconds=time.monotonic()-start,
  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,final_qpos=d.qpos.tolist(),
  thread_environment={name:os.environ[name] for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']})
 (ep/'worker_result.json').write_text(json.dumps(result));return result

if __name__=='__main__':
 results={}
 for group,workers,count in [('throughput_1',1,1),('throughput_6',6,6)]:
  print('START',group,flush=True);start=time.monotonic()
  with cf.ProcessPoolExecutor(max_workers=workers,mp_context=mp.get_context('spawn')) as pool:
   jobs=list(pool.map(worker,[(group,i,6000) for i in range(count)]))
  elapsed=time.monotonic()-start
  results[group]=dict(workers=workers,jobs=count,wall_seconds=elapsed,aggregate_steps=6000*count,steps_per_second=6000*count/elapsed,
   process_peak_rss_kib=max(j['peak_rss_kib'] for j in jobs),all_final_states_equal=all(j['final_qpos']==jobs[0]['final_qpos'] for j in jobs),
   worker_results=jobs,scope='fixed initial controls and current observations+logging, 1.5 sim seconds per job; no IK/task score; engineering only')
  (out/'parallel_throughput.json').write_text(json.dumps(results,indent=2));print('END',group,elapsed,flush=True)
 results['speedup']=results['throughput_6']['steps_per_second']/results['throughput_1']['steps_per_second']
 results['cross_group_exact_state_match']=results['throughput_1']['worker_results'][0]['final_qpos']==results['throughput_6']['worker_results'][0]['final_qpos']
 (out/'parallel_throughput.json').write_text(json.dumps(results,indent=2));print('SPEEDUP',results['speedup'],flush=True)
