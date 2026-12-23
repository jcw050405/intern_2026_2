"""Regression contracts for time/coordinate and deformation diagnostics."""
import unittest
import numpy as np
import mujoco
import physics_measurements as pm


class MeasurementTests(unittest.TestCase):
    def test_post_step_geometry_is_current_without_changing_source(self):
        m=mujoco.MjModel.from_xml_string('''<mujoco><option timestep=".01" gravity="0 0 0"/>
          <worldbody><body><joint type="slide" axis="1 0 0"/><geom size=".01"/></body></worldbody></mujoco>''')
        d=mujoco.MjData(m);d.qvel[0]=1;mujoco.mj_forward(m,d);mujoco.mj_step(m,d)
        old=d.xpos.copy();q=d.qpos.copy();warm=d.qacc_warmstart.copy()
        observed=pm.current_observation(m,d,mujoco.MjData(m))
        self.assertAlmostEqual(observed.xpos[1,0],.01,places=12)
        np.testing.assert_array_equal(d.xpos,old)
        np.testing.assert_array_equal(d.qpos,q)
        np.testing.assert_array_equal(d.qacc_warmstart,warm)

    def test_table_height_uses_rotated_collision_plane_and_radius(self):
        angle=.3;c,s=np.cos(angle),np.sin(angle)
        R=np.array([[c,0,s],[0,1,0],[-s,0,c]])
        pos=np.array([.4,0,.34]);top=pos+R[:,2]*.01
        point=top+R[:,2]*.0005
        node,surface=pm.table_clearances(point[None,:],pos,R,np.array([.1,.1,.01]),.0003)
        self.assertAlmostEqual(node[0],.0005,places=12)
        self.assertAlmostEqual(surface[0],.0002,places=12)

    def test_rigid_rotation_is_not_reported_as_deformation(self):
        ref=np.array([[x,y,z] for x in [-.01,.01] for y in [-.02,.02] for z in [-.03,.03]])
        a=.6;R=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
        moved=ref@R.T+[1,2,3]
        fit,residual=pm.rigid_fit(ref,moved)
        self.assertLess(residual,1e-12)
        np.testing.assert_allclose(fit,R,atol=1e-12)
        restored=(moved-moved.mean(axis=0))@fit
        np.testing.assert_allclose(np.ptp(restored,axis=0),np.ptp(ref,axis=0),atol=1e-12)


if __name__=='__main__':unittest.main()
