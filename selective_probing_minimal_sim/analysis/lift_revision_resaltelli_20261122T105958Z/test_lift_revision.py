import unittest,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'minimal_scene'))
import research_spec as r
class RevisionTests(unittest.TestCase):
 def test_lift_range_and_penalty(self):
  self.assertEqual(r.ACTION_BOUNDS['lift']['grip_force_N'],(3.,6.))
  for eps in [0.,.01,.05,.1,.2]:
   expected=min(1.,(1+math.exp(-.08/.03))/(1+math.exp(min(700.,(max(0.,eps)-.08)/.03))))
   self.assertAlmostEqual(r.lift_score(.5,eps),.5*expected)
   self.assertAlmostEqual(r.lift_shape_score(eps),expected)
  self.assertLess(r.lift_shape_score(.01),1.)
 def test_insertion_push_retained(self):
  self.assertEqual(r.shape_score(.10),1.)
  self.assertEqual(r.insertion_score(.0075,.10),.5)
  self.assertEqual(r.insertion_score(.02,.1),1.)
  self.assertEqual(r.ACTION_BOUNDS['insertion']['grip_force_N'],(3.,6.))
  self.assertEqual(r.push_score(0.),1.)
if __name__=='__main__':unittest.main()
