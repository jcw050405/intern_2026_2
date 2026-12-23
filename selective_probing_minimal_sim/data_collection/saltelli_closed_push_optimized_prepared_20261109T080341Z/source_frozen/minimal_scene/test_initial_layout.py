"""Initial placement contracts: FK only, no simulation stepping."""
import json
from pathlib import Path
import unittest
import numpy as np
from build_piper_scene import DEFAULT_ROBOT,ROOT,load_config


class InitialLayoutTests(unittest.TestCase):
    def test_task_contact_frames_minimize_home_wrist_translation(self):
        import initial_layout
        function=getattr(initial_layout,'apply_home_contact_layout',None)
        self.assertTrue(callable(function),'Missing task contact-frame placement')
        for task,height in [('lift',.55),('push',.55),('insertion',.8)]:
            material=load_config(ROOT/'config/push_scene_development.json')
            dev=material['piper_scene_development_only'];dev['block_center_m']=[.47,.0014,.373]
            fixture=json.loads((ROOT/'config/research_b3_b5.json').read_text())['fixture']
            relative=np.array(fixture['mouth_world_m'])-dev['block_center_m']
            layout=function(material,fixture,[.045]*3,.005,DEFAULT_ROBOT,task,height)
            np.testing.assert_allclose(np.array(fixture['mouth_world_m'])-dev['block_center_m'],relative)
            self.assertLess(layout['home_alignment_translation_m'],1e-10)
            self.assertAlmostEqual(dev['block_center_m'][2]-.0225-(dev['table_center_m'][2]+.01),.0005)
            np.testing.assert_array_equal(layout['initial_arm_qpos'],[0,1.57,-1.3485,0,0,0])

    def test_front_gap_support_and_fixture_translation_preserve_robot(self):
        import initial_layout
        for size in [[.045,.045,.045],[.050,.060,.050]]:
            material=load_config(ROOT/'config/push_scene_development.json')
            dev=material['piper_scene_development_only']
            dev['block_center_m']=[.47,.0014,.35+size[2]/2+.0005]
            fixture=json.loads((ROOT/'config/research_b3_b5.json').read_text())['fixture']
            old_fixture=np.array(fixture['mouth_world_m']);old_center=np.array(dev['block_center_m'])
            old_table=np.array(dev['table_center_m']);table_size=list(dev['table_halfsize_m'])
            layout=initial_layout.apply_home_gripper_layout(material,fixture,size,.005,DEFAULT_ROBOT)
            self.assertAlmostEqual(layout['front_gap_m'],.005,places=10)
            np.testing.assert_array_equal(layout['initial_arm_qpos'],[0,1.57,-1.3485,0,0,0])
            delta=np.array(dev['block_center_m'])-old_center
            np.testing.assert_allclose(np.array(fixture['mouth_world_m'])-old_fixture,delta,atol=1e-12)
            np.testing.assert_allclose(np.array(dev['table_center_m'])-old_table,delta,atol=1e-12)
            self.assertEqual(dev['table_halfsize_m'],table_size)
            self.assertAlmostEqual(dev['block_center_m'][2]-size[2]/2-(dev['table_center_m'][2]+table_size[2]),.0005)


if __name__=='__main__':unittest.main()
