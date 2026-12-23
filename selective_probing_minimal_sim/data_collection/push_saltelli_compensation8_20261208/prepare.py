"""Freeze a new fixed-8-mm Push sweep using the previous identical input design."""
import json
from pathlib import Path
import shutil
import sys

RUN = Path(__file__).resolve().parent
OLD = RUN.parent/'push_saltelli_final_20261206T111110Z'
FROZEN = RUN/'source_frozen/minimal_scene'
sys.path.insert(0,str(FROZEN))
import push_action_spec
import research_spec
research_spec.validate_action = push_action_spec.validate_action
research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
from collect_parallel import calibration_identity, digest, fingerprints, verify_frozen
from collect_saltelli import atomic_json


def read(path):
    return json.loads(path.read_text())


def main():
    manifest = read(OLD/'collection_manifest.json')
    assert manifest['base_config_sha256'] == digest(OLD/'base_config.json')
    assert manifest['score_provider_sha256'] == digest(FROZEN/'research_spec.py')
    for filename, sha in manifest['design_fingerprints'].items():
        assert digest(RUN/'design'/filename) == sha == digest(OLD/'design'/filename)
    base = read(OLD/'base_config.json')
    base['execution']['push_z_rise_m'] = .008
    atomic_json(RUN/'base_config.json',base)
    manifest = {k:v for k,v in manifest.items()
                if k not in ('first_started_at_unix','calibration_reuse_sha256')}
    manifest.update(mode='push_horizontal_compensation8_20261208', collection_started=False,
                    base_config_sha256=digest(RUN/'base_config.json'),source_fingerprints=fingerprints(),
                    fixed_push_z_rise_m=.008, prior_input_design=str(OLD/'design'))
    atomic_json(RUN/'collection_manifest.json',manifest)
    for name in ('rows','worker_results','row_locks','calibration_locks','calibrations'):
        (RUN/name).mkdir()
    rows = [json.loads(line) for line in (RUN/'design/samples.jsonl').read_text().splitlines()]
    assert len(rows) == 1024 and all(
        row['task']=='push' and row['sample_id']==f'push_{i:04d}' and len(row['values'])==6
        for i,row in enumerate(rows))
    old_reports=read(OLD/'calibration_reuse.json')['reused_reports']
    reused={}
    for row in rows:
        key,identity=calibration_identity(RUN,row)
        if key in reused:
            continue
        archive=OLD/'calibrations'/key/'calibration.json'
        assert digest(archive)==old_reports[key]['source_report_sha256']
        old_identity=read(OLD/'calibrations'/f'{key}.identity.json')
        assert all(old_identity[k]==v for k,v in identity.items() if k not in ('frozen_source_sha256','base_config_sha256'))
        target=RUN/'calibrations'/key/'calibration.json'
        target.parent.mkdir()
        shutil.copyfile(archive,target)
        assert digest(target)==digest(archive)
        atomic_json(target.parent.parent/f'{key}.identity.json',identity)
        reused[key]=dict(source_report=str(archive), source_report_sha256=digest(archive))
    assert len(reused)==512
    atomic_json(RUN/'calibration_reuse.json',dict(keys_reused=len(reused),old_episodes_reused=0,reused_reports=reused))
    manifest['calibration_reuse_sha256']=digest(RUN/'calibration_reuse.json')
    atomic_json(RUN/'collection_manifest.json',manifest)
    verify_frozen(RUN)
    print(f'Frozen {len(rows)} Push rows, 8 mm fixed rise, reused {len(reused)} unchanged material calibrations',flush=True)


if __name__=='__main__':
    main()
