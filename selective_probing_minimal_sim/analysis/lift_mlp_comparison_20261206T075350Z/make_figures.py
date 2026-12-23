"""Generate the seven Lift comparison figures from saved predictions and logs."""
import os
import sys

import numpy as np

from models import BRANCHES, OUT, read_json

os.environ.setdefault('MPLCONFIGDIR','/tmp/lift-mlp-comparison-mpl')
sys.path.append(str(OUT.parent/'task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

COLORS = {'existing':'#566574','M0':'#326ab2','A':'#008579','B':'#bc581a'}
DISPLAY = {'existing':'Existing','M0':'M0 · MSE','A':'A · BCE','B':'B · Hurdle'}
NAMES = tuple(COLORS)
SPLITS = (('development_oof','Development OOF'),('heldout','Heldout'))


def save(fig, name):
    fig.savefig(OUT/f'{name}.png',dpi=165,bbox_inches='tight')
    plt.close(fig)


def loss_curves(selection):
    fig, axes = plt.subplots(2,2,figsize=(12,7.3),layout='constrained')
    leaves = [('M0','score','MSE'),('A','score','Soft-label BCE'),
              ('B','gate','Binary BCE'),('B','quality','Soft-label BCE (J > 0)')]
    fold_colors = ['#28588a','#008579','#af6224']
    for ax,(name,branch,loss_name) in zip(axes.flat,leaves):
        spec = selection['models'][name]
        chosen = next(item for item in spec['candidates'] if item['lr']==spec['selected_lr'])
        for fold,color in zip(chosen['folds'],fold_colors):
            b = fold['branches'][branch]
            hist = b['history']
            epochs = [e['epoch'] for e in hist]
            val = [e['validation_loss'] for e in hist]
            ax.plot(epochs,[e['train_loss'] for e in hist],'--',lw=1.1,alpha=.74,color=color)
            ax.plot(epochs,val,lw=1.45,color=color,label=f'Fold {fold["fold"]+1}')
            index = epochs.index(b['selected_epoch'])
            ax.scatter(epochs[index],val[index],color=color,s=24,zorder=3)
        ax.set(title=f'{DISPLAY[name]} · {branch} · LR {chosen["lr"]:g}',xlabel='Epoch',ylabel=loss_name)
        ax.grid(alpha=.22)
        ax.legend(loc='best',fontsize=8)
    fig.suptitle('Selected learning rates · solid validation, dashed training, dots selected epochs')
    save(fig,'01_training_validation_curves')


def predictions_plot(data):
    fig,axes = plt.subplots(2,2,figsize=(9,8.7),layout='constrained',sharex=True,sharey=True)
    y = data['heldout_y']
    null = data['heldout_null']
    for ax,name in zip(axes.flat,NAMES):
        pred = data[f'{name}_heldout']
        ax.plot([0,1],[0,1],color='#8d969e',lw=1,linestyle='--')
        ax.scatter(y[~null],pred[~null],s=20,color=COLORS[name],alpha=.55)
        ax.scatter(y[null],pred[null],marker='x',s=42,color='#ae272e',label='Original null → 0')
        ax.set(xlim=(-.035,1.035),ylim=(-.035,1.035),title=DISPLAY[name],aspect='equal')
        ax.grid(alpha=.18)
    axes[0,0].legend(fontsize=8,loc='upper left')
    fig.supxlabel('Observed J used for training and evaluation')
    fig.supylabel('Predicted J')
    fig.suptitle('Lift heldout predictions · 208 rows')
    save(fig,'02_observed_vs_predicted')


def score_histograms(data):
    fig,axes = plt.subplots(2,2,figsize=(11,6.7),layout='constrained',sharex=True,sharey=True)
    bins = np.linspace(0,1,26)
    for ax,name in zip(axes.flat,NAMES):
        ax.hist(data['heldout_y'],bins,histtype='stepfilled',alpha=.23,color='#627185',label='Observed J')
        ax.hist(data[f'{name}_heldout'],bins,histtype='step',lw=1.9,color=COLORS[name],label='Predicted J')
        ax.set_title(DISPLAY[name])
        ax.grid(axis='y',alpha=.2)
    axes[0,0].legend(fontsize=8)
    fig.supxlabel('J')
    fig.supylabel('Rows')
    fig.suptitle('Lift heldout score distributions · observed J includes the five null penalties')
    save(fig,'03_score_distributions')


def metrics_plot(evaluation):
    fig,axes = plt.subplots(1,3,figsize=(12,4),layout='constrained')
    x = np.arange(len(NAMES))
    for ax,key in zip(axes,('MAE','RMSE','R2')):
        for j,(split,label) in enumerate(SPLITS):
            values = [evaluation['models'][name]['scores'][split]['overall'][key] for name in NAMES]
            bars = ax.bar(x+(j-.5)*.34,values,width=.34,
                          color=('#b2c4d5','#25668c')[j],label=label)
            ax.bar_label(bars,fmt='%.3f',fontsize=8,padding=2)
        ax.set_xticks(x,[k if k!='existing' else 'Existing' for k in NAMES])
        ax.set_title(key if key!='R2' else 'R²')
        bottom,top = ax.get_ylim()
        ax.set_ylim(bottom,top+(top-bottom)*.1)
        ax.grid(axis='y',alpha=.22)
    axes[0].legend(fontsize=8)
    fig.suptitle('Lift validation metrics on a common J scale')
    save(fig,'04_regression_metrics')


def regret_plot(evaluation):
    fig,axes = plt.subplots(1,2,figsize=(10.5,4.3),layout='constrained',sharey=True)
    for ax,(split,title) in zip(axes,SPLITS):
        r = [evaluation['models'][name]['scores'][split]['ranking'] for name in NAMES]
        y = [row['mean_top1_regret'] for row in r]
        bars = ax.bar(['Existing','M0','A','B'],y,color=[COLORS[name] for name in NAMES])
        ax.bar_label(bars,fmt='%.4f',padding=3,fontsize=9)
        ax.set(title=f'{title} · {r[0]["groups"]} groups',ylabel='Mean Top-1 Regret (J)')
        ax.set_ylim(0,.022 if max(y)<.02 else max(y)*1.24)
        ax.grid(axis='y',alpha=.22)
    fig.suptitle('Selecting among recorded actions at exactly matched properties')
    save(fig,'05_top1_regret')


def hurdle_outputs(data):
    fig,axes = plt.subplots(1,2,figsize=(10.8,4),layout='constrained',sharex=True)
    y = data['heldout_y']
    bins = np.linspace(0,1,26)
    for ax,branch,title in zip(axes,('gate','quality'),('Gate g(x)','Quality q(x)')):
        output = data[f'B_{branch}_heldout']
        for valid, label, color in [(y==0,'J = 0','#67778a'),(y>0,'J > 0','#bc581a')]:
            ax.hist(output[valid],bins,histtype='step',lw=1.7,color=color,label=label)
        ax.set(title=title,xlabel='Network output',ylabel='Rows')
        ax.legend(fontsize=8)
        ax.grid(axis='y',alpha=.22)
    fig.suptitle('Model B on heldout rows · quality is trained on J > 0')
    save(fig,'06_hurdle_outputs')


def timing_plot(evaluation):
    fig,ax = plt.subplots(figsize=(10.5,4.8),layout='constrained')
    x = np.arange(3)
    for i,name in enumerate(NAMES):
        timing = evaluation['models'][name]['selector_timing']
        ms = [1000*timing[c]['median_s'] for c in ('C0','C1','C2')]
        positions = x+(i-1.5)*.16
        ax.scatter(positions,ms,s=64,color=COLORS[name],label=DISPLAY[name],zorder=3)
        for px,value in zip(positions,ms):
            ax.annotate(f'{value:.1f}',(px,value),textcoords='offset points',xytext=(0,9),
                        ha='center',va='bottom',fontsize=7)
    ax.set_xticks(x,['C0 · 1,000 props','C1 · 1 prop','C2 · 100 props'])
    ax.set(yscale='log',ylabel='Median selector call (ms, log scale)',xlim=(-.5,2.5))
    ax.set_ylim(top=ax.get_ylim()[1]*1.3)
    ax.grid(axis='y',which='both',alpha=.22)
    ax.legend(ncol=4,loc='upper center',fontsize=8)
    ax.set_title('Identical Multi-start Adam schedule · three timed calls per condition')
    save(fig,'07_selector_runtime')


def main():
    selection = read_json(OUT/'selection.json')
    evaluation = read_json(OUT/'evaluation.json')
    with np.load(OUT/'predictions.npz',allow_pickle=False) as data:
        loss_curves(selection)
        predictions_plot(data)
        score_histograms(data)
        metrics_plot(evaluation)
        regret_plot(evaluation)
        hurdle_outputs(data)
        timing_plot(evaluation)


if __name__=='__main__':
    main()
