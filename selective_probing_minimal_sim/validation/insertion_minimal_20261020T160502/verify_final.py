"""Final reproducible verification. Offline only; no mj_step calls."""
import json,hashlib,sys,subprocess,difflib,csv
from pathlib import Path
import numpy as np,mujoco
P=Path(__file__).resolve().parent;R=P.parents[1]
hashfile=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
subprocess.run([sys.executable,'-B',str(P/'analyze_validation.py')],check=True,stdout=subprocess.DEVNULL)
a=json.loads((P/'analysis.json').read_text());assert a['physics_episodes']==8 and all(a['checks'].values())
ledger=json.loads((P/'all_executions.json').read_text());assert len(ledger)==8
manifest=json.loads((P/'preserved_hashes.json').read_text())
changed=[name for name,h in manifest.items() if hashfile(R/name)!=h]
assert changed==['docs/SIMULATION_TECHNICAL_STATUS.md'],changed
change=json.loads((P/'documentation_changes.json').read_text());before=R/change['backup'];now=R/change['file']
assert hashfile(before)==change['before_sha256']==manifest[change['file']]
assert hashfile(now)==change['after_sha256']
(P/'technical_status.diff').write_text(''.join(difflib.unified_diff(before.read_text().splitlines(True),now.read_text().splitlines(True),fromfile='before',tofile='after')))
state=subprocess.check_output(['git','-C',str(R/'robot_models/mujoco_menagerie'),'status','--porcelain'],text=True);assert state==''
assert mujoco.__version__=='3.13.0'
for name in ['wide_dt05_a','wide_dt05_b','wide_dt05_c','wide_dt025']:
 prov=json.loads((P/name/'provenance.json').read_text())
 for file,h in prov['sources'].items():
  candidate=P/'source_v1'/file if (P/'source_v1'/file).exists() else R/'minimal_scene'/file
  assert hashfile(candidate)==h,(name,file)
for label,snapshot in [('wide_dt05_final','source_final'),('wide_dt05_verified','source_verified')]:
 prov=json.loads((P/label/'provenance.json').read_text())
 for file,h in prov['sources'].items():
  candidate=P/snapshot/file if (P/snapshot/file).exists() else R/'minimal_scene'/file
  assert hashfile(candidate)==h,(label,file)
prov=json.loads((P/'wide_dt05_verified/provenance.json').read_text())
assert all(hashfile(R/'minimal_scene'/f)==h for f,h in prov['sources'].items())
for name,n in [('tests_final_geometry.log',6),('tests_final_tasks.log',24),('tests_final_observations.log',8)]:
 txt=(P/name).read_text();assert f'Ran {n} tests' in txt and txt.rstrip().endswith('OK')
# Final observation schema separates vertical tilt and complete rotation angle.
z=np.load(P/'wide_dt05_verified/trajectory.npz');rows=list(csv.DictReader((P/'wide_dt05_verified/metrics.csv').open()));assert len(rows)==len(z['time_s'])
for row,rot in zip(rows,z['object_fit_R']):
 assert abs(float(row['object_tilt_from_initial_rad'])-np.arccos(np.clip(rot[2,2],-1,1)))<1e-12
 assert abs(float(row['object_rotation_from_initial_rad'])-np.arccos(np.clip((np.trace(rot)-1)/2,-1,1)))<1e-12
record={'status':'passed','mujoco':mujoco.__version__,'native_episodes':8,'approved_ceiling':8,'zero_step_narrow_gate_attempts':1,'unique_fast_tests_passed':38,
 'preserved_original_files':len(manifest)-1,'tracked_original_files':len(manifest),'authorized_existing_file_changes':changed,'original_status_backup_verified':True,'robot_git_clean':True,
 'source_snapshots_match_all_native_insertion_runs':True,'final_native_run_sources_match_current':True,'final_tilt_vs_rotation_definition_verified':True,'analysis_checks':a['checks'],
 'observed_physical_outcome':'wide preparation physical_stop; no native slot entry; narrow nominal path geometry_blocked',
 'not_validated':['actual dynamic insertion and slot friction','post-insertion state','real-world contact physics','effort control','research success score and tolerances'],
 'sha256':{name:hashfile(P/name) for name in ['REPORT.md','analysis.json','all_executions.json','tests_final_geometry.log','tests_final_tasks.log','tests_final_observations.log']}}
(P/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:record[k] for k in ['status','native_episodes','unique_fast_tests_passed','preserved_original_files','authorized_existing_file_changes','analysis_checks']},indent=2))
