import unittest
from types import SimpleNamespace
import numpy as np
from insertion_observation import robot_fixture_record

class FixtureForceTests(unittest.TestCase):
    def test_force_record_retains_contact_side_and_frame(self):
        c=SimpleNamespace(frame=np.array([0,1,0,1,0,0,0,0,-1.]),dist=-.001,pos=np.array([1.,2.,3.]),friction=np.ones(5)*.5,solref=np.array([.02,1]),solimp=np.array([.9,.95,.001,.5,2]))
        r=robot_fixture_record(c,np.array([2.,3.,0.]),0,1.,'insert','wall',4)
        self.assertEqual(r['robot_side'],0)
        np.testing.assert_array_equal(r['frame_rows_world'],c.frame.reshape(3,3))
        np.testing.assert_array_equal(r['robot_force_world_N'],[-3,-2,0])
