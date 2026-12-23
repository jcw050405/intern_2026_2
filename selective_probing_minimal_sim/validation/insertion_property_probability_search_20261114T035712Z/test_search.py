import unittest, tempfile, json, time
from pathlib import Path
from search_runner import quota_snapshot, stop_for_quota, box_for_width, summarize, target_met, draw_inputs
class SearchTests(unittest.TestCase):
 def test_quota_threshold_and_missing_fail_closed(self):
  self.assertFalse(stop_for_quota({'remaining_percent':21,'known':True}))
  self.assertTrue(stop_for_quota({'remaining_percent':20,'known':True}))
  self.assertTrue(stop_for_quota({'known':False}))
 def test_quota_reads_latest_current_window(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'log.jsonl'
   payload=lambda n:json.dumps({'timestamp':'2026-11-14T03:00:00Z','payload':{'rate_limits':{'primary':{'used_percent':n,'window_minutes':300,'resets_at':time.time()+1000}}}})
   p.write_text(payload(3)+'\n'+payload(81)+'\n')
   self.assertEqual(quota_snapshot(p)['remaining_percent'],19)
   p.write_text('broken\n');self.assertFalse(quota_snapshot(p)['known'])
 def test_errors_stay_in_denominator_and_are_not_successes(self):
  s=summarize([{'J':1.,'path_resolved':True},{'J':None,'path_resolved':False},{'J':0.,'path_resolved':True},{'J':1.,'path_resolved':False}])
  self.assertEqual(s['J1_fraction_all'],.5);self.assertEqual(s['normal_J1_fraction_all'],.25);self.assertEqual(s['null_count'],1)
  self.assertFalse(target_met(s,4))
 def test_no_false_target_with_many_errors(self):
  rows=[{'J':1.,'path_resolved':True}]*20+[{'J':None,'path_resolved':False}]*20
  self.assertFalse(target_met(summarize(rows),40))
 def test_50_percent_independent_confirmation(self):
  s=summarize([{'J':1.,'path_resolved':True}]*20+[{'J':0.,'path_resolved':True}]*20)
  self.assertTrue(target_met(s,40));self.assertFalse(target_met(s,12))
 def test_boxes_and_seed(self):
  b=box_for_width(.5);self.assertEqual(b,[[.10500000000000001,.2],[.4,.7],[.55,1.]])
  a=draw_inputs(b,12,71);self.assertEqual(a,draw_inputs(b,12,71));self.assertNotEqual(a,draw_inputs(b,12,72))
  for x in a:
   for v,(lo,hi) in zip(x,b):self.assertTrue(lo<=v<=hi)
if __name__=='__main__':unittest.main()
