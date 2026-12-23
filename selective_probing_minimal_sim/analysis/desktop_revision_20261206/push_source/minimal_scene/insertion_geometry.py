"""Insertion geometry only; no integration and no success/force inference."""
import numpy as np


def box_extent(rotation,halfsize):
    return np.abs(np.asarray(rotation))@np.asarray(halfsize)


def wide_gap(external_y,radius,margin):
    # Width encloses both sides about the slot center, not just their span.
    return max(2*max(abs(np.asarray(external_y))),.03+2*radius)+2*margin


def insertion_end_vertex_ids(reference):
    """Freeze the two bottom end edges along initial world x (tilt about y).

    Include every y vertex on each edge; never reselect IDs after deformation.
    """
    v=np.asarray(reference)
    bottom=np.isclose(v[:,2],v[:,2].min(),rtol=0,atol=1e-9)
    return tuple(np.flatnonzero(bottom & np.isclose(v[:,0],x,rtol=0,atol=1e-9))
                 for x in (v[:,0].min(),v[:,0].max()))


def insertion_end_depths(vertices,mouth,end_vertex_ids):
    """Positive depth along current slot world -z, from actual flex vertices.

    The shallowest vertex of each fixed bottom edge represents that end.
    Keeping all edge vertices prevents favorable selection under deformation.
    """
    v=np.asarray(vertices);left,right=end_vertex_ids
    left_z=float(v[left,2].max());right_z=float(v[right,2].max())
    dl=float(mouth[2])-left_z;dr=float(mouth[2])-right_z
    return dict(left_end_z_m=left_z,right_end_z_m=right_z,
                left_depth_m=dl,right_depth_m=dr,effective_depth_m=min(dl,dr))


def insertion_metrics(vertices,mouth,gap,length,radius):
    v=np.asarray(vertices)-np.asarray(mouth)
    inside=(np.abs(v[:,0])+radius<=length/2)&(np.abs(v[:,1])+radius<=gap/2)
    leading=-float(v[:,2].min())
    return {'leading_depth_m':leading,'collision_leading_depth_m':leading+radius,
        'inside_leading_depth_m':-float(v[inside,2].min()) if inside.any() else None,
        'inside_vertex_count':int(inside.sum()),'below_mouth_inside_vertex_count':int((inside&(v[:,2]<=0)).sum()),
        'center_alignment_x_m':float(v[:,0].mean()),'center_alignment_y_m':float(v[:,1].mean()),
        'lower_half_width_y_m':float(np.ptp(v[v[:,2]<=np.median(v[:,2]),1]))}
