"""Actual PiPER IK/collision queries for distal upper-pad vertical Insertion."""
import math
import numpy as np
import mujoco
from execution_failures import IKError
from push_observation import contact_group
from insertion_scene import FIXTURE_NAMES


def action_gap(width,precompression):return width*(1-precompression)


def clear_above_mouth(vertices,mouth_z,radius):return float(np.asarray(vertices)[:,2].min())-radius>mouth_z


def validate_action(c):
    for k in ['precompression_fraction','grasp_height_ratio_H0','insertion_tilt_deg']:
        if not isinstance(c.get(k),(int,float)) or not math.isfinite(c[k]):raise ValueError(k)
    if not 0<=c['precompression_fraction']<1 or not 0<c['grasp_height_ratio_H0']<=1:raise ValueError('Invalid action fraction')
    if abs(c['insertion_tilt_deg'])>20:raise ValueError('Outside bounded development tilt')


def rectangle_overlap_area(a,b):
    return max(0.,min(a[1],b[1])-max(a[0],b[0]))*max(0.,min(a[3],b[3])-max(a[2],b[2]))


def axis_rotation(axis,angle):
    x=np.asarray(axis,dtype=float);x=x/np.linalg.norm(x);K=np.array([[0,-x[2],x[1]],[x[2],0,-x[0]],[-x[1],x[0],0]])
    return np.eye(3)+math.sin(angle)*K+(1-math.cos(angle))*(K@K)


def tilt_target(reference,current,axis,angle_deg,wrist,center):
    target=axis_rotation(axis,math.radians(angle_deg))@reference
    return center+(target@current.T)@(wrist-center),target


def rotation_vector(R):
    angle=math.acos(float(np.clip((np.trace(R)-1)/2,-1,1)))
    if angle<1e-10:return np.zeros(3)
    if abs(math.sin(angle))<1e-6:
        vals,vecs=np.linalg.eig(R);axis=vecs[:,np.argmin(abs(vals-1))].real;return axis/np.linalg.norm(axis)*angle
    return np.array([R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1]])*angle/(2*math.sin(angle))


def solve_pose(m,seed,target,R,position_tolerance=2e-5,rotation_tolerance=1e-5):
    d=mujoco.MjData(m);bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');q=np.asarray(seed).copy()
    for _ in range(400):
        d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d)
        err=np.r_[target-d.xpos[bid],rotation_vector(R@d.xmat[bid].reshape(3,3).T)]
        # A near-zero wrist joint makes the exact manufactured lateral offset
        # ill-conditioned. Separate, explicit numerical pose tolerances.
        if np.linalg.norm(err[:3])<position_tolerance and np.linalg.norm(err[3:])<rotation_tolerance:return q
        jp=np.zeros((3,m.nv));jr=jp.copy();mujoco.mj_jacBody(m,d,jp,jr,bid);J=np.vstack([jp[:,:6],jr[:,:6]])
        dq=J.T@np.linalg.solve(J@J.T+1e-6*np.eye(6),err)
        q=np.clip(q+np.clip(dq,-.08,.08),m.jnt_range[:6,0]+1e-6,m.jnt_range[:6,1]-1e-6)
    raise IKError(f'IK target not reached: {target.tolist()} err={np.linalg.norm(err)}')


def pose_segment(m,seed,p0,R0,p1,R1,gap,phase,resolution=.001):
    rot=rotation_vector(R1@R0.T);angle=np.linalg.norm(rot)
    n=max(1,math.ceil(np.linalg.norm(p1-p0)/resolution),math.ceil(angle/math.radians(1)))
    q=seed;items=[]
    for i in range(n+1):
        f=i/n;R=axis_rotation(rot,angle*f)@R0 if angle>1e-10 else R0.copy();p=p0+(p1-p0)*f
        q=solve_pose(m,q,p,R);items.append({'q':q.tolist(),'p':p.tolist(),'R':R.tolist(),'gap_m':gap})
    return {'phase':phase,'distance_m':float(np.linalg.norm(p1-p0)),'angle_rad':float(angle),'items':items}


def grasp_target(m,d,object_center,bottom,h,gap,height_m=.03):
    # Distal (0) pad centered on the object; rear (1) pad remains behind it.
    bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');pads=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_0') for i in [7,8]]
    s=mujoco.MjData(m);mujoco.mj_copyData(s,m,d);s.qpos[6:8]=[gap/2,-gap/2];mujoco.mj_fwdPosition(m,s)
    local=(s.geom_xpos[pads].mean(axis=0)-s.xpos[bid])@s.xmat[bid].reshape(3,3)
    R=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
    pad=np.array([object_center[0],object_center[1],bottom+h*height_m])
    return pad-R@local,R


def joint_tilt_segment(m,seed,target,rotation,gap,phase):
    """Same final tilt pose, continuous joint route near the wrist singularity.

    Linear Cartesian pose interpolation can request unreachable intermediate
    poses even with reachable endpoints. FK waypoints remain collision-gated;
    this planner never writes the live simulation state.
    """
    q0=np.asarray(seed).copy();q1=solve_pose(m,q0,np.asarray(target),rotation)
    n=max(2,math.ceil(float(np.sum(np.abs(q1-q0)))*.7/.0005))
    d=mujoco.MjData(m);bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');items=[]
    for alpha in np.linspace(0,1,n+1):
        q=q0+alpha*(q1-q0);d.qpos[:6]=q;d.qpos[6:8]=[gap/2,-gap/2];mujoco.mj_fwdPosition(m,d)
        items.append(dict(q=q.tolist(),p=d.xpos[bid].tolist(),R=d.xmat[bid].reshape(3,3).tolist(),gap_m=gap))
    distance=sum(float(np.linalg.norm(np.asarray(b['p'])-a['p'])) for a,b in zip(items,items[1:]))
    angle=sum(float(np.linalg.norm(rotation_vector(np.asarray(b['R'])@np.asarray(a['R']).T))) for a,b in zip(items,items[1:]))
    return dict(phase=phase,distance_m=distance,angle_rad=angle,items=items,trajectory_kind='joint_interpolation_to_same_tilt_pose')


