"""Hypothetical Push score: retain measured J; assign zero to every null in memory.

No simulator imports/runs, no writes to source collection, no formal score adoption.
Run from project root using the simulation venv Python -B.
"""
from pathlib import Path
import csv,hashlib,json,platform,shutil
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
SOURCE=ROOT/'data_collection/saltelli_main_20261115T052708Z'
SEED=20261116
RESAMPLES=20000
hashes={}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def read(rel):
    p=SOURCE/rel;hashes[str(rel)]=sha(p);return json.loads(p.read_text())

def write(name,data):
    with (OUT/name).open('x') as f:json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)

before={str(p.relative_to(SOURCE)):(p.stat().st_size,p.stat().st_mtime_ns) for p in SOURCE.rglob('*') if p.is_file()}
manifest=read('collection_manifest.json');design=read('design/manifest.json')
assert (design['N'],design['D'],design['calc_second_order'])==(128,6,False)
hashes['design/samples.jsonl']=sha(SOURCE/'design/samples.jsonl')
assert hashes['design/samples.jsonl']==design['samples_sha256']
rows=[json.loads(s) for s in (SOURCE/'design/samples.jsonl').read_text().splitlines() if json.loads(s)['task']=='push']
assert len(rows)==1024
assert sha(SOURCE/'design/push.npz')==design['push']['npz_sha256']
with np.load(SOURCE/'design/push.npz',allow_pickle=False) as z:
    a,b,ab,x,columns=[z[k].copy() for k in ('A_unit','B_unit','AB_unit','X','columns')]
assert x.shape==(1024,6) and a.shape==b.shape==(128,6) and ab.shape==(128,6,6)
Y=[];mask=[];export=[]
bounds=np.array(design['push']['bounds'])
for index,row in enumerate(rows):
    i,j=divmod(index,8);sid=f'push_{index:04d}'
    assert row['sample_id']==sid and row['row_index']==index and row['base_index']==i
    assert row['matrix']==('A' if j==0 else 'B' if j==7 else 'AB')
    assert row['swap_index']==(j-1 if 1<=j<=6 else None)
    u=(b[i] if j==7 else a[i]).copy()
    if 1<=j<=6:u[j-1]=b[i,j-1];assert np.array_equal(u,ab[i,j-1])
    assert np.array_equal(u,row['normalized']) and np.array_equal(x[index],row['values'])
    np.testing.assert_allclose(row['values'],bounds[:,0]+u*(bounds[:,1]-bounds[:,0]),rtol=0,atol=1e-15)
    ledger=read(f'rows/{sid}.json');receipt=read(f'worker_results/{sid}.json')
    summary=read(Path('episodes/push')/sid/'summary.json')
    assert ledger['state']=='finished' and ledger['sample']==receipt['sample']==row
    assert receipt['source_fingerprints']==manifest['source_fingerprints']
    raw=ledger['result']['J']
    assert raw==summary['J']==receipt['result']['J']
    if raw is not None:
        assert ledger['valid_score_row'] is True and np.isfinite(raw) and 0<=raw<=1
    else:assert ledger['valid_score_row'] is False
    Y.append(0. if raw is None else raw);mask.append(raw is None)
    export.append(dict(sample_id=sid,row_index=index,base_index=i,matrix=row['matrix'],swap_index=row['swap_index'],
        **dict(zip(row['columns'],row['values'])),original_J=raw,hypothetical_J=Y[-1],
        null_replaced_with_zero=mask[-1],original_status=ledger['result']['status']))
Y=np.array(Y);mask=np.array(mask)
assert int(mask.sum())==210 and int((~mask).sum())==814
blocks=(Y-Y.mean()).reshape(128,8)
ya,yb,yab=blocks[:,0],blocks[:,7],blocks[:,1:7]
variance=np.var(np.r_[ya,yb],ddof=0)
s1=np.mean(yb[:,None]*(yab-ya[:,None]),axis=0)/variance
st=.5*np.mean((ya[:,None]-yab)**2,axis=0)/variance
for j in range(6):
    assert np.isclose(st[j],sum((float(aa)-float(zz))**2 for aa,zz in zip(ya,yab[:,j]))/256/variance)
    assert np.isclose(s1[j],sum(float(bb)*(float(zz)-float(aa)) for aa,bb,zz in zip(ya,yb,yab[:,j]))/128/variance)
