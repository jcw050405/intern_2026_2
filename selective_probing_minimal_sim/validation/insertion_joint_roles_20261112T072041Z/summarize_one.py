from pathlib import Path
import csv,json,math,zipfile
import numpy as np
OUT=Path(__file__).resolve().parent;EP=OUT/'episodes/insertion/I01'
def main():
 progress=json.loads((OUT/'progress.json').read_text());assert progress['counts']['finished']==1 and progress['counts']['running']==0
 assert not (OUT/'phase_joint_summary.csv').exists()
 summary=json.loads((EP/'summary.json').read_text())
 with zipfile.ZipFile(EP/'trajectory.npz') as z:assert z.testzip() is None
 with np.load(EP/'trajectory.npz',allow_pickle=False) as a:
  t=a['time_s'];q=a['qpos'][:,:6];ref=a['arm_reference_qpos'];phase=a['phase'];R=a['object_fit_R']
  assert len(t)>0 and q.shape==ref.shape and np.isfinite(q).all() and np.isfinite(a['vertices']).all()
  assert np.all(ref[:,[0,3]]==0.)
  rows=[]
  for name in dict.fromkeys(phase.tolist()):
   ix=np.flatnonzero(phase==name);start,end=int(ix[0]),int(ix[-1]);row=dict(phase=name,start_time_s=float(t[start]),end_time_s=float(t[end]),frames=len(ix),
    object_lateral_lean_end_deg=math.degrees(math.atan2(-float(R[end,1,2]),float(R[end,2,2]))))
   for j in range(6):
    row.update({f'joint{j+1}_start_rad':float(q[start,j]),f'joint{j+1}_end_rad':float(q[end,j]),
     f'joint{j+1}_min_rad':float(q[ix,j].min()),f'joint{j+1}_max_rad':float(q[ix,j].max()),
     f'joint{j+1}_reference_end_rad':float(ref[end,j])})
   rows.append(row)
  tilt=np.flatnonzero(phase=='tilt');initial_fixed_max=np.abs(q[:,[0,3]]).max(axis=0)
  out=dict(status=summary['status'],J=summary.get('J'),error=summary.get('error'),error_kind=summary.get('error_kind'),failure_reason=summary.get('failure_reason'),termination_phase=summary['termination_phase'],
   evaluation_complete=summary['evaluation_complete'],numerically_valid=summary['numerically_valid'],frames=len(t),simulated_seconds=summary['simulated_seconds'],
   command_joint1_joint4_exact_zero=True,max_abs_actual_joint1_rad=float(initial_fixed_max[0]),max_abs_actual_joint4_rad=float(initial_fixed_max[1]),
   actual_joint6_max_abs_rad=float(np.abs(q[:,5]).max()),actual_joint6_end_rad=float(q[-1,5]),
   tilt_phase_reached=bool(len(tilt)),actual_joint6_end_tilt_rad=float(q[tilt[-1],5]) if len(tilt) else None,
   object_lateral_lean_end_tilt_deg=math.degrees(math.atan2(-float(R[tilt[-1],1,2]),float(R[tilt[-1],2,2]))) if len(tilt) else None,
   final_object_lateral_lean_deg=rows[-1]['object_lateral_lean_end_deg'],phases=[r['phase'] for r in rows],
   max_reference_joints_rad=np.abs(ref).max(axis=0).tolist(),trajectory_crc_ok=True,episode=str(EP),phase_rows=rows)
 with (OUT/'phase_joint_summary.csv').open('x',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 (OUT/'execution_analysis.json').write_text(json.dumps(out,indent=2)+'\n')
 print(json.dumps({k:v for k,v in out.items() if k!='phase_rows'},indent=2))
 for r in rows:print(r['phase'],*[round(math.degrees(r[f'joint{j}_end_rad']),5) for j in range(1,7)],'object_lean=',round(r['object_lateral_lean_end_deg'],5))
if __name__=='__main__':main()
