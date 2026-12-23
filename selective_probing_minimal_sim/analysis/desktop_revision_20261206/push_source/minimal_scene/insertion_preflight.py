"""Forward-kinematic geometry gate. Scratch configurations are NOT physical runs."""
from pathlib import Path
import json,math
import numpy as np
import mujoco
from build_piper_scene import DEFAULT_ROBOT,build_scene,load_config
from push_development import solve_offset
from push_observation import contact_group
from insertion_scene import build_insertion_scene,FIXTURE_NAMES
from insertion_geometry import wide_gap,box_extent


def make_path(m,d,c):
    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');pad=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'link7_collision_0')
    home=d.qpos[:6].copy();origin=d.xpos[wrist].copy();R=d.xmat[wrist].reshape(3,3).copy()
    bottom=c['nominal_block_center_m'][2]-.015
    dz=c['table_top_m']+c['grasp_height_ratio_H0']*.03-d.geom_xpos[pad,2]
    lift=c['fixture']['mouth_world_m'][2]+c['entry_clearance_m']-bottom
    shift=c['fixture']['mouth_world_m'][0]-c['nominal_block_center_m'][0]
    final=c['fixture']['mouth_world_m'][2]-c['target_depth_m']-bottom
    # IK residual is checked by geometry_gate. Store intended world wrist target too.
    path=[];qseed=home
    for phase,start,end in [('approach',[0,0],[0,dz]),('transfer_up',[0,dz],[0,dz+lift]),('transfer_over',[0,dz+lift],[shift,dz+lift]),('insert',[shift,dz+lift],[shift,dz+final])]:
        n=max(1,math.ceil(np.linalg.norm(np.array(end)-start)/.001))
        segment=[]
        for i in range(n+1):
            dx,z=np.array(start)+(np.array(end)-start)*i/n
            qseed=solve_offset(m,qseed,origin,R,float(dx),float(z))
            segment.append({'q':qseed.tolist(),'target':(origin+[dx,0,z]).tolist()})
        path.append({'phase':phase,'distance_m':float(np.linalg.norm(np.array(end)-start)),'samples':segment})
    return path,origin,R


def geometry_gate(m,d,c,path):
    fix=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,n) for n in FIXTURE_NAMES]
    robot=[g for g in range(m.ngeom) if contact_group(m,g) in ['tool','other_robot'] and (m.geom_contype[g] or m.geom_conaffinity[g])]
    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
    j7=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')];j8=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint8')]
    smallest=1.;first=None;ik=0.;count=0;insert_first=None
    checked=[]
    for segment in path:
        checked.append(segment)
        if segment['phase']=='approach':
            checked.append({'phase':'close','samples':[{**segment['samples'][-1],'gap_m':float(g)} for g in np.linspace(.07,c['final_gap_m'],25)]})
    for segment in checked:
        for item in segment['samples']:
            gap=item.get('gap_m',.07 if segment['phase']=='approach' else c['final_gap_m'])
            d.qpos[:6]=item['q'];d.qpos[j7]=gap/2;d.qpos[j8]=-gap/2;mujoco.mj_forward(m,d)
            ik=max(ik,float(np.linalg.norm(d.xpos[wrist]-item['target'])))
            for g in robot:
                for f in fix:
                    dist=float(mujoco.mj_geomDistance(m,d,g,f,.2,None));count+=1
                    smallest=min(smallest,dist)
                    if dist<0:
                        event={'phase':segment['phase'],'robot_geom_id':g,'robot_geom_name':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,g),'fixture':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,f),'signed_distance_m':dist,'wrist_world_m':d.xpos[wrist].tolist()}
                        if first is None:first=event
                        if segment['phase']=='insert' and insert_first is None:insert_first=event
    return {'pass':smallest>=0 and ik<1e-5,'min_robot_fixture_distance_m':smallest,'max_ik_position_error_m':ik,'first_collision':first,'first_insert_collision':insert_first,'distance_queries':count,'resolution_m':.001,'scope':'sampled ideal closed-gripper kinematics; no physical grasp guarantee; runtime contact monitoring required'}


