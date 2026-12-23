"""Render recorded Lift/Push episodes in a GLFW window without advancing physics."""
import argparse
import csv
import ctypes
from pathlib import Path
import time

import glfw
import mujoco
import numpy as np

from replay_scores import ScoreDisplay

CAMERA = dict(lookat=[.49, 0, .39], distance=.65, azimuth=135, elevation=-25)


def restore(model, data, frames, index):
    data.time = float(frames['time_s'][index])
    data.qpos[:] = frames['qpos'][index]
    data.qvel[:] = frames['qvel'][index]
    data.ctrl[:] = frames['ctrl'][index]
    mujoco.mj_kinematics(model, data)
    mujoco.mj_comPos(model, data)
    mujoco.mj_flex(model, data)
    error = float(np.abs(data.flexvert_xpos - frames['vertices'][index]).max())
    if not np.isfinite(error) or error > 1e-12:
        raise ValueError(f'Flex replay mismatch {error} m')
    return error


def context_string(name):
    address = glfw.get_proc_address('glGetString')
    get_string = ctypes.CFUNCTYPE(ctypes.c_char_p, ctypes.c_uint)(address)
    return get_string(name).decode()


def replay(path, args):
    model = mujoco.MjModel.from_xml_path(str(path / 'scene.xml'))
    data = mujoco.MjData(model)
    with np.load(path/'trajectory.npz', allow_pickle=False) as archive:
        frames = {k: archive[k] for k in ('time_s','phase','qpos','qvel','ctrl','vertices')}
    times, phases = frames['time_s'], frames['phase']
    last_index = 0
    max_error = restore(model, data, frames, 0)
    table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, 'research_table')
    top = None if table < 0 else float(data.geom_xpos[table, 2] + model.geom_size[table, 2])
    scores = ScoreDisplay(path, model.nflexvert, top, times, phases)
    camera = mujoco.MjvCamera()
    camera.lookat[:] = CAMERA['lookat']
    camera.distance, camera.azimuth, camera.elevation = (CAMERA[k] for k in ('distance','azimuth','elevation'))
    option = mujoco.MjvOption()
    if args.robot_display == 'collision':
        option.geomgroup[2] = 0
        option.geomgroup[3] = 1
    scene = mujoco.MjvScene(model, maxgeom=10000)
    # Secondary shading effects are costly on CPU renderers. Geometry stays unchanged.
    if not args.effects:
        scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = 0
        scene.flags[mujoco.mjtRndFlag.mjRND_REFLECTION] = 0
    context = mujoco.MjrContext(model, mujoco.mjtFontScale.mjFONTSCALE_100)
    previous_xy = glfw.get_cursor_pos(args.window)
    cursor = float(times[0])
    paused = False

    def key(window, key_code, _scan, action, _mods):
        nonlocal cursor, paused
        if action != glfw.PRESS:
            return
        if key_code == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(window, True)
        elif key_code == glfw.KEY_SPACE:
            paused = not paused
        elif key_code == glfw.KEY_R:
            cursor = float(times[0])

    def mouse(window, x, y):
        nonlocal previous_xy
        dx, dy = x-previous_xy[0], y-previous_xy[1]
        previous_xy = x, y
        height = max(1, glfw.get_window_size(window)[1])
        if glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS:
            action = mujoco.mjtMouse.mjMOUSE_ROTATE_V
        elif glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_RIGHT) == glfw.PRESS:
            action = mujoco.mjtMouse.mjMOUSE_MOVE_V
        else:
            return
        mujoco.mjv_moveCamera(model, action, dx/height, dy/height, camera)

    def scroll(_window, _x, y):
        mujoco.mjv_moveCamera(model, mujoco.mjtMouse.mjMOUSE_ZOOM, 0., -.05*y, camera)

    glfw.set_key_callback(args.window, key)
    glfw.set_cursor_pos_callback(args.window, mouse)
    glfw.set_scroll_callback(args.window, scroll)
    start = previous = next_frame = overlay_at = time.monotonic()
    duration = float(times[-1]-times[0])+1.
    static_overlay = list(scores.pages(scores.final_rows))
    font = mujoco.mjtFont.mjFONT_NORMAL
    swaps = []
    frame_count = 0
    restored_count = 1
    while not glfw.window_should_close(args.window):
        now = time.monotonic()
        if args.smoke_seconds and now-start >= args.smoke_seconds:
            break
        if not paused:
            cursor += now - previous
        previous = now
        glfw.poll_events()
        if cursor > times[-1] + 1.:
            cursor = float(times[0]) + (cursor-times[0]) % duration
        index = int(np.searchsorted(times, cursor, side='right') - 1)
        if index != last_index:
            max_error = max(max_error, restore(model, data, frames, index))
            last_index = index
            restored_count += 1
        if now >= overlay_at:
            diagnostics = [('PLAYBACK / saved snapshot', f'{phases[index]} / {data.time:.3f} s'),
                           *scores.live_rows(index)]
            overlay = [*static_overlay, *scores.pages(diagnostics)]
            overlay_at = now + 1./15.
        width, height = glfw.get_framebuffer_size(args.window)
        if width == 0 or height == 0:
            glfw.wait_events_timeout(.025)
            continue
        rect = mujoco.MjrRect(0, 0, width, height)
        mujoco.mjv_updateScene(model, data, option, None, camera, mujoco.mjtCatBit.mjCAT_ALL, scene)
        mujoco.mjr_render(rect, scene, context)
        if not args.hide_overlay:
            top = height
            for line_count, (labels, values) in overlay:
                if top <= 0:
                    break
                hud = mujoco.MjrRect(0, 0, width, top)
                mujoco.mjr_overlay(font, mujoco.mjtGridPos.mjGRID_TOPLEFT, hud, labels, values, context)
                top -= line_count * (context.charHeight + 5) + 4
        controls = 'Space: pause | R: restart | Esc: close | mouse: orbit/pan/zoom'
        if args.robot_display == 'collision':
            controls = 'Robot display: collision geometry\n' + controls
        mujoco.mjr_overlay(font, mujoco.mjtGridPos.mjGRID_BOTTOMLEFT,
                           rect, controls, '', context)
        before = time.monotonic_ns()
        glfw.swap_buffers(args.window)
        after = time.monotonic_ns()
        frame_count += 1
        if args.swap_log:
            swaps.append((before, after, width, height))
        if args.fps:
            next_frame += 1. / args.fps
            delay = next_frame - time.monotonic()
            if delay > 0.:
                time.sleep(delay)
            elif delay < -1. / args.fps:
                next_frame = time.monotonic()
    if args.swap_log:
        with args.swap_log.open('x', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(('before_ns','after_ns','width','height'))
            writer.writerows(swaps)
    context.free()
    print(f'{path.name}: {frame_count} swaps, {restored_count} restores, '
          f'max displayed flex-coordinate error {max_error} m', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs='+', type=Path)
    parser.add_argument('--width', type=int, default=1280)
    parser.add_argument('--height', type=int, default=800)
    parser.add_argument('--fps', type=float, default=60.)
    parser.add_argument('--vsync', action='store_true')
    parser.add_argument('--effects', action='store_true', help='enable shadows and reflections')
    parser.add_argument('--robot-display', choices=('auto', 'detail', 'collision'), default='auto',
                        help='use lightweight display-only robot geometry on software GL in auto mode')
    parser.add_argument('--smoke-seconds', type=float, default=0.)
    parser.add_argument('--swap-log', type=Path)
    parser.add_argument('--hide-overlay', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (min(args.width,args.height)<1 or not np.isfinite([args.fps,args.smoke_seconds]).all()
            or args.fps<0 or args.smoke_seconds<0):
        parser.error('Invalid window size, render cap or smoke time')
    if args.swap_log and len(args.runs)!=1:
        parser.error('--swap-log requires a single run')
    if not glfw.init():
        raise RuntimeError('GLFW could not initialize the desktop display')
    try:
        args.window = glfw.create_window(args.width,args.height,'MuJoCo recorded replay',None,None)
        if not args.window:
            raise RuntimeError('OpenGL context creation failed. See the Mesa launch command in REPORT.md.')
        glfw.make_context_current(args.window)
        glfw.swap_interval(int(args.vsync))
        renderer = context_string(0x1F01)
        software = any(name in renderer.lower() for name in ('llvmpipe','softpipe','swrast'))
        if args.robot_display == 'auto':
            args.robot_display = 'collision' if software else 'detail'
        print(f"GL_VENDOR={context_string(0x1F00)}; GL_RENDERER={renderer}; "
              f"GL_VERSION={context_string(0x1F02)}; VSync requested={args.vsync}; "
              f"robot display={args.robot_display}",flush=True)
        for path in args.runs:
            glfw.set_window_should_close(args.window, False)
            replay(path, args)
        glfw.destroy_window(args.window)
    finally:
        glfw.terminate()


if __name__ == '__main__':
    main()
