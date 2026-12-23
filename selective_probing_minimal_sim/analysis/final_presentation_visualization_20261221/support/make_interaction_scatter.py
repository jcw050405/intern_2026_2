"""Observed two-input interactions from final Lift and corrected Push data."""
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
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
meta=json.loads((OUT/'support/pca_analysis.json').read_text())
settings={'lift':('mass_kg','grip_force_N',1000,'Mass m [g]','Grip normal force sum F [N]'), 'push':('height_ratio','lateral_offset_ratio',1,'Contact height h/H [-]','Lateral offset / W [-]')}
results={}
for task,(xcol,ycol,scale,xlabel,ylabel) in settings.items():
    dest=OUT/f'{task}_interaction_scatter.png'
    if dest.exists():raise FileExistsError(dest)
    datafile=OUT/'support'/f'{task}_pca_coordinates.npz'
    with np.load(datafile,allow_pickle=False) as z:
        physical=z['physical'];cols=z['columns'].tolist();J=z['raw_J'];ids=z['sample_id'].tolist();bounds=z['bounds']
    source=Path(meta[task]['source']);rawfile=source/'results.csv';rawbytes=rawfile.read_bytes()
    ledger={r['sample_id']:r for r in csv.DictReader(rawbytes.decode().splitlines())}
    assert len(ids)==len(set(ids))==len(ledger)==1024
    np.testing.assert_array_equal(J,[float(ledger[s]['J']) if ledger[s]['J'] else np.nan for s in ids])
    valid=np.isfinite(J);null=~valid;xi=cols.index(xcol);yi=cols.index(ycol)
    x=physical[:,xi]*scale;y=physical[:,yi]
    fig,ax=plt.subplots(figsize=(8.5,6.6))
    # Keep the historical interaction-scatter style and render rare positive J last.
    for mask in [valid&(J==0),valid&(J>0)]:
        ax.scatter(x[mask],y[mask],c=J[mask],norm=Normalize(0,1),cmap='viridis',s=25,alpha=.85,edgecolors='none')
    ax.scatter(x[null],y[null],marker='x',c='#777777',s=29,linewidths=1.1,label=f'Original J=null (n={null.sum()})')
    ax.legend(loc='upper left',fontsize=9)
    ax.set(xlabel=xlabel,ylabel=ylabel,xlim=bounds[xi]*scale,ylim=bounds[yi],title=f'{task.title()} | observed two-input interaction\n1024 completed rows; valid J={valid.sum()}, original null={null.sum()}')
    ax.grid(alpha=.18)
    fig.colorbar(plt.cm.ScalarMappable(norm=Normalize(0,1),cmap='viridis'),ax=ax,label='Original observed J',ticks=[0,.25,.5,.75,1])
    fig.subplots_adjust(left=.13,right=.9,bottom=.17,top=.87)
    version='Final Lift: F=0.3–6 N; compression margin=0.' if task=='lift' else 'Final Push: horizontal EE; fixed 8 mm rise; v=0.05–2 m/s.'
    fig.text(.5,.055,version,ha='center',fontsize=9)
    fig.text(.5,.023,'Other four inputs vary; no isolated causal effect. Gray crosses are missing J, never imputed zero.',ha='center',fontsize=8)
    fig.savefig(dest,dpi=300);plt.close(fig)
    with Image.open(dest) as im:
        assert min(im.info['dpi'])>=299.99
        size=list(im.size);im.verify()
    assert rawfile.read_bytes()==rawbytes
    results[task]=dict(source=str(source),input_rows=1024,valid=int(valid.sum()),original_null=int(null.sum()),x=xlabel,y=ylabel,color='Original J, viridis [0,1]',null_policy='Gray crosses, no zero imputation',dpi=300,size=size,output=str(dest),source_results_sha256=hashlib.sha256(rawbytes).hexdigest(),output_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    print(dest)
(OUT/'support/interaction_scatter_analysis.json').write_text(json.dumps(results,indent=2)+'\n')
