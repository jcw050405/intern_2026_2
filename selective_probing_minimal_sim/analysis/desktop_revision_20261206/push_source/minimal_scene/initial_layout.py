"""Place the specimen in front of the unchanged home gripper using pad support bounds."""
import mujoco
import numpy as np
import copy


def home_state(robot,material):
    m=mujoco.MjModel.from_xml_path(str(robot/'piper.xml'));d=mujoco.MjData(m)
    if 'initial_arm_qpos' in material:
        q=np.asarray(material['initial_arm_qpos'],dtype=float)
        if q.shape!=(6,) or not np.isfinite(q).all():raise ValueError('Six finite initial arm angles required')
        mujoco.mj_resetData(m,d);d.qpos[:6]=q;d.ctrl[:6]=q
    else:
        mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'home'))
    opening=material['piper_scene_development_only']['initial_gripper_joint7_m']
    d.qpos[6:8]=[opening,-opening];d.ctrl[-1]=opening;d.qvel[:]=0
    mujoco.mj_fwdPosition(m,d)
    return m,d


def apply_home_gripper_layout(material,fixture,dimensions,clearance,robot):
    if clearance<=0:raise ValueError('Positive initial front clearance required')
    m,d=home_state(robot,material)
    dev=material['piper_scene_development_only']
    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
    R=d.xmat[wrist].reshape(3,3);forward=R[:,2].copy();forward[2]=0;forward/=np.linalg.norm(forward)
    if forward[0]<=0:raise ValueError('Home gripper must face approved world +x push direction')
    pads=[]
    for name in ['link7','link8']:
        body=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,name)
        pads.extend(g for g in range(m.ngeom) if m.geom_bodyid[g]==body and m.geom_type[g]==mujoco.mjtGeom.mjGEOM_BOX)
    if len(pads)!=4:raise ValueError('Expected original four finger collision boxes')
    front=max(float(d.geom_xpos[g]@forward+np.abs(d.geom_xmat[g].reshape(3,3).T@forward)@m.geom_size[g]) for g in pads)
    center=d.geom_xpos[pads].mean(axis=0)
    radius=.0003  # Unchanged flex collision radius in build_piper_scene.
    center+=forward*(front+clearance+radius+np.abs(forward)@np.asarray(dimensions)/2-center@forward)
    old_center=np.asarray(dev['block_center_m']).copy();center[2]=old_center[2]
    delta=center-old_center
    dev['block_center_m']=center.tolist()
    dev['table_center_m']=(np.asarray(dev['table_center_m'])+delta).tolist()
    fixture['mouth_world_m']=(np.asarray(fixture['mouth_world_m'])+delta).tolist()
    jp=np.zeros((3,m.nv));jr=jp.copy();mujoco.mj_jacBody(m,d,jp,jr,wrist)
    sv=np.linalg.svd(np.vstack([jp[:,:6],jr[:,:6]]),compute_uv=False)
    return dict(mode='home_gripper_front',initial_arm_qpos=d.qpos[:6].tolist(),
                initial_finger_qpos=d.qpos[6:8].tolist(),wrist_world_m=d.xpos[wrist].tolist(),
                wrist_R_world=R.tolist(),forward_horizontal_world=forward.tolist(),
                pad_centers_world_m=d.geom_xpos[pads].tolist(),pad_front_projection_m=front,
                flex_collision_radius_m=radius,
                front_gap_m=float(center@forward-np.abs(forward)@np.asarray(dimensions)/2-radius-front),
                object_center_world_m=center.tolist(),translation_from_legacy_m=delta.tolist(),
                table_center_world_m=dev['table_center_m'],slot_mouth_world_m=fixture['mouth_world_m'],
                jacobian_singular_values=sv.tolist(),jacobian_condition=float(sv[0]/sv[-1]))


def apply_home_contact_layout(material,fixture,dimensions,clearance,robot,task,height_ratio,push_working_clearance_m=0.,working_clearance_m=0.):
    """Translate the environment to the home grasp/contact frame, not past the fingertips."""
    layout=apply_home_gripper_layout(copy.deepcopy(material),copy.deepcopy(fixture),dimensions,clearance,robot)
    wrist=np.asarray(layout['wrist_world_m']);Rhome=np.asarray(layout['wrist_R_world'])
    distal=np.asarray(layout['pad_centers_world_m'])[[0,2]].mean(axis=0)
    local=Rhome.T@(distal-wrist)
    Rtarget=Rhome
    if task=='insertion':
        # Read the existing orientation requirement from the original target function.
        from grasp_insertion_geometry import grasp_target
        m,d=home_state(robot,material)
        d.qpos[6:8]=[dimensions[1]/2,-dimensions[1]/2];mujoco.mj_forward(m,d)
        _,Rtarget=grasp_target(m,d,np.zeros(3),0.,height_ratio,dimensions[1],dimensions[2])
    pad_target=wrist+Rtarget@local
    if task not in ['lift','push','insertion']:raise ValueError(task)
    old_center=np.asarray(material['piper_scene_development_only']['block_center_m']).copy()
    top=pad_target[2]-height_ratio*dimensions[2]
    if task=='insertion':top-=layout['flex_collision_radius_m']  # grasp_target uses the actual material-node bottom.
    center=pad_target.copy();center[2]=top+dimensions[2]/2+.0005
    if task=='push':center[:2]=layout['object_center_world_m'][:2]
    working=push_working_clearance_m if task=='push' else working_clearance_m
    if working:
        if working<0:raise ValueError('Positive working clearance required')
        # Raise the work surface for a nonsingular contact pose. Translate it
        # forward enough that its front edge stays beyond the HOME fingertips.
        forward=np.asarray(layout['forward_horizontal_world']);dev=material['piper_scene_development_only']
        shifted_table=np.asarray(dev['table_center_m'])+center-old_center
        edge=float(shifted_table@forward-np.abs(forward)@np.asarray(dev['table_halfsize_m']))
        ready_distance=max(dimensions[0]+clearance,push_working_clearance_m/2)
        forward_shift=max(0.,layout['pad_front_projection_m']+clearance-edge,ready_distance)
        center+=forward*forward_shift;center[2]+=working
    delta=center-old_center;dev=material['piper_scene_development_only']
    dev['block_center_m']=center.tolist();dev['table_center_m']=(np.asarray(dev['table_center_m'])+delta).tolist()
    fixture['mouth_world_m']=(np.asarray(fixture['mouth_world_m'])+delta).tolist()
    forward=np.asarray(layout['forward_horizontal_world'])
    layout.update(mode='home_contact_frames',task=task,placement_height_ratio=height_ratio,
                  working_clearance_m=working,
                  push_working_clearance_m=push_working_clearance_m if task=='push' else 0.,
                  push_preapproach_m=max(dimensions[0]+clearance,push_working_clearance_m/2) if task=='push' and push_working_clearance_m else 0.,
                  contact_reference_world_m=pad_target.tolist(),required_grasp_R_world=Rtarget.tolist(),
                  home_alignment_translation_m=float(np.linalg.norm(pad_target-Rtarget@local-wrist)),
                  object_center_world_m=center.tolist(),translation_from_legacy_m=delta.tolist(),
                  table_center_world_m=dev['table_center_m'],slot_mouth_world_m=fixture['mouth_world_m'],
                  front_gap_m=float(center@forward-np.abs(forward)@np.asarray(dimensions)/2-layout['flex_collision_radius_m']-layout['pad_front_projection_m']),
                  front_gap_definition='forward plane separation; negative for an object between OPEN fingers, not penetration')
    return layout
