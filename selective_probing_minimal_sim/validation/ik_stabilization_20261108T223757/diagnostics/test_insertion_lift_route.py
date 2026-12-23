exec(open('/tmp/diag_lift_joint.py').read().split('seg=g.joint_tilt_segment')[0])
seg=g.task_pose_segment(m,d.qpos[:6],p0,d.xmat[b].reshape(3,3).copy(),p0+[0,0,.06],R,gap,'lift')
assert abs(seg['items'][-1]['p'][2]-p0[2]-.06)<2e-5
assert g.collision_gate(m,d,[seg])['pass']
assert max(float(np.linalg.norm(g.rotation_vector(np.array(x['R'])@R.T))) for x in seg['items'])<.01
print('PASS: same 60mm endpoint; <.01rad orientation deviation; unchanged collision gate')
