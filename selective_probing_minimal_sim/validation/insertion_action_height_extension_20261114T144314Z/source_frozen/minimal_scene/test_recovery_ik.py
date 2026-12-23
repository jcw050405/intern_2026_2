"""Small kinematic regressions; no physics episode or altered joint limits."""
from pathlib import Path
import unittest
import json
import numpy as np
import mujoco
from grasp_insertion_geometry import solve_pose,rotation_vector


class RecoveryIKTests(unittest.TestCase):
    def test_reachable_recorded_insertion_transport_goal(self):
        p=Path(__file__).resolve().parents[1]/'validation/zero_home_validation_20261104/insertion'
        m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'))
        with np.load(p/'trajectory.npz') as a:
            seed=a['qpos'][-1,:6].copy();origin=a['wrist_pos'][-1];R0=a['wrist_R'][-1];center=a['center'][-1]
        fixture=json.loads((p/'action.json').read_text())['fixture']
        target=origin+np.r_[np.asarray(fixture['mouth_world_m'])[:2]-center[:2],0]
        R=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
        from grasp_insertion_geometry import task_pose_segment
        segment=task_pose_segment(m,seed,origin,R0,target,R,.045,'transport')
        q=np.asarray(segment['items'][-1]['q'])
        self.assertTrue(np.all((q>=m.jnt_range[:6,0])&(q<=m.jnt_range[:6,1])))
        d=mujoco.MjData(m);d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d)
        body=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
        self.assertLess(np.linalg.norm(d.xpos[body]-target),2e-5)
        self.assertLess(np.linalg.norm(rotation_vector(R@d.xmat[body].reshape(3,3).T)),1e-5)

    def test_approved_slot_ratio(self):
        from research_spec import insertion_slot_width
        self.assertAlmostEqual(insertion_slot_width(.045),.04275)

    def test_push_ready_workspace_has_room_for_the_entire_push(self):
        from initial_layout import apply_home_contact_layout
        from build_piper_scene import load_config,ROOT,DEFAULT_ROBOT
        material=load_config(ROOT/'config/push_scene_development.json')
        material['initial_arm_qpos']=[0]*6;material['piper_scene_development_only']['block_center_m']=[.47,.0014,.373]
        fixture=json.loads((ROOT/'config/research_b3_b5.json').read_text())['fixture']
        layout=apply_home_contact_layout(material,fixture,[.045]*3,.005,DEFAULT_ROBOT,'push',.55,.04)
        self.assertAlmostEqual(layout['push_preapproach_m'],.05)
        m,d=mujoco.MjModel.from_xml_path(str(DEFAULT_ROBOT/'piper.xml')),None
        R=np.asarray(layout['wrist_R_world']);start=np.asarray(layout['wrist_world_m'])+[layout['push_preapproach_m'],.0045,.04]
        q=solve_pose(m,[0,.5,-.1,0,-.4,0],start,R,5e-6,5e-6)
        for offset in np.linspace(0,.08,81):
            q=solve_pose(m,q,start+[offset,0,0],R,5e-6,5e-6)
            self.assertTrue(np.all((q>=m.jnt_range[:6,0])&(q<=m.jnt_range[:6,1])))

    def test_push_noncontact_approach_crosses_singularity_before_contact(self):
        from grasp_insertion_geometry import task_pose_segment
        p=Path(__file__).resolve().parents[1]/'validation/task_recovery_20261108/push'
        m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'))
        with np.load(p/'trajectory.npz') as a:
            j=np.flatnonzero(a['phase']=='contact_height_align')[-1]
            seed=a['qpos'][j,:6];origin=a['wrist_pos'][j];R=a['wrist_R'][j]
        segment=task_pose_segment(m,seed,origin,R,origin+[.02,0,0],R,0.,'push_preapproach')
        self.assertLess(np.linalg.norm(np.asarray(segment['items'][-1]['p'])-origin-[.02,0,0]),2e-5)
        self.assertGreater(abs(segment['items'][-1]['q'][4]),.05)

    def test_recorded_push_failure_converges_without_looser_pose_error(self):
        from push_development import solve_offset
        p=Path(__file__).resolve().parents[1]/'validation/task_recovery_20261108/refined/push'
        m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
        body=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
        with np.load(p/'trajectory.npz') as a:
            i=np.flatnonzero(a['phase']=='approach')[-1];d.qpos[:6]=a['ctrl'][i,:6];mujoco.mj_fwdPosition(m,d);origin=d.xpos[body].copy()
            R=a['wrist_R'][np.flatnonzero(a['phase']=='push_preapproach')[-1]]
        with np.load(p/'final_state.npz') as a:seed=a['ctrl'][:6].copy()
        q=solve_offset(m,seed,origin,R,.0099,0.)
        d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d)
        error=np.r_[origin+[.0099,0,0]-d.xpos[body],rotation_vector(R@d.xmat[body].reshape(3,3).T)]
        self.assertLess(np.linalg.norm(error),1e-5)


if __name__=='__main__':unittest.main()
