import unittest
from main_driver import update_guard
class GuardTests(unittest.TestCase):
 def test_repeated_numerical_stops(self):
  state={};row={'sample_id':'synthetic'};bad=dict(status='numerical_invalid',J=None,error='Observed tetrahedron inversion')
  self.assertIsNone(update_guard(state,row,bad));self.assertIsNone(update_guard(state,row,bad));self.assertIsNotNone(update_guard(state,row,bad))
 def test_alternating_numerical_also_stops(self):
  state={};row={'sample_id':'synthetic'};bad=dict(status='numerical_invalid',J=None,error='Observed tetrahedron inversion');good=dict(status='completed',J=.5)
  reasons=[update_guard(state,row,bad if i%2==0 else good) for i in range(8)]
  self.assertIsNotNone(reasons[-1])
 def test_unknown_null_stops_immediately(self):
  self.assertIsNotNone(update_guard({},dict(sample_id='synthetic'),dict(status='execution_error',J=None,error='unknown')))
if __name__=='__main__':unittest.main()
