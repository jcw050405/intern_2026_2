"""Direct structured scores only; reuse historical Saltelli/Jansen estimators."""
from pathlib import Path
import json,csv,hashlib
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]

def estimates(y,seed=20261116,resamples=20000):
 # Identical centering/formulas to analysis/push_null_zero_hypothesis_20261116T050625Z/analyze.py.
 assert np.asarray(y).shape==(1024,)
 blocks=(y-np.mean(y)).reshape(128,8);a,b,ab=blocks[:,0],blocks[:,7],blocks[:,1:7]
 variance=np.var(np.r_[a,b],ddof=0)
 if variance<=0:raise ValueError('Zero variance: Sobol undefined')
 s1=np.mean(b[:,None]*(ab-a[:,None]),axis=0)/variance
 st=.5*np.mean((a[:,None]-ab)**2,axis=0)/variance
 indices=np.random.default_rng(seed).integers(0,128,size=(resamples,128))
 aa,bb,zz=a[indices],b[indices],ab[indices]
 v=np.var(np.concatenate((aa,bb),axis=1),axis=1,ddof=0)
 if not np.all(v>0):raise ValueError('Bootstrap zero variance; no silent deletion')
 bs1=np.mean(bb[:,:,None]*(zz-aa[:,:,None]),axis=1)/v[:,None]
 bst=.5*np.mean((aa[:,:,None]-zz)**2,axis=1)/v[:,None]
 return dict(S1=s1,ST=st,S1_CI=np.quantile(bs1,[.025,.975],axis=0),ST_CI=np.quantile(bst,[.025,.975],axis=0),S1_bootstrap=bs1,ST_bootstrap=bst,block_indices=indices)

def main():
 path=WORK/'lift_main'
 if not path.exists():print('No Lift main dataset: no Sobol calculation');return
 rows=[json.loads(s) for s in (path/'design/samples.jsonl').read_text().splitlines()];records=[];scores=[];raw=[]
 for i,row in enumerate(rows):
  f=path/'rows'/(row['sample_id']+'.json')
  if not f.exists():continue
  ledger=json.loads(f.read_text())
  if ledger['state']!='finished':continue
  assert ledger['sample']==row and row['base_index']==i//8 and row['matrix']==('A' if i%8==0 else 'B' if i%8==7 else 'AB')
  s=json.loads((path/'episodes/lift'/row['sample_id']/'summary.json').read_text());j=s['J'];assert j==ledger['result']['J']
  receipt=json.loads((path/'worker_results'/(row['sample_id']+'.json')).read_text());assert receipt['sample']==row and receipt['result']['J']==j
  value=0. if j is None else j;raw.append(j);scores.append(value)
  records.append(dict(**row,original_J=j,J_derived=value,original_null=j is None,status=s['status'],error=s.get('error'),failure_reason=s.get('failure_reason'),Q_shape=s.get('Q_shape'),max_compression_fraction=s.get('max_compression_fraction'),R_hold=s.get('R_hold')))
 if len(records)!=1024:
  (WORK/'sobol_status.json').write_text(json.dumps(dict(task='lift',finished=len(records),planned=1024,Sobol='not computed; incomplete structured blocks retained; no row dropping or partial analysis'),indent=2)+'\n');print('Incomplete:',len(records),'no Sobol calculation');return
 with np.load(path/'design/lift.npz') as z:
  a,b,ab=z['A_unit'],z['B_unit'],z['AB_unit'];assert a.shape==b.shape==(128,6)
  for base in range(128):
   for step,row in enumerate(rows[base*8:base*8+8]):
    expected=(b[base] if step==7 else a[base]).copy()
    if 1<=step<=6:expected[step-1]=b[base,step-1];np.testing.assert_array_equal(expected,ab[base,step-1])
    np.testing.assert_array_equal(expected,row['normalized'])
 y=np.array(scores);res=estimates(y)
 names=rows[0]['columns'];result=dict(task='lift',N=128,D=6,calc_second_order=False,score='original valid J retained; raw null->0 only in derived scores',bootstrap_seed=20261116,bootstrap_resamples=20000,design_seed=rows[0]['seed'],estimators='same historical global centering; S1 mean(B*(AB-A))/var(A,B); ST Jansen .5 mean((A-AB)^2)/var(A,B)',estimates=[dict(variable=names[i],S1=float(res['S1'][i]),ST=float(res['ST'][i]),S1_CI95=res['S1_CI'][:,i].tolist(),ST_CI95=res['ST_CI'][:,i].tolist()) for i in range(6)],property_ST_rank=[names[i] for i in np.argsort(-res['ST'][:3])],property_top1_bootstrap_fraction={names[i]:float(np.mean(np.argmax(res['ST_bootstrap'][:,:3],axis=1)==i)) for i in range(3)})
 (WORK/'lift_sobol.json').write_text(json.dumps(result,indent=2)+'\n')
 np.savez_compressed(WORK/'lift_sobol_bootstrap.npz',Y=y,original_null=np.array([j is None for j in raw]),**res)
 with (WORK/'lift_derived_scores.json').open('x') as f:json.dump(records,f,indent=2)
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