def task_pose_segment(m,seed,p0,R0,target,Rtarget,gap,phase):
    # Reuse the proven bounded joint route when Cartesian intermediate poses
    # cross the wrist singularity. End pose and collision checks are unchanged.
    if phase in ['tilt','transport','push_preapproach']:
        segment=joint_tilt_segment(m,seed,target,Rtarget,gap,phase)
        segment['max_orientation_deviation_rad']=max(float(np.linalg.norm(rotation_vector(np.asarray(i['R'])@Rtarget.T))) for i in segment['items'])
        return segment
    return pose_segment(m,seed,p0,R0,target,Rtarget,gap,phase)


def collision_gate(m,initial,segments):
    d=mujoco.MjData(m);mujoco.mj_copyData(d,m,initial)
    fixtures=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,n) for n in FIXTURE_NAMES]
    table=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'research_table')
    robots=[g for g in range(m.ngeom) if contact_group(m,g) in ['tool','other_robot'] and (m.geom_contype[g] or m.geom_conaffinity[g])]
    minfix=1.;mintable=1.;first=None;self_first=None;position_error=0.;rotation_error=0.
    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
    for seg in segments:
        for item in seg['items']:
            d.qpos[:6]=item['q'];d.qpos[6:8]=[item['gap_m']/2,-item['gap_m']/2];mujoco.mj_fwdPosition(m,d)
            position_error=max(position_error,float(np.linalg.norm(d.xpos[wrist]-item['p'])))
            rotation_error=max(rotation_error,float(np.linalg.norm(rotation_vector(np.array(item['R'])@d.xmat[wrist].reshape(3,3).T))))
            for g in robots:
                mintable=min(mintable,float(mujoco.mj_geomDistance(m,d,g,table,.2,None)))
                for f in fixtures:
                    dist=float(mujoco.mj_geomDistance(m,d,g,f,.2,None));minfix=min(minfix,dist)
                    if dist<0 and first is None:first={'phase':seg['phase'],'robot_geom_id':g,'robot_geom':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,g),'fixture':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,f),'distance_m':dist}
            for con in d.contact:
                if con.dist>=0 or con.exclude or np.any(con.flex>=0):continue
                if all(int(g) in robots for g in con.geom) and self_first is None:self_first={'phase':seg['phase'],'geom_ids':con.geom.tolist(),'dist_m':float(con.dist)}
    return {'pass':minfix>=0 and mintable>=0 and self_first is None and position_error<2e-5 and rotation_error<1e-5,'max_ik_position_error_m':position_error,'max_ik_rotation_error_rad':rotation_error,'min_robot_fixture_distance_m':minfix,'min_robot_table_distance_m':mintable,'first_fixture_collision':first,'first_self_collision':self_first,'scope':'<=1mm/1deg sampled collision geometry, nominal ideal carried object only; actual physics still required'}


def nominal_path(m,d,c):
    bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');p=d.xpos[bid].copy();R=d.xmat[bid].reshape(3,3).copy();q=d.qpos[:6].copy()
    obj=d.flexvert_xpos.mean(axis=0);bottom=d.flexvert_xpos[:,2].min();gap=action_gap(.03,c['precompression_fraction'])
    target,Rg=grasp_target(m,d,obj,bottom,c['grasp_height_ratio_H0'],gap)
    p1=p+[0,0,c.get('preapproach_clearance_m',.02)]
    clearance=pose_segment(m,q,p,R,p1,R,.07,'preapproach_raise')
    q=np.array(clearance['items'][-1]['q']);p=p1
    approach=pose_segment(m,q,p,R,target,Rg,.07,'approach');out=[clearance,approach]
    q=np.array(approach['items'][-1]['q']);p=target;R=Rg
    out.append({'phase':'close','distance_m':0.,'angle_rad':0.,'items':[{**approach['items'][-1],'gap_m':float(g)} for g in np.linspace(.07,gap,25)]})
    mouth=np.array(c['fixture']['mouth_world_m']);lift=c['lift_command_m'];p1=p+[0,0,lift]
    seg=pose_segment(m,q,p,R,p1,R,gap,'lift');out.append(seg);q=np.array(seg['items'][-1]['q']);p=p1
    p1=p+np.array([mouth[0]-obj[0],mouth[1]-obj[1],0.]);seg=pose_segment(m,q,p,R,p1,R,gap,'transport');out.append(seg);q=np.array(seg['items'][-1]['q']);p=p1
    center=obj+[mouth[0]-obj[0],mouth[1]-obj[1],lift];T=axis_rotation([0,1,0],math.radians(c['insertion_tilt_deg']));p1=center+T@(p-center);R1=T@R
    seg=pose_segment(m,q,p,R,p1,R1,gap,'tilt');out.append(seg);q=np.array(seg['items'][-1]['q']);p=p1;R=R1
    predicted=(d.flexvert_xpos-obj)@T.T+center
    target_bottom=mouth[2]-c['target_depth_m'];p1=p+[0,0,target_bottom-predicted[:,2].min()]
    seg=pose_segment(m,q,p,R,p1,R,gap,'insert');out.append(seg)
    return out