def preflight(output):
    from build_piper_scene import ROOT
    p=Path(output);p.mkdir(exist_ok=False)
    material=load_config(ROOT/'config/push_scene_development.json');material['timestep_s']=.0005
    (p/'scene_config.json').write_text(json.dumps(material,indent=2))
    base=build_scene(DEFAULT_ROBOT,p/'scene_config.json',p/'base.xml');m=mujoco.MjModel.from_xml_path(str(base));d=mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(m,d)
    c={'status':'approved engineering baseline; uncalibrated fixture; not final research condition','timestep_s':.0005,'grasp_height_ratio_H0':.8,'final_gap_m':.027,'closing_gap_speed_m_s':.01,'insertion_speed_m_s':.01,'transfer_speed_m_s':.02,'target_depth_m':.015,'entry_clearance_m':.005,'settle_s':.5,'grasp_settle_s':.2,'terminal_observe_s':.2,'detail_period_s':.01,'table_top_m':.35,'nominal_block_center_m':material['piper_scene_development_only']['block_center_m'],'fixture':{'mouth_world_m':[.56,.0014,.385],'gap_m':.027,'length_m':.08,'wall_thickness_m':.005,'cavity_depth_m':.020,'friction':[.5,.005,.0001],'solref':[.02,1.],'solimp':[.9,.95,.001,.5,2.]}}
    path,origin,R=make_path(m,d,c)
    j7=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')];j8=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint8')]
    d.qpos[:6]=path[0]['samples'][-1]['q'];d.qpos[j7]=.0135;d.qpos[j8]=-.0135;mujoco.mj_forward(m,d)
    pads=[g for g in range(m.ngeom) if contact_group(m,g)=='tool' and m.geom_type[g]==mujoco.mjtGeom.mjGEOM_BOX]
    envelope=[];shapes=[]
    for g in pads:
        ext=box_extent(d.geom_xmat[g].reshape(3,3),m.geom_size[g]);pos=d.geom_xpos[g]
        envelope.extend([pos[1]-ext[1]-c['fixture']['mouth_world_m'][1],pos[1]+ext[1]-c['fixture']['mouth_world_m'][1]])
        shapes.append({'name':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,g),'halfsize_local_m':m.geom_size[g].tolist(),'center_world_m':pos.tolist(),'world_extent_m':ext.tolist(),'bottom_above_nominal_object_bottom_m':float(pos[2]-ext[2]-(c['nominal_block_center_m'][2]-.015))})
    # Round UP to whole millimeter, preserving >=2mm each-side geometric margin.
    wide=math.ceil(wide_gap(envelope,float(m.flex_radius[0]),.002)*1000)/1000
    report={'physics_steps':0,'pad_shapes_at_nominal_grasp':shapes,'wide_gap_m':wide,'wide_gap_derivation':{'external_y_limits_m':[min(envelope),max(envelope)],'minimum_each_side_margin_m':.002,'rounding':'up to 1mm'},'cases':{}}
    for label,gap in [('wide',wide),('narrow',.027)]:
        case=json.loads(json.dumps(c));case['fixture']['gap_m']=gap
        scene=build_insertion_scene(DEFAULT_ROBOT,p/'scene_config.json',case['fixture'],p/(label+'.xml'))
        cm=mujoco.MjModel.from_xml_path(str(scene));cd=mujoco.MjData(cm)
        mujoco.mj_resetDataKeyframe(cm,cd,mujoco.mj_name2id(cm,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(cm,cd)
        report['cases'][label]=geometry_gate(cm,cd,case,path)
        (p/(label+'_config.json')).write_text(json.dumps(case,indent=2))
    (p/'path.json').write_text(json.dumps(path));(p/'geometry.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    import sys
    preflight(sys.argv[1])