indices=np.random.default_rng(SEED).integers(0,128,size=(RESAMPLES,128))
av,bv,abv=ya[indices],yb[indices],yab[indices]
v=np.var(np.concatenate((av,bv),axis=1),axis=1,ddof=0)
assert np.all(v>0)
bs1=np.mean(bv[:,:,None]*(abv-av[:,:,None]),axis=1)/v[:,None]
bst=.5*np.mean((av[:,:,None]-abv)**2,axis=1)/v[:,None]
slo,shi=np.quantile(bs1,[.025,.975],axis=0);tlo,thi=np.quantile(bst,[.025,.975],axis=0)
estimates=[dict(variable=str(columns[j]),S1=float(s1[j]),S1_CI95=[float(slo[j]),float(shi[j])],
    ST=float(st[j]),ST_CI95=[float(tlo[j]),float(thi[j])]) for j in range(6)]
rank=np.argsort(-st[:3]);allrank=np.argsort(-st)
report=dict(analysis='Hypothetical error-penalized score; NOT completed physical Task J',
    collection=str(SOURCE),N=128,D=6,calc_second_order=False,total_rows=1024,
    measured_valid_J=814,null_imputed_zero_only_in_analysis=210,raw_collection_unchanged=True,
    score_definition='J_hypothetical = original J if non-null, otherwise 0',
    estimators=dict(S1='mean(B*(AB_i-A))/var(concat(A,B),ddof=0)',ST='mean((A-AB_i)^2)/(2*var(concat(A,B),ddof=0))'),
    centering='Subtract mean of all 1024 hypothetical scores once; same procedure as Lift analysis.',
    CI='Pointwise percentile 95% bootstrap of 128 complete Saltelli blocks; no index clipping',
    bootstrap_seed=SEED,bootstrap_resamples=RESAMPLES,design_seed=design['push']['seed'],
    estimates=estimates,property_ST_rank=[str(columns[j]) for j in rank],
    all_input_ST_rank=[str(columns[j]) for j in allrank],
    conditional_C2_top_property=str(columns[rank[0]]),formal_C2_changed=False,
    property_top1_bootstrap_fraction={str(columns[j]):float(np.mean(np.argmax(bst[:,:3],axis=1)==j)) for j in range(3)},
    score_mean=float(Y.mean()),software=dict(python=platform.python_version(),numpy=np.__version__))
write('sobol_results.json',report)
write('source_input_sha256.json',hashes)
with (OUT/'push_inputs_scores.csv').open('x',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(export[0]));w.writeheader();w.writerows(export)
np.savez_compressed(OUT/'sobol_bootstrap.npz',Y=Y,null_mask=mask,S1=s1,ST=st,
    S1_bootstrap=bs1,ST_bootstrap=bst,bootstrap_block_indices=indices)
shutil.copyfile(SOURCE/'design/push.npz',OUT/'source_push_design.npz')
shutil.copyfile(SOURCE/'design/manifest.json',OUT/'source_design_manifest.json')
after={str(p.relative_to(SOURCE)):(p.stat().st_size,p.stat().st_mtime_ns) for p in SOURCE.rglob('*') if p.is_file()}
assert before==after
for rel,h in hashes.items():assert sha(SOURCE/rel)==h
write('verification.json',dict(original_collection_metadata_unchanged=len(before),consumed_source_hashes_unchanged=True,
    all_1024_block_rows_verified=True,all_raw_J_unchanged=True,imputed_only_in_analysis=210,
    scalar_estimator_check=True,no_simulations=True))
print(json.dumps(report,ensure_ascii=False,indent=2))
