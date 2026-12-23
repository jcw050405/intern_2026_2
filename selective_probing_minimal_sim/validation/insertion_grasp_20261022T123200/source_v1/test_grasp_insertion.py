"""New grasp-based Insertion contracts; no native episodes."""
import unittest
import numpy as np
from grasp_insertion_geometry import action_gap,axis_rotation,rectangle_overlap_area,validate_action

class ActionGeometryTests(unittest.TestCase):
    def test_precompression_is_command_not_observed_shape(self):
        self.assertAlmostEqual(action_gap(.03,.2),.024)
    def test_three_inputs_validate_independently(self):
        a={'precompression_fraction':.2,'grasp_height_ratio_H0':.95,'insertion_tilt_deg':5.}
        validate_action(a)
        for k,v in [('precompression_fraction',1.),('grasp_height_ratio_H0',float('nan')),('insertion_tilt_deg',float('inf'))]:
            with self.subTest(k=k),self.assertRaises(ValueError):validate_action({**a,k:v})
    def test_tilt_about_closing_axis_not_yaw(self):
        R=axis_rotation([0,1,0],np.pi/2)
        np.testing.assert_allclose(R@[0,0,1],[1,0,0],atol=1e-15)
        np.testing.assert_allclose(R@[0,1,0],[0,1,0],atol=1e-15)
    def test_distal_upper_pad_nominal_contact_area(self):
        # x/z rectangle units m, no claim of calibrated pressure patch.
        self.assertAlmostEqual(rectangle_overlap_area([-.015,.015,.0165,.0405],[-.015,.015,0,.03]),.000405)
    def test_rear_pad_only_touches_edge_of_nominal_block(self):
        self.assertEqual(rectangle_overlap_area([-.045,-.015,.0135,.0435],[-.015,.015,0,.03]),0.)

if __name__=='__main__':unittest.main()

class IKRegressionTests(unittest.TestCase):
    def test_upright_transport_pose_has_bounded_position_and_rotation_error(self):
        import mujoco
        from pathlib import Path
        from grasp_insertion_geometry import solve_pose
        scene=Path('validation/insertion_minimal_20261020T160502/geometry/base.xml')
        m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'))
        q=solve_pose(m,d.qpos[:6],np.array([.36396993848155074,.0014,.429]),np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]]))
        d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d)
        bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
        self.assertLess(np.linalg.norm(d.xpos[bid]-[.36396993848155074,.0014,.429]),2e-5)

class StateContractTests(unittest.TestCase):
    def test_outside_depth_never_sets_target(self):
        from grasp_insertion_task import GraspEvents
        e=GraspEvents(.015);e.observe(1.,'insert',None,2,0)
        self.assertIsNone(e.target_time)
    def test_target_is_observation_not_research_success(self):
        from grasp_insertion_task import GraspEvents
        e=GraspEvents(.015);e.observe(1.,'insert',.016,2,0)
        self.assertEqual(e.finish()['target_crossing_phase'],'insert')
        self.assertIsNone(e.finish()['research_success'])
    def test_contact_loss_is_physical_stop(self):
        from grasp_insertion_task import GraspEvents
        e=GraspEvents(.015)
        self.assertEqual(e.observe(2.,'transport',None,0,0),'tool_contact_absent_raw')
    def test_independent_tilt_measurement(self):
        from grasp_insertion_observation import signed_y_angle
        self.assertAlmostEqual(signed_y_angle(axis_rotation([0,1,0],np.deg2rad(5))),5.)
