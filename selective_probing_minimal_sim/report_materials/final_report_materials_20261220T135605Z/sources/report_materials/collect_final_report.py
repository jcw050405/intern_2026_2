"""Collect existing artifacts only; never import simulation, training, or selectors."""
import csv, json, hashlib, shutil, zipfile, math
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict
from itertools import combinations
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
STAMP=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
OUT=ROOT/'report_materials'/f'final_report_materials_{STAMP}'
OUT.mkdir(exist_ok=False)
manifest=[]
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def copy(p,category,version,note=''):
    p=Path(p);p=p if p.is_absolute() else ROOT/p
    if not p.is_file():raise FileNotFoundError(p)
    rel=p.relative_to(ROOT);dst=OUT/'sources'/rel
    if dst.exists():return dst
    dst.parent.mkdir(parents=True,exist_ok=True)
    digest=sha(p);shutil.copy2(p,dst);assert sha(dst)==digest
    manifest.append(dict(package_path=str(dst.relative_to(OUT)),source_path=str(p),category=category,version=version,note=note,bytes=dst.stat().st_size,sha256=digest))
    return dst
def tree(p,category,version,suffixes=None,note=''):
    p=ROOT/p
    for f in sorted(p.rglob('*')):
        if f.is_file() and not any(x in f.parts for x in ['__pycache__','plot_cache','plot_packages','.git']) and (suffixes is None or f.suffix.lower() in suffixes):copy(f,category,version,note)
def flat(p,category,version,extensions=('.json','.csv','.npz','.py','.md','.png','.log','.sh')):
    for f in sorted((ROOT/p).iterdir()):
        if f.is_file() and f.suffix.lower() in extensions:copy(f,category,version)
def write_json(name,d):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def write_csv(name,rows):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)));w.writeheader();w.writerows(rows)
def readjson(p):return json.loads((ROOT/p).read_text())
def readcsv(p):
    with (ROOT/p).open(newline='') as f:return list(csv.DictReader(f))
collections={
 'lift':'analysis/lift_push_final_20261122T112342Z/lift_main',
 'push':'data_collection/push_saltelli_compensation8_20261208',
 'insertion':'data_collection/insertion_saltelli_slot098_20261217'}
versions={'lift':'Lift F0.3-6N_margin0_seed2026112203 (2026-11-22/23 data, Hurdle refit 12-06)',
 'push':'Push horizontal_EE_fixed8mm_speed0.05-2m_s_20261208_seed2026112204',
 'insertion':'Insertion slot0.98W_20261217-18_seed20261105'}
