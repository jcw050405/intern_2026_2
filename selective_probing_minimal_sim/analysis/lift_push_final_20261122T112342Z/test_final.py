import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'minimal_scene'))
import research_spec as r
class FinalTests(unittest.TestCase):
 def test_range_and_retained_penalty(self):
  self.assertEqual(r.ACTION_BOUNDS['lift']['grip_force_N'],(.3,6.))
  self.assertLess(r.lift_shape_score(.01),1.)
  self.assertEqual(r.shape_score(.1),1.)
  self.assertEqual(r.ACTION_BOUNDS['push']['speed_m_s'],(.01,.05))
 def test_new_endpoints_accepted(self):
  for force in [.3,6.]:r.validate_action('lift',dict(grip_force_N=force,height_ratio=.55,acceleration_m_s2=.05))
if __name__=='__main__':unittest.main()
