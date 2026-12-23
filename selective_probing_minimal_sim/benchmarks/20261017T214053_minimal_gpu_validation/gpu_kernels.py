import warp as wp


@wp.kernel
def set_control(controls: wp.array2d(dtype=float), index: wp.array(dtype=int),
                ctrl: wp.array2d(dtype=float)):
    world, actuator = wp.tid()
    ctrl[world, actuator] = controls[index[0], actuator]


@wp.kernel
def increment(index: wp.array(dtype=int)):
    index[0] = index[0]+1
