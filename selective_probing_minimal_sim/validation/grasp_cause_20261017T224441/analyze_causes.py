"""Read saved evidence; no physics steps and no changes to previous records."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
import mujoco
from cause_tools import restore

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'physics_20261017T222101'


def rows(path):
    with path.open() as f:return list(csv.DictReader(f))


def material_markers(folder,source):
    """Track fixed contact-adjacent material vertices in actual finite pad frames.

    Select nearest tetra vertex at each initially overlapping broad-face contact.
    These are material markers, not a claim that a migrating contact is the same vertex.
    """
    m=mujoco.MjModel.from_xml_path(str(source/'scene.xml'));d=restore(m,np.load(source/'lift_state.npz')['integration']);mujoco.mj_fwdPosition(m,d)
    a=np.load(folder/'trajectory.npz');tet=m.flex_elem.reshape(-1,4);result={}
    for side in [7,8]:
        for suffix in [0,1]:
            name=f'link{side}_collision_{suffix}';gid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name)
            pp=d.geom_xpos[gid];pr=d.geom_xmat[gid].reshape(3,3);ids=set()
            for c in d.contact:
                hit=np.flatnonzero(c.geom==gid)
                if not len(hit) or c.dist>0:continue
                fs=1-int(hit[0])
                if c.flex[fs]<0 or abs((pr.T@c.frame[:3])[2])<.9:continue
                if c.vert[fs]>=0:ids.add(int(c.vert[fs]))
                elif c.elem[fs]>=0:
                    candidates=tet[int(c.elem[fs])];ids.add(int(candidates[np.argmin(np.linalg.norm(d.flexvert_xpos[candidates]-c.pos,axis=1))]))
            if not ids:continue
            ids=sorted(ids);initial=(d.flexvert_xpos[ids]-pp)@pr
            # collision_1 is translated in the same finger frame from collision_0.
            i=side-7;last_R=a['pad_R'][-1,i];last_pos=a['pad_pos'][-1,i]
            if suffix:last_pos=last_pos+last_R@np.array([0.,-.03 if side==7 else .03,0.])
            final=(a['vertices'][-1,ids]-last_pos)@last_R;delta=final-initial
            size=m.geom_size[gid]
            result[name]={'vertex_ids':ids,'tangent_displacement_median_mm':float(np.median(np.linalg.norm(delta[:,:2],axis=1))*1000),
                'local_x_displacement_median_mm':float(np.median(delta[:,0])*1000),
                'normal_displacement_median_mm':float(np.median(delta[:,2])*1000),
                'initial_in_face_footprint_count':int(np.count_nonzero(np.all(np.abs(initial[:,:2])<=size[:2]+m.flex_radius[0],axis=1))),
                'final_in_face_footprint_count':int(np.count_nonzero(np.all(np.abs(final[:,:2])<=size[:2]+m.flex_radius[0],axis=1))),
                'marker_count':len(ids)}
    return result


def main():
    ref=HERE/'runs/reference_full';reference=np.load(ref/'trajectory.npz')
    reports={p.parent.name:json.loads(p.read_text()) for p in (HERE/'runs').glob('*/report.json')}
    summary={'scope':'cause-isolation engineering diagnostics; no physical calibration or task success claim','conditions':{}}
    old=np.load(OLD/'runs/grasp_dt05/trajectory.npz')
    summary['old_replay_exact']={}
    for phase in ['close','lift','hold']:
        i=np.flatnonzero(reference['phase']==phase)[-1];j=np.flatnonzero(old['phase']==phase)[-1]
        summary['old_replay_exact'][phase]={k:bool(np.array_equal(reference[k][i],old[k][j])) for k in ['qpos','qvel','ctrl','vertices']}
    assert all(all(v.values()) for v in summary['old_replay_exact'].values())
    uninterrupted=np.load(ref/'hold_state.npz');resumed=np.load(HERE/'runs/hold_base/final_state.npz')
    summary['restart_exact']={k:bool(np.array_equal(uninterrupted[k],resumed[k])) for k in ['qpos','qvel','ctrl','integration']}
    assert all(summary['restart_exact'].values())
    for name,report in sorted(reports.items()):
        if report['status']!='completed':
            summary['conditions'][name]={'status':'unsupported' if 'noslip not yet supported with flex' in report.get('error','') else 'failed','error':report.get('error')}
            continue
        folder=HERE/'runs'/name;a=np.load(folder/'trajectory.npz');r=rows(folder/'metrics.csv');hold=[x for x in r if x['phase']=='hold']
        source=folder if report['args']['prepare'] else ref;initial=np.load(source/'trajectory.npz');i=np.flatnonzero(initial['phase']=='lift')[-1]
        c0=initial['vertices'][i].mean(axis=0);c1=a['vertices'][-1].mean(axis=0)
        p0=initial['pad_pos'][i].mean(axis=0);p1=a['pad_pos'][-1].mean(axis=0);R0=initial['wrist_R'][i];R1=a['wrist_R'][-1]
        rel0=R0.T@(c0-p0);rel1=R1.T@(c1-p1)
        decomposition={'center_change_mm':float((c1[2]-c0[2])*1000),'pad_translation_mm':float((p1[2]-p0[2])*1000),
            'wrist_rotation_lever_mm':float(((R1-R0)@rel0)[2]*1000),'relative_motion_mm':float((R1@(rel1-rel0))[2]*1000)}
        assert abs(decomposition['center_change_mm']-sum(decomposition[k] for k in ['pad_translation_mm','wrist_rotation_lever_mm','relative_motion_mm']))<1e-10
        times=np.array([float(x['time_state_s']) for x in hold]);tail=[x for x in hold if float(x['time_state_s'])>=times[-1]-1]
        metrics={'status':'completed','bottom_after_lift_mm':float((initial['vertices'][i,:,2].min()-.35)*1000),
            'bottom_after_hold_mm':float(hold[-1]['bottom_m'])*1000,'decomposition':decomposition,
            'wrist_drop_mm':float((initial['wrist_pos'][i,2]-a['wrist_pos'][-1,2])*1000),
            'wrist_rotation_deg':float(np.degrees(np.arccos(np.clip((np.trace(R1@R0.T)-1)/2,-1,1)))),
            'model':report['model'],'wall_instrumented_s':report['wall_s'],'max_contact_penetration_mm':report['max_applied_penetration_m']*1000,
            'min_volume_ratio':min(float(x['volume_ratio_min']) for x in hold),'warnings':max(int(x['warnings']) for x in r),
            'inverted_observed':max(int(x['inverted']) for x in r),
            'max_force_projection_error_N':max(float(x['contact_force_projection_error_N']) for x in hold),
            'max_momentum_balance_error_N':max(float(x['momentum_balance_error_N']) for x in hold),
            'mean_momentum_balance_error_N':float(np.mean([float(x['momentum_balance_error_N']) for x in hold])),
            'min_finger_contact_counts':{g:min(int(x[g+'_contacts']) for x in hold) for g in ['finger7','finger8']},
            'end':{key:float(hold[-1][key]) for key in ['finger7_normal_N','finger8_normal_N','finger_support_z_N','normal_support_z_N','tangent_support_z_N','vertical_capacity_upper_N','normal_weighted_tangent_speed_m_s','normal_weight_saturated_fraction','inner_pad_gap_m']},
            'tail_mean':{key:float(np.mean([float(x[key]) for x in tail])) for key in ['finger_support_z_N','vertical_capacity_upper_N','normal_weighted_tangent_speed_m_s','normal_weight_saturated_fraction']},
            'actuators':{},'hold_windows':{}}
        start_time=times[-1]-4
        for lo,hi in [(0,.2),(.5,1),(2,3),(3,4)]:
            window=[x for x in hold if lo<float(x['time_state_s'])-start_time<=hi+1e-9]
            metrics['hold_windows'][f'{lo}-{hi}s']={key:float(np.mean([float(x[key]) for x in window])) for key in ['vertical_capacity_upper_N','normal_weighted_tangent_speed_m_s','normal_weight_saturated_fraction','finger_support_z_N']}
            metrics['hold_windows'][f'{lo}-{hi}s']['min_capacity_N']=min(float(x['vertical_capacity_upper_N']) for x in window)
        metrics['bottom_drop_mm']=metrics['bottom_after_lift_mm']-metrics['bottom_after_hold_mm']
        metrics['end_capacity_over_weight']=metrics['end']['vertical_capacity_upper_N']/(report['model']['mass_kg']*9.81)
        for aid,act in enumerate(report['model']['actuator_names']):
            values=np.array([float(x[act+'_actuator_force']) for x in hold]);limits=np.array(report['model']['forcerange'][aid]);ctrls=np.array([float(x[act+'_ctrl']) for x in hold]);clims=np.array(report['model']['ctrlrange'][aid])
            metrics['actuators'][act]={'end_qpos':float(hold[-1][act+'_qpos_end']),'end_ctrl':float(ctrls[-1]),
                'end_length_error':float(hold[-1][act+'_length_error_m_or_rad']),'max_abs_length_error':max(abs(float(x[act+'_length_error_m_or_rad'])) for x in hold),
                'peak_abs_output':float(np.max(np.abs(values))),'end_output':float(values[-1]),
                'force_limit_hits':int(np.count_nonzero(np.isclose(values,limits[0],atol=1e-9,rtol=0)|np.isclose(values,limits[1],atol=1e-9,rtol=0))),
                'ctrl_out_of_range':int(np.count_nonzero((ctrls<clims[0])|(ctrls>clims[1])))}
        contacts=rows(folder/'contacts.csv');hc=[x for x in contacts if x['phase']=='hold' and x['group'].startswith('finger') and float(x['normal_N'])>1e-8]
        metrics['contact_point_percentiles']={key:np.percentile([float(x[key]) for x in hc],[0,50,90,100]).tolist() for key in ['normal_N','utilization','tangent_speed_m_s']} if hc else {}
        metrics['friction_positive_power_fraction']=float(np.mean([float(x['friction_power_W'])>1e-10 for x in hc])) if hc else 0.
        metrics['contact_parameters_actual']=list({(float(x['solref0']),float(x['solref1']),float(x['solimp0']),float(x['solimp1']),float(x['solimp2'])) for x in hc})
        metrics['material_markers']=material_markers(folder,source)
        for k in ['qpos','qvel','ctrl','vertices']:assert np.isfinite(a[k]).all()
        assert metrics['warnings']==metrics['inverted_observed']==0
        assert metrics['max_force_projection_error_N']<1e-10
        # Interventions must not change mass, bulk elasticity, friction or actuator gains.
        m=mujoco.MjModel.from_binary_path(str(folder/'effective.mjb')) if (folder/'effective.mjb').exists() else mujoco.MjModel.from_xml_path(str(folder/'scene.xml'))
        original=mujoco.MjModel.from_xml_path(str(ref/'scene.xml'))
        for attr in ['flex_stiffness','flex_radius','flex_damping','flex_edgedamping','flex_edgestiffness']:
            np.testing.assert_array_equal(getattr(m,attr),getattr(original,attr))
        np.testing.assert_array_equal(m.body_mass[m.flex_vertbodyid],original.body_mass[original.flex_vertbodyid])
        for g in range(m.ngeom):
            gname=mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,g)
            if not gname:continue
            src=mujoco.mj_name2id(original,mujoco.mjtObj.mjOBJ_GEOM,gname)
            np.testing.assert_array_equal(m.geom_friction[g],original.geom_friction[src])
        for aid in range(m.nu):
            aname=mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_ACTUATOR,aid);src=mujoco.mj_name2id(original,mujoco.mjtObj.mjOBJ_ACTUATOR,aname)
            for attr in ['actuator_gainprm','actuator_biasprm','actuator_forcerange','actuator_ctrlrange']:
                np.testing.assert_array_equal(getattr(m,attr)[aid],getattr(original,attr)[src])
        if 'gripper' in report['model']['actuator_names']:
            j7=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')];j8=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint8')];aid=report['model']['actuator_names'].index('gripper')
            q7=float(a['qpos'][-1,j7]);q8=float(a['qpos'][-1,j8]);u=float(a['ctrl'][-1,aid])
            metrics['gap_decomposition_mm']={'command':2*u*1000,'actual':(q7-q8)*1000,'servo_contribution':2*(q7-u)*1000,'equality_contribution':-(q7+q8)*1000,'equality_error':(q7+q8)*1000}
        summary['conditions'][name]=metrics
    manifest=json.loads((HERE/'preserved_hashes.json').read_text());project=HERE.parent.parent
    changed=[name for name,h in manifest.items() if not (project/name).is_file() or hashlib.sha256((project/name).read_bytes()).hexdigest()!=h]
    allowed_file=HERE/'authorized_document_updates.json'
    allowed=json.loads(allowed_file.read_text()) if allowed_file.exists() else {}
    for name in changed:
        assert name in allowed,name
        update=allowed[name]
        assert hashlib.sha256((project/name).read_bytes()).hexdigest()==update['after_sha256']
        assert hashlib.sha256((HERE/update['backup']).read_bytes()).hexdigest()==manifest[name]==update['before_sha256']
    summary['preservation']={'checked':len(manifest),'unchanged':len(manifest)-len(changed),'authorized_document_updates':changed,'unapproved_changes':[]}
    summary['counts']={'attempted':len(reports),'completed':sum(x['status']=='completed' for x in reports.values()),'unsupported':sum(x.get('status')=='unsupported' for x in summary['conditions'].values())}
    assert len(reports)<=20
    (HERE/'analysis.json').write_text(json.dumps(summary,indent=2))
    table=['| Condition | bottom drop mm | pad dz mm | relative dz mm | end capacity / mg | end slip mm/s |','|---|---:|---:|---:|---:|---:|']
    for name,r in summary['conditions'].items():
        if r['status']!='completed':continue
        table.append(f"| {name} | {r['bottom_drop_mm']:.6f} | {r['decomposition']['pad_translation_mm']:.6f} | {r['decomposition']['relative_motion_mm']:.6f} | {r['end_capacity_over_weight']:.6f} | {r['end']['normal_weighted_tangent_speed_m_s']*1000:.6f} |")
    (HERE/'comparison.md').write_text('\n'.join(table)+'\n');print('\n'.join(table));print(summary['counts'],summary['preservation'])


if __name__=='__main__':main()
