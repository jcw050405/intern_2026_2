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
        self.assertLess(np.linalg.norm(d.xmat[bid].reshape(3,3)-np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])),2e-5)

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

class SafetyReviewTests(unittest.TestCase):
    def test_one_finger_contact_is_not_retained_bilateral_grasp(self):
        from grasp_insertion_task import GraspEvents
        e=GraspEvents(.015)
        self.assertEqual(e.observe(2.,'transport',None,2,0,finger_counts=[2,0]),'bilateral_contact_absent_raw')
    def test_actual_robot_table_contact_stops_even_if_static_gate_passed(self):
        from grasp_insertion_task import GraspEvents
        e=GraspEvents(.015)
        self.assertEqual(e.observe(2.,'lift',None,2,0,finger_counts=[1,1],table=1),'robot_table_interference_raw')
    def test_signed_tilt_uses_defined_closing_axis(self):
        from grasp_insertion_observation import signed_axis_tilt
        a=np.array([.02,1.,.01]);a/=np.linalg.norm(a)
        self.assertAlmostEqual(signed_axis_tilt(axis_rotation(a,np.deg2rad(5)),a),5.,places=10)


class ClearancePathTests(unittest.TestCase):
    def test_nominal_path_raises_before_reorienting_near_table(self):
        import json,mujoco
        from pathlib import Path
        from grasp_insertion_geometry import nominal_path
        from build_piper_scene import ROOT
        c=json.loads((ROOT/'config/grasp_insertion_development.json').read_text())
        m=mujoco.MjModel.from_xml_path('validation/insertion_minimal_20261020T160502/geometry/base.xml');d=mujoco.MjData(m)
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_fwdPosition(m,d)
        path=nominal_path(m,d,c)
        self.assertEqual(path[0]['phase'],'preapproach_raise')
        self.assertGreaterEqual(path[0]['items'][-1]['p'][2]-path[0]['items'][0]['p'][2],.01999)

class CarryClearanceTests(unittest.TestCase):
    def test_horizontal_transport_requires_object_above_mouth(self):
        from grasp_insertion_geometry import clear_above_mouth
        self.assertFalse(clear_above_mouth(np.array([[.5,0,.374],[.5,0,.4]]),.375,.0003))
        self.assertTrue(clear_above_mouth(np.array([[.5,0,.380],[.5,0,.41]]),.375,.0003))

class ContactDiagnosticTests(unittest.TestCase):
    def test_diagnostic_changes_only_generated_pad_contact_reference(self):
        import tempfile,xml.etree.ElementTree as ET
        from pathlib import Path
        from grasp_insertion_task import apply_contact_diagnostic
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'s.xml';f.write_text('<mujoco><worldbody><geom name="research_table" solref=".02 1"/><body><geom name="link7_collision_0" solref=".02 1"/><geom name="link8_collision_0" solref=".02 1"/></body></worldbody></mujoco>')
            apply_contact_diagnostic(f,.005)
            r=ET.parse(f).getroot()
            self.assertEqual(r.find('.//geom[@name="research_table"]').get('solref'),'.02 1')
            self.assertEqual(list(map(float,r.find('.//geom[@name="link7_collision_0"]').get('solref').split())),[.005,1.])


class TiltPersistenceTests(unittest.TestCase):
    def test_tilt_target_is_relative_to_grasp_reference_not_tracking_drift(self):
        from grasp_insertion_geometry import tilt_target
        ref=np.eye(3);current=axis_rotation([0,1,0],np.deg2rad(-2));w=np.array([0.,0.,.2]);center=np.array([0.,0.,.1])
        p,R=tilt_target(ref,current,[0,1,0],5,w,center)
        np.testing.assert_allclose(R,axis_rotation([0,1,0],np.deg2rad(5)),atol=1e-14)
        self.assertAlmostEqual(np.linalg.norm(p-center),np.linalg.norm(w-center))
    def test_slot_diagnostic_leaves_pad_and_table_separate(self):
        import tempfile,xml.etree.ElementTree as ET
        from pathlib import Path
        from grasp_insertion_task import apply_slot_diagnostic
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'s.xml';f.write_text('<mujoco><worldbody><geom name="research_table" solref=".02 1"/><geom name="insertion_wall_left" solref=".02 1"/><geom name="insertion_floor" solref=".02 1"/><geom name="link7_collision_0" solref=".005 1"/></worldbody></mujoco>')
            apply_slot_diagnostic(f,.005);r=ET.parse(f).getroot()
            self.assertEqual(r.find('.//geom[@name="research_table"]').get('solref'),'.02 1')
            self.assertEqual(list(map(float,r.find('.//geom[@name="insertion_wall_left"]').get('solref').split())),[.005,1.])
            self.assertEqual(r.find('.//geom[@name="link7_collision_0"]').get('solref'),'.005 1')

if __name__=='__main__':unittest.main()
