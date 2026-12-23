"""Measure link6 and the midpoint of the two distal pad collision centers."""
import math

import mujoco as mj
import numpy as np


class Measurements:
    def __init__(self,model,rotation):
        self.wrist=model.body('link6').id
        self.table=model.geom('research_table').id
        self.pads=[model.geom(f'link{i}_collision_{j}').id for i in (7,8) for j in (0,1)]
        self.distal=[self.pads[0], self.pads[2]]
        ref=mj.MjData(model)
        mj.mj_kinematics(model,ref)
        local=ref.xmat[self.wrist].reshape(3,3).T @ (ref.geom_xpos[self.distal].mean(axis=0)-ref.xpos[self.wrist])
        self.target_tcp_offset=rotation @ local
        self.target_pitch=math.degrees(math.asin(float(rotation[2,2])))
        self.jacobian=np.empty((3,model.nv))

    def measure(self,m,d,state,time,phase,target,ctrl,qvel):
        link=d.xpos[self.wrist]
        pad=d.geom_xpos[self.distal].mean(axis=0)
        pitch=math.degrees(math.asin(float(np.clip(d.xmat[self.wrist,8],-1,1))))
        mj.mj_jacBody(m,d,self.jacobian,None,self.wrist)
        speed=float(self.jacobian[0] @ qvel)
        row=dict(time_s=float(time),phase=phase,actual_pitch_deg=pitch,target_pitch_deg=self.target_pitch,
                 link_z_tracking_error_m=float(link[2]-target[2]),link_vx_m_s=speed,
                 object_tool_contacts=int(state['tool_contacts']),robot_table_contacts=int(state['robot_table_contacts']),
                 table_clearance_m=min(float(mj.mj_geomDistance(m,d,g,self.table,.5,None)) for g in self.pads))
        for key,coords in [('link',link),('target_link',target),('tcp',pad),('target_tcp',target+self.target_tcp_offset)]:
            row.update({f'{key}_{axis}_m':float(v) for axis,v in zip('xyz',coords)})
        return row