original_tables={'lift':'analysis/new_mlp_selection_20261124T111340Z/lift_data.csv','push':'analysis/push_compensation8_20261208/artifacts/push_scores.csv','insertion':'analysis/insertion_slot098_20261218/insertion_scores.csv'}
records={};data_summary={};settings={}
for task,root in collections.items():
    base=readjson(root+'/base_config.json');cm=readjson(root+'/collection_manifest.json');dm=readjson(root+'/design/manifest.json')
    samples=[json.loads(l) for l in (ROOT/root/'design/samples.jsonl').read_text().splitlines() if json.loads(l)['task']==task]
    ledger={r['sample_id']:r for r in readcsv(root+'/results.csv')};original={r['sample_id']:r for r in readcsv(original_tables[task])}
    assert len(samples)==len(ledger)==len(original)==1024
    rows=[]
    for d in samples:
        sid=d['sample_id'];r=ledger[sid];row=readjson(root+'/rows/'+sid+'.json');result=row['result'];o=original[sid]
        assert r['state']=='finished' and row['state']=='finished' and row['sample']==d
        j=None if r['J']=='' else float(r['J']);assert j==result.get('J')
        oj=o['original_J'] if task=='lift' else o['raw_J'];assert j==(None if oj=='' else float(oj))
        deriv=float(o['J_derived'] if task=='lift' else o['derived_J']);assert deriv==(0. if j is None else j)
        cfg=readjson(root+'/inputs/'+sid+'.json');vals=dict(zip(d['columns'],d['values']))
        for k,v in vals.items():assert (cfg['properties'][k] if k in cfg['properties'] else cfg['actions'][task][k])==v
        if j is None:
            error=result.get('error') or '';cause='tetrahedron_inversion' if 'Observed tetrahedron inversion' in error else result.get('failure_reason') or result.get('status')
        else:cause=''
        out=dict(task=task,data_version=versions[task],sample_id=sid,row_index=d['row_index'],base_index=d['base_index'],matrix=d['matrix'],swap_index=d.get('swap_index'),swap_variable=d.get('swap_variable'),design_seed=d['seed'])
        out.update(vals);out.update(raw_J=j,original_null=j is None,analysis_J=deriv,null_to_zero=j is None,status=result.get('status'),failure_reason=result.get('failure_reason'),error=result.get('error'),null_cause=cause,calibrated_keff_N_mm=result.get('calibrated_keff_N_mm'),young_pa=result.get('young_pa'),configuration_source=str(ROOT/root/'inputs'/f'{sid}.json'),row_source=str(ROOT/root/'rows'/f'{sid}.json'),episode_path=result.get('episode_path'))
        rows.append(out)
    records[task]=rows
    assert len({r['sample_id'] for r in rows})==1024
    assert Counter(r['base_index'] for r in rows)=={i:8 for i in range(128)}
    for i in range(128):
        block=rows[8*i:8*i+8];assert [r['matrix'] for r in block]==['A']+['AB']*6+['B']
        cols=samples[0]['columns'];A=np.array([block[0][k] for k in cols]);B=np.array([block[-1][k] for k in cols])
        for j in range(6):
            expected=A.copy();expected[j]=B[j];np.testing.assert_array_equal([block[j+1][k] for k in cols],expected)
    raw=[r['raw_J'] for r in rows];valid=[j for j in raw if j is not None]
    data_summary[task]=dict(version=versions[task],collection=str(ROOT/root),rows=1024,valid=len(valid),raw_null=raw.count(None),zero=valid.count(0.),one=valid.count(1.),partial=sum(0<j<1 for j in valid),null_causes=dict(Counter(r['null_cause'] for r in rows if r['original_null'])),full_Saltelli_blocks=128,input_score_ledger_matches=True,original_derived_table_matches=True)
    settings[task]=dict(version=versions[task],columns=samples[0]['columns'],bounds=dm.get(task,dm)['bounds'],design_seed=samples[0]['seed'],N=128,D=6,block_order='A,AB_0,...,AB_5,B',base_config=base,manifest=cm,actual_sample0_input=readjson(root+'/inputs/'+task+'_0000.json'),important_note='Per-row inputs and frozen code override inactive task defaults in the shared base_config. Insertion timestep is 0.00025s; base template says 0.0005s.')
    write_csv(f'01_data/{task}_final_1024.csv',rows)
    copy(original_tables[task],'final_original_data_table',versions[task])
    for name in ['base_config.json','collection_manifest.json','progress.json','results.csv','runtime.json','calibration_reuse.json']:
        if (ROOT/root/name).is_file():copy(root+'/'+name,'final_collection_settings_and_ledger',versions[task])
    for folder in ['design','inputs','rows','worker_results','source_frozen']:
        tree(root+'/'+folder,'final_collection_'+folder,versions[task])
    for p in sorted((ROOT/root/'calibrations').rglob('calibration.json')):copy(p,'existing_material_calibration',versions[task])
write_json('01_data/dataset_summary.json',data_summary);write_json('01_data/actual_settings.json',settings)
# Reuse Sobol estimates, bootstrap arrays and the actual estimator, without recalculation.
sobol={
 'lift':readjson('analysis/final_lift_push_20261206T111110Z/analysis/sobol_summary.json')['lift'],
 'push':readjson('analysis/push_compensation8_20261208/artifacts/sobol_summary.json'),
 'insertion':readjson('analysis/insertion_slot098_20261218/sobol_summary.json')}
