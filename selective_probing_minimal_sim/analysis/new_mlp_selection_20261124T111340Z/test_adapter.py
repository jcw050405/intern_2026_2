import unittest
import numpy as np
from selector_adapter import base, ActionSelector, OUT


class SelectionVersionTests(unittest.TestCase):
    def test_new_bounds_without_changing_push(self):
        self.assertEqual(base.EXPECTED_BOUNDS['lift'][3],[.3,6.])
        self.assertEqual(base.EXPECTED_BOUNDS['push'][3],[.01,.05])

    def test_information_barrier(self):
        b = np.array(base.EXPECTED_BOUNDS['push'])[:3]
        self.assertEqual(base.property_grid('C0',{},b,'mu_table').shape,(1000,3))
        grid = base.property_grid('C2',{'mu_table':.55},b,'mu_table')
        self.assertEqual(grid.shape,(100,3))
        np.testing.assert_array_equal(grid[:,2],np.full(100,.55))
        with self.assertRaises(ValueError):
            base.property_grid('C0',{'mass_kg':.1},b,'mu_table')
        with self.assertRaises(ValueError):
            base.property_grid('C2',{'mass_kg':.1,'mu_table':.55},b,'mu_table')


if __name__=='__main__':
    unittest.main()
