"""Study figures and numeric summaries from the four measured Push runs."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

RUN=Path(__file__).resolve().parent
OUT=RUN/'analysis'
sys.path.append(str(RUN.parents[1]/'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

STYLE = ['#146a96','#db5536','#607c39','#a14699','#444444']


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def col(rows,key):
    return np.array([float(row[key]) if row.get(key) not in ('',None) else np.nan for row in rows])


def select(rows,mask):
    return [row for row,include in zip(rows,mask) if include]


def stats(event,steps,points):
    time=col(steps,'t_s')
    mask=(np.array([row['phase'] for row in steps])=='push')
    active=col(steps,'active_ee_object')>0
    forward=col(steps,'ee_pitch_deg')
    before=(time<0)&(time>=-.020)
    first=int(np.flatnonzero(active)[0])
    t=event['first_contact_s']
    # Geometric onset precedes the first nonzero solver reaction by up to one dt.
    around={}
    for offset in [-.2,-.02,0,.005,.02,.05,.1,.2]:
        i=int(np.argmin(abs(time-offset)))
        around[str(offset)]={k:float(col(steps,k)[i]) for k in (
            't_s','ee_m_z','z_error_mm','ee_pitch_deg','ee_object_N_x','ee_object_N_z',
            'tau5_ee_object_Nm','qfrc_actuator_5','j5_error_deg')}
    windows={}
    for name,window in [('pre',before),('first50ms',(time>=0)&(time<.05)),('push',mask),
                        ('retreat',np.isin([row['phase'] for row in steps],['release','post_release']))]:
        limited=window&active
        if not np.any(window):
            continue
        d={}
        for k in ('ee_pitch_deg','z_error_mm','j5_error_deg','qfrc_actuator_5','qfrc_bias_5','qfrc_gravcomp_5',
                  'qfrc_passive_5','qacc_5','ee_object_N_x','ee_object_N_y','ee_object_N_z',
                  'ee_object_normal_N_z','ee_object_tangent_N_z','tau5_ee_object_Nm','tau5_horizontal_Nm',
                  'tau5_vertical_Nm','tau5_direct_Nm'):
            v=col(steps,k)[window]
            d[k]=dict(min=float(v.min()),max=float(v.max()),mean=float(v.mean()))
        for k in ('object_pitch_deg','ee_surface_pitch_deg','relative_angle_deg','solver_vs_mesh_deg',
                  'object_normal_spread_deg','local_pitch_range_deg','N_sum_ee_object'):
            v=col(steps,k)[limited]
            if np.isfinite(v).any():
                d[k]=dict(min=float(np.nanmin(v)),max=float(np.nanmax(v)),median=float(np.nanmedian(v)))
        windows[name]=d
    px,pz,tau,horiz,vertical,gain = (col(steps,k) for k in ('ee_object_N_x','ee_object_N_z','tau5_ee_object_Nm',
            'tau5_horizontal_Nm','tau5_vertical_Nm','pitch_derivative_j5'))
    take=mask&active
    abs_int=lambda x:float(np.sum(np.abs(x[take]))*.0005)
    from collections import Counter
    patch_count=Counter((p['pad_region'],p['ee_face']) for p in points if p.get('ee_face'))
    i=int(np.argmin(abs(time+.0005)))
    before_surface={k:float(col(steps,k)[i]) for k in ('expected_object_pitch_deg','expected_ee_surface_pitch_deg',
                                                   'expected_relative_angle_deg','expected_gap_mm')}
    data=dict(event,first_force_rel_s=float(time[first]),first_force_Nx=float(px[first]),
                first_force_Nz=float(pz[first]),pre_contact_surface=before_surface,
                pre_contact_actual_pitch_deg=float(forward[i]),pre_contact_z_error_mm=float(col(steps,'z_error_mm')[i]),
                push_wrist_z_drop_mm=float((col(steps,'ee_m_z')[i]-col(steps,'ee_m_z')[mask].min())*1000),
                push_downward_force_s=float(np.count_nonzero(take&(pz<0))*.0005),
                push_active_s=float(np.count_nonzero(take)*.0005),
                push_downward_joint5_s=float(np.count_nonzero(take&(tau*gain<0))*.0005),
                mean_abs_Fx_N=float(np.mean(abs(px[take]))),mean_abs_Fz_N=float(np.mean(abs(pz[take]))),
                normal_Z_abs_impulse_Ns=abs_int(col(steps,'ee_object_normal_N_z')),
                tangent_Z_abs_impulse_Ns=abs_int(col(steps,'ee_object_tangent_N_z')),
                horizontal_abs_angular_impulse_Nms=abs_int(horiz),
                vertical_abs_angular_impulse_Nms=abs_int(vertical),
                contact_centroid_offset_Z_mm=float(1000*np.nanmedian((col(steps,'contact_centroid_m_z')-col(steps,'joint5_center_m_z'))[take])),
                max_jacobian_difference_Nm=float(np.nanmax(np.abs(col(steps,'tau5_ee_object_Nm')-col(steps,'tau5_jacobian_Nm')))),
                surface_face_counts={f'{a} {b}':c for (a,b),c in patch_count.items()},
                edge_candidates=sum(int(p.get('ee_face_candidates') or 0)>1 for p in points),
                contact_vertex_mappings=dict(Counter(p['boundary_selection'] for p in points)),
                force_elevation_active_deg_median=float(np.nanmedian(np.degrees(np.arctan2(pz[take],np.hypot(px[take],col(steps,'ee_object_N_y')[take]))))),
                windows=windows,around_onset=around)
    return data


def marks(ax,event):
    origin=event['first_contact_s']
    ax.axvline(0,color='#444444',lw=1,ls=':',label='First object touch / Push start')
    if event['retreat_s'] is not None:
        ax.axvline(event['retreat_s']-origin,color='#68894c',lw=1,ls='--',label='Push end / retreat start')
    if event['first_environment_contact_s'] is not None:
        t=event['first_environment_contact_s']-origin
        ax.axvline(t,color='#ba3b33',lw=1.4,ls='--',label='Push end / table contact')
    ax.grid(alpha=.22)


def time_figure(entries, filename, ylabel, series, secondary=()):
    fig,axes=plt.subplots(2,2,figsize=(12.4,7.3),layout='constrained')
    for ax,(event,steps,points) in zip(axes.flat,entries):
        origin=col(steps,'t_s')
        for i,(key,label,scale) in enumerate(series):
            ax.plot(origin,col(steps,key)*scale,color=STYLE[i],lw=1.05,label=label)
        if secondary:
            twin=ax.twinx()
            for j,(key,label,scale) in enumerate(secondary,len(series)):
                twin.plot(origin,col(steps,key)*scale,color=STYLE[j],lw=1.,ls='--',label=label)
            twin.set_ylabel('Z error [mm]')
            twin.legend(loc='center right',fontsize=7)
        marks(ax,event)
        ax.set(title=event['case'],xlabel='Time from first object contact [s]',ylabel=ylabel)
        ax.legend(loc='best',fontsize=7)
    fig.savefig(OUT/filename,dpi=150)
    plt.close(fig)


def direction_plot(entries):
    fig,axes=plt.subplots(2,2,figsize=(12.4,7.7),layout='constrained')
    for ax,(event,steps,_) in zip(axes.flat,entries):
        x,z=col(steps,'ee_m_x')*1000,col(steps,'ee_m_z')*1000
        ax.plot(col(steps,'target_m_x')*1000,col(steps,'target_m_z')*1000,'--',label='Target wrist',color=STYLE[0])
        ax.plot(x,z,label='Actual wrist',color=STYLE[1])
        pxx,pzz=col(steps,'contact_centroid_m_x')*1000,col(steps,'contact_centroid_m_z')*1000
        fx,fz=col(steps,'ee_object_N_x'),col(steps,'ee_object_N_z')
        ids=np.flatnonzero(np.isfinite(pxx))[::max(1,np.isfinite(pxx).sum()//19)]
        ax.quiver(pxx[ids],pzz[ids],fx[ids],fz[ids],scale_units='xy',angles='xy',scale=.45,
                  width=.004,color=STYLE[2],label='Robot reactions (2.22 mm/N)')
        for key,color,label in [('first_contact_s','#444444','Object touch / Push start'),
                                ('push_end_s','#68894c','Push end / retreat if entered'),
                                ('first_environment_contact_s','#ba3b33','Table contact')]:
            if event[key] is not None:
                i=int(np.argmin(abs(col(steps,'time_s')-event[key])))
                ax.scatter(x[i],z[i],c=color,marker='x',label=label)
        ax.set(title=event['case'],xlabel='World X [mm]',ylabel='World Z [mm]',aspect='equal')
        ax.legend(fontsize=7);ax.grid(alpha=.22)
    fig.savefig(OUT/'10_xz_and_reaction.png',dpi=160)
    plt.close(fig)


def local_triangles(entries):
    fig=plt.figure(figsize=(13,9),layout='constrained')
    for i,(event,_,points) in enumerate(entries,1):
        ax=fig.add_subplot(2,2,i,projection='3d')
        t=col(points,'t_s')
        force=col(points,'normal_force_N')
        targets=[t.min(),t[np.argmax(force)],t[np.argmin(abs(t-np.quantile(t,.83)))]]
        origin=np.array([col(points,'contact_m_'+k)[0] for k in 'xyz'])*1000
        bounds=[]
        for tt,color in zip(targets,STYLE):
            chosen=np.flatnonzero(abs(t-tt)<1e-8)
            polys=[]
            for j in chosen:
                r=points[j]
                tri=np.array([[float(r[f'v{v}_m_{k}'])*1000 for k in 'xyz'] for v in range(1,4)])-origin
                polys.append(tri)
            ax.add_collection3d(Poly3DCollection(polys,facecolors=color,edgecolors=color,alpha=.26))
            p=np.array([[float(points[j]['contact_m_'+k])*1000 for k in 'xyz'] for j in chosen])-origin
            ax.scatter(*p.T,color=color,s=18,label=f'{tt*1000:.1f} ms since touch')
            bounds.extend(polys)
        ax.auto_scale_xyz(*np.concatenate(bounds).T)
        ax.set(title=event['case'],xlabel='Relative X [mm]',ylabel='Relative Y [mm]',zlabel='Relative Z [mm]')
        ax.legend(fontsize=8)
    fig.savefig(OUT/'11_local_flex_triangles.png',dpi=155)
    plt.close(fig)


def shared_time(entries):
    fig,axs=plt.subplots(4,4,figsize=(15.2,9.3),sharex='col',layout='constrained')
    specs=[('ee_object_N_z','Object reaction Fz [N]',1.),('tau5_ee_object_Nm','Object contact τ5 [N m]',1.),
           ('ee_pitch_deg','Actual EE pitch [deg]',1.),('ee_m_z','Actual wrist Z [mm]',1000.)]
    for i,(event,steps,_) in enumerate(entries):
        axs[0,i].set_title(event['case'])
        for j,(key,label,scale) in enumerate(specs):
            ax=axs[j,i]
            ax.plot(col(steps,'t_s'),col(steps,key)*scale,color=STYLE[j],lw=1.05)
            marks(ax,event)
            if i==0: ax.set_ylabel(label)
            if j==3: ax.set_xlabel('Time from first touch [s]')
    axs[0,0].legend(fontsize=6,loc='best')
    fig.savefig(OUT/'12_shared_time_force_moment_pose.png',dpi=165)
    plt.close(fig)


def main():
    events=json.loads((OUT/'events.json').read_text())
    entries=[(e,read(OUT/f"{e['case']}_steps.csv"),read(OUT/f"{e['case']}_contacts.csv")) for e in events]
    summary=[stats(*entry) for entry in entries]
    (OUT/'hypothesis_evidence.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
    specs=[
      ('01_z_tracking.png','Wrist Z [mm]',[('target_m_z','Command',1000.),('ee_m_z','Actual',1000.)],[('z_error_mm','Tracking error',1.)]),
      ('02_ee_pitch.png','EE forward pitch [deg]',[('target_pitch_deg','Target',1.),('ee_pitch_deg','Actual',1.)],[]),
      ('03_surface_pitch.png','Facing-normal pitch [deg]',[('object_pitch_deg','Flex weighted pitch',1.),('ee_surface_pitch_deg','Gripper face weighted pitch',1.),('expected_object_pitch_deg','Expected flex',1.),('expected_ee_surface_pitch_deg','Expected gripper',1.)],[]),
      ('04_relative_surface.png','Surface angles [deg]',[('relative_angle_deg','Weighted 3D mismatch',1.),('pitch_difference_deg','Signed pitch difference',1.),('yaw_difference_deg','Signed yaw difference',1.),('expected_relative_angle_deg','Expected 3D mismatch',1.),('object_normal_spread_deg','Max local normal deviation',1.)],[]),
      ('05_reaction_components.png','Object reaction on PiPER [N]',[(f'ee_object_N_{k}','F'+k,1.) for k in 'xyz'],[]),
      ('06_normal_and_friction.png','Robot reaction components [N]',[('ee_object_normal_N_norm','Normal resultant',1.),('ee_object_tangent_N_norm','Friction resultant',1.),('ee_object_normal_N_z','Normal Fz',1.),('ee_object_tangent_N_z','Friction Fz',1.)],[]),
      ('07_joint5_moments.png','Joint 5 torque [N m]',[('tau5_ee_object_Nm','Object contact',1.),('qfrc_actuator_5','Actuator',1.),('tau5_horizontal_Nm','Moment from Fx,Fy',1.),('tau5_vertical_Nm','Moment from Fz',1.),('qfrc_bias_5','Dynamic bias',1.)],[]),
      ('08_joint5_angles.png','Joint 5 angle [deg]',[('j5_target_rad','Command',180/np.pi),('j5_actual_rad','Actual',180/np.pi),('j5_error_deg','Actual - command',1.)],[]),
      ('09_contact_position.png','EE–object contact centroid [mm]',[(f'contact_centroid_m_{k}',k.upper(),1000.) for k in 'xyz'],[]),
    ]
    for filename,label,series,secondary in specs:
        time_figure(entries,filename,label,series,secondary)
    direction_plot(entries)
    local_triangles(entries)
    shared_time(entries)
    for row in summary:
        print(row['case'],'J',row['J'],'first force (ms)',row['first_force_rel_s']*1000,
              'mean |Fx|, |Fz|',row['mean_abs_Fx_N'],row['mean_abs_Fz_N'],
              'horizontal / vertical |moment| exposure',row['horizontal_abs_angular_impulse_Nms'],row['vertical_abs_angular_impulse_Nms'],flush=True)


if __name__=='__main__':
    main()