ss=[]
for task,d in sobol.items():
    for e in d['estimates']:
        ss.append(dict(task=task,version=versions[task],variable=e['variable'],S1=e['S1'],ST=e['ST'],S1_CI95_low=e['S1_CI95'][0],S1_CI95_high=e['S1_CI95'][1],ST_CI95_low=e['ST_CI95'][0],ST_CI95_high=e['ST_CI95'][1],bootstrap_resamples=d['bootstrap_resamples'],bootstrap_seed=d['bootstrap_seed'],C2_property=d['selected_C2_property']))
write_csv('02_sobol/final_indices_all_tasks.csv',ss);write_json('02_sobol/final_sobol_original_extract.json',sobol)
for task,f in [('lift','analysis/lift_push_resume_20261123T061755Z/lift_sobol.json'),('lift','analysis/lift_push_resume_20261123T061755Z/lift_sobol_bootstrap.npz'),('push','analysis/push_compensation8_20261208/artifacts/sobol_summary.json'),('push','analysis/push_compensation8_20261208/artifacts/push_sobol_bootstrap.npz'),('insertion','analysis/insertion_slot098_20261218/sobol_summary.json'),('insertion','analysis/insertion_slot098_20261218/sobol_indices.csv'),('insertion','analysis/insertion_slot098_20261218/sobol_bootstrap.npz')]:
    if (ROOT/f).exists():copy(f,'final_Sobol',versions[task])
for f in ['analysis/lift_revision_resaltelli_20261122T105958Z/analyze_sobol.py','analysis/lift_push_resume_20261123T061755Z/analyze.py','analysis/final_lift_push_20261206T111110Z/analysis/analyze.py','analysis/push_compensation8_20261208/postprocess.py','overnight/insertion_20261217/postprocess.py','overnight/insertion_20261217/run_policy.py']:
    if (ROOT/f).exists():copy(f,'existing_Sobol_or_postprocess_code','Check task-specific source constants; do not execute to collect materials')
# Model originals and training/evaluation code, not executed.
flat('analysis/lift_mlp_comparison_20261206T075350Z','Lift_Hurdle_model_comparison',versions['lift'])
flat('analysis/unified_hurdle_20261208','Push_final_Hurdle_code_report',versions['push'])
flat('analysis/unified_hurdle_20261208/artifacts','Push_final_Hurdle_training',versions['push'])
flat('analysis/insertion_slot098_20261218','Insertion_final_Hurdle_training',versions['insertion'])
for f in ['final_model.py','final_training.json','normalization.json','lift_hurdle_final.npz','training_predictions.npz','training.log']:
    copy('validation/lift_hurdle_push_20261206T081004Z/lift/'+f,'Lift_final_Hurdle_training',versions['lift'])
for f in ['mlp.py','lift_splits.json','lift_data.npz','lift_normalization.json']:
    copy('analysis/new_mlp_selection_20261124T111340Z/'+f,'Lift_data_or_shared_dependency',versions['lift'])
for f in ['push_data.npz','normalization.json']:
    copy('analysis/push_compensation8_20261208/artifacts/'+f,'Push_final_training_data',versions['push'])
