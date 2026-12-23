import unittest
import numpy as np
import mujoco
from push_observation import aggregate_forces, contact_group


class PushObservationTests(unittest.TestCase):
    def test_classification_includes_other_robot_and_table(self):
        m=mujoco.MjModel.from_xml_string('<mujoco><worldbody><geom name="research_table" size="1"/><body name="base_link"><geom name="base" size=".1"/><body name="link7"><geom name="pad" size=".01"/></body><body name="link6"><geom name="wrist" size=".02"/></body></body></worldbody></mujoco>')
        expected=['table','other_robot','tool','other_robot']
        self.assertEqual([contact_group(m,i) for i in range(m.ngeom)],expected)

    def test_world_normal_tangent_aggregation_and_mu_zero(self):
        contacts=[{'group':'table','object_force_world_N':[.1,0,.3],'normal_force_world_N':[0,0,.3],
                   'normal_force_N':.3,'tangent_force_norm_N':.1,'mu_sliding':.5},
                  {'group':'tool','object_force_world_N':[-.2,0,0],'normal_force_world_N':[-.2,0,0],
                   'normal_force_N':.2,'tangent_force_norm_N':0.,'mu_sliding':0.}]
        a=aggregate_forces(contacts)
        np.testing.assert_allclose(a['table']['tangent_world_N'],[.1,0,0])
        np.testing.assert_allclose(a['tool']['force_world_N'],[-.2,0,0])
        self.assertAlmostEqual(a['table']['friction_capacity_sum_N'],.15)


if __name__=='__main__':unittest.main()
