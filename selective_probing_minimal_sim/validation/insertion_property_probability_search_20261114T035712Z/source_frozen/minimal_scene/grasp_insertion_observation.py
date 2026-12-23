"""Three independent action commands and measured grasp-based insertion state."""
import math
import numpy as np
from insertion_observation import InsertionObserver


def signed_y_angle(R):return math.degrees(math.atan2(float(R[0,2]),float(R[2,2])))


def signed_axis_tilt(R,axis):
    a=np.asarray(axis)/np.linalg.norm(axis);u=np.array([0.,0.,1.]);v=R@u
    u=u-a*np.dot(a,u);v=v-a*np.dot(a,v)
    return math.degrees(math.atan2(float(a@np.cross(u,v)),float(u@v)))


class GraspInsertionObserver(InsertionObserver):
    def __init__(self,m,d,c):
        super().__init__(m,d,c['fixture']);self.c=c;self.reference_bottom=float(self.reference[:,2].min())
        self.band=self.reference[:,2]-self.reference_bottom>=c['grasp_height_ratio_H0']*.03-.012
        self.grasp_reference_R=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
        self.tilt_axis=np.array([0.,1.,0.])

    def state(self,d):
        s=super().state(d);v=self.s.flexvert_xpos;f=self.fixture;local=v-f['mouth_world_m']
        inwall=(abs(local[:,0])<=f['length_m']/2)&(local[:,2]<=0)&(local[:,2]>=-f['cavity_depth_m'])
        s['sidewall_node_overlap_m']=float(max(0.,(abs(local[inwall,1])-f['gap_m']/2).max())) if inwall.any() else 0.
        return s

    def detailed(self,d,state,phase,before_velocity=None,applied_valid=True):
        row,arrays,contacts=super().detailed(d,state,phase,before_velocity,applied_valid)
        axis=self.s.xaxis[self.joint7];v=self.s.flexvert_xpos;full=float(np.ptp(v@axis));band=float(np.ptp(v[self.band]@axis))
        fn=0.;pad_force={g:0. for g in self.pads}
        for contact in contacts:
            if contact.get('geom_id') not in self.pads:continue
            n=max(0.,contact['normal_force_N']);fn+=n;pad_force[contact['geom_id']]+=n
        # Contact positions are applied t-dt; compare to corresponding pre-step geometry.
        prior_bottom=float(d.flexvert_xpos[:,2].min())
        contact_height=sum(max(0.,x.get('normal_force_N',0))*(x['position_world_m'][2]-prior_bottom) for x in contacts if x.get('geom_id') in self.pads)
        row.update(precompression_command_fraction=self.c['precompression_fraction'],precompression_command_m=self.c['precompression_fraction']*.03,
            actual_full_compression_fraction=(.03-full)/.03,actual_grasp_band_compression_fraction=(.03-band)/.03,
            grasp_height_command_ratio=self.c['grasp_height_ratio_H0'],grasp_height_command_m=self.c['grasp_height_ratio_H0']*.03,
            applied_contact_height_above_node_bottom_m=contact_height/fn if fn>0 else None,
            insertion_tilt_command_deg=self.c['insertion_tilt_deg'],actual_object_y_tilt_deg=signed_y_angle(arrays['object_fit_R']),
            actual_object_axis_tilt_deg=signed_axis_tilt(arrays['object_fit_R'],self.tilt_axis),
            actual_gripper_y_tilt_deg=signed_y_angle(arrays['wrist_R']@self.grasp_reference_R.T),sidewall_node_overlap_m=state['sidewall_node_overlap_m'])
        for g,n in pad_force.items():row['pad_'+str(g)+'_normal_N']=n if applied_valid else None
        arrays['closing_axis_world']=axis;arrays['grasp_band_width_m']=band
        arrays['insertion_axis_world']=self.tilt_axis
        return row,arrays,contacts