copy('analysis/final_lift_push_20261206T111110Z/push_mlp/train_push.py','shared_Hurdle_training_code','Used by final Push and Insertion; older task data constants require reading')
# Independently verify stored holdout metrics and ranking from stored prediction arrays only.
metric_sources={
'lift':('analysis/lift_mlp_comparison_20261206T075350Z/evaluation.json','analysis/lift_mlp_comparison_20261206T075350Z/predictions.npz'),
'push':('analysis/unified_hurdle_20261208/artifacts/comparison.json','analysis/unified_hurdle_20261208/artifacts/predictions.npz'),
'insertion':('analysis/insertion_slot098_20261218/final_training.json','analysis/insertion_slot098_20261218/heldout_predictions.npz')}
metrics=[];verifications=[]
for task,(meta,predpath) in metric_sources.items():
    d=readjson(meta)
    original=d['models']['B']['scores']['heldout'] if task=='lift' else d['models']['B'] if task=='push' else d['heldout_metrics']
    with np.load(ROOT/predpath,allow_pickle=False) as z:
        y=z['heldout_y'] if task=='lift' else z['training_J'];pred=z['B_heldout'] if task=='lift' else z['B'] if task=='push' else z['prediction'];ids=z['heldout_sample_ids'] if task=='lift' else z['sample_id']
    err=pred-y
    reg=dict(R2=float(1-np.sum(err**2)/np.sum((y-y.mean())**2)),MAE=float(np.abs(err).mean()),RMSE=float(np.sqrt(np.mean(err**2))))
    for key,value in reg.items():assert math.isclose(value,original['overall'][key],rel_tol=1e-12,abs_tol=1e-12)
    byid={r['sample_id']:r for r in records[task]};groups=defaultdict(list)
    for i,sid in enumerate(ids.tolist()):
        r=byid[sid];groups[(r['base_index'],r['mass_kg'],r['keff_N_mm'],r['mu_table'])].append(i)
    groups=[v for v in groups.values() if len(v)>1];assert len(groups)==26 and all(len(g)==4 for g in groups)
    regrets=[];agreement=0.;compared=0;ties=0
    for g in groups:
        yy=y[g];pp=pred[g];regrets.append(float(yy.max()-yy[np.argmax(pp)]))
        for a,b in combinations(range(4),2):
            if yy[a]==yy[b]:ties+=1;continue
            compared+=1;agreement+=(.5 if pp[a]==pp[b] else float((pp[a]>pp[b])==(yy[a]>yy[b])))
    rr=original['ranking'];rank=agreement/compared;regret=float(np.mean(regrets))
    assert math.isclose(rank,rr['pairwise_accuracy'],abs_tol=1e-12) and math.isclose(regret,rr['mean_top1_regret'],abs_tol=1e-12)
    metrics.append(dict(task=task,data_version=versions[task],model='Hurdle B: 2 x (6-32-16-1)',evaluation='Saltelli complete-block holdout, development model; NOT full-data refit training fit',heldout_rows=len(y),**reg,ranking_accuracy=rank,mean_top1_regret=regret,ranking_groups=len(groups),non_tied_pairs=compared,tied_pairs=ties,metric_source=meta,prediction_source=predpath))
    verifications.append(dict(task=task,recomputed_from_saved_predictions=reg,ranking_accuracy=rank,mean_top1_regret=regret,matches_original=True,model_checkpoint_source={'lift':'validation/lift_hurdle_push_20261206T081004Z/lift/lift_hurdle_final.npz','push':'analysis/unified_hurdle_20261208/artifacts/push_hurdle_final.npz','insertion':'analysis/insertion_slot098_20261218/insertion_hurdle_final.npz'}[task]))
write_csv('03_models/verified_final_holdout_metrics.csv',metrics)
write_json('03_models/metric_attribution_verification.json',dict(lift_push_swapped_in_checked_originals=False,checked_sources=list(metric_sources.values()),verification=verifications,scope='Original JSON, saved predictions, and 2026-12-18 report table. No claim about unseen slides or user-authored documents.'))
# Existing C-condition outputs and real evaluation records, with model versions separated.
tree('deployment/lift_push_selector_unified_hurdle_20261208','final_Lift_Push_selector_bundle','Lift Hurdle 12-06 / Push Hurdle 8mm 12-08')
for f in ['overnight/insertion_20261217/selector_insertion.py','overnight/insertion_20261217/verification.json','overnight/insertion_20261217/INSERTION_OVERNIGHT_PLAN.md','overnight/insertion_20261217/INSERTION_OVERNIGHT_PROGRESS.md']:
    copy(f,'Insertion_selector_and_run_provenance',versions['insertion'])
ref=readjson('deployment/lift_push_selector_unified_hurdle_20261208/reference_results.json')['cases'];ins=readjson('analysis/insertion_slot098_20261218/selection_c012.json')
selections=[]
for c in ref+list(ins.values()):
    selections.append(dict(task=c['task'],condition=c['condition'],data_version=versions[c['task']],input_estimates=json.dumps(c['input_estimates'],sort_keys=True),c2_property=c['c2_property'],property_combinations=c['property_combinations'],action_normalized=json.dumps(c['action_normalized'],sort_keys=True),action_physical=json.dumps(c['action_physical'],sort_keys=True),predicted_expected_J=c['predicted_expected_score'],actual_MuJoCo_J=None,evaluation_status='This representative input/action has no matched saved physical evaluation; predictions only',seed=c['seed'],model_sha256=c['checkpoint_sha256']))
