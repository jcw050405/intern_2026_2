"""Figures from the heldout Push comparison and sealed training logs."""
from pathlib import Path
import os
import sys
import numpy as np

OUT=Path(__file__).resolve().parent
SOURCE=OUT.parents[1]/'lift_mlp_comparison_20261206T075350Z'
os.environ.setdefault('MPLCONFIGDIR','/tmp/final-push-mpl-20261206')
sys.path.insert(0,str(SOURCE))
import make_figures as previous
from models import read_json
plt=previous.plt
NAMES=('M0','A','B')
COLORS=[previous.COLORS[k] for k in NAMES]
previous.OUT=OUT


def scatter(pred):
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained',sharex=True,sharey=True)
    y=pred['heldout_y']; null=pred['heldout_null']
    for ax,name,color in zip(axes,NAMES,COLORS):
        p=pred[f'{name}_heldout']
        ax.plot([0,1],[0,1],'--',color='#88929c',lw=1)
        ax.scatter(y[~null],p[~null],s=16,alpha=.6,color=color)
        if null.any():
            ax.scatter(y[null],p[null],s=22,marker='x',color='#b5343c',label='Raw null → 0')
        ax.set(xlim=(-.04,1.04),ylim=(-.04,1.04),title=previous.DISPLAY[name],aspect='equal')
        ax.grid(alpha=.18)
    if null.any():
        axes[0].legend(fontsize=8)
    fig.suptitle('Push · heldout predictions on 26 Saltelli blocks')
    fig.supxlabel('Observed J or approved derived zero')
    fig.supylabel('Predicted J')
    previous.save(fig,'02_heldout_scatter')


def histogram(pred):
    fig,axes=plt.subplots(1,3,figsize=(12,3.7),layout='constrained',sharey=True)
    bins=np.linspace(0,1,26)
    for ax,name,color in zip(axes,NAMES,COLORS):
        ax.hist(pred['heldout_y'],bins=bins,histtype='stepfilled',color='#52667c',alpha=.22,label='Observed / derived J')
        ax.hist(pred[f'{name}_heldout'],bins=bins,histtype='step',lw=2,color=color,label='Prediction')
        ax.set(title=previous.DISPLAY[name],xlabel='J',xlim=(0,1))
        ax.grid(axis='y',alpha=.2)
    axes[0].set_ylabel('Rows')
    axes[0].legend(fontsize=8)
    fig.suptitle('Push · heldout score distributions')
    previous.save(fig,'03_heldout_distribution')


def comparison(metrics):
    fig,axes=plt.subplots(2,3,figsize=(12,7.1),layout='constrained')
    splits=('development_oof','heldout')
    panels=[('overall','MAE','MAE'),('overall','RMSE','RMSE'),('overall','R2','R²'),
            ('ranking','mean_top1_regret','Top-1 regret'),('ranking','pairwise_accuracy','Pairwise accuracy'),
            ('high','MAE','High-J MAE (J ≥ 0.90)')]
    for ax,(scope,key,title) in zip(axes.flat,panels):
        for k,(split,color) in enumerate(zip(splits,('#b3c3d4','#285983'))):
            values=[]
            for name in NAMES:
                row=metrics['models'][name]['scores'][split]
                v=(row['subgroups']['high_J_ge_0p90'] if scope=='high' else row[scope])[key]
                values.append(np.nan if v is None else v)
            bars=ax.bar(np.arange(3)+(k-.5)*.34,values,width=.34,color=color,
                        label=('Development OOF','Heldout')[k])
            ax.bar_label(bars,labels=['N/A' if np.isnan(v) else f'{v:.3f}' for v in values],fontsize=8)
        ax.set_xticks(range(3),NAMES)
        ax.set_title(title)
        low,high=ax.get_ylim()
        ax.set_ylim(low,high+(high-low)*.16)
        ax.grid(axis='y',alpha=.19)
    axes[0,0].legend(fontsize=8)
    fig.suptitle('Push · predictive accuracy and recorded-action selection')
    previous.save(fig,'04_model_comparison')


def main():
    previous.loss_curves(read_json(OUT/'selection.json'))
    with np.load(OUT/'comparison_predictions.npz',allow_pickle=False) as data:
        scatter(data)
        histogram(data)
    comparison(read_json(OUT/'comparison_metrics.json'))


if __name__=='__main__':
    main()
