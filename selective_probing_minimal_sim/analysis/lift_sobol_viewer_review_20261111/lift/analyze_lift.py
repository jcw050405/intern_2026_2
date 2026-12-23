"""Read-only Jansen total-order analysis of frozen Lift Saltelli blocks.
Writes new analysis artifacts only. No MuJoCo or simulator imports.
Run from project root with the simulation venv Python -B.
"""
from pathlib import Path
import csv, hashlib, json, platform, shutil
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'data_collection/saltelli_main_20261109T151700Z'
OUT=Path(__file__).resolve().parent
SEED=20261111
RESAMPLES=20000
hashes={}
def read(rel):
    p=SOURCE/rel; b=p.read_bytes(); hashes[str(rel)]=hashlib.sha256(b).hexdigest(); return json.loads(b)
manifest=read('collection_manifest.json'); design=read('design/manifest.json')
assert (design['N'],design['D'],design['calc_second_order'])==(128,6,False)
samples_path=SOURCE/'design/samples.jsonl'
hashes['design/samples.jsonl']=hashlib.sha256(samples_path.read_bytes()).hexdigest()
assert hashes['design/samples.jsonl']==design['samples_sha256']
all_samples=[json.loads(s) for s in samples_path.read_text().splitlines()]
rows=[r for r in all_samples if r['task']=='lift']; assert len(rows)==1024
npzpath=SOURCE/'design/lift.npz'; hashes['design/lift.npz']=hashlib.sha256(npzpath.read_bytes()).hexdigest()
assert hashes['design/lift.npz']==design['lift']['npz_sha256']
with np.load(npzpath,allow_pickle=False) as z:
    au,bu,abu,x,columns=[z[k].copy() for k in ['A_unit','B_unit','AB_unit','X','columns']]
assert x.shape==(1024,6) and np.array_equal(columns,rows[0]['columns'])
bounds=np.array(design['lift']['bounds']); y=[]; export=[]
results=list(csv.DictReader((SOURCE/'results.csv').open())); results={r['sample_id']:r for r in results}
for index,r in enumerate(rows):
    i,j=divmod(index,8); sid=f'lift_{index:04d}'
    assert r['sample_id']==sid and r['row_index']==index and r['base_index']==i
    assert r['matrix']==('A' if j==0 else 'B' if j==7 else 'AB')
    assert r['swap_index']==(j-1 if 1<=j<=6 else None)
    u=au[i].copy() if j<7 else bu[i].copy()
    if 1<=j<=6:
        u[j-1]=bu[i,j-1]; assert np.array_equal(u,abu[i,j-1])
    assert np.array_equal(u,r['normalized'])
    assert np.allclose(bounds[:,0]+u*np.diff(bounds,axis=1).ravel(),r['values'],rtol=0,atol=1e-15)
    assert np.array_equal(x[index],r['values'])
    ledger=read(f'rows/{sid}.json'); result=ledger['result']
    receipt=read(f'worker_results/{sid}.json')
    cfg=read(f'inputs/{sid}.json')
    ep=Path('episodes/lift')/sid
    action=read(ep/'action.json'); summary=read(ep/'summary.json'); marker=read(ep/'episode_complete.json')
    assert ledger['sample']==receipt['sample']==r and ledger['state']=='finished'
    assert receipt['source_fingerprints']==manifest['source_fingerprints']
    assert ledger['valid_score_row'] is True
    assert all(result[k] is True for k in ['numerically_valid','evaluation_complete','score_valid','input_verified'])
    assert result['status'] in ['completed','completed_physical_failure']
    assert all(summary[k] is True for k in ['numerically_valid','evaluation_complete','score_valid'])
    score=result['J']; assert isinstance(score,(int,float)) and np.isfinite(score) and 0<=score<=1
    assert summary['J']==receipt['result']['J']==score==float(results[sid]['J'])
    assert marker['sample_id']==sid and marker['task']=='lift' and marker['status']==result['status']
    assert marker['files']['summary.json']['sha256']==hashes[str(ep/'summary.json')]
    for name,value in zip(r['columns'][:3],r['values'][:3]): assert cfg['properties'][name]==value
    for name,value in zip(r['columns'][3:],r['values'][3:]):
        assert cfg['actions']['lift'][name]==action['action'][name]==value
    y.append(score)
    export.append(dict(sample_id=sid,row_index=index,base_index=i,matrix=r['matrix'],swap_index=r['swap_index'],
        **dict(zip(r['columns'],r['values'])),J=score,status=result['status'],
        actual_keff_N_mm=result['calibrated_keff_N_mm'],actual_mass_kg=result['actual_mass_kg'],
        actual_mu_table=result['actual_mu_table'],episode_path=str(SOURCE/ep)))
