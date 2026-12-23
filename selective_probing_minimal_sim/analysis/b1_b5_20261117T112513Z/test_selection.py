"""Catches oracle leakage, broken input derivatives and wrong ascent direction."""
import unittest
import numpy as np
import selector as s


class SelectionTests(unittest.TestCase):
    def test_property_grids_endpoints_and_strict_information(self):
        bounds = np.array([[.01,.2],[.3,1.],[.1,1.]])
        c0 = s.property_grid('C0',{},bounds,'mass_kg')
        self.assertEqual(c0.shape,(1000,3))
        np.testing.assert_array_equal(c0[0],[.01,.3,.1])
        np.testing.assert_array_equal(c0[-1],[.2,1.,1.])
        self.assertEqual(len(np.unique(c0,axis=0)),1000)
        for j in range(3):
            np.testing.assert_allclose(np.diff(np.unique(c0[:,j])),(bounds[j,1]-bounds[j,0])/9)
        estimates = dict(mass_kg=.08,keff_N_mm=.6,mu_table=.7)
        np.testing.assert_array_equal(s.property_grid('C1',estimates,bounds,'mass_kg'),[[.08,.6,.7]])
        for known in s.PROPERTIES:
            grid = s.property_grid('C2',{known:estimates[known]},bounds,known)
            self.assertEqual(grid.shape,(100,3))
            np.testing.assert_array_equal(grid[:,s.PROPERTIES.index(known)],np.full(100,estimates[known]))
        for condition,invalid in [('C0',{'mass_kg':.08}),('C1',{'mass_kg':.08}),('C2',estimates),('C2',{'mu_table':.7})]:
            with self.assertRaises(ValueError):
                s.property_grid(condition,invalid,bounds,'mass_kg')
        for value in [float('nan'),float('inf'),-.01,.201,True,'0.08']:
            with self.assertRaises(ValueError):
                s.property_grid('C2',{'mass_kg':value},bounds,'mass_kg')

    def test_normalization_roundtrip_and_model_contract(self):
        for task in ('lift','push'):
            model = s.FrozenModel(task)
            physical = np.mean(model.bounds,axis=1)[None,:]
            np.testing.assert_allclose(model.normalize(physical),.5)
            np.testing.assert_array_equal(model.denormalize_actions(np.array([[0.,.5,1.]])),
                np.array([[model.bounds[3,0],np.mean(model.bounds[4]),model.bounds[5,1]]]))
            with self.assertRaises(ValueError):
                model.normalize(np.array([[80.,.5,.5,2.,.7,.1]]))
            for p in model.model.parameters():
                self.assertFalse(p.flags.writeable)
        with self.assertRaises(ValueError):
            s.FrozenModel('insertion')

    def test_all_six_input_derivatives_match_finite_difference(self):
        for task in ('lift','push'):
            model = s.FrozenModel(task)
            x = np.random.default_rng(34).uniform(.2,.8,(4,6))
            pred,grad = model.score_input_gradient(x)
            np.testing.assert_array_equal(pred,model.model.predict(x))
            for j in range(6):
                xp,xm=x.copy(),x.copy()
                xp[:,j]+=1e-6;xm[:,j]-=1e-6
                numerical=(model.model.predict(xp)-model.model.predict(xm))/(2e-6)
                np.testing.assert_allclose(grad[:,j],numerical,rtol=1e-5,atol=1e-8)

    def test_expected_action_gradient_averages_properties_without_mutation(self):
        model=s.FrozenModel('push')
        before=[p.copy() for p in model.model.parameters()]
        props=np.array([[.03,.5,.3],[.16,.8,.9]])
        objective=s.ExpectedScore(model,props)
        action=np.array([[.3,.4,.6],[.5,.5,.5]])
        val,grad=objective(action)
        full=np.array([np.r_[p,a] for a in action for p in model.normalize_properties(props)])
        np.testing.assert_array_equal(val,model.model.predict(full).reshape(2,2).mean(axis=1))
        for j in range(3):
            ap,am=action.copy(),action.copy();ap[:,j]+=1e-6;am[:,j]-=1e-6
            numerical=(objective(ap)[0]-objective(am)[0])/(2e-6)
            np.testing.assert_allclose(grad[:,j],numerical,rtol=1e-5,atol=1e-8)
        for a,b in zip(before,model.model.parameters()):
            np.testing.assert_array_equal(a,b)

    def test_adam_ascent_projection_budget_and_best_visited(self):
        def linear(u):
            return u.sum(axis=1),np.ones_like(u)
        settings=s.OptimizerSettings()
        starts=s.starting_points(42,settings)
        result=s.multistart_adam(linear,42,settings)
        np.testing.assert_array_equal(result['initial_actions'],starts)
        history=np.asarray(result['action_history'])
        self.assertEqual(history.shape,(51,8,3))
        self.assertTrue(np.all((history>=0)&(history<=1)))
        self.assertTrue(np.all(history[1]>=history[0]))
        np.testing.assert_allclose(result['action'],[1.,1.,1.],rtol=0,atol=0)
        self.assertEqual(result['score'],3.)
        self.assertEqual(result['score'],np.max(result['score_history']))
        np.testing.assert_array_equal(result['action'],s.multistart_adam(linear,42,settings)['action'])
        # Adam may overshoot a maximum: return the best visited point, not last.
        def quadratic(u):
            return -np.sum((u-.51)**2,axis=1),-2*(u-.51)
        out=s.multistart_adam(quadratic,4,settings)
        self.assertEqual(out['score'],np.max(out['score_history']))
        self.assertAlmostEqual(out['score'],quadratic(np.array([out['action']]))[0][0])

    def test_selector_rejects_extra_truth_and_is_reproducible(self):
        selection=s.ActionSelector('lift')
        with self.assertRaises(ValueError):
            selection.select('C0',{'oracle_mass_kg':.1})
        with self.assertRaises(ValueError):
            selection.select('C2',dict(mass_kg=.08,mu_table=.4))
        a=selection.select('C1',dict(mass_kg=.08,keff_N_mm=.6,mu_table=.7),seed=19)
        b=selection.select('C1',dict(mass_kg=.08,keff_N_mm=.6,mu_table=.7),seed=19)
        self.assertEqual(a,b)
        self.assertEqual(a['property_combinations'],1)
        self.assertEqual(a['known_properties'],list(s.PROPERTIES))
        self.assertTrue(0<=a['predicted_expected_score']<=1)

    def test_configurable_c2_metadata_does_not_mislabel_sobol_evidence(self):
        selection=s.ActionSelector('push',c2_property='mu_table',
            settings=s.OptimizerSettings(updates=1))
        out=selection.select('C2',{'mu_table':.5})
        self.assertFalse(out['c2_matches_A_stage'])
        self.assertIn('override',out['c2_uncertainty'])
        self.assertIn('steps 0..1)',out['selection_rule'])
        self.assertEqual(out['known_properties'],['mu_table'])
        self.assertEqual(len(out['optimizer_trace']['action_history']),2)


if __name__=='__main__':unittest.main()
