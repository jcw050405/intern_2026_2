"""Saved-path collision policy check; compile/FK only, no dynamics."""
import json,unittest
from pathlib import Path
import mujoco
import numpy as np
from grasp_insertion_geometry import collision_gate

class InsertToolFixturePolicyTests(unittest.TestCase):
 def test_only_opt_in_tool_fixture_prediction_can_stop_blocking(self):
  ep=Path(__file__).resolve().parents[1]/'validation/insertion_joint_roles_20261112T072041Z/episodes/insertion/I01'
  model=mujoco.MjModel.from_xml_path(str(ep/'scene.xml'));data=mujoco.MjData(model)
  with np.load(ep/'final_state.npz') as f:mujoco.mj_setState(model,data,f['integration'],mujoco.mjtState.mjSTATE_INTEGRATION)
  mujoco.mj_fwdPosition(model,data)
  segment=json.loads((ep/'path_insert.json').read_text())['segment']
  normal=collision_gate(model,data,[segment]);allowed=collision_gate(model,data,[segment],allow_tool_fixture=True)
  self.assertFalse(normal['pass']);self.assertTrue(allowed['pass'])
  self.assertLess(allowed['min_robot_fixture_distance_m'],0.)
  self.assertGreaterEqual(allowed['min_robot_table_distance_m'],0.)
  self.assertIsNone(allowed['first_self_collision'])
  for k in ['min_robot_fixture_distance_m','min_robot_table_distance_m','max_ik_position_error_m','max_ik_rotation_error_rad']:
   self.assertEqual(normal[k],allowed[k])

if __name__=='__main__':unittest.main()
