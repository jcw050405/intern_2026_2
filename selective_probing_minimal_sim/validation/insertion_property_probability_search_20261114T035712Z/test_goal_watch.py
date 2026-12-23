import unittest
from goal_watch import user_goal_met
class GoalTests(unittest.TestCase):
 def test_requires_independent_confirmation(self):
  s={'n':40,'J1_fraction_all':.5,'normal_J1_fraction_all':.5,'null_count':20}
  self.assertTrue(user_goal_met({'phase':'confirmation','planned':40,'summary':s}))
  self.assertFalse(user_goal_met({'phase':'discovery','planned':40,'summary':s}))
  self.assertFalse(user_goal_met({'phase':'confirmation','planned':40,'summary':dict(s,n=39)}))
 def test_no_conditional_success_or_false_path(self):
  for raw,path in [(1.,1.),(.25,.25),(.5,.1)]:
   self.assertFalse(user_goal_met({'phase':'confirmation','planned':40,'summary':{'n':40,'J1_fraction_all':raw,'normal_J1_fraction_all':path}}))
if __name__=='__main__':unittest.main()
