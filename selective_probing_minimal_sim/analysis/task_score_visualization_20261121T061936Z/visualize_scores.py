"""Read frozen Saltelli records; verify original scores; render six raw PNGs.

No simulation, model inference, sampling, fitting, smoothing or imputation.
"""
import ast
import collections
import csv
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
SOURCE=ROOT/'data_collection/saltelli_main_20261115T052708Z'
SPEC=ROOT/'minimal_scene/research_spec.py'
TASKS=('lift','push','insertion')
os.environ['MPLCONFIGDIR']=str(OUT/'plot_cache')
sys.path.insert(0,str(OUT/'plot_packages'))


def score_masks(scores):
    null=np.array([s is None for s in scores])
    y=np.array([np.nan if s is None else s for s in scores],dtype=float)
    if not np.isfinite(y[~null]).all() or np.any(y[~null]<0) or np.any(y[~null]>1):
        raise ValueError('Expected original finite scores in [0,1] or None')
    return dict(null=null,zero=(~null)&(y==0),one=(~null)&(y==1),partial=(~null)&(y>0)&(y<1))


def pca_projection(x,bounds):
    x=np.asarray(x,dtype=float);bounds=np.asarray(bounds,dtype=float)
    if x.ndim!=2 or x.shape[1]!=6 or len(x)<2 or bounds.shape!=(6,2):
        raise ValueError('Expected N x 6 input and 6 x 2 approved bounds')
    if not np.isfinite(x).all() or np.any(x<bounds[:,0]) or np.any(x>bounds[:,1]):
        raise ValueError('Inputs must lie in the approved physical range')
    normalized=(x-bounds[:,0])/(bounds[:,1]-bounds[:,0])
    center=normalized.mean(axis=0);centered=normalized-center
    _,singular,components=np.linalg.svd(centered,full_matrices=False)
    variance=singular**2/(len(x)-1)
    if variance.sum()<=0:raise ValueError('No input variance')
    for component in components:
        if component[np.argmax(abs(component))]<0:component*=-1
    projection=centered@components[:2].T
    return projection,dict(components=components[:2].tolist(),
        explained_variance_ratio=(variance/variance.sum()).tolist(),
        explained_variance=variance.tolist(),normalized_input_mean=center.tolist(),
        score_used_as_input=False,normalization='approved bounds to [0,1], then subtract sample mean; no variance standardization',
        sign_convention='largest absolute component loading is positive')


def load_score_functions(path=SPEC):
    names={'shape_score','lift_score','push_score','insertion_score'}
    tree=ast.parse(Path(path).read_text())
    nodes=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
    if {node.name for node in nodes}!=names:raise ValueError('Score helpers missing')
    namespace={'np':np,'math':math}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),namespace)
    return {name:namespace[name] for name in names}


def write_json(name,value):
    with (OUT/name).open('x') as f:json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False)


def write_csv(name,rows):
    with (OUT/name).open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


class Reader:
    def __init__(self):self.files={}
    def read(self,path):
        path=Path(path);raw=path.read_bytes();stat=path.stat()
        item=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=stat.st_size,mtime_ns=stat.st_mtime_ns)
        key=str(path.relative_to(ROOT))
        if key in self.files:assert self.files[key]==item,('source changed',key)
        self.files[key]=item
        return raw
    def json(self,path):return json.loads(self.read(path))
    def verify(self):
        for name in list(self.files):self.read(ROOT/name)


