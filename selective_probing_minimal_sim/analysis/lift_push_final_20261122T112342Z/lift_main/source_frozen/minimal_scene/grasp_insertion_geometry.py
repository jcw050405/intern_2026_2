"""Actual PiPER IK/collision queries for distal upper-pad vertical Insertion."""
import math
import threading
import numpy as np
import mujoco
from execution_failures import IKError
from push_observation import contact_group
from insertion_scene import FIXTURE_NAMES


_scratch_local=threading.local()


def _ik_scratch(m):
    """One reusable model-bound scratch per thread, bounded across episodes.

    Holding the actual model prevents pointer/ID reuse bugs. Replacing the
    last model releases its scratch; no unbounded global model registry.
    """
    cached=getattr(_scratch_local,'ik',None)
    if cached is None or cached['model'] is not m:
        cached=dict(model=m,data=mujoco.MjData(m),
                    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6'),
                    jp=np.zeros((3,m.nv)),jr=np.zeros((3,m.nv)),J=np.empty((6,6)),eye=np.eye(6))
        _scratch_local.ik=cached
    # Preserve the original fresh-MjData starting state on every solve.
    mujoco.mj_resetData(m,cached['data'])
    return cached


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
 """Bounded DLS with accepted descent steps and deterministic wrist branches.

 Joint limits and pose tolerances are unchanged. Alternate seeds find a
 configuration, never command a discontinuous live robot state.
 """
 tolp=position_tolerance;tolr=rotation_tolerance
 scratch=_ik_scratch(m);d=scratch['data'];bid=scratch['wrist'];low=m.jnt_range[:6,0]+1e-6;high=m.jnt_range[:6,1]-1e-6
 jp=scratch['jp'];jr=scratch['jr'];J=scratch['J'];eye=scratch['eye']
 def jacobian():
  jp.fill(0.);jr.fill(0.);mujoco.mj_jacBody(m,d,jp,jr,bid);J[:3]=jp[:,:6];J[3:]=jr[:,:6]
  return J
 def err(q):
  d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d);return np.r_[target-d.xpos[bid],rotation_vector(R@d.xmat[bid].reshape(3,3).T)]
 # Preserve the historical local DLS branch on already working paths.
 q=np.clip(np.asarray(seed).copy(),low,high)
 for _ in range(400):
  e=err(q)
  if np.linalg.norm(e[:3])<tolp and np.linalg.norm(e[3:])<tolr:return q
  J=jacobian()
  dq=J.T@np.linalg.solve(J@J.T+1e-6*eye,e)
  q=np.clip(q+np.clip(dq,-.08,.08),low,high)
 candidates=[np.asarray(seed).copy(),q.copy()]
 for sign in [-1,1]:
  for bend in [-.3,.3]:
   q=np.asarray(seed).copy();q[1:3]=[max(q[1],.15),min(q[2],-.2)];q[3:]=[sign*1.4,bend,-sign*1.4];candidates.append(q)
 logs=[]
 for seed2 in candidates:
  q=np.clip(seed2,low,high);lam=1e-6;hist=[]
  for it in range(250):
   e=err(q);cost=e@e;hist.append([float(np.linalg.norm(e[:3])),float(np.linalg.norm(e[3:]))])
   if hist[-1][0]<tolp and hist[-1][1]<tolr:return q
   J=jacobian()
   active=np.ones(6,bool);dq=np.zeros(6)
   for z in range(7):
    A=J[:,active];dq[:]=0;dq[active]=A.T@np.linalg.solve(A@A.T+lam*eye,e)
    outward=((q<=low+1e-7)&(dq<0))|((q>=high-1e-7)&(dq>0))
    if not np.any(outward&active):break
    active[outward]=False
   scale=min(1.,.15/max(np.max(np.abs(dq)),1e-30));dq*=scale
   accepted=False
   for ls in range(10):
    qnext=np.clip(q+dq*(.5**ls),low,high);en=err(qnext)
    if en@en<cost-1e-16:q=qnext;lam=max(1e-10,lam*.5);accepted=True;break
   if not accepted:
    lam=min(.1,lam*10)
    if lam>=.1:break
  logs.append(hist[-1])
 raise IKError(f'IK target not reached: {np.asarray(target).tolist()} residuals(position_m,rotation_rad)={logs}')

