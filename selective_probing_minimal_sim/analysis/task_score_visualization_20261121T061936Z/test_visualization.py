import unittest
import numpy as np
import visualize_scores as v


class VisualizationTests(unittest.TestCase):
    def test_raw_masks_do_not_impute_null_or_round_partial_scores(self):
        masks=v.score_masks([None,0.,1.,.5,.999999999])
        np.testing.assert_array_equal(masks['null'],[True,False,False,False,False])
        self.assertEqual({k:int(masks[k].sum()) for k in ('zero','one','partial','null')},
                         dict(zero=1,one=1,partial=2,null=1))
        with self.assertRaises(ValueError):v.score_masks([1.1])

    def test_pca_only_normalizes_and_projects_six_input_columns(self):
        x=np.zeros((8,6))
        x[:,:2]=[[0,0],[0,1],[1,0],[1,1],[.2,.3],[.3,.2],[.7,.8],[.8,.7]]
        bounds=np.tile([0.,1.],(6,1))
        scores,meta=v.pca_projection(x,bounds)
        self.assertEqual(scores.shape,(8,2))
        np.testing.assert_allclose(scores.mean(0),0,atol=1e-14)
        components=np.array(meta['components'])
        np.testing.assert_allclose(components@components.T,np.eye(2),atol=1e-14)
        self.assertAlmostEqual(sum(meta['explained_variance_ratio'][:2]),1.)
        np.testing.assert_allclose(scores@components,x-x.mean(0),atol=1e-14)
        self.assertFalse(meta['score_used_as_input'])

    def test_original_shape_score_plateau_and_depth_clipping(self):
        f=v.load_score_functions()
        self.assertEqual(f['shape_score'](.1),1.)
        self.assertLess(f['shape_score'](.2),1.)
        self.assertEqual(f['lift_score'](0.,0.),0.)
        self.assertEqual(f['lift_score'](1.000000000001,0.),1.)
        self.assertEqual(f['insertion_score'](-.001,0.,False),0.)
        self.assertEqual(f['insertion_score'](.02,0.,False),1.)
        self.assertEqual(f['insertion_score'](.02,0.,True),0.)
        self.assertGreater(f['push_score'](1.,False),0.)
        self.assertEqual(f['push_score'](0.,False),1.)
        self.assertEqual(f['push_score'](0.,True),0.)


if __name__=='__main__':unittest.main()
