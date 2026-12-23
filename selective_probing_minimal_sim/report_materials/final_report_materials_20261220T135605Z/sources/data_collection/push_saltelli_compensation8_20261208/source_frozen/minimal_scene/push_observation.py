"""Thin Push adapter over unchanged Lift observations; no duplicate force solve."""
import mujoco
import numpy as np
from sim_observation import FlexObserver, force_on_side

GROUPS=('tool','table','other_robot','other')


def contact_group(model,geom_id):
    if geom_id<0:return 'other'
    if mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,geom_id)=='research_table':return 'table'
    body=int(model.geom_bodyid[geom_id])
    while body:
        name=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_BODY,body)
        if name in ('link7','link8'):return 'tool'
        if name=='base_link':return 'other_robot'
        body=int(model.body_parentid[body])
    return 'other'


def aggregate_forces(contacts):
    result={g:{'force_world_N':np.zeros(3),'normal_world_N':np.zeros(3),'tangent_world_N':np.zeros(3),
               'normal_sum_N':0.,'friction_capacity_sum_N':0.,'tangent_norm_sum_N':0.,'contacts':0} for g in GROUPS}
    for c in contacts:
        a=result[c['group']];f=np.asarray(c['object_force_world_N']);n=np.asarray(c['normal_force_world_N'])
        a['force_world_N']+=f;a['normal_world_N']+=n;a['tangent_world_N']+=f-n
        a['normal_sum_N']+=c['normal_force_N'];a['friction_capacity_sum_N']+=c['normal_force_N']*c['mu_sliding']
        a['tangent_norm_sum_N']+=c['tangent_force_norm_N'];a['contacts']+=1
    return result


class PushObserver(FlexObserver):
    def __init__(self,m,d):
        super().__init__(m,d);self.groups={g:contact_group(m,g) for g in range(m.ngeom)}

    def _contact_state(self,o):
        counts={g:0 for g in GROUPS};robot_table=0;fingers=[0,0]
        for c in o.contact:
            if c.dist>0 or c.exclude:continue
            for side in [0,1]:
                if c.flex[side]>=0:
                    g=int(c.geom[1-side])
                    if g in self.pad_side:fingers[self.pad_side[g]]+=1
            if c.flex[0]>=0:counts[self.groups.get(int(c.geom[1]),'other')]+=1
            elif c.flex[1]>=0:counts[self.groups.get(int(c.geom[0]),'other')]+=1
            else:
                groups=[self.groups.get(int(g),'other') for g in c.geom]
                robot_table+=int('table' in groups and any(g in ['tool','other_robot'] for g in groups))
        return dict(counts=fingers,tool_contacts=counts['tool'],other_robot_contacts=counts['other_robot'],
                    robot_contacts=counts['tool']+counts['other_robot'],table_contacts=counts['table'],robot_table_contacts=robot_table)

    def detailed(self,d,state,phase,before_velocity=None,applied_valid=True):
        row,arrays,contacts=super().detailed(d,state,phase,before_velocity,applied_valid)
        raw=(c for c in d.contact if np.any(c.flex>=0)) if applied_valid else ()
        for record,c in zip(contacts,raw):
            side=record['flex_side'];gid=int(c.geom[1-side]);fn=record['local_force_N'][0]
            record.update(geom_id=gid,body_name=self.geom_body_names[gid] if gid>=0 else None,
                group=self.groups.get(gid,'other'),normal_force_N=fn,
                normal_force_world_N=force_on_side(c,np.array([fn,0.,0.]),side).tolist(),
                tangent_force_norm_N=float(np.linalg.norm(record['local_force_N'][1:3])),mu_sliding=record['mu'][0])
        groups=aggregate_forces(contacts)
        for group,a in groups.items():
            for field in ['force_world_N','normal_world_N','tangent_world_N']:
                for i,axis in enumerate('xyz'):row[f'{group}_{field}_{axis}']=float(a[field][i]) if applied_valid else None
            for field in ['normal_sum_N','friction_capacity_sum_N','tangent_norm_sum_N','contacts']:
                row[f'{group}_applied_{field}']=a[field] if applied_valid else None
        for key in ['tool_contacts','other_robot_contacts','robot_contacts','table_contacts','robot_table_contacts']:row[key+'_current']=state[key]
        arrays['object_velocity_world']=np.average(d.qvel[-self.m.nflexvert*3:].reshape(-1,3),axis=0,weights=self.mass)
        return row,arrays,contacts
