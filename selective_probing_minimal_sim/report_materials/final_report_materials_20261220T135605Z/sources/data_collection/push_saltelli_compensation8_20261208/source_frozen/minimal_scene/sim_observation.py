"""CPU flex observations: current geometry, separately timestamped applied forces.

Reuses the verified scratch/rigid-fit definitions from the October 17 diagnostics.
No operation here modifies the live integration state or warmstart.
"""
import mujoco
import numpy as np


def current_observation(model,data,scratch):
    mujoco.mj_copyData(scratch,model,data);mujoco.mj_fwdPosition(model,scratch)
    return scratch


def table_clearances(vertices,pos,rotation,halfsize,radius):
    local=(vertices-pos)@rotation;node=local[:,2]-halfsize[2]
    return node,node-radius


def rigid_fit(reference,vertices):
    a=reference-reference.mean(axis=0);b=vertices-vertices.mean(axis=0)
    u,_,vt=np.linalg.svd(a.T@b);sign=np.eye(3);sign[2,2]=np.linalg.det(vt.T@u.T)
    rotation=vt.T@sign@u.T
    return rotation,float(np.sqrt(np.mean(np.sum((a@rotation.T-b)**2,axis=1))))


def force_on_side(contact,local_force,side):
    return contact.frame.reshape(3,3).T@local_force*(1 if side==1 else -1)


