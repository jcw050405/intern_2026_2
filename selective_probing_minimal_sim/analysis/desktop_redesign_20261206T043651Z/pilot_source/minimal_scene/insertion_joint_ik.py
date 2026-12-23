"""Insertion-only bounded planar IK. Kinematics only; never steps physics.

J1/J4 commands are exactly zero. J2/J3/J5 position x,z and retain the
initial pitch; J6 alone supplies tilt. Every returned pose is actual FK,
ready for the existing collision gate. Model limits and physics are untouched.
"""
import math
import numpy as np
import mujoco
from grasp_insertion_geometry import rotation_vector


class InsertionJointPlanner:
    POSITION_TOL_M=2e-6
    PLANE_TOL_M=2e-5  # only model-axis roundoff; never accommodates a lateral move
    PITCH_TOL_RAD=1e-7
    STEP_M=.001
    STEP_RAD=math.pi/180
    ACTIVE=np.array([1,2,4])

    def __init__(self,model,initial_q6vector):
        self.model=model
        self.data=mujoco.MjData(model)
        self.wrist=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_BODY,'link6')
        if self.wrist<0:raise ValueError('link6 wrist body is missing')
        self.limits=model.jnt_range[:6].copy()
        self.initial=self._validate(initial_q6vector)
        self.reference_p,self.reference_R=self._fk(self.initial)

    def _validate(self,q):
        q=np.asarray(q,dtype=float).copy()
        if q.shape!=(6,) or not np.all(np.isfinite(q)):
            raise ValueError('expected six finite arm joint values')
        if np.any(abs(q[[0,3]])>1e-10):raise ValueError('Insertion requires J1=J4=0')
        q[[0,3]]=0.
        if np.any(q<self.limits[:,0]) or np.any(q>self.limits[:,1]):
            raise ValueError('arm seed violates model joint limits')
        return q

    def _fk(self,q):
        self.data.qpos[:6]=q
        mujoco.mj_fwdPosition(self.model,self.data)
        return self.data.xpos[self.wrist].copy(),self.data.xmat[self.wrist].reshape(3,3).copy()

    def fk(self,q,gap=0.):
        """Return wrist FK using cached data; optional gap sets fingers only."""
        q=self._validate(q)
        self.data.qpos[6:8]=[gap/2,-gap/2]
        return self._fk(q)

    def _desired_rotation(self,q6):
        # Joint6 is wrist-local z; retain true model mounting transforms.
        initial=self.initial.copy();initial[5]=q6
        return self._fk(initial)[1]

    def _solve(self,seed,target,desired_R):
        lower=self.limits[self.ACTIVE,0];upper=self.limits[self.ACTIVE,1]
        q=seed.copy()
        def residual(v):
            q[self.ACTIVE]=v
            p,R=self._fk(q)
            return np.r_[p[[0,2]]-target[[0,2]],rotation_vector(desired_R@R.T)[1]]
        starts=[seed[self.ACTIVE]]
        # A zero-home bound/singularity must not trigger another joint family.
        for a,b in ((.08,-.08),(.3,-.3),(.6,-.6),(1.,-1.)):
            starts.append(np.clip([a,b,self.initial[self.ACTIVE].sum()-a-b],lower,upper))
        for start in starts:
            v=np.clip(start,lower,upper).copy()
            jp=np.zeros((3,self.model.nv));jr=np.zeros_like(jp)
            for iteration in range(100):
                error=residual(v)
                if np.linalg.norm(error[:2])<=self.POSITION_TOL_M and abs(error[2])<=self.PITCH_TOL_RAD:break
                mujoco.mj_jacBody(self.model,self.data,jp,jr,self.wrist)
                J=np.vstack((jp[[0,2]][:,self.ACTIVE],-jr[1,self.ACTIVE]))
                step=-np.linalg.solve(J.T@J+1e-8*np.eye(3),J.T@error)
                step*=min(1.,.15/max(1e-12,np.max(abs(step))))
                norm=np.linalg.norm(error)
                accepted=False
                for fraction in (1.,.5,.25,.125,.0625):
                    candidate=np.clip(v+fraction*step,lower,upper)
                    if np.linalg.norm(residual(candidate))<norm:
                        v=candidate;accepted=True;break
                if not accepted:break
            error=residual(v)
            if np.linalg.norm(error[:2])<=self.POSITION_TOL_M and abs(error[2])<=self.PITCH_TOL_RAD:
                q[self.ACTIVE]=v
                p,R=self._fk(q)
                if abs(p[1]-target[1])>self.PLANE_TOL_M:
                    raise ValueError('target is outside the fixed Insertion wrist plane')
                if np.linalg.norm(rotation_vector(desired_R@R.T))>1e-5:
                    raise ValueError('model axes cannot retain the requested wrist orientation')
                return q.copy()
        raise ValueError('bounded Insertion J2/J3/J5 IK target is unreachable')

    def return_segment(self,seed,gap):
        """Return J6 to zero at the inserted J2/J3/J5 command, without IK."""
        q=self._validate(seed)
        p,_=self.fk(q,gap)
        return self.segment(q,p,gap,'tilt_return',tilt_rad=0.)

    def segment(self,seed,target,gap,phase,tilt_rad=None):
        q=self._validate(seed);target=np.asarray(target,dtype=float)
        if target.shape!=(3,) or not np.all(np.isfinite(target)) or not np.isfinite(gap) or gap<0:
            raise ValueError('expected finite world xyz target and nonnegative gap')
        start_p,start_R=self._fk(q)
        items=[dict(q=q.tolist(),p=start_p.tolist(),R=start_R.tolist(),gap_m=float(gap))]
        def append_between(begin,end):
            p0,R0=self._fk(begin);p1,R1=self._fk(end)
            count=max(1,math.ceil(np.max(abs(end-begin))/self.STEP_RAD),math.ceil(np.linalg.norm(p1-p0)/(.5*self.STEP_M)))
            # Subdivide by measured FK as well: joint interpolation can arc.
            while True:
                candidates=[];previous_p=p0;previous_R=R0;valid=True
                for t in np.linspace(0,1,count+1)[1:]:
                    v=begin+(end-begin)*t;p,R=self._fk(v)
                    if np.linalg.norm(p-previous_p)>self.STEP_M+1e-12 or np.linalg.norm(rotation_vector(R@previous_R.T))>self.STEP_RAD+1e-12:
                        valid=False;break
                    candidates.append(dict(q=v.tolist(),p=p.tolist(),R=R.tolist(),gap_m=float(gap)))
                    previous_p=p;previous_R=R
                if valid:items.extend(candidates);return
                count*=2
        if tilt_rad is not None:
            if not np.isfinite(tilt_rad) or abs(tilt_rad)>math.radians(15)+1e-12:
                raise ValueError('Insertion J6 tilt must be within +/-15 degrees')
            if np.linalg.norm(target-start_p)>self.PLANE_TOL_M:
                raise ValueError('J6-only tilt cannot also command wrist translation')
            end=q.copy();end[5]=float(tilt_rad);end=self._validate(end)
            append_between(q,end)
        else:
            if abs(target[1]-self.reference_p[1])>self.PLANE_TOL_M:
                raise ValueError('target is outside the fixed Insertion wrist plane')
            desired_R=self._desired_rotation(q[5])
            if np.linalg.norm(rotation_vector(desired_R@start_R.T))>1e-5:
                raise ValueError('seed does not retain the initial Insertion wrist pitch')
            count=max(1,math.ceil(np.linalg.norm(target-start_p)/self.STEP_M))
            for t in np.linspace(0,1,count+1)[1:]:
                end=self._solve(q,start_p+t*(target-start_p),desired_R)
                append_between(q,end);q=end
        end_p=np.asarray(items[-1]['p']);end_R=np.asarray(items[-1]['R'])
        return dict(phase=phase,distance_m=float(np.linalg.norm(end_p-start_p)),
                    angle_rad=float(np.linalg.norm(rotation_vector(end_R@start_R.T))),items=items)
