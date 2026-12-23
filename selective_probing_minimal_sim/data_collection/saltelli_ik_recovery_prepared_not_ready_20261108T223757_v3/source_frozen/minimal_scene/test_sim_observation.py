import unittest
import mujoco
import numpy as np
from sim_observation import current_observation, table_clearances, rigid_fit, force_on_side


class ObservationTests(unittest.TestCase):
    def test_current_geometry_does_not_mutate_source(self):
        m=mujoco.MjModel.from_xml_string('<mujoco><option timestep=".01" gravity="0 0 0"/><worldbody><body><joint type="slide" axis="1 0 0"/><geom size=".01"/></body></worldbody></mujoco>')
        d=mujoco.MjData(m);d.qvel[0]=1;mujoco.mj_forward(m,d);mujoco.mj_step(m,d)
        old=d.xpos.copy();warm=d.qacc_warmstart.copy()
        o=current_observation(m,d,mujoco.MjData(m));self.assertAlmostEqual(o.xpos[1,0],.01)
        np.testing.assert_array_equal(d.xpos,old);np.testing.assert_array_equal(d.qacc_warmstart,warm)

    def test_rotated_table_and_rigid_pose(self):
        a=.3;R=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
        point=R[:,2]*.0105
        node,envelope=table_clearances(point[None,:],np.zeros(3),R,np.array([1,1,.01]),.0003)
        self.assertAlmostEqual(node[0],.0005);self.assertAlmostEqual(envelope[0],.0002)
        ref=np.array([[x,y,z] for x in [-1,1] for y in [-1,1] for z in [-1,1]])
        fitted,residual=rigid_fit(ref,ref@R.T+3)
        np.testing.assert_allclose(fitted,R,atol=1e-14);self.assertLess(residual,1e-14)

    def test_force_world_direction_matches_constraint_force(self):
        m=mujoco.MjModel.from_xml_string('<mujoco><worldbody><geom type="plane" size="1 1 .1"/><body pos="0 0 .009"><joint type="slide" axis="0 0 1"/><geom size=".01" mass=".03"/></body></worldbody></mujoco>')
        d=mujoco.MjData(m);mujoco.mj_forward(m,d);f=np.zeros(6);mujoco.mj_contactForce(m,d,0,f)
        w=force_on_side(d.contact[0],f[:3],1)
        self.assertGreater(w[2],0);self.assertAlmostEqual(w[2],d.qfrc_constraint[0])
        np.testing.assert_allclose(force_on_side(d.contact[0],f[:3],0),-w)


if __name__=='__main__':unittest.main()
