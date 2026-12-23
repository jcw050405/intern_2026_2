import unittest
from run import approved_zero,pilot_gate
class PolicyTests(unittest.TestCase):
 def test_only_known_nulls_get_zero(self):
  self.assertTrue(approved_zero(dict(J=None,status='numerical_invalid',error="FloatingPointError('Observed tetrahedron inversion')")))
  self.assertTrue(approved_zero(dict(J=None,status='physical_stop',failure_reason='release_not_observed')))
  self.assertFalse(approved_zero(dict(J=None,status='execution_error',error='unknown')))
  self.assertFalse(approved_zero(dict(J=None,status='numerical_invalid',error='other numerical error')))
 def test_repeated_numerical_blocks_pilot(self):
  rows=[dict(status='numerical_invalid',valid_score_row=False,J_derived=0.,grip_force_N=6,force_settled=True,grasp_force_sum_N=6) for _ in range(6)]
  self.assertFalse(pilot_gate(rows,dict(phase='attempts_finished'))['passed'])
if __name__=='__main__':unittest.main()
