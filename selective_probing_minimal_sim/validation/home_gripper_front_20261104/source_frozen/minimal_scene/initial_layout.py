"""Place the specimen in front of the unchanged home gripper using pad support bounds."""
import mujoco
import numpy as np


def apply_home_gripper_layout(material,fixture,dimensions,clearance,robot):
    if clearance<=0:raise ValueError('Positive initial front clearance required')
    m=mujoco.MjModel.from_xml_path(str(robot/'piper.xml'));d=mujoco.MjData(m)
    key=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'home')
    mujoco.mj_resetDataKeyframe(m,d,key)
    dev=material['piper_scene_development_only'];opening=dev['initial_gripper_joint7_m']
    d.qpos[6:8]=[opening,-opening];mujoco.mj_forward(m,d)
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
