import unittest
from pathlib import Path
import sys
import numpy as np
import mujoco
import cause_tools as ct

OLD=Path(__file__).resolve().parent.parent/'physics_20261017T222101'


class CauseToolsTests(unittest.TestCase):
    def test_contact_frame_sign_and_virtual_work(self):
        m=mujoco.MjModel.from_xml_string('''<mujoco><option gravity="0 0 -9.81"/><worldbody>
          <geom type="plane" size="1 1 .1"/><body pos="0 0 .009"><joint type="slide" axis="0 0 1"/>
          <geom size=".01" mass=".03"/></body></worldbody></mujoco>''')
        d=mujoco.MjData(m);mujoco.mj_forward(m,d)
        self.assertGreater(d.ncon,0)
        c=d.contact[0];local=np.zeros(6);mujoco.mj_contactForce(m,d,0,local)
        world=ct.force_on_side(c,local[:3],1)
        self.assertGreater(world[2],0)
        np.testing.assert_allclose(ct.force_on_side(c,local[:3],0),-world,atol=1e-14)
        jac=np.zeros(m.nv);mujoco.mj_applyFT(m,d,world,np.zeros(3),c.pos,1,jac)
        np.testing.assert_allclose(jac,d.qfrc_constraint,rtol=1e-12,atol=1e-12)

    def test_weld_preserves_actual_geometry_and_flex_properties(self):
        m=mujoco.MjModel.from_xml_path(str(OLD/'runs/grasp_dt05/scene.xml'));d=mujoco.MjData(m)
        a=np.load(OLD/'runs/grasp_dt05/trajectory.npz');i=np.flatnonzero(a['phase']=='lift')[-1]
        d.qpos[:]=a['qpos'][i];d.qvel[:]=a['qvel'][i];d.ctrl[:]=a['ctrl'][i];mujoco.mj_forward(m,d)
        for mode in ['arm','gripper','all']:
            xml=ct.weld_xml(OLD/'runs/grasp_dt05/scene.xml',m,d,mode)
            fm=mujoco.MjModel.from_xml_string(xml);fd=ct.map_state(m,d,fm)
            for name in ['link7_collision_0','link8_collision_0','link7_collision_1','link8_collision_1']:
                x=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name);y=mujoco.mj_name2id(fm,mujoco.mjtObj.mjOBJ_GEOM,name)
                np.testing.assert_allclose(fd.geom_xpos[y],d.geom_xpos[x],atol=2e-14)
                np.testing.assert_allclose(fd.geom_xmat[y],d.geom_xmat[x],atol=2e-14)
            np.testing.assert_allclose(fd.flexvert_xpos,d.flexvert_xpos,atol=2e-14)
            np.testing.assert_array_equal(m.flex_stiffness,fm.flex_stiffness)
            np.testing.assert_array_equal(m.body_mass[m.flex_vertbodyid],fm.body_mass[fm.flex_vertbodyid])
            np.testing.assert_array_equal(fd.qvel[-m.nflexvert*3:],d.qvel[-m.nflexvert*3:])
            for jid in range(fm.njnt):
                name=mujoco.mj_id2name(fm,mujoco.mjtObj.mjOBJ_JOINT,jid)
                if name and name.startswith('joint'):
                    old=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,name)
                    self.assertEqual(fd.qvel[fm.jnt_dofadr[jid]],d.qvel[m.jnt_dofadr[old]])

    def test_direct_solref_equivalence(self):
        template='''<mujoco><option timestep=".0005"/><worldbody><geom type="plane" size="1 1 .1" solref="%s" solimp=".9 .95 .001 .5 2" priority="1"/>
          <body pos="0 0 .009"><joint type="slide" axis="0 0 1"/><geom size=".01" mass=".03"/></body></worldbody></mujoco>'''
        values=[]
        for solref in ['.02 1','-2500 -100']:
            m=mujoco.MjModel.from_xml_string(template%solref);d=mujoco.MjData(m);mujoco.mj_forward(m,d)
            values.append((d.efc_aref.copy(),d.qacc.copy(),d.qfrc_constraint.copy()))
        for a,b in zip(*values):np.testing.assert_allclose(a,b,rtol=1e-12,atol=1e-12)


if __name__=='__main__':unittest.main()