def pose_segment(m,seed,p0,R0,p1,R1,gap,phase,resolution=.001):
    rot=rotation_vector(R1@R0.T);angle=np.linalg.norm(rot)
    n=max(1,math.ceil(np.linalg.norm(p1-p0)/resolution),math.ceil(angle/math.radians(1)))
    q=seed;items=[]
    for i in range(n+1):
        f=i/n;R=axis_rotation(rot,angle*f)@R0 if angle>1e-10 else R0.copy();p=p0+(p1-p0)*f
        previous=np.asarray(q).copy()
        q=solve_pose(m,q,p,R)
        if i and np.max(np.abs(q-previous))>.25:raise IKError('Cartesian path requires a discontinuous wrist branch')
        items.append({'q':q.tolist(),'p':p.tolist(),'R':R.tolist(),'gap_m':gap})
    return {'phase':phase,'distance_m':float(np.linalg.norm(p1-p0)),'angle_rad':float(angle),'items':items}


def grasp_target(m,d,object_center,bottom,h,gap,height_m=.03):
    # Distal (0) pad centered on the object; rear (1) pad remains behind it.
    bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');pads=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_0') for i in [7,8]]
    s=mujoco.MjData(m);mujoco.mj_copyData(s,m,d);s.qpos[6:8]=[gap/2,-gap/2];mujoco.mj_fwdPosition(m,s)
    local=(s.geom_xpos[pads].mean(axis=0)-s.xpos[bid])@s.xmat[bid].reshape(3,3)
    R=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
    pad=np.array([object_center[0],object_center[1],bottom+h*height_m])
    return pad-R@local,R


def clear_proximal_grasp_target(m,d,target,R,gap,object_center,object_length,clearance=.001):
    """Keep low proximal pads off the table while distal pads still grasp the object.

    Only fore-aft contact location changes. Height, orientation, object and
    table are unchanged. The returned path still requires collision_gate.
    """
    target=np.asarray(target).copy();q=solve_pose(m,d.qpos[:6],target,R)
    s=mujoco.MjData(m);s.qpos[:6]=q;s.qpos[6:8]=[gap/2,-gap/2];mujoco.mj_fwdPosition(m,s)
    table=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'research_table')
    top=s.geom_xpos[table,2]+m.geom_size[table,2];front=s.geom_xpos[table,0]-m.geom_size[table,0];shift=0.
    for link in [7,8]:
        g=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,f'link{link}_collision_1');rot=s.geom_xmat[g].reshape(3,3);extent=np.abs(rot)@m.geom_size[g]
        if s.geom_xpos[g,2]-extent[2]<top+clearance:
            shift=min(shift,front-clearance-(s.geom_xpos[g,0]+extent[0]))
    if shift:
        original=target.copy()
        for _ in range(20):
            candidate=original+[shift,0,0];q=solve_pose(m,q,candidate,R)
            s.qpos[:6]=q;mujoco.mj_fwdPosition(m,s)
            distal=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'link7_collision_0')
            extent=np.abs(s.geom_xmat[distal].reshape(3,3))@m.geom_size[distal]
            overlap=min(s.geom_xpos[distal,0]+extent[0],object_center[0]+object_length/2)-max(s.geom_xpos[distal,0]-extent[0],object_center[0]-object_length/2)
            if overlap<.005:raise IKError('No table-clear grasp with at least 5mm distal object overlap')
            pads=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_{j}') for i in [7,8] for j in [0,1]]
            if min(float(mujoco.mj_geomDistance(m,s,g,table,.2,None)) for g in pads)>=clearance:return candidate
            shift-=.002
        raise IKError('No collision-clear low grasp target')
    return target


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
    try:
        return pose_segment(m,seed,p0,R0,target,Rtarget,gap,phase)
    except IKError:
        if phase not in ['lift','tilt','transport','push_preapproach','align','approach','insert']:raise
        segment=joint_tilt_segment(m,seed,target,Rtarget,gap,phase)
        segment['max_orientation_deviation_rad']=max(float(np.linalg.norm(rotation_vector(np.asarray(i['R'])@Rtarget.T))) for i in segment['items'])
        if phase=='insert':
            points=np.asarray([i['p'] for i in segment['items']])
            lateral=float(np.linalg.norm(points[:,:2]-np.asarray(p0)[:2],axis=1).max())
            if lateral>.002 or np.any(np.diff(points[:,2])>1e-8) or segment['max_orientation_deviation_rad']>math.radians(3):
                raise IKError('No bounded monotone insertion route with unchanged endpoint')
            segment['bounded_insertion_route']=dict(max_lateral_m=lateral,lateral_limit_m=.002,orientation_limit_rad=math.radians(3),monotone_down=True)
        return segment