write_csv('05_selection/representative_C0_C1_C2_predictions.csv',selections)
# Precomputed actual Lift Hurdle evaluation, preserve interrupted rows and Oracle semantics.
EVAL='validation/lift_hurdle_push_20261206T081004Z/lift'
for f in ['scenarios.json','lift_paired_rows.csv','lift_scenario_comparisons.csv','lift_summary.json','preflight.json','progress.json','results.csv','run_paired.py','summarize_lift.py','selection_timing.jsonl']:
    copy(EVAL+'/'+f,'actual_latest_Lift_Hurdle_Oracle_evaluation','294 planned / 288 finished / 6 interrupted; no resumption')
for folder in ['design','rows']:
    tree(EVAL+'/'+folder,'Lift_Hurdle_evaluation_inputs',versions['lift'])
tree(EVAL+'/figures','Lift_Hurdle_evaluation_figures',versions['lift'])
actual=[]
for rowpath in sorted((ROOT/EVAL/'rows').glob('*.json')):
    r=json.loads(rowpath.read_text());s=r['sample'];res=r.get('result') or {};vals=dict(zip(s['columns'],s['values']))
    actual.append(dict(task='lift',scenario_id=s['scenario_id'],condition=s['condition'],state=r['state'],stratum=s['property_stratum'],input_estimates=json.dumps(s['estimates']),estimate_semantics=s['estimate_semantics'],**vals,selection_expected_J=s['selection_expected_prediction'],point_prediction=s['point_prediction'],raw_J=res.get('J'),status=res.get('status'),error=res.get('error'),failure_reason=res.get('failure_reason'),model_hash=s['model_hash'],source=str(rowpath.relative_to(ROOT))))
assert len(actual)==294;write_csv('05_selection/lift_Hurdle_actual_evaluation_294_records.csv',actual)
for f in ['REPORT.md','evaluation_results.csv','evaluation_results.json','paired_differences.csv','scenarios.json','artifact_manifest.json','final_verification.json']:
    p='validation/ab_independent_20261124T115800Z/'+f
    if (ROOT/p).is_file():copy(p,'HISTORICAL_actual_588_Oracle_evaluation','2026-11-24 single-output models, old Push 0.01-0.05m/s; NOT final Push/Insertion Hurdle')
# Collect existing figures, never create replacement figures or Viewer captures.
figure_inventory=[]
def figures(folder,version,role,patterns=('*.png',)):
    for pattern in patterns:
        for p in sorted((ROOT/folder).glob(pattern)):
            copy(p,'figure_'+role,version)
            figure_inventory.append(dict(file=str(Path('sources')/p.relative_to(ROOT)),version=version,role=role,source=str(p)))
figures('analysis/final_lift_push_20261206T111110Z/analysis',versions['lift'],'FINAL_Lift_linear_PCA',('lift_pca*.png',))
for p in sorted((ROOT/'analysis/final_lift_push_20261206T111110Z/analysis').glob('lift_pca*')):
    if p.suffix in ['.json','.csv']:copy(p,'FINAL_Lift_linear_PCA_results',versions['lift'])
for f in ['analysis/final_lift_push_20261206T111110Z/analysis/plot_pca_details.py','analysis/final_lift_push_20261206T111110Z/analysis/plot_sobol.py']:
    copy(f,'existing_plot_code','Task provenance from original reports')
figures('analysis/final_lift_push_20261206T111110Z/analysis','Push 2026-12-06 speed 0.05-2, BEFORE horizontal/8mm correction','HISTORICAL_Push_linear_PCA',('push_pca*.png',))
for p in sorted((ROOT/'analysis/final_lift_push_20261206T111110Z/analysis').glob('push_pca*')):
    if p.suffix in ['.json','.csv']:copy(p,'HISTORICAL_Push_linear_PCA_results','12-06, not final 8mm collection')
