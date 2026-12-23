"""Descriptive plots of saved Insertion scores; no simulation or imputation."""
import os,sys,json,csv,hashlib
from pathlib import Path
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
SOURCE=ROOT/'data_collection/insertion_saltelli_slot098_20261217'
os.environ['MPLCONFIGDIR']=str(OUT/'plot_cache')
sys.path.insert(0,str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
consumed={}
def read(p):
    b=p.read_bytes();consumed[str(p.relative_to(ROOT))]=hashlib.sha256(b).hexdigest();return b.decode()
manifest=json.loads(read(SOURCE/'design/manifest.json'))['insertion']
design=[json.loads(line) for line in read(SOURCE/'design/samples.jsonl').splitlines()]
ledger={r['sample_id']:r for r in csv.DictReader(read(SOURCE/'results.csv').splitlines())}
rows=[]
for d in design:
    sid=d['sample_id'];r=ledger[sid]
    if r['state']!='finished':continue
    s=json.loads(read(SOURCE/'episodes/insertion'/sid/'summary.json'))
    j=s.get('J');assert (None if r['J']=='' else float(r['J']))==j
    row={k:d.get(k) for k in ['sample_id','base_index','matrix','swap_index']}
    row.update(zip(d['columns'],d['values']))
    row.update(J=j,original_null=j is None,status=s['status'],failure_reason=s.get('failure_reason'),error=s.get('error'))
    rows.append(row)
assert len(rows)==1024 and len({r['sample_id'] for r in rows})==1024
cols=manifest['columns'];X=np.array([[r[k] for k in cols] for r in rows]);bounds=np.array(manifest['bounds'])
assert ((X>=bounds[:,0])&(X<=bounds[:,1])).all()
y=np.array([np.nan if r['J'] is None else r['J'] for r in rows]);valid=np.isfinite(y);null=~valid
assert ((y[valid]>=0)&(y[valid]<=1)).all()
labels=['Mass m [g]','Effective stiffness [N/mm]','Table friction [-]','Grip normal-force sum [N]','Grasp height h/H [-]','Tilt [deg]']
XP=X.copy();XP[:,0]*=1000
fig,axes=plt.subplots(2,3,figsize=(14,8),layout='constrained')
for i,ax in enumerate(axes.flat):
    ax.scatter(XP[valid,i],y[valid],c=y[valid],cmap='viridis',vmin=0,vmax=1,s=14,alpha=.65,edgecolors='none')
    ax.scatter(XP[null,i],np.full(null.sum(),-.075),marker='x',color='.5',s=16,label='Original null (separate strip)')
    ax.axhline(0,color='.7',lw=.6);ax.set(xlabel=labels[i],ylabel='Original J',ylim=(-.13,1.05));ax.grid(alpha=.15)
axes.flat[0].legend(fontsize=7,loc='center right')
fig.suptitle(f'Insertion slot 0.98W | original scores: valid={valid.sum()}, null={null.sum()}\nNull markers below zero are missing scores, not negative J.')
fig.savefig(OUT/'insertion_feature_vs_J.png',dpi=180);plt.close(fig)
pairs=[(3,4),(3,5),(4,5)]
fig,axes=plt.subplots(1,3,figsize=(17,5.4),layout='constrained')
for ax,(i,k) in zip(axes,pairs):
    sc=ax.scatter(X[valid,i],X[valid,k],c=y[valid],cmap='viridis',norm=Normalize(0,1),s=24,alpha=.75,edgecolors='none')
    ax.scatter(X[null,i],X[null,k],color='.5',marker='x',s=24,label='Original null')
    ax.set(xlabel=labels[i],ylabel=labels[k],xlim=bounds[i],ylim=bounds[k]);ax.grid(alpha=.15)
axes[0].legend(fontsize=8)
fig.colorbar(sc,ax=axes,label='Original observed J',shrink=.85)
fig.suptitle('Insertion: action pairs vs original J | other four inputs also vary')
fig.savefig(OUT/'insertion_action_pair_scatter.png',dpi=180);plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(18,6),layout='constrained');stats=[]
for ax,(i,k) in zip(axes,pairs):
    xe=np.linspace(*bounds[i],4);ye=np.linspace(*bounds[k],4)
    ix=np.searchsorted(xe[1:-1],X[:,i],side='right');iy=np.searchsorted(ye[1:-1],X[:,k],side='right')
    means=np.full((3,3),np.nan)
    for b in range(3):
        for a in range(3):
            pick=(ix==a)&(iy==b);nv=int((pick&valid).sum());nn=int((pick&null).sum());mean=float(y[pick&valid].mean()) if nv else None
            means[b,a]=np.nan if mean is None else mean
            stats.append(dict(x=cols[i],y=cols[k],x_low=xe[a],x_high=xe[a+1],y_low=ye[b],y_high=ye[b+1],n_total=int(pick.sum()),n_valid=nv,n_null=nn,mean_valid_J=mean,small_valid_n=nv<30))
            txt=f'J={mean:.3f}' if mean is not None else 'No valid J'
            txt+=f'\nvalid={nv}\nnull={nn}'
            if nv<30:txt+='\nSMALL n'
            ax.text((xe[a]+xe[a+1])/2,(ye[b]+ye[b+1])/2,txt,ha='center',va='center',fontsize=9,color='white' if mean is not None and mean<.5 else 'black')
    mesh=ax.pcolormesh(xe,ye,means,cmap='viridis',vmin=0,vmax=1,edgecolors='white',linewidth=1.5)
    ax.set(xlabel=labels[i],ylabel=labels[k],xticks=xe,yticks=ye)
    ax.tick_params(axis='x',rotation=25)
fig.colorbar(mesh,ax=axes,label='Mean original valid J (null excluded)',shrink=.85)
fig.suptitle('Insertion: approved-range thirds | original null kept separate\nCounts are Saltelli rows, not independent blocks; other inputs vary.')
fig.savefig(OUT/'insertion_action_pair_heatmap.png',dpi=180);plt.close(fig)
for name,data in [('plot_data.csv',rows),('heatmap_cells.csv',stats)]:
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0].keys());w.writeheader();w.writerows(data)
summary=dict(source=str(SOURCE),n=len(rows),valid=int(valid.sum()),null=int(null.sum()),zero=int((y==0).sum()),one=int((y==1).sum()),partial=int(((y>0)&(y<1)).sum()),heatmap_policy='Original valid J only; null excluded, counted separately; no null-to-zero',bins='Equal-width approved-range thirds, left closed/right open except final maximum included',limits='Descriptive Saltelli rows; overlap possible. No causal isolation, smoothing, prediction or imputation.',matplotlib=matplotlib.__version__,source_sha256=consumed)
for rel,sha in consumed.items():assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==sha
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='source_sha256'},indent=2))
print('PNG files:')
for p in sorted(OUT.glob('*.png')):print(p)