class FlexObserver:
    def __init__(self,m,d):
        if m.nflex!=1 or m.flex_dim[0]!=3:raise ValueError('Observer requires one 3D flex')
        self.m=m;self.s=mujoco.MjData(m)
        gid=lambda name:mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name)
        self.table=gid('research_table');self.pads=[gid(f'link{i}_collision_{j}') for i in [7,8] for j in [0,1]]
        self.wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
        if min([self.table,self.wrist,*self.pads])<0:raise ValueError('Missing PiPER/table observation geometry')
        self.mass=m.body_mass[m.flex_vertbodyid];self.reference=current_observation(m,d,self.s).flexvert_xpos.copy()
        self.tet=m.flex_elem.reshape(-1,4);a=self.reference[self.tet];self.volume0=np.linalg.det(a[:,1:]-a[:,:1])
        self.j7=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')]
        self.j8=m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint8')]
        self.joint7=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')
        self.grip=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_ACTUATOR,'gripper')
        self.pad_side={g:i//2 for i,g in enumerate(self.pads)}
        self.geom_names=tuple(mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,g) or 'unnamed' for g in range(m.ngeom))
        self.geom_body_names=tuple(mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_BODY,int(b)) for b in m.geom_bodyid)
        self._contact_force=np.zeros(6)

    def _contact_state(self,o):
        counts=[0,0]
        for c in o.contact:
            if c.dist>0 or c.exclude:continue
            for side in [0,1]:
                if c.flex[side]>=0:
                    g=int(c.geom[1-side])
                    if g in self.pad_side:counts[self.pad_side[g]]+=1
        return {'counts':counts}

    def state(self,d):
        m=self.m;o=current_observation(m,d,self.s);v=o.flexvert_xpos
        t=self.table;R=o.geom_xmat[t].reshape(3,3);local=(v-o.geom_xpos[t])@R
        node=local[:,2]-m.geom_size[t,2];envelope=node-m.flex_radius[0]
        contacts=self._contact_state(o)
        return {'height_m':float(node.min()),'envelope_height_m':float(envelope.min()),
                'center':np.average(v,axis=0,weights=self.mass),**contacts,
                'outside_vertices':int(np.count_nonzero(np.any(np.abs(local[:,:2])>m.geom_size[t,:2],axis=1))),
                'warning_total':int(d.warning.number.sum())}

    def detailed(self,d,state,phase,before_velocity=None,applied_valid=True):
        m=self.m;o=self.s;v=o.flexvert_xpos.copy();center=state['center'];pads=o.geom_xpos[self.pads].copy();pr=o.geom_xmat[self.pads].reshape(4,3,3).copy()
        wr=o.xmat[self.wrist].reshape(3,3).copy();mid=pads[[0,2]].mean(axis=0);relative=(center-mid)@wr
        rotation,residual=rigid_fit(self.reference,v);aligned=(v-v.mean(axis=0))@rotation
        a=v[self.tet];vol=np.linalg.det(a[:,1:]-a[:,:1])/self.volume0
        axis=o.xaxis[self.joint7];gap=abs(float((pads[2]-pads[0])@axis))-sum(float(np.abs(pr[i].T@axis)@m.geom_size[self.pads[i]]) for i in [0,2])
        contacts=[];forces=np.zeros(3);finger_force=np.zeros(3);normal_z=0.;capacity=0.;normal=[0.,0.];weighted_speed=0.;normal_sum=0.;saturated=0.
        if applied_valid:
            for ci,c in enumerate(d.contact):
                if c.flex[0]>=0:side=0
                elif c.flex[1]>=0:side=1
                else:continue
                g=int(c.geom[1-side]);name=self.geom_names[g] if g>=0 else 'flex'
                f=self._contact_force;f.fill(0.);mujoco.mj_contactForce(m,d,ci,f);world=force_on_side(c,f[:3],side);n=force_on_side(c,np.array([f[0],0.,0.]),side);forces+=world
                vt=d.efc_vel[c.efc_address+1:c.efc_address+3] if c.efc_address>=0 and c.dim==3 else np.zeros(2)
                speed=float(np.linalg.norm(vt));util=float(np.linalg.norm(f[1:3])/(f[0]*c.friction[0])) if f[0]>1e-12 else 0.
                if g in self.pad_side:
                    normal[self.pad_side[g]]+=float(f[0]);finger_force+=world;normal_z+=n[2]
                    nz=float(n[2]/f[0]) if f[0]>1e-12 else 0.
                    capacity+=f[0]*(nz+c.friction[0]*np.sqrt(max(0.,1-nz*nz)))
                    weighted_speed+=f[0]*speed;normal_sum+=f[0];saturated+=f[0]*(util>=.99)
                contacts.append({'time_force_s':float(d.time-m.opt.timestep),'phase':phase,'geom':name,'flex_side':side,
                    'element':int(c.elem[side]),'vertex':int(c.vert[side]),'dist_m':float(c.dist),'position_world_m':c.pos.tolist(),
                    'frame_rows_world':c.frame.reshape(3,3).tolist(),'local_force_N':f[:3].tolist(),'object_force_world_N':world.tolist(),
                    'mu':c.friction.tolist(),'utilization':util,'tangent_speed_m_s':speed,'solref':c.solref.tolist(),'solimp':c.solimp.tolist()})
        row={'time_state_s':float(d.time),'time_force_s':float(d.time-m.opt.timestep) if applied_valid else None,'phase':phase,
            'object_bottom_m':state['height_m'],'collision_bottom_m':state['envelope_height_m'],
            'center_x_m':float(center[0]),'center_y_m':float(center[1]),'center_z_m':float(center[2]),
            'wrist_z_m':float(o.xpos[self.wrist,2]),'pad_mid_z_m':float(mid[2]),'relative_x_m':float(relative[0]),'relative_y_m':float(relative[1]),'relative_z_m':float(relative[2]),
            'command_gap_m':float(2*d.ctrl[self.grip]),'joint_gap_m':float(d.qpos[self.j7]-d.qpos[self.j8]),'pad_gap_m':gap,
            'coupling_error_m':float(d.qpos[self.j7]+d.qpos[self.j8]),'deformation_rms_m':residual,
            'width_closing_axis_m':float(np.ptp(v@axis)),'intrinsic_width_x_m':float(np.ptp(aligned[:,0])),
            'intrinsic_width_y_m':float(np.ptp(aligned[:,1])),'intrinsic_width_z_m':float(np.ptp(aligned[:,2])),
            'volume_ratio_min':float(vol.min()),'inverted_tetrahedra':int(np.count_nonzero(vol<=0)),
            'outside_table_vertices':state['outside_vertices'],'finger7_contacts_current':state['counts'][0],'finger8_contacts_current':state['counts'][1],
            'finger7_normal_N':normal[0] if applied_valid else None,'finger8_normal_N':normal[1] if applied_valid else None,
            'support_z_N':float(finger_force[2]) if applied_valid else None,'normal_support_z_N':float(normal_z) if applied_valid else None,
            'capacity_upper_z_N':float(capacity) if applied_valid else None,'weight_N':float(self.mass.sum()*np.linalg.norm(m.opt.gravity)),
            'tangent_speed_weighted_m_s':float(weighted_speed/max(normal_sum,1e-30)) if applied_valid else None,
            'saturated_normal_fraction':float(saturated/max(normal_sum,1e-30)) if applied_valid else None,
            'applied_penetration_m':float(max(0.,-d.contact.dist.min())) if applied_valid and d.ncon else 0.,
            'force_projection_error_N':None,'momentum_error_N':None,'solver_iterations':int(d.solver_niter.max()),'warning_total':state['warning_total']}
        if applied_valid:
            constraint=d.qfrc_constraint[-len(v)*3:].reshape(-1,3).sum(axis=0)
            row['force_projection_error_N']=float(np.linalg.norm(forces-constraint))
            if before_velocity is not None:
                impulse=(self.mass[:,None]*(d.qvel[-len(v)*3:].reshape(-1,3)-before_velocity)).sum(axis=0)/m.opt.timestep
                external=d.qfrc_applied[-len(v)*3:].reshape(-1,3).sum(axis=0)
                row['momentum_error_N']=float(np.linalg.norm(impulse-forces-self.mass.sum()*m.opt.gravity-external))
        arrays={'time_s':d.time,'phase':phase,'qpos':d.qpos,'qvel':d.qvel,'ctrl':d.ctrl,'actuator_output':d.actuator_force,
                'actuator_force_time_s':d.time-m.opt.timestep if applied_valid else -1.,'applied_force_valid':applied_valid,
                'vertices':v,'center':center,'object_fit_R':rotation,'pad_pos':pads,'pad_R':pr,'wrist_pos':o.xpos[self.wrist],
                'wrist_R':wr,'relative_center':relative,'padlocal_vertices':np.stack([(v-pads[i])@pr[i] for i in range(4)])}
        return row,arrays,contacts