figures('analysis/desktop_redesign_20261206T043651Z','Lift final input dataset; Push old 0.01-0.05m/s dataset; two-task composite','Kernel_PCA',('*kpca*.png',))
for f in ['offline_audit.py','offline_audit.json','REPORT.md','lift_pca_coordinates.csv','push_pca_coordinates.csv']:
    copy('analysis/desktop_redesign_20261206T043651Z/'+f,'Kernel_PCA_code_and_original_results','Lift final / historical Push; PCA inputs exclude J')
for folder in ['analysis/insertion_plots_20261220','analysis/insertion_top2_property_plots_20261220']:
    flat(folder,'FINAL_Insertion_scatter_heatmap',versions['insertion']);figures(folder,versions['insertion'],'FINAL_Insertion_scatter_heatmap')
for folder in ['analysis/task_score_visualization_20261121T061936Z','analysis/task_interactions_20261121T074906Z']:
    flat(folder,'HISTORICAL_scatter_heatmap_PCA','2026-11-15 original Saltelli, Lift F0.3-3 / Push0.01-0.05 / Insertion0.95W',('.png','.json','.csv','.py','.md'))
    figures(folder,'2026-11-15 historical collection; not final task versions','HISTORICAL_scatter_heatmap_PCA')
for folder in ['analysis/lift_mlp_comparison_20261206T075350Z','analysis/insertion_slot098_20261218',EVAL+'/figures']:
    figures(folder,versions['insertion'] if 'insertion' in folder else versions['lift'],'model_or_evaluation_figures')
# Existing simulation screen captures: these are historical, not category-complete final captures.
for folder in ['analysis/desktop_redesign_20261206T043651Z','analysis/desktop_revision_20261206']:
    figures(folder,'Historical Viewer development; exact episode and J documented in original logs/reports','HISTORICAL_Viewer_capture',('viewer*.png',))
    for p in sorted((ROOT/folder).glob('*render.log')):copy(p,'Viewer_capture_provenance','Historical Viewer development')
    for f in ['viewer_capture.log','REPORT.md']:
        if (ROOT/folder/f).exists():copy(folder+'/'+f,'Viewer_capture_provenance','Historical Viewer development')
copy('robot_models/mujoco_menagerie/agilex_piper/piper.png','robot_model_reference_image','Menagerie asset reference; not a task result')
for folder in ['validation/push_upward_compensation_20261208','validation/push_trajectory_correction_20261207']:
    figures(folder+'/analysis','Pilot trajectories, not final1024 score evaluation','trajectory_diagnostics')
    for p in sorted((ROOT/folder).glob('*.md')):copy(p,'trajectory_diagnostics_report','Historical pilot')
    for p in sorted((ROOT/folder/'analysis').glob('*')):
        if p.suffix in ['.json','.csv','.py']:copy(p,'trajectory_diagnostics_original_data','Historical pilot')
write_csv('04_figures/FIGURE_INDEX.csv',figure_inventory)
# Representative conditions and score-class records without inventing success labels/captures.
representatives=[]
for task,rows in records.items():
    categories=[('J_equals_1',lambda r:r['raw_J']==1.),('J_equals_0',lambda r:r['raw_J']==0.),('partial_0_to_1',lambda r:r['raw_J'] is not None and 0<r['raw_J']<1),('raw_null',lambda r:r['raw_J'] is None)]
    if task=='push':categories=[('near_1_low_speed',lambda r:r['raw_J'] is not None and r['speed_m_s']<=.1),('near_0_low_speed',lambda r:r['raw_J'] is not None and r['speed_m_s']<=.1),('raw_null',lambda r:r['raw_J'] is None)]
    for category,test in categories:
        picks=[r for r in rows if test(r)]
        if not picks:continue
        pick=(max(picks,key=lambda r:r['raw_J']) if category=='near_1_low_speed' else min(picks,key=lambda r:r['raw_J']) if category=='near_0_low_speed' else min(picks,key=lambda r:abs(r['raw_J']-.5)) if category=='partial_0_to_1' else picks[0])
        ep=Path(pick['episode_path']);replayable=all((ep/f).exists() for f in ['scene.xml','summary.json','trajectory.npz'])
        representatives.append(dict(category=category,**pick,replayable_now=replayable,verified_category_specific_Viewer_capture_available=False))
        if ep.is_dir():
            for f in ['summary.json','action.json','configuration.json','scene_config.json','initial_layout.json','model.json','provenance.json','scene.xml','initial_state.npz','final_state.npz']:
                if (ep/f).exists():copy(ep/f,'representative_original_episode_records',versions[task])
