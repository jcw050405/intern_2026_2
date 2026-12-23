"""CPU reuse contracts against frozen source and stored states; no stepping."""
import importlib.util
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
import mujoco
import numpy as np
import grasp_insertion_geometry as geometry
from push_observation import PushObserver

ROOT=Path(__file__).resolve().parents[1]
FROZEN=ROOT/'validation/collection_optimization_20261109T080341Z/source_before'
EPISODE=ROOT/'validation/action_depth_7cases_20261109T054038Z/P04'


def frozen(name):
    spec=importlib.util.spec_from_file_location('frozen_'+name,FROZEN/(name+'.py'))
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    if name=='push_observation':
        frozen('sim_observation')
        source=(FROZEN/(name+'.py')).read_text().replace('from sim_observation import','from frozen_sim_observation import')
        exec(compile(source,str(FROZEN/(name+'.py')),'exec'),module.__dict__)
    else:spec.loader.exec_module(module)
    return module


class ComputeReuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=mujoco.MjModel.from_xml_path(str(EPISODE/'scene.xml'))
        with np.load(EPISODE/'trajectory.npz') as a:
            cls.frames={k:a[k] for k in ['qpos','qvel','ctrl','time_s','wrist_pos','wrist_R','phase']}

    def test_repeated_ik_reuses_scratch_and_returns_independent_answers(self):
        m=self.model;frames=self.frames;i=np.flatnonzero(frames['phase']=='push')[0]
        args=(m,frames['qpos'][i,:6],frames['wrist_pos'][i],frames['wrist_R'][i])
        expected=frozen('grasp_insertion_geometry').solve_pose(*args)
        # First solve for this model may allocate; subsequent solves must not.
        answer=geometry.solve_pose(*args)
        with patch.object(geometry.mujoco,'MjData',side_effect=AssertionError('duplicate IK allocation')):
            other=geometry.solve_pose(*args)
        np.testing.assert_array_equal(answer,expected)
        np.testing.assert_array_equal(other,expected)
        answer[:]=99
        np.testing.assert_array_equal(other,expected)

    def test_observation_matches_frozen_rows_and_arrays_without_name_lookups(self):
        m=self.model;d=mujoco.MjData(m)
        # Both modules consume a shared reference initial shape.
        d.qpos[:]=self.frames['qpos'][0];mujoco.mj_forward(m,d)
        observer=PushObserver(m,d);old=frozen('push_observation').PushObserver(m,d)
        for i in [0,int(len(self.frames['time_s'])/2),len(self.frames['time_s'])-1]:
            d.qpos[:]=self.frames['qpos'][i];d.qvel[:]=self.frames['qvel'][i];d.ctrl[:]=self.frames['ctrl'][i];d.time=float(self.frames['time_s'][i]);mujoco.mj_forward(m,d)
            expected=old.state(d);row,arrays,contacts=old.detailed(d,expected,'stored')
            with patch.object(mujoco,'mj_id2name',side_effect=AssertionError('repeated fixed name lookup')):
                actual=observer.state(d);newrow,newarrays,newcontacts=observer.detailed(d,actual,'stored')
            for key,value in expected.items():np.testing.assert_array_equal(actual[key],value,err_msg=key)
            self.assertEqual(row,newrow)
            self.assertEqual(contacts,newcontacts)
            for key,value in arrays.items():np.testing.assert_array_equal(newarrays[key],value,err_msg=key)

    def test_different_models_never_share_scratch(self):
        other=mujoco.MjModel.from_xml_path(str(EPISODE/'scene.xml'))
        d=mujoco.MjData(other);mujoco.mj_fwdPosition(other,d);bid=mujoco.mj_name2id(other,mujoco.mjtObj.mjOBJ_BODY,'link6')
        q=geometry.solve_pose(other,d.qpos[:6],d.xpos[bid].copy(),d.xmat[bid].reshape(3,3).copy())
        expected=frozen('grasp_insertion_geometry').solve_pose(other,d.qpos[:6],d.xpos[bid].copy(),d.xmat[bid].reshape(3,3).copy())
        np.testing.assert_array_equal(q,expected)
        # Return to the original model to exercise cache replacement safely.
        self.test_repeated_ik_reuses_scratch_and_returns_independent_answers()

if __name__=='__main__':unittest.main()