def read_data(reader):
    manifest=reader.json(SOURCE/'collection_manifest.json')
    design=reader.json(SOURCE/'design/manifest.json')
    assert reader.json(SOURCE/'runtime.json')['state']=='stopped_by_request'
    samples_raw=reader.read(SOURCE/'design/samples.jsonl')
    assert hashlib.sha256(samples_raw).hexdigest()==design['samples_sha256']
    samples=[json.loads(line) for line in samples_raw.splitlines()]
    csv_rows={r['sample_id']:r for r in csv.DictReader(reader.read(SOURCE/'results.csv').decode().splitlines())}
    source_versions={}
    for rel in ('minimal_scene/research_spec.py','minimal_scene/research_tasks.py','minimal_scene/insertion_geometry.py'):
        frozen=reader.read(SOURCE/'source_frozen'/rel);current=reader.read(ROOT/rel)
        fh=hashlib.sha256(frozen).hexdigest();ch=hashlib.sha256(current).hexdigest()
        assert fh==manifest['source_fingerprints'][rel]
        source_versions[rel]=dict(frozen=fh,current=ch,equal=fh==ch)
    functions=load_score_functions(SOURCE/'source_frozen/minimal_scene/research_spec.py')
    data={};summaries={}
    for task in TASKS:
        planned=[r for r in samples if r['task']==task]
        assert len(planned)==1024
        rows=[];records=[];states=collections.Counter()
        for sample in planned:
            sid=sample['sample_id'];ledger_path=SOURCE/'rows'/f'{sid}.json'
            ledger=reader.json(ledger_path) if ledger_path.exists() else None
            state=ledger['state'] if ledger else 'pending';states[state]+=1
            if state!='finished':continue
            assert ledger['sample']==sample
            result=ledger['result'];summary=reader.json(SOURCE/'episodes'/task/sid/'summary.json')
            raw_j=summary['J']
            assert raw_j==result['J']
            assert summary['status']==result['status']==csv_rows[sid]['status']
            assert (csv_rows[sid]['J']=='' if raw_j is None else float(csv_rows[sid]['J'])==raw_j)
            if raw_j is not None:
                assert all(summary[k] is True for k in ('evaluation_complete','numerically_valid','score_valid'))
                compression=summary['max_compression_fraction']
                if task=='lift':expected=functions['lift_score'](summary['R_hold'],compression)
                elif task=='push':expected=functions['push_score'](summary['position_error_m'],summary['fallen'])
                else:
                    if summary['evaluated_depth_m'] is not None:
                        np.testing.assert_allclose(summary['evaluated_depth_m'],min(summary['evaluated_left_depth_m'],summary['evaluated_right_depth_m']),rtol=0,atol=1e-15)
                    expected=functions['insertion_score'](summary['evaluated_depth_m'] or 0.,compression,summary['fully_out'])
                np.testing.assert_allclose(raw_j,expected,rtol=0,atol=1e-12)
            records.append(summary)
            rows.append(dict(sample_id=sid,row_index=sample['row_index'],base_index=sample['base_index'],
                matrix=sample['matrix'],swap_index=sample['swap_index'],
                **dict(zip(sample['columns'],sample['values'])),J=raw_j,original_null=raw_j is None,
                status=summary['status'],failure_reason=summary.get('failure_reason'),recovery_stop_reason=summary.get('recovery_stop_reason'),
                error_kind=summary.get('error_kind'),error=summary.get('error'),
                **{k:summary.get(k) for k in ('R_hold','Q_shape','Q_depth','fully_out','fallen','position_error_m','evaluated_depth_m','max_compression_fraction')}))
        masks=score_masks([r['J'] for r in rows]);valid=~masks['null']
        y=np.array([r['J'] for r in rows if r['J'] is not None])
        dist=dict(task=task,planned=1024,finished=len(rows),pending=states['pending'],
            valid=int(valid.sum()),J_zero=int(masks['zero'].sum()),J_one=int(masks['one'].sum()),
            J_partial=int(masks['partial'].sum()),J_null=int(masks['null'].sum()),
            endpoint_fraction_among_valid=float((masks['zero'].sum()+masks['one'].sum())/valid.sum()),
            quantiles_valid=dict(zip(('min','q25','median','q75','max'),np.quantile(y,[0,.25,.5,.75,1]).tolist())),
            near_zero_le_0_05_valid=int(sum(y<=.05)),near_one_ge_0_95_valid=int(sum(y>=.95)),
            null_status_counts=dict(collections.Counter(r['status'] for r in rows if r['original_null'])),
            null_primary_cause_counts=dict(collections.Counter(
                'numerical_invalid' if r['status']=='numerical_invalid' else r['recovery_stop_reason'] or r['failure_reason'] or r['error_kind'] or r['status']
                for r in rows if r['original_null'])),
            zero_status_counts=dict(collections.Counter(r['status'] for r in rows if r['J']==0)),
            zero_physical_failure_reasons=dict(collections.Counter(r['failure_reason'] or r['status'] for r in rows if r['J']==0)),
            valid_shape_plateau_count=sum(r.get('Q_shape')==1 for r in records if r['J'] is not None) if task!='push' else None,
            zero_cause_counts={})
        if task=='lift':
            dist['zero_cause_counts']=dict(R_hold_zero=sum(r['J']==0 and r['R_hold']==0 for r in records))
            dist['partial_score_components']=[dict(sample_id=row['sample_id'],J=row['J'],R_hold=row['R_hold'],Q_shape=row['Q_shape']) for row in rows if row['J'] is not None and 0<row['J']<1]
        elif task=='push':
            dist['zero_cause_counts']=dict(fallen_true=sum(r['J']==0 and r.get('fallen') is True for r in records))
        else:
            dist['zero_cause_counts']=dict(fully_out_true=sum(r['J']==0 and r['fully_out'] for r in records),
                not_fully_out_and_depth_nonpositive=sum(r['J']==0 and not r['fully_out'] and (r['evaluated_depth_m'] or 0.)<=0 for r in records),
                zero_depth_missing_fallback=sum(r['J']==0 and r['evaluated_depth_m'] is None for r in records))
            dist['partial_score_components']=[dict(sample_id=row['sample_id'],J=row['J'],Q_depth=row['Q_depth'],Q_shape=row['Q_shape'],depth_m=row['evaluated_depth_m']) for row in rows if row['J'] is not None and 0<row['J']<1]
        assert dist['valid']+dist['J_null']==len(rows)
        assert dist['J_zero']+dist['J_one']+dist['J_partial']==dist['valid']
        assert all(r['row_index']<1024 for r in rows)
        bounds=np.array(design[task]['bounds']);columns=design[task]['columns']
        x=np.array([[r[k] for k in columns] for r in rows])
        assert np.all((x>=bounds[:,0])&(x<=bounds[:,1]))
        data[task]=dict(rows=rows,x=x,columns=columns,bounds=bounds,masks=masks,distribution=dist)
        summaries[task]=dist
        write_csv(f'{task}_raw_inputs_scores.csv',rows)
    return data,summaries,source_versions


