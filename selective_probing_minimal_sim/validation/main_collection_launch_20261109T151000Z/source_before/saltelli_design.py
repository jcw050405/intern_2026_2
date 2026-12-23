"""Frozen AB-only Saltelli design. SciPy is needed only during generation.

Construction matches SALib.sample.sobol's A,AB_i,B ordering (no BA_i).
https://salib.readthedocs.io/en/latest/_modules/SALib/sample/sobol.html
"""
import argparse,csv,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from research_spec import PROPERTY_BOUNDS,ACTION_BOUNDS

TASKS=('lift','push','insertion')
PROPERTY_NAMES=('mass_kg','keff_N_mm','mu_table')

def generate_base(n,seed):
    from scipy.stats import qmc
    if n<1 or n&(n-1):raise ValueError('Base N must be a power of two')
    base=qmc.Sobol(d=12,scramble=True,bits=30,seed=seed).random_base2(int(math.log2(n)))
    return base[:,:6],base[:,6:]

def assemble_rows(task,a,b,seed):
    a=np.asarray(a);b=np.asarray(b)
    if a.shape!=b.shape or a.ndim!=2 or a.shape[1]!=6:raise ValueError('Expected matching N by6 A/B matrices')
    names=[*PROPERTY_NAMES,*ACTION_BOUNDS[task]]
    bounds=np.vstack([PROPERTY_BOUNDS,np.array(list(ACTION_BOUNDS[task].values()))])
    sa=bounds[:,0]+a*(bounds[:,1]-bounds[:,0]);sb=bounds[:,0]+b*(bounds[:,1]-bounds[:,0]);rows=[]
    for i in range(len(a)):
        for kind,j in [('A',None),*[('AB',j) for j in range(6)],('B',None)]:
            x=(sb[i] if kind=='B' else sa[i]).copy();u=(b[i] if kind=='B' else a[i]).copy()
            if j is not None:x[j]=sb[i,j];u[j]=b[i,j]
            index=len(rows)
            rows.append(dict(task=task,sample_id=f'{task}_{index:04d}',row_index=index,base_index=i,matrix=kind,
                             swap_index=j,swap_variable=names[j] if j is not None else None,seed=seed,
                             columns=names,values=x.tolist(),normalized=u.tolist()))
    return rows

def write_design(output,n=128,seed=20261103):
    import scipy
    output=Path(output);output.mkdir(parents=True,exist_ok=False);all_rows=[];manifest={}
    for t,task in enumerate(TASKS):
        task_seed=seed+t;a,b=generate_base(n,task_seed);rows=assemble_rows(task,a,b,task_seed)
        ab=np.stack([a.copy() for _ in range(6)],axis=1)
        for j in range(6):ab[:,j,j]=b[:,j]
        p=output/(task+'.npz')
        np.savez_compressed(p,A_unit=a,B_unit=b,AB_unit=ab,X=np.array([r['values'] for r in rows]),columns=np.array(rows[0]['columns']))
        manifest[task]=dict(seed=task_seed,rows=len(rows),columns=rows[0]['columns'],bounds=[*PROPERTY_BOUNDS.tolist(),*map(list,ACTION_BOUNDS[task].values())],npz_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        with (output/(task+'.csv')).open('x',newline='') as stream:
            fields=['sample_id','row_index','base_index','matrix','swap_index','swap_variable','seed',*rows[0]['columns']]
            writer=csv.DictWriter(stream,fields);writer.writeheader()
            for row in rows:writer.writerow({**{k:row[k] for k in fields if k in row},**dict(zip(row['columns'],row['values']))})
        all_rows.extend(rows)
    with (output/'samples.jsonl').open('x') as stream:
        for row in all_rows:stream.write(json.dumps(row,allow_nan=False)+'\n')
    manifest.update(N=n,D=6,calc_second_order=False,order='per base row: A,AB_0..AB_5,B; AB_i=A with column i from B',
                    distribution='independent uniform input coordinates',scipy=scipy.__version__,generator='scipy.stats.qmc.Sobol(d=12,scramble=True,bits=30,seed=task_seed)',
                    samples_sha256=hashlib.sha256((output/'samples.jsonl').read_bytes()).hexdigest())
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2));return all_rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=int,default=20261103);p.add_argument('--packages',type=Path,required=True)
    a=p.parse_args();sys.path.insert(0,str(a.packages.resolve()));rows=write_design(a.output,128,a.seed);print(f'Frozen {len(rows)} structured rows')
if __name__=='__main__':main()
