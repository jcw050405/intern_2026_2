"""Direct Sobol intervals and cross-version sensitivity figures."""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
sys.path.append(str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
os.environ.setdefault('MPLCONFIGDIR','/tmp/final-sobol-mpl-20261206')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

LABELS={'mass_kg':'Mass','keff_N_mm':'Target stiffness','mu_table':'Table friction',
        'grip_force_N':'Normal force sum','height_ratio':'Height',
        'acceleration_m_s2':'Lift acceleration','speed_m_s':'Push command speed',
        'lateral_offset_ratio':'Offset'}
COLORS=('#287499','#c76536')


def plot_panel(ax, names, pairs, ylabel):
    x=np.arange(len(names))
    ax.axhline(0,color='#8590a0',lw=.9)
    for i,(label,values,intervals) in enumerate(pairs):
        u=x+(i-.5)*.26
        lo,hi=np.asarray(intervals).T
        ax.vlines(u,lo,hi,color=COLORS[i],lw=1.5,alpha=.7)
        ax.scatter(u,values,color=COLORS[i],s=31,zorder=3,label=label)
    ax.set_xticks(x,names,rotation=20,ha='right')
    ax.set_ylabel(ylabel)
    ax.grid(axis='y',color='#eaedf1')
    ax.legend(fontsize=8,loc='best')
    ax.spines[['top','right']].set_visible(False)


def collect(label, estimates, key):
    return label,[e[key] for e in estimates],[e[f'{key}_CI95'] for e in estimates]


def finish(fig,name,title):
    fig.suptitle(title,fontweight='bold')
    fig.savefig(OUT/f'{name}.png',dpi=165,bbox_inches='tight')
    plt.close(fig)


def task_plot(task,record):
    entries=record['estimates']
    names=[LABELS[e['variable']] for e in entries]
    fig,ax=plt.subplots(figsize=(10.5,4.6),layout='constrained')
    plot_panel(ax,names,[collect('First-order Sᵢ',entries,'S1'),collect('Total-order STᵢ',entries,'ST')],'Sobol index')
    c2=LABELS[record['selected_C2_property']]
    finish(fig,f'{task}_sobol_indices',f'{task.title()} · direct Sobol with 95% intervals · C2 {c2}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lift-only',action='store_true')
    args=parser.parse_args()
    summary=json.loads((OUT/'sobol_summary.json').read_text())
    if not (OUT/'lift_sobol_indices.png').exists():
        task_plot('lift',summary['lift'])
    if args.lift_only:
        return
    task_plot('push',summary['push'])
    fig,ax=plt.subplots(figsize=(7.6,4.5),layout='constrained')
    entries=[summary[t]['estimates'][:3] for t in ('lift','push')]
    names=[LABELS[e['variable']] for e in entries[0]]
    selectors=[LABELS[summary[t]['selected_C2_property']] for t in ('lift','push')]
    plot_panel(ax,names,[collect(t.title(),entry,'ST') for t,entry in zip(('lift','push'),entries)],'Material total-order STᵢ')
    finish(fig,'sobol_material_comparison',f'Material sensitivity · C2 Lift {selectors[0]} / Push {selectors[1]}')
    old=json.loads((ROOT/'analysis/lift_push_resume_20261123T061755Z/push_sobol.json').read_text())
    previous,new=old['estimates'],summary['push']['estimates']
    names=[LABELS[e['variable']] for e in new]
    assert [x['variable'] for x in previous]==[x['variable'] for x in new]
    fig,axes=plt.subplots(2,1,figsize=(10,7.5),layout='constrained')
    for ax,key,yl in zip(axes,('S1','ST'),('First-order Sᵢ','Total-order STᵢ')):
        plot_panel(ax,names,[collect('Previous 0.01–0.05 m/s',previous,key),
                            collect('New 0.05–2.00 m/s',new,key)],yl)
    finish(fig,'sobol_push_range_comparison','Push speed domain change · direct Sobol and 95% intervals')


if __name__=='__main__':
    main()