def closed_pad_roundoff_contact(m,contact,gap,pad_fingers):
    """Only machine-roundoff overlap at intentionally touching CLOSED pads.

    No physical clearance tolerance: the bound is a floating point error scale,
    and all other robot contacts and fixture/table distances remain unchanged.
    """
    sides={pad_fingers.get(int(g)) for g in contact.geom}
    if gap!=0. or sides!={7,8}:return False
    scale=max(1.,float(np.max(np.abs(contact.pos))),float(np.max(m.geom_size[contact.geom])))
    return contact.dist>=-32*np.finfo(float).eps*scale


def collision_gate(m,initial,segments,allow_tool_fixture=False):
    d=mujoco.MjData(m);mujoco.mj_copyData(d,m,initial)
    fixtures=[i for n in FIXTURE_NAMES if (i:=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,n))>=0]
    table=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'research_table')
    robots=[g for g in range(m.ngeom) if contact_group(m,g) in ['tool','other_robot'] and (m.geom_contype[g] or m.geom_conaffinity[g])]
    minfix=1.;blocking_fix=1.;mintable=1.;first=None;self_first=None;position_error=0.;rotation_error=0.
    allowed_tools={g for g in robots if contact_group(m,g)=='tool'} if allow_tool_fixture else set()
    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
    pad_fingers={g:i for i in (7,8) for j in (0,1) if (g:=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,f'link{i}_collision_{j}'))>=0}
    for seg in segments:
        for item in seg['items']:
            d.qpos[:6]=item['q'];d.qpos[6:8]=[item['gap_m']/2,-item['gap_m']/2];mujoco.mj_fwdPosition(m,d)
            position_error=max(position_error,float(np.linalg.norm(d.xpos[wrist]-item['p'])))
            rotation_error=max(rotation_error,float(np.linalg.norm(rotation_vector(np.array(item['R'])@d.xmat[wrist].reshape(3,3).T))))
            for g in robots:
                mintable=min(mintable,float(mujoco.mj_geomDistance(m,d,g,table,.2,None)))
                for f in fixtures:
                    dist=float(mujoco.mj_geomDistance(m,d,g,f,.2,None));minfix=min(minfix,dist)
                    if g not in allowed_tools:blocking_fix=min(blocking_fix,dist)
                    if dist<0 and first is None:first={'phase':seg['phase'],'robot_geom_id':g,'robot_geom':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,g),'fixture':mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,f),'distance_m':dist}
            for con in d.contact:
                if con.dist>=0 or con.exclude or np.any(con.flex>=0):continue
                if closed_pad_roundoff_contact(m,con,item['gap_m'],pad_fingers):continue
                if all(int(g) in robots for g in con.geom) and self_first is None:self_first={'phase':seg['phase'],'geom_ids':con.geom.tolist(),'dist_m':float(con.dist)}
    return {'pass':blocking_fix>=0 and mintable>=0 and self_first is None and position_error<2e-5 and rotation_error<1e-5,'max_ik_position_error_m':position_error,'max_ik_rotation_error_rad':rotation_error,'min_robot_fixture_distance_m':minfix,'min_robot_table_distance_m':mintable,'first_fixture_collision':first,'first_self_collision':self_first,'scope':'<=1mm/1deg sampled collision geometry, robot geometry only; actual Flex contact and deformation require physics audit'}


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
