import unittest
from collect_revision import pilot_checks
from research_spec import lift_shape_score
class GateTests(unittest.TestCase):
 def rows(self):
  return [dict(status='completed',grip_force_N=f,force_settled=True,grasp_force_error_N=0.,Q_shape=lift_shape_score(.01),max_compression_fraction=.01,R_hold=1.,J=lift_shape_score(.01),valid_score_row=True) for f in [3.,6.]*3]
 def test_null_non_numerical_does_not_pass_gate(self):
  rows=self.rows();rows[0].update(status='calibration_failed',J=None,Q_shape=None)
  checks=pilot_checks(rows,dict(phase='attempts_finished'))
  self.assertFalse(checks['all_six_have_valid_scores']);self.assertFalse(all(checks.values()))
 def test_scoreless_physical_stop_does_not_pass_gate(self):
  rows=self.rows();rows[0].update(status='physical_stop',J=None,Q_shape=None)
  self.assertFalse(pilot_checks(rows,dict(phase='attempts_finished'))['all_six_have_valid_scores'])
 def test_ledger_invalid_flag_blocks_even_finite_score(self):
  rows=self.rows();rows[0]['valid_score_row']=False
  self.assertFalse(pilot_checks(rows,dict(phase='attempts_finished'))['all_six_have_valid_scores'])
 def test_valid_observed_zero_is_allowed(self):
  rows=self.rows();rows[0].update(status='completed_physical_failure',J=0.,R_hold=0.)
  self.assertTrue(all(pilot_checks(rows,dict(phase='attempts_finished')).values()))
if __name__=='__main__':unittest.main()
