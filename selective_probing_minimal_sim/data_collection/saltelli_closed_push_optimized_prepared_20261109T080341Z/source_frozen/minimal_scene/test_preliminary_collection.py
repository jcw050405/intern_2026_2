"""Software-only collection gates. No calibration or physics execution."""
import json
from pathlib import Path
import tempfile
import unittest
from collect_preliminary import PreliminaryCollection, SystemCollectionError


def samples():
    return [dict(task='lift',sample_id=f'lift_{i:04d}',row_index=i,base_index=0,
                 matrix='A' if i==0 else 'AB',swap_index=None,swap_variable=None,
                 seed=1,columns=['mass_kg','keff_N_mm','mu_table','a','b','c'],
                 values=[.08,.5,.5,1.,.5,.1]) for i in range(4)]


def valid(score):
    return dict(status='completed',J=score,numerically_valid=True,
                evaluation_complete=True,score_valid=True,input_verified=True,task_executed=True)


class PreliminaryTests(unittest.TestCase):
    def test_continue_errors_keep_order_missing_scores_and_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=samples();calls=[]
            results=[dict(status='execution_error',J=None,error="RuntimeError('IK target not reached')",task_executed=True),
                     dict(status='numerical_invalid',J=None,numerically_valid=False,task_executed=True),
                     valid(0.),valid(.5)]
            def execute(row):
                calls.append(row['sample_id']);return results[row['row_index']]
            collection=PreliminaryCollection(Path(tmp),rows)
            progress=collection.run(execute)
            self.assertEqual(calls,[r['sample_id'] for r in rows])
            self.assertIsNone(collection.results['lift_0000']['result']['J'])
            self.assertIsNone(collection.results['lift_0001']['result']['J'])
            self.assertEqual(collection.results['lift_0002']['result']['J'],0.)
            self.assertEqual(progress['phase'],'complete_attempts')
            self.assertFalse(progress['sobol_ready'])
            self.assertEqual(progress['totals']['finished_rows'],4)
            self.assertEqual(progress['totals']['valid'],2)
            self.assertEqual(progress['totals']['zero_J'],1)
            self.assertEqual(progress['totals']['ik_errors'],1)
            self.assertEqual(progress['totals']['numerical_invalid'],1)

    def test_resume_never_retries_finished_invalid_or_valid_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);rows=samples();first=PreliminaryCollection(p,rows)
            first.evaluate(rows[0],'preliminary',lambda row:dict(status='execution_error',J=None,error='IK failed',task_executed=True))
            first.evaluate(rows[1],'preliminary',lambda row:valid(0.))
            calls=[]
            def execute(row):calls.append(row['sample_id']);return valid(.4)
            progress=PreliminaryCollection(p,rows).run(execute)
            self.assertEqual(calls,['lift_0002','lift_0003'])
            self.assertEqual(progress['totals']['finished_rows'],4)

    def test_disk_failure_stops_before_next_row_and_keeps_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);rows=samples();calls=[]
            def execute(row):
                calls.append(row['sample_id'])
                if row['row_index']==1:raise OSError(28,'No space left on device')
                return valid(.5)
            with self.assertRaises(OSError):PreliminaryCollection(p,rows).run(execute)
            self.assertEqual(calls,['lift_0000','lift_0001'])
            stored=json.loads((p/'rows/lift_0000.json').read_text())
            self.assertTrue(stored['valid_score_row'])

    def test_input_verification_failure_stops_instead_of_continuing(self):
        with tempfile.TemporaryDirectory() as tmp:
            def execute(row):return {**valid(.5),'input_verified':False}
            with self.assertRaises(SystemCollectionError):PreliminaryCollection(Path(tmp),samples()).run(execute)

    def test_resume_rejects_changed_sample_even_with_same_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);rows=samples();PreliminaryCollection(p,rows).evaluate(rows[0],'preliminary',lambda row:valid(.5))
            changed=json.loads(json.dumps(rows));changed[0]['values'][0]=.09
            with self.assertRaises(SystemCollectionError):PreliminaryCollection(p,changed)

    def test_interrupted_output_is_system_failure_not_finished_missing_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            def execute(row):return dict(status='interrupted_episode',J=None,error='No summary')
            with self.assertRaises(SystemCollectionError):PreliminaryCollection(Path(tmp),samples()).run(execute)

    def test_storage_error_serialized_by_calibration_still_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            def execute(row):return dict(status='calibration_failed',J=None,error="OSError(28, 'No space left on device')")
            with self.assertRaises(SystemCollectionError):PreliminaryCollection(Path(tmp),samples()).run(execute)

    def test_other_row_execution_error_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            def execute(row):return dict(status='execution_error',J=None,error="RuntimeError('bounded execution failure')",task_executed=True)
            progress=PreliminaryCollection(Path(tmp),samples()).run(execute)
            self.assertEqual(progress['totals']['finished_rows'],4)
            self.assertEqual(progress['totals']['other_execution_errors'],4)

    def test_completed_physical_failure_zero_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            def execute(row):return {**valid(0.),'status':'completed_physical_failure'}
            progress=PreliminaryCollection(Path(tmp),samples()).run(execute)
            self.assertEqual(progress['totals']['valid'],4)
            self.assertEqual(progress['totals']['zero_J'],4)


if __name__=='__main__':unittest.main()