LABELS={
    'mass_kg':'Mass [g]','keff_N_mm':r'Target $k_{eff}$ [N/mm]','mu_table':r'Table friction $\mu$ [-]',
    'grip_force_N':'Bilateral contact-normal force [N]','height_ratio':'Height [H ratio]',
    'acceleration_m_s2':r'Lift acceleration [m/s$^2$]','speed_m_s':'Push speed [m/s]',
    'lateral_offset_ratio':'Lateral offset [W ratio]','tilt_deg':'Insertion tilt [deg]',
}


def plots(data):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.colors import Normalize
    plt.rcParams.update({'font.size':10,'axes.titlesize':11,'axes.labelsize':10,'axes.spines.top':False,'axes.spines.right':False})
    pca_meta={}
    for task,item in data.items():
        x=item['x'];masks=item['masks'];dist=item['distribution']
        y=np.array([np.nan if r['J'] is None else r['J'] for r in item['rows']])
        fig=plt.figure(figsize=(16,9))
        outer=fig.add_gridspec(2,3,left=.065,right=.985,bottom=.095,top=.87,hspace=.47,wspace=.25)
        for j,column in enumerate(item['columns']):
            inner=outer[j//3,j%3].subgridspec(2,1,height_ratios=[7,1],hspace=.04)
            ax=fig.add_subplot(inner[0]);strip=fig.add_subplot(inner[1],sharex=ax)
            scale=1000 if column=='mass_kg' else 1
            values=x[:,j]*scale
            for kind,color,size in [('zero','#345995',12),('one','#188977',12),('partial','#d97706',22)]:
                select=masks[kind]
                ax.scatter(values[select],y[select],s=size,c=color,alpha=.6 if kind!='partial' else .85,
                    edgecolors='none',rasterized=True)
            ax.set_ylim(-.025,1.025);ax.set_yticks(np.linspace(0,1,6))
            ax.set_ylabel('Original J');ax.grid(alpha=.15);ax.tick_params(axis='x',labelbottom=False)
            ax.set_title(column)
            low,high=item['bounds'][j]*scale;margin=.025*(high-low)
            ax.set_xlim(low-margin,high+margin)
            strip.set_facecolor('#f2f2f2');strip.set_ylim(-1,1)
            strip.set_yticks([0]);strip.set_yticklabels(['null'],color='#666666',fontsize=9)
            strip.tick_params(axis='y',length=0)
            strip.scatter(values[masks['null']],np.zeros(masks['null'].sum()),marker='x',s=15,c='#777777',alpha=.5,linewidths=.7)
            strip.set_xlabel(LABELS[column])
            if not masks['null'].any():strip.text(.5,.5,'no null rows',transform=strip.transAxes,ha='center',va='center',color='#999999',fontsize=8)
        legend=[Line2D([],[],marker='o',linestyle='',color=c,label=label,markersize=5)
            for c,label in [('#345995','Observed J = 0'),('#d97706','Observed 0 < J < 1'),('#188977','Observed J = 1')]]
        legend.append(Line2D([],[],marker='x',linestyle='',color='#777777',label='Original J = null (separate strip)',markersize=5))
        fig.legend(handles=legend,loc='upper center',bbox_to_anchor=(.5,.94),ncol=4,frameon=False)
        fig.suptitle(f'{task.title()} | frozen Saltelli inputs vs original J | finished {len(x)} / 1024; valid {dist["valid"]}, null {dist["J_null"]}, pending {dist["pending"]}',y=.985,fontsize=14)
        fig.text(.5,.02,'Original scores only. Null strip has no numeric J coordinate. No jitter, smoothing, fitting or predictions; overlapping points may conceal repeated samples.',ha='center',fontsize=9,color='#555555')
        with (OUT/f'{task}_feature_vs_J.png').open('xb') as f:fig.savefig(f,format='png',dpi=180,facecolor='white')
        plt.close(fig)
        pc,meta=pca_projection(x,item['bounds'])
        meta.update(task=task,n=len(x),valid_J=dist['valid'],null_J=dist['J_null'],pending_excluded=dist['pending'],
            columns=item['columns'],approved_bounds=item['bounds'].tolist(),null_rows_included_in_PCA=True)
        pca_meta[task]=meta
        write_csv(f'{task}_pca_coordinates.csv',[dict(sample_id=r['sample_id'],PC1=float(pc[i,0]),PC2=float(pc[i,1]),J=r['J'],original_null=r['original_null']) for i,r in enumerate(item['rows'])])
        fig,ax=plt.subplots(figsize=(8,6))
        valid=~masks['null']
        points=ax.scatter(pc[valid,0],pc[valid,1],c=y[valid],cmap='viridis',norm=Normalize(0,1),s=19,alpha=.85,linewidths=.15,edgecolors='#333333')
        if masks['null'].any():ax.scatter(pc[masks['null'],0],pc[masks['null'],1],marker='x',c='#777777',s=27,linewidths=.8,alpha=.75,label=f'Original J = null (n={dist["J_null"]})')
        ratios=meta['explained_variance_ratio']
        ax.set_xlabel(f'PC1 ({ratios[0]*100:.2f}% input variance)')
        ax.set_ylabel(f'PC2 ({ratios[1]*100:.2f}% input variance)')
        ax.set_title(f'{task.title()} | PCA of six normalized inputs\nfinished n={len(x)}; PC1+PC2={sum(ratios[:2])*100:.2f}%')
        cbar=fig.colorbar(points,ax=ax,pad=.025);cbar.set_label('Original observed J');cbar.set_ticks([0,.25,.5,.75,1])
        ax.grid(alpha=.16)
        if masks['null'].any():ax.legend(loc='best',framealpha=.9,fontsize=9)
        fig.text(.5,.025,'PCA uses X only (including completed null rows); no J input. Pending rows excluded. No imputation or predictions.',ha='center',fontsize=8)
        fig.tight_layout(rect=[0,.05,1,1])
        with (OUT/f'{task}_pca_2d.png').open('xb') as f:fig.savefig(f,format='png',dpi=180,facecolor='white')
        plt.close(fig)
    return pca_meta,matplotlib.__version__


def main():
    if (OUT/'score_distribution.json').exists():raise FileExistsError('Outputs already exist; never overwrite')
    reader=Reader()
    # Reference earlier work without merging its rows or running its models.
    for path in (A_REPORT:=ROOT/'analysis/a1_a4_20261117T103914Z/REPORT.md',
                 ROOT/'analysis/b1_b5_20261117T112513Z/REPORT.md',
                 ROOT/'analysis/ab_followup_20261118T062457Z/REPORT.md',
                 ROOT/'validation/ab_independent_20261117T130603Z/REPORT.md'):
        reader.read(path)
    protected={}
    for folder in (ROOT/'analysis/a1_a4_20261117T103914Z',ROOT/'analysis/b1_b5_20261117T112513Z'):
        for p in folder.iterdir():
            if p.is_file():reader.read(p);protected[str(p.relative_to(ROOT))]=reader.files[str(p.relative_to(ROOT))]
    data,distribution,versions=read_data(reader)
    pca,matplotlib_version=plots(data)
    write_json('score_distribution.json',distribution)
    write_csv('score_distribution.csv',[{k:d[k] for k in ('task','planned','finished','pending','valid','J_zero','J_one','J_partial','J_null','endpoint_fraction_among_valid')} for d in distribution.values()])
    write_json('pca_metadata.json',pca)
    reader.verify()
    write_json('provenance.json',dict(source_collection=str(SOURCE.relative_to(ROOT)),consumed_files=reader.files,
        files_unchanged=len(reader.files),score_source_versions=versions,A_B_top_level_files_protected=len(protected),
        reconstructed_original_valid_scores=sum(d['valid'] for d in distribution.values()),
        python=sys.version,numpy=np.__version__,matplotlib=matplotlib_version,
        plotting_packages='local plot_packages only; existing simulation venv unchanged',
        original_nulls_not_imputed=True,Insertion_pending_not_read_as_observations=True,
        no_simulations=True,no_training_or_predictions=True))
    assert 'mujoco' not in sys.modules
    print(json.dumps(dict(distribution=distribution,pca_explained_variance={t:m['explained_variance_ratio'] for t,m in pca.items()}),indent=2))


if __name__=='__main__':main()
