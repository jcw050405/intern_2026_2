exec(open('/tmp/diag_new_insert.py').read().split("for mode in ['actual','command']:")[0])
Rnom=g.axis_rotation([0,1,0],np.radians(10))@np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
results=[]
for dz in [.02,.04]:
 start=origin+[0,0,dz]
 try:
  q=g.solve_pose(m,d.qpos[:6],start,Rnom);seg=g.pose_segment(m,q,start,Rnom,start+delta,Rnom,gap,'insert');r=dict(dz_m=dz,success=True,min_abs_q5=min(abs(x['q'][4]) for x in seg['items']));print(r,flush=True)
 except Exception as e:r=dict(dz_m=dz,success=False,error=str(e));print(r,flush=True)
 results.append(r)
(out/'diagnostics/P06_vertical_workspace.json').write_text(json.dumps(results,indent=2))
