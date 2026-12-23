"""Read-only original/source/evidence verification; never integrates physics."""
import json,hashlib,subprocess,sys,difflib
from pathlib import Path
import mujoco
P=Path(__file__).resolve().parent;R=P.parents[1]
hashfile=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
subprocess.run([sys.executable,'-B',str(P/'analyze_results.py')],check=True,stdout=subprocess.DEVNULL)
a=json.loads((P/'analysis.json').read_text());assert a['native_episodes']==10 and all(a['checks'].values())
manifest=json.loads((P/'preserved_hashes.json').read_text());changed=[x for x,h in manifest.items() if hashfile(R/x)!=h]
assert changed==['docs/SIMULATION_TECHNICAL_STATUS.md'],changed
ch=json.loads((P/'documentation_changes.json').read_text());backup=R/ch['backup'];now=R/ch['file']
assert hashfile(backup)==manifest[ch['file']]==ch['before_sha256'];assert hashfile(now)==ch['after_sha256']
(P/'technical_status.diff').write_text(''.join(difflib.unified_diff(backup.read_text().splitlines(True),now.read_text().splitlines(True),fromfile='before',tofile='after')))
assert subprocess.check_output(['git','-C',str(R/'robot_models/mujoco_menagerie'),'status','--porcelain'],text=True)==''
assert mujoco.__version__=='3.13.0'
versions={'transport_a':'source_v1','transport_b':'source_v2','transport_c':'source_v3','diagnostic_full_a':'source_v4','diagnostic_full_b':'source_v5','diagnostic_repeat':'source_v5','diagnostic_dt025':'source_v5','diagnostic_upright':'source_v5'}
for label,folder in versions.items():
 prov=json.loads((P/label/'provenance.json').read_text())
 for name,h in prov['sources'].items():
  f=P/folder/name if (P/folder/name).exists() else R/'minimal_scene'/name
  assert hashfile(f)==h,(label,name)
for label in ['diagnostic_full_b','diagnostic_repeat','diagnostic_dt025','diagnostic_upright']:
 prov=json.loads((P/label/'provenance.json').read_text());assert all(hashfile(R/'minimal_scene'/name)==h for name,h in prov['sources'].items())
inputs=json.loads((P/'run_inputs.json').read_text())
for label,record in inputs.items():assert hashfile(P/record['input_config_source'])==json.loads((P/label/'provenance.json').read_text())['config_source_sha256']
txt=(P/'tests_final.log').read_text();assert 'Ran 56 tests' in txt and txt.rstrip().endswith('OK')
default=json.loads((R/'minimal_scene/config/grasp_insertion_development.json').read_text());assert not any(k.startswith('diagnostic_') for k in default)
counts={s:sum(e['status']==s for e in a['episodes'].values()) for s in ['completed','physical_stop','numerical_invalid']}
v={'status':'evidence_checks_passed','native_runs':10,'grasp_insertion_runs':8,'unchanged_lift_push_regressions':2,'fast_tests_passed':56,'grasp_run_outcomes':counts,'accepted_physically_valid_insertion_successes':0,
 'tracked_existing_files':len(manifest),'existing_files_unchanged':len(manifest)-1,'only_authorized_existing_change':changed,'original_status_backup_verified':True,'robot_git_clean':True,'mujoco':mujoco.__version__,
 'source_versions_match_all_runs':True,'current_runtime_sources_match_final_four_runs':True,'postrun_command_annotations_crosschecked':True,'default_config_has_original_contacts_no_diagnostic_override':True,'analysis_checks':a['checks'],
 'not_established':['valid15mm insertion in original physics','contact/mesh/timestep convergence','calibrated real PiPER pad/wall contact','final research score/ranges/fixture'],
 'sha256':{n:hashfile(P/n) for n in ['REPORT.md','analysis.json','all_executions.json','tests_final.log','run_inputs.json','notion_sources.json']}}
(P/'verification.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps({k:v[k] for k in ['status','native_runs','fast_tests_passed','accepted_physically_valid_insertion_successes','existing_files_unchanged','only_authorized_existing_change','grasp_run_outcomes','analysis_checks']},indent=2))
