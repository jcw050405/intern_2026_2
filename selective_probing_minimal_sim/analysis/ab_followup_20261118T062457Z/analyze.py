"""Paired regional post-analysis; NumPy only, no simulator or model imports."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
A=ROOT/'analysis/a1_a4_20261117T103914Z'
B=ROOT/'analysis/b1_b5_20261117T112513Z'
PROPERTIES=('mass_kg','keff_N_mm','mu_table')
CONDITIONS=('C0','C1','C2')
CONTRASTS=('D10','D20','D12')
SEED=20261118
RESAMPLES=10000


def write_json(name,value):
    with (OUT/name).open('x') as f:json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def write_csv(name,rows):
    with (OUT/name).open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def unify(rows):
    out=[]
    for row in rows:
        if row['task'] not in ('lift','push') or row['state']!='finished':
            raise ValueError('Only completed Lift/Push evaluation rows are authorized')
        raw=row['original_J']
        if raw is not None and (not np.isfinite(raw) or not 0<=raw<=1):
            raise ValueError('Invalid original score')
        r=copy.deepcopy(row)
        r['previous_analysis_J']=r['J']
        r['original_null']=raw is None
        r['J']=0. if raw is None else float(raw)
        r['new_null_to_zero']=raw is None
        r['score_policy']='both tasks: preserve valid original J, otherwise derived zero'
        out.append(r)
    return out


def bin_indices(values,low,high):
    values=np.asarray(values)
    if not np.isfinite(values).all() or np.any(values<low) or np.any(values>high):
        raise ValueError('Property outside approved bounds')
    return np.searchsorted(np.linspace(low,high,4)[1:-1],values,side='right')


def differences(scores):
    return np.column_stack((scores[:,1]-scores[:,0],scores[:,2]-scores[:,0],scores[:,1]-scores[:,2]))


def distribution(d):
    return dict(n=len(d),mean=float(np.mean(d)),median=float(np.median(d)),
        positive=int(sum(d>0)),negative=int(sum(d<0)),zero=int(sum(d==0)),
        mean_absolute_difference=float(np.mean(abs(d))),min=float(np.min(d)),max=float(np.max(d)),
        positive_contribution=float(np.sum(d[d>0])/len(d)),negative_contribution=float(np.sum(d[d<0])/len(d)),
        absolute_difference_le_0_001=int(sum(abs(d)<=.001)))


def bootstrap_means(d,indices):
    return d[indices].mean(axis=1)


def discover_source():
    candidates=[]
    for p in (ROOT/'validation').glob('*/evaluation_results.json'):
        summary=p.parent/'summary.json'
        if not summary.exists():continue
        doc=json.loads(summary.read_text());status=doc.get('evaluation_status',{})
        if status.get('finished')==588 and status.get('pending')==0 and all(t in doc for t in ('lift','push')):
            candidates.append((status['runtime']['ended_at_unix'],p.parent))
    if not candidates:raise RuntimeError('No complete Lift/Push independent evaluation found')
    return max(candidates)[1],[dict(ended_at_unix=t,path=str(p.relative_to(ROOT))) for t,p in candidates]


def snapshot(source):
    return {str(p.relative_to(ROOT)):dict(sha256=sha(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns)
            for folder in (A,B,source) for p in folder.iterdir() if p.is_file()}


def analyze():
    if (OUT/'results.json').exists():raise FileExistsError('Never overwrite prior analysis outputs')
    source,candidates=discover_source()
    before=snapshot(source)
    for folder,manifest_name in ((A,'artifact_manifest.json'),(B,'artifact_manifest.json'),(source,'analysis_artifact_manifest.json')):
        manifest=json.loads((folder/manifest_name).read_text())
        for name,record in manifest.items():assert sha(folder/name)==record['sha256'],str(folder/name)
    old_summary=json.loads((source/'summary.json').read_text())
    rows=unify(json.loads((source/'evaluation_results.json').read_text()))
    assert len(rows)==588 and len({r['sample_id'] for r in rows})==588
    indices=np.random.default_rng(SEED).integers(0,98,size=(RESAMPLES,98))
    results={};regions=[];paired=[];before_after=[];representatives={};bootstrap_arrays={}
    consumed={}
    for task in ('lift','push'):
        metadata=json.loads((A/f'{task}_normalization.json').read_text())
        bounds=np.array(metadata['bounds']);columns=metadata['columns']
        task_rows=[r for r in rows if r['task']==task]
        lookup={(r['scenario_id'],r['condition']):r for r in task_rows}
        ids=sorted({r['scenario_id'] for r in task_rows})
        assert len(ids)==98 and len(lookup)==294
        props=np.array([[lookup[s,'C0']['properties'][k] for k in PROPERTIES] for s in ids])
        scores=np.array([[lookup[s,c]['J'] for c in CONDITIONS] for s in ids])
        raw_null=np.array([[lookup[s,c]['original_null'] for c in CONDITIONS] for s in ids])
        actions=np.array([[list(lookup[s,c]['action'][k] for k in columns[3:]) for c in CONDITIONS] for s in ids])
        pred=np.array([[lookup[s,c]['point_prediction'] for c in CONDITIONS] for s in ids])
        for s in ids:
            assert all(lookup[s,c]['properties']==lookup[s,'C0']['properties'] for c in CONDITIONS)
        d=differences(scores)
        boot=bootstrap_means(d,indices)
        lo,hi=np.quantile(boot,[.025,.975],axis=0)
        bootstrap_arrays[task+'_mean_differences']=boot
        baseline={}
        for j,c in enumerate(CONDITIONS):
            previous=[lookup[s,c]['previous_analysis_J'] for s in ids if lookup[s,c]['previous_analysis_J'] is not None]
            old=float(np.mean(previous));new=float(scores[:,j].mean())
            assert np.isclose(old,old_summary[task]['conditions'][c]['mean_J'],rtol=0,atol=1e-14)
            baseline[c]=dict(previous_mean=old,unified_mean=new,mean_change=new-old,
                previous_n=len(previous),new_n=98,original_null=int(raw_null[:,j].sum()))
            before_after.append(dict(task=task,condition=c,**baseline[c]))
        contrasts={}
        for j,(name,(left,right)) in enumerate(zip(CONTRASTS,((1,0),(2,0),(1,2)))):
            stats=distribution(d[:,j]);stats['bootstrap_CI95']=[float(lo[j]),float(hi[j])]
            both_null=raw_null[:,left]&raw_null[:,right]
            any_null=raw_null[:,left]|raw_null[:,right]
            stats.update(both_original_null=int(both_null.sum()),one_original_null=int((any_null&~both_null).sum()),
                zero_difference_with_both_null=int(sum((d[:,j]==0)&both_null)),
                zero_difference_both_observed=int(sum((d[:,j]==0)&~any_null)))
            old_d=[]
            for sid in ids:
                l,r=lookup[sid,CONDITIONS[left]]['previous_analysis_J'],lookup[sid,CONDITIONS[right]]['previous_analysis_J']
                if l is not None and r is not None:old_d.append(l-r)
            stats.update(previous_pair_n=len(old_d),previous_pair_mean=float(np.mean(old_d)),
                         pair_mean_change=stats['mean']-float(np.mean(old_d)))
            contrasts[name]=stats
        for j,key in enumerate(PROPERTIES):
            edges=np.linspace(*bounds[j],4)
            membership=bin_indices(props[:,j],*bounds[j])
            for group,band in enumerate(('low','middle','high')):
                m=membership==group
                assert m.any()
                means=scores[m].mean(axis=0);dmeans=d[m].mean(axis=0)
                regions.append(dict(task=task,property=key,band=band,
                    lower=float(edges[group]),upper=float(edges[group+1]),upper_inclusive=group==2,
                    n=int(m.sum()),C0_mean=float(means[0]),C1_mean=float(means[1]),C2_mean=float(means[2]),
                    D10_mean=float(dmeans[0]),D20_mean=float(dmeans[1]),D12_mean=float(dmeans[2]),
                    D10_nonzero=int(sum(d[m,0]!=0)),D20_nonzero=int(sum(d[m,1]!=0)),D12_nonzero=int(sum(d[m,2]!=0)),
                    C0_original_null=int(raw_null[m,0].sum()),C1_original_null=int(raw_null[m,1].sum()),C2_original_null=int(raw_null[m,2].sum())))
        action_distance=np.max(abs((actions[:,1]-actions[:,2])/(bounds[3:,1]-bounds[3:,0])),axis=1)
        action_equal=np.all(actions[:,1]==actions[:,2],axis=1)
        valid_pair=~(raw_null[:,1]|raw_null[:,2])
        big_action_small_score=valid_pair&(action_distance>=.2)&(abs(d[:,2])<=.01)
        small_action_big_score=valid_pair&(action_distance<=.05)&(abs(d[:,2])>=.1)
        small_action=valid_pair&(action_distance<=.05)
        prediction_gap=pred[:,1]-pred[:,2]
        relationships=dict(action_distance='max absolute difference in three [0,1]-normalized action coordinates (L-infinity)',
            descriptive_thresholds=dict(large_action_at_least=.2,small_action_at_most=.05,similar_score_at_most=.01,large_score_at_least=.1),
            C1_C2_exact_same_actions=int(action_equal.sum()),C1_C2_original_valid_pairs=int(valid_pair.sum()),
            large_action_similar_observed_score_count=int(big_action_small_score.sum()),
            small_action_large_observed_score_count=int(small_action_big_score.sum()),
            largest_observed_score_gap_when_action_distance_le_0_05=float(np.max(abs(d[small_action,2]))) if small_action.any() else None,
            mean_point_prediction_C1_minus_C2=float(prediction_gap[valid_pair].mean()),
            predicted_C1_higher_actual_C1_lower_count=int(sum(valid_pair&(prediction_gap>0)&(d[:,2]<0))),
            predicted_C1_higher_by_0_001_actual_C1_lower_by_0_01_count=int(sum(valid_pair&(prediction_gap>.001)&(d[:,2]<-.01))))
        for i,sid in enumerate(ids):
            paired.append(dict(task=task,scenario_id=sid,stratum=lookup[sid,'C0']['stratum'],
                **dict(zip(PROPERTIES,props[i].tolist())),
                **{c+'_J':float(scores[i,j]) for j,c in enumerate(CONDITIONS)},
                **{c+'_original_null':bool(raw_null[i,j]) for j,c in enumerate(CONDITIONS)},
                **dict(zip(CONTRASTS,d[i].tolist())),C1_C2_action_distance=float(action_distance[i]),
                C1_C2_point_prediction_difference=float(prediction_gap[i])))
        selected=set(int(i) for i in np.argsort(-abs(d[:,2]))[:3])
        selected.add(int(np.argmax(d[:,2])));selected.add(int(np.argmin(d[:,2])))
        if big_action_small_score.any():selected.add(int(np.argmax(np.where(big_action_small_score,action_distance,-1))))
        if small_action.any():selected.add(int(np.argmax(np.where(small_action,abs(d[:,2]),-1))))
        case_records=[]
        for i in sorted(selected):
            sid=ids[i];conditions={}
            for c in CONDITIONS:
                r=copy.deepcopy(lookup[sid,c]);ep=source/'episodes'/task/r['sample_id']/'summary.json'
                original=json.loads(ep.read_text())
                assert original['J']==r['original_J']
                consumed[str(ep.relative_to(ROOT))]=sha(ep)
                r['action_normalized']=((np.array([r['action'][k] for k in columns[3:]])-bounds[3:,0])/(bounds[3:,1]-bounds[3:,0])).tolist()
                r['episode_diagnostics']={k:original.get(k) for k in ('R_hold','Q_shape','position_error_m','final_bottom_m','max_compression_fraction','max_applied_penetration_m','min_observed_volume_ratio')}
                conditions[c]=r
            case_records.append(dict(task=task,scenario_id=sid,properties=dict(zip(PROPERTIES,props[i].tolist())),
                differences=dict(zip(CONTRASTS,d[i].tolist())),C1_C2_action_distance=float(action_distance[i]),
                large_action_similar_observed_score=bool(big_action_small_score[i]),
                small_action_large_observed_score=bool(small_action_big_score[i]),conditions=conditions))
        representatives[task]=case_records
        results[task]=dict(n=98,condition_means_before_after=baseline,paired_contrasts=contrasts,
            action_score_relationships=relationships,
            score_range_scenario_counts=dict(all_three_exactly_one=int(np.all(scores==1,axis=1).sum()),
                all_three_zero=int(np.all(scores==0,axis=1).sum()),
                all_three_original_null=int(np.all(raw_null,axis=1).sum())),
            stratum_counts={g:sum(lookup[s,'C0']['stratum']==g for s in ids) for g in ('uniform','boundary')})
    assert before==snapshot(source)
    for name,h in consumed.items():assert sha(ROOT/name)==h
    write_json('results.json',results)
    write_json('representatives.json',representatives)
    write_json('derived_scores.json',rows)
    write_csv('paired_scenarios.csv',paired)
    write_csv('regions.csv',regions)
    write_csv('mean_changes.csv',before_after)
    write_csv('derived_scores.csv',[dict(task=r['task'],sample_id=r['sample_id'],scenario_id=r['scenario_id'],condition=r['condition'],
        original_J=r['original_J'],previous_analysis_J=r['previous_analysis_J'],J=r['J'],original_null=r['original_null'],
        status=r['status'],failure_reason=r['failure_reason'],error_kind=r['error_kind'],error=r['error']) for r in rows])
    with (OUT/'bootstrap.npz').open('xb') as f:
        np.savez_compressed(f,scenario_indices=indices.astype(np.int16),contrast_names=np.array(CONTRASTS),**bootstrap_arrays)
    write_json('analysis_config.json',dict(source=str(source.relative_to(ROOT)),completed_candidates=candidates,
        policy='original null -> derived zero for BOTH tasks; original experiment and previous analysis preserved',
        approved_property_bounds={'mass_kg':[.01,.2],'keff_N_mm':[.3,1.],'mu_table':[.1,1.]},
        regions='approved range equal-width thirds, lower inclusive / upper exclusive except final upper inclusive',
        sign_counts='exact >0, <0, ==0; no tolerance changes sign counts',
        bootstrap=dict(seed=SEED,resamples=RESAMPLES,unit='one paired scenario containing C0/C1/C2',
            method='pointwise percentile 95% CI of mean paired contrasts; 98 empirical scenario rows resampled jointly',
            shared_indices_across_contrasts_and_tasks=True,
            limitation='84 uniform + 14 fixed boundary scenarios; empirical mixture bootstrap is exploratory, not exact iid-prior or simultaneous coverage'),
        no_27_region_analysis=True,no_additional_statistical_tests=True))
    write_json('source_preservation.json',dict(top_level_files=before,consumed_episode_summaries=consumed,
        top_level_files_unchanged=len(before),consumed_episode_summaries_unchanged=len(consumed),
        no_simulations=True,no_training=True,no_model_inference=True,no_insertion_work=True))
    print(json.dumps(results,ensure_ascii=False,indent=2))


if __name__=='__main__':analyze()
