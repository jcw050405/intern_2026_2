"""Plot post-contact actual wrist and TCP paths and pilot responses."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

RUN=Path(__file__).resolve().parents[1]
ROOT=RUN.parents[1]
OUT=RUN/'analysis'
sys.path.append(str(ROOT/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

SPEEDS=('005','010','020')
COLORS=['#54616d','#519bb0','#19708f','#e27c43','#85478b']
SPEED_COLORS=['#19708f','#e27c43','#85478b']


def trajectory(rows):
    for sid in SPEEDS:
        group=[row for row in rows if row['speed_id']==sid]
        fig,axes=plt.subplots(1,2,figsize=(11,4.7),layout='constrained')
        for row,color in zip(group,COLORS):
            path=OUT/f"v{sid}_z{row['rise_mm']:02}_trajectory.csv"
            with path.open(newline='') as f:
                trace=list(csv.DictReader(f))
            anchor=min(trace,key=lambda item:abs(float(item['time_from_contact_s'])))
            stroke=[anchor]+[r for r in trace if r['phase']=='push']
            retract=[stroke[-1]]+[r for r in trace if r['phase'] in ('release','post_release')]
            for ax,part,title in zip(axes,('link','tcp'),('link6 origin','Distal-pad TCP')):
                xx=lambda seq:[1000*float(r[f'{part}_x_from_contact_m']) for r in seq]
                zz=lambda seq:[1000*float(r[f'{part}_horizontal_deviation_m']) for r in seq]
                ax.plot(xx(stroke),zz(stroke),color=color,lw=1.55,label=f"{row['rise_mm']} mm")
                ax.plot(xx(retract),zz(retract),color=color,lw=1.,ls='--',alpha=.58)
                ax.scatter(xx(stroke)[-1],zz(stroke)[-1],color=color,s=16,zorder=4)
                ax.set(xlabel='Actual X from first object contact [mm]',
                       ylabel='Actual Z from first object contact [mm]',title=title)
        for ax in axes:
            ax.axhline(0,color='#404040',ls=':',lw=1.,label='Horizontal')
            ax.grid(alpha=.2)
        handles,labels=axes[0].get_legend_handles_labels()
        handles.append(Line2D([],[],color='#505050',ls='--',lw=1,label='Retreat'))
        axes[0].legend(handles=handles,fontsize=8,ncol=2)
        fig.suptitle(f"Actual Push paths at {group[0]['speed_m_s']:.2f} m/s · 0.75H")
        fig.savefig(OUT/f'xz_v{sid}.png',dpi=170)
        plt.close(fig)


def compare(rows):
    fig,axes=plt.subplots(2,3,figsize=(15,7.4),layout='constrained')
    definitions=[('max_drop_mm','Maximum drop [mm]'),('rms_mm','Horizontal RMS [mm]'),
                 ('end_delta_mm','Height change at Push end [mm]'),
                 ('min_table_gap_mm','Minimum pad–table clearance [mm]'),
                 ('J','Final J'),('push_tool_contact_fraction','Push steps with tool contact [%]')]
    for ax,(key,label) in zip(axes.flat,definitions):
        for sid,color in zip(SPEEDS,SPEED_COLORS):
            trace=[r for r in rows if r['speed_id']==sid]
            x=[r['rise_mm'] for r in trace]
            if key in ('max_drop_mm','rms_mm','end_delta_mm'):
                for name,dash in [('link','-'),('tcp','--')]:
                    ax.plot(x,[r['metrics']['push'][name][key] for r in trace],marker='o',
                            ls=dash,color=color,label=f"{trace[0]['speed_m_s']:.2f} · {name}")
            else:
                scale=100 if key=='push_tool_contact_fraction' else 1
                y=[r[key]*scale if r[key] is not None else np.nan for r in trace]
                ax.plot(x,y,marker='o',color=color,label=f"{trace[0]['speed_m_s']:.2f} m/s")
        if key in ('end_delta_mm','min_table_gap_mm'):
            ax.axhline(0,color='#444444',ls=':',lw=.9)
        ax.set(xticks=[0,3,6,9,12],xlabel='Commanded terminal rise [mm]',ylabel=label)
        ax.grid(alpha=.2)
        ax.legend(fontsize=7)
    fig.savefig(OUT/'quantitative_comparison.png',dpi=155)
    plt.close(fig)


def main():
    rows=json.loads((OUT/'results.json').read_text())
    trajectory(rows)
    compare(rows)


if __name__=='__main__':
    main()
