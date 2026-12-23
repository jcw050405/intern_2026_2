"""Final 1024-row input-only PCA/KPCA. Never loads models or executes physics."""
import ast,csv,hashlib,json,os,sys
from pathlib import Path
import numpy as np
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[1]
os.environ['MPLCONFIGDIR']=str(OUT/'support/plot_cache')
sys.path.insert(0,str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
plt.rcParams.update({'font.size':10,'axes.titlesize':11,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'figure.titlesize':13,'axes.spines.top':False,'axes.spines.right':False})
SOURCES={'lift':'analysis/lift_push_final_20261122T112342Z/lift_main','push':'data_collection/push_saltelli_compensation8_20261208','insertion':'data_collection/insertion_saltelli_slot098_20261217'}
LABELS={'mass_kg':('Mass','kg'),'keff_N_mm':('Target stiffness','N/mm'),'mu_table':('Table friction','dimensionless'),'grip_force_N':('Grip normal force sum','N'),'height_ratio':('Grasp height','H'),'acceleration_m_s2':('Lift acceleration','m/s²'),'speed_m_s':('Push velocity (command)','m/s'),'lateral_offset_ratio':('Lateral offset','W'),'tilt_deg':('Tilt angle','deg')}
files={}
def read(p):
 b=p.read_bytes();files[str(p)]=hashlib.sha256(b).hexdigest();return b.decode()
def js(p):return json.loads(read(p))
# Reuse precisely the existing linear PCA function, without importing its module's output/cache globals.
pca_src=ROOT/'analysis/task_score_visualization_20261121T061936Z/visualize_scores.py'
tree=ast.parse(read(pca_src));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pca_projection')
namespace={'np':np};exec(compile(ast.Module(body=[node],type_ignores=[]),str(pca_src),'exec'),namespace);pca_projection=namespace['pca_projection']
# RBF double-centering/eigenvalue-scaled embedding and median heuristic follow this original.
read(ROOT/'analysis/desktop_redesign_20261206T043651Z/offline_audit.py')
metadata={};allrows=[]
for task,rel in SOURCES.items():
 source=ROOT/rel;design=js(source/'design/manifest.json');entries=[json.loads(l) for l in read(source/'design/samples.jsonl').splitlines() if json.loads(l)['task']==task]
 ledger={r['sample_id']:r for r in csv.DictReader(read(source/'results.csv').splitlines())}
 completed=[d for d in entries if ledger[d['sample_id']]['state']=='finished']
 assert len(entries)==len(completed)==1024
 cols=completed[0]['columns'];bounds=np.array(design.get(task,design)['bounds'],dtype=float)
 physical=np.array([d['values'] for d in completed]);raw=np.array([float(ledger[d['sample_id']]['J']) if ledger[d['sample_id']]['J'] else np.nan for d in completed]);valid=np.isfinite(raw);null=~valid
 for d,j in zip(completed,raw):
  r=js(source/'rows'/f"{d['sample_id']}.json");assert r['sample']==d and r['state']=='finished';assert (r['result']['J'] is None) if np.isnan(j) else r['result']['J']==j
 pc,linear=pca_projection(physical,bounds);ratios=linear['explained_variance_ratio'];x=(physical-bounds[:,0])/(bounds[:,1]-bounds[:,0])
 fig,ax=plt.subplots(figsize=(8,6))
 # Retain historical viridis 0-1 and gray null crosses; paint rare positives last at identical projected coordinates.
 for pick in [valid&(raw==0),valid&(raw>0)]:ax.scatter(pc[pick,0],pc[pick,1],c=raw[pick],cmap='viridis',norm=Normalize(0,1),s=19,alpha=.85,linewidths=.15,edgecolors='#333333')
 ax.scatter(pc[null,0],pc[null,1],marker='x',c='#777777',s=27,linewidths=.8,alpha=.75,label=f'Original J = null (n={null.sum()})')
 ax.set(xlabel=f'PC1 ({ratios[0]*100:.2f}% explained variance)',ylabel=f'PC2 ({ratios[1]*100:.2f}% explained variance)',title=f'{task.title()} | PCA of six normalized inputs\nfinished n={len(x)}; PC1+PC2={sum(ratios[:2])*100:.2f}%')
 ax.grid(alpha=.18);ax.legend(loc='best',fontsize=8)
 color=plt.cm.ScalarMappable(norm=Normalize(0,1),cmap='viridis');fig.colorbar(color,ax=ax,label='Original observed J',ticks=[0,.25,.5,.75,1])
 fig.subplots_adjust(left=.13,right=.88,bottom=.18,top=.86)
 fig.text(.5,.047,f'Final {task.title()} Saltelli: 1024 completed rows; valid J={valid.sum()}, original null={null.sum()}.',ha='center',fontsize=8)
 fig.text(.5,.022,'PCA uses six approved-range [0,1] inputs, including null rows; J is color only. No imputation or MLP.',ha='center',fontsize=8)
 fig.savefig(OUT/f'{task}_linear_pca.png',dpi=300);plt.close(fig)
 gram=x@x.T;norm=np.sum(x*x,axis=1);dist2=np.maximum(0.,norm[:,None]+norm-2*gram);median=float(np.median(dist2[np.triu_indices(len(x),1)]));gamma=1./median
 kernel=np.exp(-gamma*dist2);centered=kernel-kernel.mean(0)-kernel.mean(1)[:,None]+kernel.mean();values,vectors=np.linalg.eigh(centered);order=np.argsort(values)[::-1];values=values[order];vectors=vectors[:,order[:2]]
 assert values[1]>0
 for vector in vectors.T:vector*=1. if vector[np.argmax(np.abs(vector))]>=0 else -1.
 coordinates=vectors*np.sqrt(values[:2]);xx=(coordinates[:,0].min(),coordinates[:,0].max());yy=(coordinates[:,1].min(),coordinates[:,1].max());dx=.05*(xx[1]-xx[0]);dy=.05*(yy[1]-yy[0])
 fig,axes=plt.subplots(2,3,figsize=(10.5,6.4),layout='constrained')
 for i,ax in enumerate(axes.flat):
  label,unit=LABELS[cols[i]]
  if cols[i]=='height_ratio' and task=='push':label='Contact height'
  sc=ax.scatter(coordinates[:,0],coordinates[:,1],c=physical[:,i],cmap='cividis',s=8,norm=Normalize(*bounds[i]),rasterized=False)
  ax.set(title=label,xlabel='Component 1',ylabel='Component 2',xlim=(xx[0]-dx,xx[1]+dx),ylim=(yy[0]-dy,yy[1]+dy));ax.set_aspect('equal',adjustable='box')
  cb=fig.colorbar(sc,ax=ax,shrink=.85);cb.set_label(f'[{unit}]',fontsize=8);cb.ax.tick_params(labelsize=8)
 fig.suptitle(f'{task.title()} · RBF Kernel PCA by property (top) and action (bottom)\n1024 completed inputs; one shared embedding; gamma={gamma:.6f}',fontsize=12)
 fig.savefig(OUT/f'{task}_rbf_kernel_pca.png',dpi=300);plt.close(fig)
 np.savez_compressed(OUT/'support'/f'{task}_pca_coordinates.npz',sample_id=np.array([d['sample_id'] for d in completed]),physical=physical,normalized=x,columns=np.array(cols),bounds=bounds,raw_J=raw,original_null=null,linear_pca=pc,rbf_kernel_pca=coordinates)
 metadata[task]=dict(source=str(source),rows=len(x),valid=int(valid.sum()),null=int(null.sum()),columns=cols,bounds=bounds.tolist(),design_seed=completed[0]['seed'],linear=linear,kpca=dict(kernel='RBF exp(-gamma * squared Euclidean distance)',gamma=gamma,gamma_rule='1 / median off-diagonal pairwise squared distance; historical 1x median-heuristic panel',median_pairwise_squared_distance=median,normalization='approved physical bounds to [0,1], no variance standardization',centering='K - column_mean - row_mean + grand_mean',coordinates='largest two eigenvectors multiplied by square roots of eigenvalues',dimensions=2,fit_count=1,kernel_eigenvalue_share=(values[:2]/values[values>0].sum()).tolist(),note='Kernel eigenvalue share is not original-input explained variance; not displayed as linear explained variance'),original_null_policy='valid inputs included in PCA; gray x for raw-null J in linear plot, no zero imputation',dpi=300)
 print(task,'PC1+2',sum(ratios[:2])*100,'gamma',gamma,flush=True)
for p,h in files.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
(OUT/'support/pca_analysis.json').write_text(json.dumps(metadata,indent=2)+'\n');(OUT/'support/pca_source_hashes.json').write_text(json.dumps(files,indent=2)+'\n')
print('Saved 6 PNG files',flush=True)
