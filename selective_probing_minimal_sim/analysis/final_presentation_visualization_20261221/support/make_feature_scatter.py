"""Plot final Lift/Push physical inputs against original measured J."""
import os,sys,json,csv,hashlib
from pathlib import Path
import numpy as np
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[1]
os.environ['MPLCONFIGDIR']=str(OUT/'support/plot_cache')
sys.path.insert(0,str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from PIL import Image
plt.rcParams.update({'font.size':10,'axes.titlesize':11,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'axes.spines.top':False,'axes.spines.right':False})
LABELS={'mass_kg':'Mass m [g]','keff_N_mm':'Target stiffness [N/mm]','mu_table':'Table friction [-]','grip_force_N':'Grip normal force sum [N]','acceleration_m_s2':'Lift acceleration [m/s²]','speed_m_s':'Push velocity (command) [m/s]','lateral_offset_ratio':'Lateral offset / W [-]'}
meta=json.loads((OUT/'support/pca_analysis.json').read_text());summaries={}
for task in ['lift','push']:
    dest=OUT/f'{task}_feature_vs_J_scatter.png'
    if dest.exists():raise FileExistsError(dest)
    datafile=OUT/'support'/f'{task}_pca_coordinates.npz'
    with np.load(datafile,allow_pickle=False) as z:
        X=z['physical'].copy();J=z['raw_J'].copy();ids=z['sample_id'].tolist();cols=z['columns'].tolist();bounds=z['bounds'].copy()
    source=Path(meta[task]['source']);rawfile=source/'results.csv'
    rawbytes=rawfile.read_bytes();original={r['sample_id']:r for r in csv.DictReader(rawbytes.decode().splitlines())}
    assert len(ids)==len(set(ids))==len(original)==1024
    expected=np.array([float(original[s]['J']) if original[s]['J'] else np.nan for s in ids])
    np.testing.assert_array_equal(J,expected)
    assert all(original[s]['state']=='finished' for s in ids)
    valid=np.isfinite(J);null=~valid;X[:,0]*=1000;bounds[0]*=1000
    fig,axes=plt.subplots(2,3,figsize=(12,7.5))
    for k,ax in enumerate(axes.flat):
        for mask in [valid&(J==0),valid&(J>0)]:
            ax.scatter(X[mask,k],J[mask],c=J[mask],cmap='viridis',norm=Normalize(0,1),s=15,alpha=.7,edgecolors='none')
        ax.scatter(X[null,k],np.full(null.sum(),-.09),marker='x',c='#777777',s=19,linewidths=.8,label='Original null (separate strip)')
        ax.axhline(-.04,color='.75',lw=.7,ls='--')
        label=('Grasp height h/H [-]' if task=='lift' else 'Contact height h/H [-]') if cols[k]=='height_ratio' else LABELS[cols[k]]
        ax.set(xlabel=label,ylabel='Original observed J',xlim=bounds[k],ylim=(-.145,1.045),yticks=[0,.25,.5,.75,1]);ax.grid(alpha=.15)
    axes.flat[0].legend(loc='upper center',bbox_to_anchor=(.5,1.23),frameon=False,fontsize=8)
    fig.suptitle(f'{task.title()} | six physical inputs vs original J\n1024 completed rows; valid J={valid.sum()}, original null={null.sum()}',fontsize=13,y=.98)
    fig.subplots_adjust(left=.07,right=.90,bottom=.14,top=.84,hspace=.36,wspace=.28)
    cax=fig.add_axes([.925,.18,.014,.62]);fig.colorbar(plt.cm.ScalarMappable(norm=Normalize(0,1),cmap='viridis'),cax=cax,label='Original observed J',ticks=[0,.25,.5,.75,1])
    version='Final Lift: force 0.3–6 N; compression margin 0.' if task=='lift' else 'Final Push: horizontal EE; fixed 8 mm rise; command velocity 0.05–2 m/s.'
    fig.text(.5,.055,version,ha='center',fontsize=9)
    fig.text(.5,.025,'Gray crosses below zero denote missing J, not negative/zero scores. Other inputs vary; no fitting or MLP predictions.',ha='center',fontsize=8)
    fig.savefig(dest,dpi=300);plt.close(fig)
    with Image.open(dest) as im:
        assert min(im.info['dpi'])>=299.99
        size=list(im.size);im.verify()
    assert rawfile.read_bytes()==rawbytes
    summaries[task]=dict(source=str(source),rows=1024,valid=int(valid.sum()),original_null=int(null.sum()),score_policy='Original J only; null shown below zero in a separate strip, never imputed',columns=cols,units='Mass plotted in g; all other variables retain original physical units',PNG=str(dest),size=size,dpi=300,source_results_sha256=hashlib.sha256(rawbytes).hexdigest(),reused_data_sha256=hashlib.sha256(datafile.read_bytes()).hexdigest(),PNG_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    print(dest,flush=True)
(OUT/'support/scatter_analysis.json').write_text(json.dumps(summaries,indent=2)+'\n')
