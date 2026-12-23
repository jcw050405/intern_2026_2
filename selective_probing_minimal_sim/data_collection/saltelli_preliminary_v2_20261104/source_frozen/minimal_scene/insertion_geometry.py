"""Insertion geometry only; no integration and no success/force inference."""
import numpy as np


def box_extent(rotation,halfsize):
    return np.abs(np.asarray(rotation))@np.asarray(halfsize)


def wide_gap(external_y,radius,margin):
    # Width encloses both sides about the slot center, not just their span.
    return max(2*max(abs(np.asarray(external_y))),.03+2*radius)+2*margin


def insertion_metrics(vertices,mouth,gap,length,radius):
    v=np.asarray(vertices)-np.asarray(mouth)
    inside=(np.abs(v[:,0])+radius<=length/2)&(np.abs(v[:,1])+radius<=gap/2)
    leading=-float(v[:,2].min())
    return {'leading_depth_m':leading,'collision_leading_depth_m':leading+radius,
        'inside_leading_depth_m':-float(v[inside,2].min()) if inside.any() else None,
        'inside_vertex_count':int(inside.sum()),'below_mouth_inside_vertex_count':int((inside&(v[:,2]<=0)).sum()),
        'center_alignment_x_m':float(v[:,0].mean()),'center_alignment_y_m':float(v[:,1].mean()),
        'lower_half_width_y_m':float(np.ptp(v[v[:,2]<=np.median(v[:,2]),1]))}
