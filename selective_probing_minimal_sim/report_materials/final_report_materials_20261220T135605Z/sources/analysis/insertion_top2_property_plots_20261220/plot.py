"""Original Insertion J, top-two Sobol properties and action comparisons."""
import os,sys,csv,json,hashlib
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
os.environ['MPLCONFIGDIR']=str(OUT/'plot_cache')
sys.path.insert(0,str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
DATA=ROOT/'analysis/insertion_plots_20261220/plot_data.csv'
SOBOL=ROOT/'analysis/insertion_slot098_20261218/sobol_indices.csv'
rows=list(csv.DictReader(DATA.open()));indices=list(csv.DictReader(SOBOL.open()))
props=sorted([r for r in indices if r['variable'] in ['mass_kg','keff_N_mm','mu_table']],key=lambda r:float(r['ST']),reverse=True)[:2]
assert [r['variable'] for r in props]==['mass_kg','keff_N_mm']
X={key:np.array([float(r[key]) for r in rows]) for key in ['mass_kg','keff_N_mm','grip_force_N','height_ratio','tilt_deg']}
X['mass_kg']*=1000
J=np.array([float(r['J']) if r['J'] else np.nan for r in rows]);valid=np.isfinite(J);null=~valid
labels={'mass_kg':'Mass m [g]','keff_N_mm':'Effective stiffness [N/mm]','grip_force_N':'Grip normal-force sum [N]','height_ratio':'Grasp height h/H [-]','tilt_deg':'Tilt [deg]'}
actions=['grip_force_N','height_ratio','tilt_deg'];bounds=[(3,6),(.5,.9),(-15,15)]
# Paint zero first so rare positive scores remain visible at overlapping Saltelli coordinates.
def scatter(ax,x,y,mask):
    zero=mask&valid&(J==0);positive=mask&valid&(J>0);missing=mask&null
    for pick,size,z in [(zero,16,1),(positive,34,3)]:
        ax.scatter(x[pick],y[pick],c=J[pick],norm=Normalize(0,1),cmap='viridis',s=size,alpha=.85,edgecolors='none',zorder=z)
    ax.scatter(x[missing],y[missing],marker='x',color='.55',s=19,linewidths=.8,zorder=2)
    ax.grid(alpha=.15)
    return f'n={mask.sum()}, valid={(mask&valid).sum()}, null={missing.sum()}, J>0={positive.sum()}'
sm=plt.cm.ScalarMappable(norm=Normalize(0,1),cmap='viridis')
fig,axes=plt.subplots(2,3,figsize=(15,9),layout='constrained')
for i,prop in enumerate(['mass_kg','keff_N_mm']):
    for k,action in enumerate(actions):
        ax=axes[i,k];scatter(ax,X[prop],X[action],np.ones(len(rows),bool));ax.set(xlabel=labels[prop],ylabel=labels[action])
fig.colorbar(sm,ax=axes,label='Original observed J',shrink=.8)
fig.suptitle('Insertion | top-two properties vs actions, colored by original J\nGray crosses: original null. Positive scores drawn last; overlapping rows remain possible.')
fig.savefig(OUT/'insertion_top2_properties_vs_actions.png',dpi=180);plt.close(fig)
fig,axes=plt.subplots(3,3,figsize=(15,12),layout='constrained');counts=[]
for i,(action,bound) in enumerate(zip(actions,bounds)):
    edges=np.linspace(*bound,4);bins=np.searchsorted(edges[1:-1],X[action],side='right')
    for k in range(3):
        ax=axes[i,k];mask=bins==k;txt=scatter(ax,X['mass_kg'],X['keff_N_mm'],mask)
        closing=']' if k==2 else ')'
        ax.set(xlabel=labels['mass_kg'],ylabel=labels['keff_N_mm'],xlim=(10,200),ylim=(.3,1),title=f'{labels[action]}: [{edges[k]:.3g}, {edges[k+1]:.3g}{closing}\n{txt}',)
        counts.append(dict(action=action,bin=['low','middle','high'][k],lower=float(edges[k]),upper=float(edges[k+1]),n=int(mask.sum()),valid=int((mask&valid).sum()),null=int((mask&null).sum()),positive=int((mask&valid&(J>0)).sum())))
fig.colorbar(sm,ax=axes,label='Original observed J',shrink=.8)
fig.suptitle('Insertion | Mass vs stiffness, split by action thirds\nOther inputs vary; descriptive observations, not isolated causal effects.')
fig.savefig(OUT/'insertion_mass_stiffness_by_action_bins.png',dpi=180);plt.close(fig)
with (OUT/'action_bin_counts.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=counts[0].keys());w.writeheader();w.writerows(counts)
meta={'data':str(DATA),'source_collection':'data_collection/insertion_saltelli_slot098_20261217','top2_properties':props,'raw_score_counts':dict(total=len(rows),valid=int(valid.sum()),null=int(null.sum()),positive=int((J>0).sum())),'score_policy':'Original valid J only; null gray crosses, never zero-imputed. Sobol ranking source used approved derived null zeros.','ranking_limit':'Mass and stiffness are point-estimate top two; stiffness ST .214731 vs friction .213680 does not imply statistically reliable second place.','plot_limit':'Zero first, positive last; Saltelli projections overlap. Other inputs vary; no causal inference.','files_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [DATA,SOBOL]}}
(OUT/'summary.json').write_text(json.dumps(meta,indent=2)+'\n')
for p in sorted(OUT.glob('*.png')):print(p)
print(json.dumps(counts))
