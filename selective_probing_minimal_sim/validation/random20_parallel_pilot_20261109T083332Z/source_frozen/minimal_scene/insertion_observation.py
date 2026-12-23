"""Insertion-only geometry/contact adapter over unchanged shared observers."""
import numpy as np
import mujoco
from push_observation import PushObserver,contact_group
from sim_observation import force_on_side
from insertion_scene import FIXTURE_NAMES
from insertion_geometry import insertion_metrics,insertion_end_vertex_ids,insertion_end_depths


def rotation_metrics(rotation):
    return {'object_tilt_from_initial_rad':float(np.arccos(np.clip(rotation[2,2],-1,1))),
        'object_rotation_from_initial_rad':float(np.arccos(np.clip((np.trace(rotation)-1)/2,-1,1)))}


def robot_fixture_record(c,force,side,t,phase,fixture_name,robot_geom_id):
    return {'time_force_s':t,'phase':phase,'group':'robot_fixture','geom':fixture_name,'robot_geom_id':robot_geom_id,
        'robot_side':side,'frame_rows_world':c.frame.reshape(3,3).tolist(),'dist_m':float(c.dist),'position_world_m':c.pos.tolist(),
        'local_force_N':force[:3].tolist(),'robot_force_world_N':force_on_side(c,force[:3],side).tolist(),
        'mu':c.friction.tolist(),'solref':c.solref.tolist(),'solimp':c.solimp.tolist()}


class InsertionObserver(PushObserver):
    def __init__(self,m,d,fixture):
        super().__init__(m,d);self.fixture=fixture
        self.end_vertex_ids=insertion_end_vertex_ids(self.reference)
        self.fixture_ids={mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,n):n for n in FIXTURE_NAMES}

    def state(self,d):
        state=super().state(d);o=self.s
        metrics=insertion_metrics(o.flexvert_xpos,self.fixture['mouth_world_m'],self.fixture['gap_m'],self.fixture['length_m'],self.m.flex_radius[0])
        metrics.update(insertion_end_depths(o.flexvert_xpos,self.fixture['mouth_world_m'],self.end_vertex_ids))
        counts={n:0 for n in FIXTURE_NAMES};robot_fixture=0
        for c in o.contact:
            if c.dist>0 or c.exclude:continue
            sides=np.flatnonzero(c.flex>=0)
            if len(sides):
                g=int(c.geom[1-int(sides[0])])
                if g in self.fixture_ids:counts[self.fixture_ids[g]]+=1
            elif any(int(g) in self.fixture_ids for g in c.geom) and any(contact_group(self.m,int(g)) in ['tool','other_robot'] for g in c.geom):robot_fixture+=1
        state.update(metrics);state['robot_fixture_contacts']=robot_fixture
        for n,count in counts.items():state[n+'_contacts']=count
        return state

    def detailed(self,d,state,phase,before_velocity=None,applied_valid=True):
        row,arrays,contacts=super().detailed(d,state,phase,before_velocity,applied_valid)
        sums={n:np.zeros(3) for n in FIXTURE_NAMES};normal={n:0. for n in FIXTURE_NAMES}
        for c in contacts:
            if c['geom_id'] in self.fixture_ids:
                n=self.fixture_ids[c['geom_id']];c['group']=n;sums[n]+=c['object_force_world_N'];normal[n]+=c['normal_force_N']
        robot_fixture_records=[]
        if applied_valid:
            for ci,c in enumerate(d.contact):
                if np.any(c.flex>=0) or not any(int(g) in self.fixture_ids for g in c.geom):continue
                robot=[side for side,g in enumerate(c.geom) if contact_group(self.m,int(g)) in ['tool','other_robot']]
                if not robot:continue
                side=robot[0];f=np.zeros(6);mujoco.mj_contactForce(self.m,d,ci,f)
                robot_fixture_records.append(robot_fixture_record(c,f,side,float(d.time-self.m.opt.timestep),phase,
                    mujoco.mj_id2name(self.m,mujoco.mjtObj.mjOBJ_GEOM,int(c.geom[1-side])),int(c.geom[side])))
        for n in FIXTURE_NAMES:
            row[n+'_contacts_current']=state[n+'_contacts']
            row[n+'_normal_sum_N']=normal[n] if applied_valid else None
            for i,axis in enumerate('xyz'):row[n+'_force_world_N_'+axis]=float(sums[n][i]) if applied_valid else None
        for key in ['leading_depth_m','collision_leading_depth_m','inside_leading_depth_m','inside_vertex_count','below_mouth_inside_vertex_count','center_alignment_x_m','center_alignment_y_m','lower_half_width_y_m','robot_fixture_contacts']:row[key]=state[key]
        row.update(rotation_metrics(arrays['object_fit_R']))
        for key in ['left_end_z_m','right_end_z_m','left_depth_m','right_depth_m','effective_depth_m']:row[key]=state[key]
        arrays['left_end_vertex_ids']=self.end_vertex_ids[0]
        arrays['right_end_vertex_ids']=self.end_vertex_ids[1]
        arrays['slot_local_vertices']=arrays['vertices']-self.fixture['mouth_world_m']
        return row,arrays,contacts+robot_fixture_records
