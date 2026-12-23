"""Plot saved PCA variance and loadings without fitting another PCA."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sys

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
PACKAGE = ROOT / 'analysis/task_score_visualization_20261121T061936Z/plot_packages'
LABELS = {
    'mass_kg': 'Mass', 'keff_N_mm': 'Target stiffness', 'mu_table': 'Table friction',
    'grip_force_N': 'Normal force sum', 'height_ratio': 'Height',
    'acceleration_m_s2': 'Lift acceleration', 'speed_m_s': 'Push command speed',
    'lateral_offset_ratio': 'Offset',
}


def main():
    with TemporaryDirectory(prefix='final-pca-detail-') as cfg:
        os.environ.setdefault('MPLCONFIGDIR', cfg)
        sys.path.append(str(PACKAGE))
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'axes.axisbelow':True})
        x = np.arange(1,7)
        for task in ('lift','push'):
            s = json.loads((OUT / f'{task}_pca_summary.json').read_text())
            variance = np.array(s['explained_variance_ratio'])*100
            cumulative = np.array(s['cumulative_explained_variance_ratio'])*100
            loads = np.array(s['PC1_PC2_PC3_loadings']).T
            fig, axes = plt.subplots(1,3,figsize=(13.2,4.55),layout='constrained',
                                     gridspec_kw={'width_ratios':[1,1,1.28]})
            ax = axes[0]
            bars = ax.bar(x,variance,color='#2d758d',width=.67)
            ax.bar_label(bars,fmt='%.2f',fontsize=8,padding=3)
            ax.set(title='Explained variance',xlabel='Principal component',ylabel='Variance share (%)',
                   xticks=x,ylim=(0,max(variance)*1.16))
            ax.grid(axis='y',color='#e7ecf0')
            ax = axes[1]
            ax.plot(x,cumulative,marker='o',color='#a65a35',lw=1.9,ms=5)
            ax.set(title='Cumulative variance',xlabel='Through principal component',
                   ylabel='Cumulative share (%)',xticks=x,ylim=(0,106))
            ax.grid(axis='y',color='#e7ecf0')
            ax = axes[2]
            picture = ax.imshow(loads,vmin=-1,vmax=1,cmap='RdBu_r',aspect='auto')
            ax.set_xticks(range(3),['PC1','PC2','PC3'])
            ax.set_yticks(range(6),[LABELS[c] for c in s['input_columns']])
            ax.set_title('Signed loadings')
            for i,row in enumerate(loads):
                for j,v in enumerate(row):
                    ax.text(j,i,f'{v:+.2f}',ha='center',va='center',fontsize=8,
                            color='white' if abs(v)>.58 else '#162b3a')
            fig.colorbar(picture,ax=ax,shrink=.85,label='Loading')
            fig.suptitle(f'{task.title()} · linear PCA on six normalized inputs',fontweight='bold')
            fig.savefig(OUT/f'{task}_pca_variance_loadings.png',dpi=165,bbox_inches='tight')
            plt.close(fig)


if __name__=='__main__':
    main()
