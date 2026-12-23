import unittest
import numpy as np
import analyze as a


class AnalysisTests(unittest.TestCase):
    def test_original_null_is_used_not_old_analysis_score(self):
        rows=[dict(task='lift',state='finished',original_J=None,J=None,failure_reason='numerical'),
              dict(task='push',state='finished',original_J=None,J=0.,failure_reason='numerical'),
              dict(task='lift',state='finished',original_J=0.,J=0.,failure_reason='physical_failure')]
        out=a.unify(rows)
        self.assertEqual([r['J'] for r in out],[0.,0.,0.])
        self.assertEqual([r['original_null'] for r in out],[True,True,False])
        self.assertIsNone(rows[0]['J'])
        self.assertIsNone(out[0]['previous_analysis_J'])
        self.assertEqual(out[1]['previous_analysis_J'],0.)

    def test_equal_width_bins_include_upper_endpoint_and_right_cut(self):
        np.testing.assert_array_equal(a.bin_indices(np.array([0.,.9,1.,1.9,2.,3.]),0.,3.),[0,0,1,1,2,2])
        with self.assertRaises(ValueError):a.bin_indices(np.array([3.01]),0.,3.)

    def test_paired_differences_sign_counts_and_cancellation(self):
        scores=np.array([[.2,.5,.4],[.5,.2,.3],[.1,.1,.1]])
        d=a.differences(scores)
        np.testing.assert_allclose(d,[[.3,.2,.1],[-.3,-.2,-.1],[0.,0.,0.]],atol=1e-15)
        m=a.distribution(np.array([.3,-.3,0.]))
        self.assertEqual([m[k] for k in ('mean','median','positive','negative','zero')],[0.,0.,1,1,1])
        self.assertAlmostEqual(m['mean_absolute_difference'],.2)
        self.assertAlmostEqual(m['positive_contribution']+m['negative_contribution'],m['mean'])

    def test_bootstrap_resamples_whole_paired_rows(self):
        d=np.array([[1.,2.,-1.],[3.,6.,-3.]])
        idx=np.array([[0,0],[1,1],[0,1]])
        out=a.bootstrap_means(d,idx)
        np.testing.assert_array_equal(out,[[1.,2.,-1.],[3.,6.,-3.],[2.,4.,-2.]])


if __name__=='__main__':unittest.main()
