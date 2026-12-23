"""World +X push reference for the link6 frame and closed distal pad."""
import numpy as np


def horizontal_rotation(home_rotation, table_normal):
    """Align link6 +Z with +X and retain the home gripper closing direction."""
    forward = np.array([1., 0., 0.])
    if abs(float(forward @ table_normal)) > 1e-9:
        raise ValueError('The world +X push direction must lie in the table plane')
    closing = home_rotation[:, 1] - (home_rotation[:, 1] @ forward) * forward
    closing /= np.linalg.norm(closing)
    return np.column_stack((np.cross(closing, forward), closing, forward))


def wrist_at_pad_height(wrist_position, rotation, pad_local, pad_height):
    """Retain the original distal pad-center height convention."""
    wrist_position = np.array(wrist_position, dtype=float, copy=True)
    wrist_position[2] = pad_height - (rotation @ pad_local)[2]
    return wrist_position
