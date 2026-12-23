"""Final read-only checks of preserved inputs and generated evidence."""
from pathlib import Path
import json,hashlib,subprocess,sys,difflib
import mujoco
P=Path(__file__).resolve().parent;R=P.parents[1]
hashfile=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
subprocess.run([sys.executable,'-B',str(P/'analyze_validation.py')],check=True,stdout=subprocess.DEVNULL)
manifest=json.loads((P/'preserved_hashes.json').read_text())
changed=[name for name,h in manifest.items() if hashfile(R/name)!=h]
assert changed==['docs/SIMULATION_TECHNICAL_STATUS.md'],changed
change=json.loads((P/'documentation_changes.json').read_text())
before=R/change['backup'];current=R/change['file']
assert hashfile(before)==manifest[change['file']]==change['before_sha256']
assert hashfile(current)==change['after_sha256']
(P/'technical_status.diff').write_text(''.join(difflib.unified_diff(before.read_text().splitlines(True),current.read_text().splitlines(True),fromfile='before',tofile='after')))
robot_state=subprocess.check_output(['git','-C',str(R/'robot_models/mujoco_menagerie'),'status','--porcelain'],text=True)
assert robot_state==''
assert mujoco.__version__=='3.13.0'
for label in ['push_dt05_b','push_dt05_c','push_dt025']:
 prov=json.loads((P/label/'provenance.json').read_text())
 assert all(hashfile(R/'minimal_scene'/name)==h for name,h in prov['sources'].items())
v1=json.loads((P/'push_dt05_a/provenance.json').read_text())['sources']
for name in ['push_task.py','push_observation.py']:
 assert hashfile(P/'source_v1'/name)==v1[name]
for logfile,count in [('tests_final_task.log',16),('tests_final_observation.log',5)]:
 s=(P/logfile).read_text();assert f'Ran {count} tests' in s and s.rstrip().endswith('OK')
assert '\nOK\n' in (P/'legacy_push.log').read_text()
analysis=json.loads((P/'analysis.json').read_text());assert all(analysis['checks'].values())
verification={'status':'passed','mujoco':mujoco.__version__,'native_simulation_episodes':6,'budget_ceiling':8,'fast_tests_passed':21,'native_legacy_push_test_passed':True,'original_files_tracked':len(manifest),'original_files_unchanged':len(manifest)-1,'only_authorized_existing_file_updated':changed,'original_status_document_backup_verified':True,'robot_model_git_clean':True,'final_source_matches_three_postfix_push_runs':True,'first_run_source_snapshot_verified':True,'analysis_checks':analysis['checks'],'sha256':{name:hashfile(P/name) for name in ['analysis.json','REPORT.md','executions.json','tests_final_task.log','tests_final_observation.log']},'remaining_limitations':['real-world calibration absent','contact penetration remains','Lift retention unresolved','only one Push physical/action condition','research success thresholds and scores unapproved','failure branches unit-tested, not all exercised in native episodes']}
(P/'verification.json').write_text(json.dumps(verification,indent=2)+'\n')
print(json.dumps({k:verification[k] for k in ['status','native_simulation_episodes','fast_tests_passed','original_files_tracked','original_files_unchanged','only_authorized_existing_file_updated','analysis_checks']},indent=2))