# Current Lift Hurdle actual examples, not Saltelli rows.
for sid in ['lift_S002_C1','lift_S032_C1','lift_S086_C0']:
    ep=ROOT/EVAL/'episodes/lift'/sid
    for f in ['summary.json','action.json','configuration.json','scene_config.json','initial_layout.json','scene.xml']:
        if (ep/f).exists():copy(ep/f,'Lift_Hurdle_Oracle_representative','12-06 actual Hurdle evaluation, not training Saltelli')
write_csv('06_cases/representative_conditions_and_scores.csv',representatives)
commands=['#!/usr/bin/env bash','# Saved replay only. No new simulation. Requires original desktop project and trajectories.','cd /home/rllab/selective_probing_minimal_sim']
for r in representatives:
    if r['replayable_now']:commands+=['# '+r['task']+' '+r['category']+' raw_J='+str(r['raw_J']),'/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py '+r['episode_path']]
(OUT/'06_cases/replay_existing_representatives.sh').write_text('\n'.join(commands)+'\n')
copy('minimal_scene/replay_episode.py','existing_replay_code','Saved-state playback only')
copy('minimal_scene/replay_score_overlay.py','existing_replay_code','Final score versus frame diagnostics')
# Research decisions and original change records.
for f in ['AGENTS.md','docs/RESEARCH_DECISIONS.md','docs/SIMULATION_TECHNICAL_STATUS.md','docs/PROVENANCE_AND_OPEN_ITEMS.md','docs/CHAT_HANDOFF_20261116.md','docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md','docs/LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md']:
    if (ROOT/f).exists():copy(f,'research_decisions_and_provenance','Read dated entries; historical claims may be superseded')
for f in ['docs/source/연구계획_최종통합_2026-10-07.md','docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md']:
    if (ROOT/f).exists():copy(f,'original_research_plan','2026-10-07 historical source')
for folder in ['analysis/lift_revision_resaltelli_20261122T105958Z','analysis/lift_push_final_20261122T112342Z','analysis/lift_push_resume_20261123T061755Z','analysis/new_mlp_selection_20261124T111340Z']:
    for f in ['REPORT.md','code_changes.diff','verification.json','input_provenance.json']:
        if (ROOT/folder/f).exists():copy(folder+'/'+f,'historical_design_change_evidence',folder.split('/')[-1])
# Source snapshots of this collection code are documentation only; none executed.
copy(Path(__file__),'materials_collection_script','2026-12-20; performs copies/joins/numeric checks only')
write_json('01_data/data_integrity_checks.json',dict(original_sources_not_modified=True,complete_rows_per_task={t:len(v) for t,v in records.items()},full_128_by_8_structure_verified=True,configuration_inputs_verified=True,raw_and_existing_derived_scores_verified=True,new_simulations=0,new_training_runs=0,new_model_predictions=0,new_Sobol_runs=0,new_PCA_runs=0,new_Viewer_captures=0))
# Defer README/timeline/availability to a separate hand-written completion step.
write_csv('SOURCE_MANIFEST.csv',manifest)
write_json('collection_status.json',dict(created_utc=STAMP,output=str(OUT),copied_files=len(manifest),copied_bytes=sum(r['bytes'] for r in manifest),data_summary=data_summary,metrics=metrics,ready_for_documentation=True))
print(json.dumps(dict(output=str(OUT),copied_files=len(manifest),copied_bytes=sum(r['bytes'] for r in manifest),metrics=metrics),indent=2))
