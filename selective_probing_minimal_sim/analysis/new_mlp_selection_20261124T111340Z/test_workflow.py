"""Regression checks for new score-version preparation; no simulator imports."""
import unittest
import numpy as np
from workflow import prepare, load_training_module


class DataVersionTests(unittest.TestCase):
    def test_structured_inputs_and_null_provenance(self):
        data, provenance = prepare()
        for task, count in [('lift',14),('push',209)]:
            d = data[task]
            self.assertEqual(d['x'].shape,(1024,6))
            self.assertEqual(int(d['mask'].sum()),count)
            self.assertTrue(np.all(d['y'][d['mask']] == 0))
            for i, row in enumerate(d['records']):
                self.assertEqual(row['base_index'],i//8)
                if not d['mask'][i]:
                    self.assertEqual(d['y'][i],row['original_J'])
            self.assertEqual(len(provenance['collections'][task]['samples_sha256']),64)
        self.assertEqual(data['lift']['bounds'][3].tolist(),[.3,6.])

    def test_block_separation(self):
        module = load_training_module()
        blocks = np.repeat(np.arange(128),8)
        dev, test, folds = module.block_splits(blocks,20261124)
        self.assertEqual((len(dev),len(test)),(816,208))
        self.assertFalse(set(blocks[dev]) & set(blocks[test]))
        for tr,val in folds:
            self.assertFalse(set(blocks[tr]) & set(blocks[val]))
            self.assertFalse(set(blocks[val]) & set(blocks[test]))


if __name__ == '__main__':
    unittest.main()
