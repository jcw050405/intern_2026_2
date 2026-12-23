"""Copy exact frozen inference artifacts; never copy research datasets or train."""
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
PACKAGE=Path(__file__).parent/'lift_push_selector_20261128T054539Z'
SOURCE=ROOT/'analysis/new_mlp_selection_20261124T111340Z'
SELECTOR=ROOT/'analysis/b1_b5_20261117T112513Z/selector.py'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if (PACKAGE/'SHA256SUMS').exists():raise FileExistsError('Package already frozen')
    provenance={}
    names=['lift_model.npz','push_model.npz','mlp.py','lift_normalization.json','push_normalization.json',
           'c2_selection.json','selector_adapter.py','artifact_manifest.json','protected_inputs.json']
    source_manifest=json.loads((SOURCE/'artifact_manifest.json').read_text())
    source_protection=json.loads((SOURCE/'protected_inputs.json').read_text())
    for path in [*[SOURCE/name for name in names],SELECTOR]:
        relative=path.relative_to(ROOT)
        if path.parent==SOURCE and path.name!='artifact_manifest.json':
            assert sha(path)==source_manifest[path.name]['sha256'],path.name
        if path==SELECTOR:assert sha(path)==source_protection[str(relative)]
        target=PACKAGE/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():raise FileExistsError(target)
        shutil.copy2(path,target)
        assert sha(target)==sha(path)
        provenance[str(relative)]=dict(original_path=str(path),sha256=sha(path),bytes=path.stat().st_size,
            mtime_ns=path.stat().st_mtime_ns,copy_byte_identical=True)
    examples=json.loads((SOURCE/'selection_examples.json').read_text())
    keep=['task','condition','input_estimates','known_properties','c2_property','action_normalized',
          'action_physical','action_units','predicted_expected_score','settings','seed','property_combinations']
    cases=[{key:case[key] for key in keep} for case in examples]
    assert len(cases)==6 and all(c['seed']==20261124 for c in cases)
    with (PACKAGE/'reference_cases.json').open('x') as f:json.dump(cases,f,ensure_ascii=False,indent=2)
    with (PACKAGE/'requirements.txt').open('x') as f:f.write('numpy==2.5.3\n')
    info=dict(package='Lift/Push frozen score MLP and C0/C1/C2 selector',created_utc='2026-11-28T05:45:39Z',
        source_directory=str(SOURCE),source_files=provenance,
        reference_source=dict(path=str(SOURCE/'selection_examples.json'),sha256=sha(SOURCE/'selection_examples.json')),
        tested_environment=dict(python=platform.python_version(),numpy=np.__version__,platform=platform.platform(),
            executable=sys.executable,requires_python='>=3.12',third_party_dependencies=['numpy==2.5.3']),
        model=dict(architecture=[6,64,32,1],hidden='tanh',output='sigmoid',target='continuous J regression',
            dtype='float64',normalization='(physical_input-low)/(high-low)'),
        C2=dict(lift='mass_kg',push='mu_table',push_selection='ST point estimate only; dominance CI includes0'),
        optimizer=dict(starts=8,updates=50,learning_rate=.03,seed=20261124,
            property_grid_points=10,endpoints_included=True,combinations=dict(C0=1000,C1=1,C2=100),
            rule='best visited point per start, then global best among starts'),
        deployment_scope='inference and offline verification only; no ROS, MuJoCo or robot commands')
    with (PACKAGE/'bundle_info.json').open('x') as f:json.dump(info,f,ensure_ascii=False,indent=2)
    for relative,record in provenance.items():assert sha(ROOT/relative)==record['sha256']
    print('Copied byte-identical source files:',len(provenance))


if __name__=='__main__':main()
