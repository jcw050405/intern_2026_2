"""Saltelli identities and durable collection orchestration; no task physics."""
import json,tempfile,unittest
from pathlib import Path
import numpy as np
import research_spec as spec

class SamplingTests(unittest.TestCase):
    def test_latest_approved_bounds(self):
        np.testing.assert_array_equal(spec.PROPERTY_BOUNDS,[[.01,.2],[.3,1.],[.1,1.]])
        self.assertEqual(spec.ACTION_BOUNDS['lift']['height_ratio'],(.55,1.))
        self.assertEqual(spec.ACTION_BOUNDS['lift']['grip_force_N'],(.3,3.))
        self.assertEqual(spec.ACTION_BOUNDS['insertion']['grip_force_N'],(3.,6.))
        self.assertEqual(spec.ACTION_BOUNDS['push']['height_ratio'],(.55,.9))
        self.assertEqual(spec.ACTION_BOUNDS['insertion']['height_ratio'],(.5,.9))
        for height in [.5,.9]:spec.validate_action('insertion',dict(grip_force_N=3.,height_ratio=height,tilt_deg=0.))
        for height in [.499,.901]:
            with self.assertRaises(ValueError):spec.validate_action('insertion',dict(grip_force_N=3.,height_ratio=height,tilt_deg=0.))

    def test_ab_rows_change_only_named_column_and_preserve_block_order(self):
        from saltelli_design import assemble_rows
        a=np.array([[.1,.2,.3,.4,.5,.6]]);b=np.array([[.7,.8,.9,.1,.2,.3]])
        rows=assemble_rows('lift',a,b,17)
        self.assertEqual([r['matrix'] for r in rows],['A']+['AB']*6+['B'])
        np.testing.assert_allclose(rows[0]['values'],[.029,.44,.37,1.38,.775,.14])
        np.testing.assert_allclose(rows[-1]['values'],[.143,.86,.91,.57,.64,.095])
        for j in range(6):
            x=rows[j+1];expected=np.array(rows[0]['values']);expected[j]=rows[-1]['values'][j]
            np.testing.assert_array_equal(x['values'],expected)
            self.assertEqual(x['swap_index'],j)
            self.assertEqual(x['base_index'],0)
            self.assertEqual(x['seed'],17)
        self.assertEqual(len({r['sample_id'] for r in rows}),8)

    def test_full_design_counts_repeatability_and_matrix_archive(self):
        from saltelli_design import generate_base,assemble_rows
        a,b=generate_base(128,123);a2,b2=generate_base(128,123)
        np.testing.assert_array_equal(a,a2);np.testing.assert_array_equal(b,b2)
        for task in ['lift','push','insertion']:
            rows=assemble_rows(task,a,b,123)
            self.assertEqual(len(rows),1024)
            self.assertEqual(sum(r['matrix']=='AB' for r in rows),768)
            self.assertEqual(sum(r['matrix']=='A' for r in rows),128)
            self.assertEqual(sum(r['matrix']=='B' for r in rows),128)

class CollectionTests(unittest.TestCase):
    def make_collection(self,path):
        from collect_saltelli import Collection
        rows=[]
        for task in ['lift','push','insertion']:
            for i in range(2):rows.append(dict(task=task,sample_id=f'{task}_{i:04d}',row_index=i,base_index=0,matrix='A' if i==0 else 'AB',swap_index=None,swap_variable=None,seed=9,columns=['mass_kg','keff_N_mm','mu_table','a','b','c'],values=[.08,.5,.5,1.,.5,.1]))
        return Collection(path,rows)

    def valid(self,row):return dict(status='completed',J=.25,numerically_valid=True,score_valid=True,evaluation_complete=True,input_verified=True,task_executed=True)

    def test_completed_rows_are_not_reexecuted_on_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);calls=[]
            def execute(row):calls.append(row['sample_id']);return self.valid(row)
            first=self.make_collection(p);first.run(execute)
            self.assertEqual(len(calls),6)
            self.make_collection(p).run(lambda row:self.fail('completed row was run twice'))
            self.assertEqual(len(calls),6)
            self.assertTrue(json.loads((p/'progress.json').read_text())['sobol_ready'])

    def test_pilot_numerical_invalid_blocks_main_without_imputing_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);calls=[]
            def execute(row):
                calls.append(row['sample_id'])
                return dict(status='numerical_invalid',J=None,numerically_valid=False,task_executed=True,error='tet inversion') if row['task']=='push' else self.valid(row)
            self.make_collection(p).run(execute)
            self.assertEqual(calls,['lift_0000','push_0000','insertion_0000'])
            progress=json.loads((p/'progress.json').read_text());self.assertFalse(progress['main_started']);self.assertFalse(progress['sobol_ready'])
            row=json.loads((p/'rows/push_0000.json').read_text());self.assertIsNone(row['result']['J'])
            self.make_collection(p).run(lambda row:self.fail('invalid row silently retried'))
            self.assertEqual(len(calls),3)

    def test_main_stops_at_first_invalid_row_without_running_following_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);calls=[]
            def execute(row):
                calls.append(row['sample_id'])
                return dict(status='numerical_invalid',J=None,numerically_valid=False,task_executed=True) if row['sample_id']=='lift_0001' else self.valid(row)
            self.make_collection(p).run(execute)
            self.assertEqual(calls,['lift_0000','push_0000','insertion_0000','lift_0001'])
            progress=json.loads((p/'progress.json').read_text());self.assertTrue(progress['main_started']);self.assertFalse(progress['sobol_ready'])

if __name__=='__main__':unittest.main()
