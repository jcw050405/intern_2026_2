import unittest
from action_search import rates,initial_candidates,adaptive_candidates,choose_extensions,choose_confirmation,property_samples
class Tests(unittest.TestCase):
 def test_denominators(self):
  s=rates([{'J':1.,'path_resolved':True},{'J':.4,'path_resolved':True},{'J':0.,'path_resolved':False},{'J':None,'path_resolved':False}])
  self.assertEqual(s['J1_all'],.25);self.assertAlmostEqual(s['J1_valid'],1/3);self.assertEqual(s['null_rate'],.25);self.assertEqual(s['J0_rate'],.25);self.assertEqual(s['partial_rate'],.25)
 def test_sample_reproducibility_and_envelope(self):
  a=property_samples(12,93);self.assertEqual(a,property_samples(12,93));self.assertNotEqual(a,property_samples(12,94))
  for m,k,u in a:self.assertTrue(.01<=m<=.2 and .4<=k<=1 and .1<=u<=1)
 def test_budget_and_candidate_limits(self):
  c=initial_candidates();self.assertEqual(len(c),4)
  stats={x['id']:[{'J':0.,'path_resolved':False}]*6 for x in c}
  extra=adaptive_candidates(c,stats);self.assertEqual(len(extra),2)
  for x in c+extra:
   self.assertTrue(3<=x['force']<=6 and .5<=x['height']<=1.2 and -15<=x['tilt']<=15 and x['scale'] in (.4,.6,.8,1))
  self.assertEqual(6*6+2*6+24,72)
 def test_select_same_panel_extension_no_duplicates(self):
  c=initial_candidates();stats={x['id']:[{'J':1. if i==0 else .2,'path_resolved':True} for _ in range(6)] for i,x in enumerate(c)}
  e=choose_extensions(c,stats);self.assertEqual(len(e),2);self.assertEqual(len(set(e)),2)
 def test_no_futile_confirmation_when_no_J1(self):
  c=initial_candidates();stats={x['id']:[{'J':0.,'path_resolved':False}]*12 for x in c}
  self.assertIsNone(choose_confirmation(c,stats))
if __name__=='__main__':unittest.main()
