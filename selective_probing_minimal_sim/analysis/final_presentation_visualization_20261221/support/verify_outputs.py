"""Check existing records, saved-state replay and presentation PNG metadata."""
from pathlib import Path
import json,hashlib,subprocess,sys,os,importlib.util
import numpy as np
import mujoco
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[1]
sys.path.insert(0,str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
from PIL import Image
cases=json.loads((OUT/'support/selected_cases.json').read_text());verified=[]
for c in cases:
 ep=Path(c['episode_path']);model=mujoco.MjModel.from_xml_path(str(ep/'scene.xml'));data=mujoco.MjData(model)
 with np.load(ep/'trajectory.npz',allow_pickle=False) as z:
  indices=np.unique(np.linspace(0,len(z['time_s'])-1,5).astype(int));error=0.
  for i in indices:
   data.qpos[:]=z['qpos'][i];data.qvel[:]=z['qvel'][i];data.ctrl[:]=z['ctrl'][i]
   mujoco.mj_kinematics(model,data);mujoco.mj_comPos(model,data);mujoco.mj_flex(model,data)
   error=max(error,float(np.max(np.abs(data.flexvert_xpos-z['vertices'][i]))))
  assert error<1e-12,(c['episode_id'],error)
 verified.append(dict(episode_id=c['episode_id'],sampled_frames=len(indices),max_flex_error_m=error))
images=[]
for p in sorted(OUT.glob('*.png')):
 with Image.open(p) as im:
  dpi=im.info.get('dpi');assert dpi and min(dpi)>=299.99;im.verify()
 with Image.open(p) as im:images.append(dict(file=str(p),size=list(im.size),dpi=list(dpi)))
assert len(images)==6
protected={}
for filename in ['pca_source_hashes.json','lift_rerun_source_hashes.json']:
 protected.update(json.loads((OUT/'support'/filename).read_text()))
for p,expected in protected.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==expected,p
for task,path,meta,key in [
 ('lift','validation/lift_hurdle_push_20261206T081004Z/lift/lift_hurdle_final.npz','validation/lift_hurdle_push_20261206T081004Z/lift/final_training.json','sha256'),
 ('push','analysis/unified_hurdle_20261208/artifacts/push_hurdle_final.npz','analysis/unified_hurdle_20261208/artifacts/final_training.json','checkpoint_sha256'),
 ('insertion','analysis/insertion_slot098_20261218/insertion_hurdle_final.npz','analysis/insertion_slot098_20261218/final_training.json','checkpoint_sha256')]:
 expected=json.loads((ROOT/meta).read_text())[key];assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected
spec=importlib.util.spec_from_file_location('presentation_viewer',OUT/'support/presentation_viewer.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
for c in cases:
 s=json.loads((Path(c['episode_path'])/'summary.json').read_text());terms=v.presentation_score_terms(Path(c['episode_path']),s)
 text=v.presentation_text(s,0.,terms)
 assert not any(term in text for term in ['Mass','Force vector','Contact point','Table friction'])
 if c['J'] is None:assert 'null' in text and 'N/A' in text
 if c['episode_id']=='push_0617':assert 'e-40' in text
smokes=[]
with (OUT/'support/viewer_smoke_all.log').open('w') as log:
 for c in cases:
  command=[sys.executable,'-B',str(OUT/'support/presentation_viewer.py'),c['episode_path'],'--smoke-seconds','1']
  if c['start_time_s'] is not None:command+=['--start-time',str(c['start_time_s'])]
  result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=45)
  log.write(c['episode_id']+'\n'+result.stdout+'\n');log.flush()
  assert result.returncode==0,(c['episode_id'],result.stdout)
  assert 'flex-coordinate error: 0.0m' in result.stdout
  fps=next((line for line in result.stdout.splitlines() if 'updates/s' in line),None)
  smokes.append(dict(episode_id=c['episode_id'],returncode=result.returncode,updater_measurement=fps))
  print(c['episode_id'],fps,flush=True)
verification=dict(PNGs=images,replay_frame_checks=verified,viewer_smokes=smokes,original_source_hashes_verified=len(protected),model_checkpoint_hashes_match_original_metadata=True,original_collections_not_modified=True,raw_J_null_preserved=True,requested_case_count=8,available_case_count=7,missing_case='No physical_stop null in the final Lift1024 collection; all14 nulls are numerical_invalid.',new_episode_runs=1,new_episode_scope='Only Lift0002 missing-trajectory visualization recovery; exact frozen config/calibration/code; same original null/time/phase/error.',new_training=0,model_inference=0,Sobol_recalculation=0,selector_modification=False)
(OUT/'support/verification.json').write_text(json.dumps(verification,indent=2)+'\n')
print('Verification passed.',flush=True)
