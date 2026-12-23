from pathlib import Path
import json,shutil,sys
sys.path.insert(0,'minimal_scene')
from collect_preliminary import validate_design,fingerprints,source_files,prepare,MIN_FREE_BYTES
from collect_saltelli import digest
out=Path(Path('/tmp/ik_stab_out').read_text().strip());original=Path('data_collection/saltelli_preliminary_v3_20261104').resolve();path=Path('data_collection')/('saltelli_ik_recovery_prepared_not_ready_'+out.name.removeprefix('ik_stabilization_')+'_v3');path.mkdir()
rows=validate_design(original/'design');shutil.copytree(original/'design',path/'design');shutil.copy2('minimal_scene/config/research_b3_b5.json',path/'base_config.json')
frozen=path/'source_frozen';frozen.mkdir()
for p in source_files():
 rel=p.relative_to(Path.cwd());dest=frozen/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
manifest=dict(mode='preliminary_continue_errors',N=128,D=6,calc_second_order=False,planned_per_task=1024,planned_total=3072,original_collection=str(original),source_fingerprints=fingerprints(),base_config_sha256=digest(path/'base_config.json'),design_fingerprints={p.name:digest(p) for p in (path/'design').iterdir() if p.is_file()},input_mapping='Identical original IDs/values/order/A-B exchange structure. No old episodes or scores imported.',error_policy='Continue recorded per-row failures with J=null; stop system/integrity failures',adoption_status='NOT READY: P01 tracking safety and P03 fixed-orientation geometry are unresolved by user decision',minimum_free_bytes=MIN_FREE_BYTES,headless=True,ready_for_execution=False,collection_started=False,base_config_source=str(Path('minimal_scene/config/research_b3_b5.json').resolve()),validation_root=str(out),known_blockers=['P01 low grasp: actual tracking error causes robot-table contact; user keeps controller','P03 low push: fixed orientation is unsafe; user keeps orientation'])
(path/'collection_manifest.json').write_text(json.dumps(manifest,indent=2))
validated=prepare(path,original);assert validated==rows and len(rows)==3072
assert all(digest(path/'design'/p.name)==digest(p) for p in (original/'design').iterdir() if p.is_file())
assert not (path/'rows').exists() and not (path/'episodes').exists() and not (path/'collector.lock').exists()
(out/'collection_prepared_final.json').write_text(json.dumps(dict(path=str(path.resolve()),sample_count=len(rows),source_and_config_guard_pass=True,no_inherited_results=True,execution_started=False,ready=False),indent=2));print('PREPARED_NOT_READY',path,'SAMPLES',len(rows),'EXECUTED',0)
