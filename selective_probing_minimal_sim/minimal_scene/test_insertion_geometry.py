"""Geometry contracts without integrating physics."""
import unittest
import numpy as np
from insertion_geometry import box_extent, insertion_metrics, wide_gap

class GeometryTests(unittest.TestCase):
    def test_rotated_box_extent(self):
        R=np.array([[0,0,1],[0,1,0],[-1,0,0]])
        np.testing.assert_array_equal(box_extent(R,[1,2,3]),[3,2,1])
    def test_gap_uses_full_external_envelope_and_both_margins(self):
        self.assertAlmostEqual(wide_gap([-.02,.019],.0003,.002),.044)
    def test_below_plane_outside_opening_is_not_insertion(self):
        v=np.array([[0,.020,-.015],[0,.019,-.01],[0,.02,.01]])
        r=insertion_metrics(v,[0,0,0],.027,.08,.0003)
        self.assertEqual(r['inside_vertex_count'],0)
        self.assertIsNone(r['inside_leading_depth_m'])
        self.assertAlmostEqual(r['leading_depth_m'],.015)
    def test_surface_radius_and_alignment_separate(self):
        v=np.array([[-.01,-.01,-.015],[.01,.01,.015]])
        r=insertion_metrics(v,[0,0,0],.027,.08,.0003)
        self.assertAlmostEqual(r['collision_leading_depth_m'],.0153)
        self.assertEqual(r['inside_vertex_count'],2)
        self.assertAlmostEqual(r['inside_leading_depth_m'],.015)
    def test_target_plane_does_not_clip_negative_depth(self):
        r=insertion_metrics(np.array([[0,0,.005]]),[0,0,0],.04,.08,.0003)
        self.assertAlmostEqual(r['leading_depth_m'],-.005)


class GateTests(unittest.TestCase):
    def test_open_gripper_is_included_in_preflight(self):
        import json,tempfile,mujoco
        from pathlib import Path
        from unittest.mock import patch
        from build_piper_scene import ROOT,DEFAULT_ROBOT
        from insertion_scene import build_insertion_scene
        from insertion_preflight import geometry_gate,make_path
        c=json.loads((ROOT/'config/insertion_development.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            scene=build_insertion_scene(DEFAULT_ROBOT,ROOT/'config/push_scene_development.json',c['fixture'],Path(tmp)/'scene.xml')
            m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
            mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(m,d)
            path,_,_=make_path(m,d,c)
            def distance(model,data,*args):return -.001 if data.qpos[6]>.02 else .01
            with patch('insertion_preflight.mujoco.mj_geomDistance',side_effect=distance):r=geometry_gate(m,d,c,path)
            self.assertFalse(r['pass'])

if __name__=='__main__':unittest.main()