y=np.asarray(y); blocks=y.reshape(128,8); a=blocks[:,0]; b=blocks[:,7]; ab=blocks[:,1:7]
variance=np.var(np.r_[a,b],ddof=0); assert variance>0
st=.5*np.mean((a[:,None]-ab)**2,axis=0)/variance
# Independent implementation by one-column means (check row slicing and estimator).
st_check=np.array([sum((float(aa)-float(zz))**2 for aa,zz in zip(a,ab[:,j]))/256/variance for j in range(6)])
np.testing.assert_allclose(st,st_check,rtol=1e-13,atol=1e-15)
# Resample 128 complete A/AB/B blocks with replacement; never shuffle scores alone.
rng=np.random.default_rng(SEED); indices=rng.integers(0,128,size=(RESAMPLES,128))
bootvar=np.var(np.concatenate([a[indices],b[indices]],axis=1),axis=1,ddof=0)
assert np.all(bootvar>0)
boot=.5*np.mean((a[indices,None]-ab[indices])**2,axis=1)/bootvar[:,None]
lo,hi=np.quantile(boot,[.025,.975],axis=0)
results_st=[dict(variable=str(columns[j]),ST=float(st[j]),CI95_percentile_low=float(lo[j]),
 CI95_percentile_high=float(hi[j]),normal95_halfwidth=float(1.959963984540054*np.std(boot[:,j],ddof=1))) for j in range(6)]
property_order=np.argsort(-st[:3]); selection=str(columns[property_order[0]])
report=dict(collection=str(SOURCE),N=128,D=6,scores=1024,valid=1024,zero_count=int(np.sum(y==0)),
 one_count=int(np.sum(y==1)),intermediate_count=int(np.sum((y>0)&(y<1))),score_mean=float(y.mean()),variance_A_B=float(variance),
 design_seed=design['lift']['seed'],bootstrap_seed=SEED,bootstrap_resamples=RESAMPLES,
 estimator='Jansen ST_i = mean((Y_A-Y_AB_i)^2)/(2*var(concat(Y_A,Y_B),ddof=0))',
 CI_method='pointwise 95% percentile block bootstrap over 128 complete Saltelli base blocks; no clipping',
 notes=['Bootstrap intervals approximate finite-design uncertainty; not simultaneous intervals or proof of rank stability.',
 'Stiffness input is requested keff; realized calibrated keff is archived, not substituted into Saltelli coordinates.',
 'Finite-sample ST/CI may exceed 1. ST includes interactions; sums need not equal 1.'],
 ST=results_st,property_rank=[str(columns[j]) for j in property_order],C2_point_estimate_property=selection,
 property_top1_bootstrap_frequencies={str(columns[j]):float(np.mean(np.argmax(boot[:,:3],axis=1)==j)) for j in range(3)},
 checks='All IDs/order/A/B/AB swaps/NPZ/normalized scaling/ledger/config/action/summary/receipt/J validity match.',
 software=dict(python=platform.python_version(),numpy=np.__version__))
(OUT/'sobol_results.json').write_text(json.dumps(report,indent=2)+'\n')
for name,data in [('lift_inputs_scores.csv',export),('sobol_total_order.csv',results_st)]:
 with (OUT/name).open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
np.savez_compressed(OUT/'sobol_bootstrap.npz',ST=st,ST_bootstrap=boot,bootstrap_block_indices=indices,Y=y)
for src,name in [(samples_path,'source_samples.jsonl'),(npzpath,'source_lift_design.npz'),(SOURCE/'design/manifest.json','source_design_manifest.json'),(SOURCE/'collection_manifest.json','source_collection_manifest.json')]:
 shutil.copyfile(src,OUT/name)
(OUT/'consumed_input_sha256.json').write_text(json.dumps(hashes,indent=2)+'\n')
print(json.dumps(report,indent=2))
