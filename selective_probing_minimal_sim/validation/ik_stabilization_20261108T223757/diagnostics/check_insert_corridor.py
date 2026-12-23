exec(open('/tmp/diag_new_insert.py').read().split("for mode in ['actual','command']:")[0])
Rnom=g.axis_rotation([0,1,0],np.radians(10))@np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
results=[]
for dx in [-.015,.015,.025]:
 start=origin+[dx,0,0]
 try:
  q=g.solve_pose(m,d.qpos[:6],start,Rnom);seg=g.pose_segment(m,q,start,Rnom,start+delta,Rnom,gap,'insert');result=dict(dx_m=dx,success=True,min_abs_q5=float(min(abs(x['q'][4]) for x in seg['items'])));print(result,flush=True)
 except Exception as e:result=dict(dx_m=dx,success=False,error=str(e));print(result,flush=True)
 results.append(result)
(out/'diagnostics/P06_insert_corridor.json').write_text(json.dumps(results,indent=2))
