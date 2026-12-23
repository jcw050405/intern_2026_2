"""Verify hashes, six fixed-seed cases and information barriers; never actuate."""
import hashlib
import json
from pathlib import Path
import platform
import sys
import numpy as np
from selector_api import ActionSelector, select_action, adapter

ROOT=Path(__file__).resolve().parent


def checksum(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_hashes():
    files={}
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        expected,relative=line.split('  ',1)
        path=(ROOT/relative).resolve()
        if not path.is_relative_to(ROOT):raise ValueError('Unsafe checksum path')
        if checksum(path)!=expected:raise ValueError('SHA256 mismatch: '+relative)
        files[relative]=expected
    return files


def main():
    before=verify_hashes()
    cases=json.loads((ROOT/'reference_cases.json').read_text())
    results=[]
    for task in ('lift','push'):
        selector=ActionSelector(task)
        frozen=selector.frozen
        assert frozen.artifacts_dir.is_relative_to(ROOT)
        assert adapter.SOURCE.is_relative_to(ROOT)
        assert frozen.default_c2==('mass_kg' if task=='lift' else 'mu_table')
        weight_before=hashlib.sha256(b''.join(p.tobytes() for p in frozen.model.parameters())).hexdigest()
        np.testing.assert_array_equal(frozen.normalize(frozen.bounds.T),np.array([[0.]*6,[1.]*6]))
        np.testing.assert_array_equal(frozen.denormalize_actions(np.array([[0.]*3,[1.]*3])),frozen.bounds[3:].T)
        for case in [c for c in cases if c['task']==task]:
            condition=case['condition'];estimates=case['input_estimates']
            objective,grid=selector.objective(condition,estimates)
            assert len(grid)==dict(C0=1000,C1=1,C2=100)[condition]
            known=[] if condition=='C0' else list(adapter.base.PROPERTIES) if condition=='C1' else [selector.c2_property]
            assert set(estimates)==set(known)
            for i,key in enumerate(adapter.base.PROPERTIES):
                if key in estimates:np.testing.assert_array_equal(grid[:,i],np.full(len(grid),estimates[key]))
                else:assert len(np.unique(grid[:,i]))==10
            invalid={} if condition=='C1' else dict(mass_kg=.105,keff_N_mm=.65,mu_table=.55)
            try:selector.objective(condition,invalid)
            except ValueError:pass
            else:raise AssertionError('Information barrier failed')
            out=selector.select(condition,estimates,seed=case['seed'])
            expected_u=np.array(list(case['action_normalized'].values()))
            actual_u=np.array(list(out['action_normalized'].values()))
            np.testing.assert_allclose(actual_u,expected_u,rtol=1e-7,atol=1e-8)
            np.testing.assert_allclose(list(out['action_physical'].values()),list(case['action_physical'].values()),rtol=1e-7,atol=1e-8)
            np.testing.assert_allclose(out['predicted_expected_score'],case['predicted_expected_score'],rtol=1e-10,atol=1e-10)
            assert out['settings']==case['settings']
            assert out['seed']==20261124
            assert np.all((actual_u>=0)&(actual_u<=1))
            assert out['known_properties']==known
            results.append(dict(task=task,condition=condition,seed=out['seed'],
                input_estimates=estimates,action_normalized=out['action_normalized'],
                action_physical=out['action_physical'],predicted_expected_score=out['predicted_expected_score'],
                max_normalized_action_difference=float(np.max(np.abs(actual_u-expected_u))),
                expected_score_difference=float(out['predicted_expected_score']-case['predicted_expected_score'])))
        assert weight_before==hashlib.sha256(b''.join(p.tobytes() for p in frozen.model.parameters())).hexdigest()
        assert all(not p.flags.writeable for p in frozen.model.parameters())
    assert len(results)==6 and before==verify_hashes()
    assert not any(name in sys.modules for name in ('mujoco','rclpy','can','torch'))
    print(json.dumps(dict(passed=True,python=platform.python_version(),numpy=np.__version__,
        package_path=str(ROOT),sha256_files_verified=len(before),cases=results,
        normalization_roundtrip=True,information_barriers=True,weights_unchanged=True,
        simulations=0,robot_commands=0,
        tolerance=dict(action_rtol=1e-7,action_atol=1e-8,score_rtol=1e-10,score_atol=1e-10)),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
