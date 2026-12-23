import unittest,sys,json
from pathlib import Path
sys.path.insert(0,'minimal_scene')
import mujoco,numpy as np
from grasp_insertion_geometry import solve_pose,rotation_vector
OUT=Path(Path('/tmp/ik_stab_out').read_text().strip())
class RepairTests(unittest.TestCase):
 def test_saved_reachable_failures_respect_original_pose_tolerances(self):
  for ID in ['REP_I60','I60_P06']:
   with self.subTest(case=ID):
    m=mujoco.MjModel.from_xml_path(f'validation/insertion_lift60_20261108T221351/{ID}/scene.xml');r=json.loads((OUT/'diagnostics'/f'{ID}.json').read_text());f=next(x for x in r['old_calls'] if not x['success']);q=solve_pose(m,np.array(f['seed']),np.array(f['target']),np.array(f['R']));d=mujoco.MjData(m);d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d);b=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
    self.assertLess(np.linalg.norm(d.xpos[b]-f['target']),2e-5);self.assertLess(np.linalg.norm(rotation_vector(np.array(f['R'])@d.xmat[b].reshape(3,3).T)),1e-5);self.assertTrue(np.all(q>=m.jnt_range[:6,0]));self.assertTrue(np.all(q<=m.jnt_range[:6,1]))
if __name__=='__main__':unittest.main()
