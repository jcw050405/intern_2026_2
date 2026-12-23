"""Analyze completed structured rows; never pool versions or fill unapproved nulls."""
from pathlib import Path
import csv,json,importlib.util
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]
prev=ROOT/'analysis/lift_revision_resaltelli_20261122T105958Z/analyze_sobol.py'
spec=importlib.util.spec_from_file_location('historical_sobol_revision',prev);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def counts(records):
 raw=[r['original_J'] for r in records];valid=[j for j in raw if j is not None];derived=[r['J_derived'] for r in records if r['J_derived'] is not None]
 from collections import Counter
 return dict(finished=len(records),valid=len(valid),raw_J0=sum(j==0 for j in valid),raw_J1=sum(j==1 for j in valid),raw_partial=sum(0<j<1 for j in valid),raw_null=len(raw)-len(valid),derived_J0=sum(j==0 for j in derived),derived_nonmissing=len(derived),null_causes=dict(Counter((r['status']+':'+str(r.get('failure_reason'))+':'+str(r.get('error'))) for r in records if r['original_J'] is None)),valid_Q_below1=sum(r.get('Q_shape') is not None and r['Q_shape']<1 for r in records if r['original_J'] is not None))

def main():
 result={};c2={}
 for task in ['lift','push']:
  path=WORK/(task+'_main');records=[]
  if (path/'design/samples.jsonl').exists():
   from run import approved_zero
   for line in (path/'design/samples.jsonl').read_text().splitlines():
    row=json.loads(line);f=path/'rows'/(row['sample_id']+'.json')
    if not f.exists():continue
    rec=json.loads(f.read_text())
    if rec['state']!='finished':continue
    r=rec['result'];sf=path/'episodes'/task/row['sample_id']/'summary.json';summary=json.loads(sf.read_text()) if sf.exists() else {}
    if sf.exists():assert summary['J']==r['J']
    records.append(dict(task=task,sample_id=row['sample_id'],original_J=r['J'],original_null=r['J'] is None,J_derived=r['J'] if r['J'] is not None else 0. if approved_zero(r) else None,status=r['status'],error=r.get('error'),failure_reason=r.get('failure_reason'),Q_shape=summary.get('Q_shape'),max_compression_fraction=summary.get('max_compression_fraction')))
   (WORK/(task+'_analysis_scores.json')).write_text(json.dumps(records,indent=2)+'\n')
  result[task]=counts(records);result[task]['planned']=1024
  if len(records)!=1024 or any(r['J_derived'] is None for r in records):result[task]['Sobol']='not computed; incomplete structured dataset or unapproved null; rows not dropped';continue
  rows=[json.loads(s) for s in (path/'design/samples.jsonl').read_text().splitlines()]
  assert len(rows)==1024 and [r['sample_id'] for r in rows]==[r['sample_id'] for r in records]
  with np.load(path/'design'/(task+'.npz')) as z:
   a,b,ab,x=z['A_unit'],z['B_unit'],z['AB_unit'],z['X'];assert a.shape==b.shape==(128,6) and ab.shape==(128,6,6)
   for index,row in enumerate(rows):
    i,k=divmod(index,8);expected=(b[i] if k==7 else a[i]).copy()
    if 1<=k<=6:expected[k-1]=b[i,k-1];np.testing.assert_array_equal(expected,ab[i,k-1])
    np.testing.assert_array_equal(expected,row['normalized']);np.testing.assert_array_equal(x[index],row['values']);assert row['base_index']==i
    receipt=json.loads((path/'worker_results'/(row['sample_id']+'.json')).read_text());ledger=json.loads((path/'rows'/(row['sample_id']+'.json')).read_text());assert receipt['sample']==ledger['sample']==row and ledger['state']=='finished' and receipt['result']['J']==ledger['result']['J']==records[index]['original_J']
  y=np.array([r['J_derived'] for r in records]);r=mod.estimates(y,seed=20261116,resamples=20000);names=rows[0]['columns'];rank=np.argsort(-r['ST'][:3]);diff=r['ST_bootstrap'][:,rank[0]]-r['ST_bootstrap'][:,rank[1]]
  report=dict(task=task,N=128,D=6,design_seed=rows[0]['seed'],bootstrap_seed=20261116,bootstrap_resamples=20000,bootstrap_unit='128 complete A/AB_0..AB_5/B blocks',calc_second_order=False,score_definition='valid original J; explicitly approved nulls ->0 in derivative only',estimates=[dict(variable=names[i],S1=float(r['S1'][i]),ST=float(r['ST'][i]),S1_CI95=r['S1_CI'][:,i].tolist(),ST_CI95=r['ST_CI'][:,i].tolist()) for i in range(6)],property_ST_rank=[names[i] for i in rank],top_minus_second_ST=float(r['ST'][rank[0]]-r['ST'][rank[1]]),top_minus_second_CI95=np.quantile(diff,[.025,.975]).tolist(),property_top1_bootstrap_fraction={names[i]:float(np.mean(np.argmax(r['ST_bootstrap'][:,:3],axis=1)==i)) for i in range(3)})
  (WORK/(task+'_sobol.json')).write_text(json.dumps(report,indent=2)+'\n');np.savez_compressed(WORK/(task+'_sobol_bootstrap.npz'),Y=y,original_null=np.array([r['original_null'] for r in records]),**r)
  c2[task]=dict(selected_C2_property=names[rank[0]],selection='property ST point estimate only; action variables excluded',old_C2='mass_kg',changed=names[rank[0]]!='mass_kg',uncertainty=report['top_minus_second_CI95'],existing_model_or_selector_not_modified=True)
  result[task]['Sobol']='computed'
 (WORK/'new_data_summary.json').write_text(json.dumps(result,indent=2)+'\n')
 (WORK/'c2_selection.json').write_text(json.dumps(c2,indent=2)+'\n')
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
