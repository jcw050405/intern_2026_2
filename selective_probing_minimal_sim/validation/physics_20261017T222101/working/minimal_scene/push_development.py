"""Closed-gripper Push development episode with contact-based distance origin."""

import argparse
import csv
import json
import math
import time
from pathlib import Path

import mujoco
from physics_measurements import current_observation
import numpy as np

from build_piper_scene import DEFAULT_ROBOT, ROOT, build_scene, load_config


DEFAULT_ACTION = ROOT / "config/push_development.json"
TARGET_TRANSLATION_M = .07  # approved fixed goal, distinct from command distance


def position_score(distance_m: float, r_pos_m: float, s_pos_m: float) -> float:
    """Approved Q_pos form; coefficients must be supplied after design decision."""
    if min(distance_m, r_pos_m) < 0 or s_pos_m <= 0:
        raise ValueError("distance and r must be nonnegative, s positive")
    return (1+math.exp(-r_pos_m/s_pos_m))/(1+math.exp((distance_m-r_pos_m)/s_pos_m))


def solve_offset(model, start_q, wrist_origin, wrist_orientation, dx, dz):
    """Preserve the wrist orientation and world y using damped least-squares IK."""
    data = mujoco.MjData(model)
    wrist = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "link6")
    target = wrist_origin + np.array([dx, 0., dz])
    q = np.array(start_q, dtype=float).copy()
    for _ in range(80):
        data.qpos[:6] = q
        mujoco.mj_forward(model, data)
        current = data.xmat[wrist].reshape(3, 3)
        rotation_error = .5 * sum(
            (np.cross(current[:, i], wrist_orientation[:, i]) for i in range(3)),
            np.zeros(3))
        error = np.r_[target-data.xpos[wrist], rotation_error]
        if np.linalg.norm(error) < 1e-5:
            return q
        jacp = np.zeros((3, model.nv))
        jacr = np.zeros((3, model.nv))
        mujoco.mj_jacBody(model, data, jacp, jacr, wrist)
        jac = np.vstack([jacp[:, :6], jacr[:, :6]])
        dq = jac.T @ np.linalg.solve(jac @ jac.T + 1e-5*np.eye(6), error)
        q = np.clip(q + np.clip(dq, -.1, .1),
                    model.jnt_range[:6, 0]+1e-5, model.jnt_range[:6, 1]-1e-5)
    raise RuntimeError(f"Push IK failed for dx={dx:.4f}, dz={dz:.4f}")


def run_push(robot: Path, action_file: Path, output: Path, view=False) -> dict:
    action_file = Path(action_file)
    action = json.loads(action_file.read_text(encoding="utf-8"))
    scene_config = action_file.parent / action["scene_config"]
    material = load_config(scene_config)
    distance = float(action["push_command_distance_m"])
    speed = float(action["push_speed_m_s"])
    ratio = float(action["contact_height_ratio_H0"])
    if not (.05 <= distance <= .09 and .01 <= speed <= .05 and .2 <= ratio <= .6):
        raise ValueError("Push action is outside approved bounds")
    if abs(float(action["post_release_observation_s"])-.3) > 1e-12:
        raise ValueError("Push final observation must be 0.3 s after actual release")
    scene = build_scene(robot, scene_config, ROOT / "model/generated_push_development.xml")
    model = mujoco.MjModel.from_xml_path(str(scene))
    data = mujoco.MjData(model)
    observation_scratch = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data,
        mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "development_open"))
    mujoco.mj_forward(model, data)
    dt = model.opt.timestep
    gripper = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "gripper")
    wrist = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "link6")
    pad = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "link7_collision_0")
    table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "research_table")
    fingers = {mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM,
                f"link{side}_collision_{i}") for side in (7, 8) for i in (0, 1)}
    j7 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint7")]
    j8 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint8")]
    dev = material["piper_scene_development_only"]
    table_top = dev["table_center_m"][2] + dev["table_halfsize_m"][2]
    wrist_origin = data.xpos[wrist].copy()
    orientation = data.xmat[wrist].reshape(3, 3).copy()
    home_q = data.qpos[:6].copy()
    height_delta = table_top + ratio*float(material["block_height_m"]) - data.geom_xpos[pad, 2]
    start_x = float(action["approach_start_wrist_x_offset_m"])
    start_q = solve_offset(model, home_q, wrist_origin, orientation, start_x, height_delta)
    # Precompute one IK pose per millimeter; interpolation keeps step() cheap.
    furthest_x = start_x + float(action["approach_limit_m"]) + distance
    path_offsets = np.linspace(start_x, furthest_x,
                               math.ceil((furthest_x-start_x)/.001)+1)
    path_q = np.array([solve_offset(model, home_q, wrist_origin, orientation,
                                   float(x), height_delta) for x in path_offsets])
    # Initial pose is reset before simulation starts: gripper closed and clear
    # of the object. There is no physical teleport during this episode.
    data.qpos[:6] = start_q
    data.qpos[j7] = 0
    data.qpos[j8] = 0
    data.ctrl[:6] = start_q
    data.ctrl[gripper] = 0
    mujoco.mj_forward(model, data)

    columns = ["phase", "time_s", "command_wrist_x_m", "actual_wrist_x_m",
               "command_contact_based_distance_m", "object_center_x_m", "object_center_y_m",
               "object_center_z_m", "object_bottom_above_table_m", "pad_height_above_table_m",
               "actual_gripper_joint_gap_m", "finger_flex_contacts", "table_flex_contacts",
               "robot_table_contacts", "min_contact_dist_m", "max_abs_arm_joint_error_rad"]
    rows = []
    extrema = {"max_finger_flex_contacts": 0, "max_robot_table_contacts": 0,
               "max_penetration_m": 0, "min_table_flex_contacts_during_push": math.inf}
    counter = 0
    first_contact_time = release_time = None
    contact_command_offset = None
    contact_actual_x = push_end_actual_x = None
    wall_start = time.perf_counter()
    stride = int(action["record_every_steps"])
    if stride <= 0:
        raise ValueError("record_every_steps must be positive")

    def capture(phase, command_x, contact_distance=float("nan"), force=False):
        nonlocal counter
        observed = current_observation(model, data, observation_scratch)
        vert = np.asarray(observed.flexvert_xpos)
        object_center = np.mean(vert, axis=0)
        finger_count = table_count = robot_count = 0
        least = math.inf
        for i in range(observed.ncon):
            c = observed.contact[i]
            pair = {c.geom1, c.geom2}
            # A small positive contact distance can be within flex margin;
            # use penetration/touch for first-contact and release timing.
            finger_count += (-1 in pair and bool(pair & fingers) and c.dist <= 0)
            table_count += table in pair and -1 in pair
            robot_count += table in pair and -1 not in pair
            least = min(least, c.dist)
        extrema["max_finger_flex_contacts"] = max(extrema["max_finger_flex_contacts"], finger_count)
        extrema["max_robot_table_contacts"] = max(extrema["max_robot_table_contacts"], robot_count)
        if phase == "push":
            extrema["min_table_flex_contacts_during_push"] = min(
                extrema["min_table_flex_contacts_during_push"], table_count)
        if observed.ncon:
            extrema["max_penetration_m"] = max(extrema["max_penetration_m"], -least)
        if force or counter % stride == 0:
            vals = [phase, observed.time, wrist_origin[0]+command_x, observed.xpos[wrist, 0],
                    contact_distance, *object_center, float(np.min(vert[:, 2]))-table_top,
                    observed.geom_xpos[pad, 2]-table_top, observed.qpos[j7]-observed.qpos[j8],
                    finger_count, table_count, robot_count,
                    least if observed.ncon else float("nan"),
                    np.max(np.abs(observed.qpos[:6]-observed.ctrl[:6]))]
            rows.append(dict(zip(columns, vals)))
        return finger_count

    def step(phase, dx, contact_distance=float("nan"), viewer=None, last=False):
        nonlocal counter
        fraction = (dx-start_x)/(furthest_x-start_x)*(len(path_q)-1)
        before = min(max(int(fraction), 0), len(path_q)-2)
        blend = min(max(fraction-before, 0.), 1.)
        data.ctrl[:6] = path_q[before]*(1-blend) + path_q[before+1]*blend
        mujoco.mj_step(model, data)
        counter += 1
        if not np.isfinite(data.qpos).all() or not np.isfinite(data.flexvert_xpos).all():
            raise RuntimeError(f"Nonfinite state at simulation step {counter}")
        count = capture(phase, dx, contact_distance, last)
        if viewer is not None:
            viewer.sync()
            time.sleep(dt)
        return count

    def execute(viewer=None):
        nonlocal first_contact_time, release_time, contact_command_offset
        nonlocal contact_actual_x, push_end_actual_x
        capture("initial", start_x, force=True)
        settle_steps = round(float(action["settle_s"])/dt)
        for i in range(settle_steps):
            step("settle", start_x, viewer=viewer, last=i==settle_steps-1)
        initial_after_settle = np.mean(current_observation(model, data, observation_scratch).flexvert_xpos, axis=0).copy()
        limit = float(action["approach_limit_m"])
        approach_steps = round(limit/float(action["approach_speed_m_s"])/dt)
        for i in range(approach_steps):
            dx = start_x + limit*(i+1)/approach_steps
            n = step("approach", dx, viewer=viewer, last=i==approach_steps-1)
            if n:
                first_contact_time = float(data.time)
                contact_command_offset = dx
                contact_actual_x = float(current_observation(model, data, observation_scratch).xpos[wrist, 0])
                capture("first_contact", dx, 0., True)
                break
        if first_contact_time is None:
            raise RuntimeError("No finger-flex contact within approach limit")
        push_steps = round(distance/speed/dt)
        for i in range(push_steps):
            moved = distance*(i+1)/push_steps
            step("push", contact_command_offset+moved, moved, viewer, i==push_steps-1)
        push_end_actual_x = float(current_observation(model, data, observation_scratch).xpos[wrist, 0])
        retract = float(action["release_retract_m"])
        retract_steps = round(retract/float(action["release_speed_m_s"])/dt)
        for i in range(retract_steps):
            dx = contact_command_offset+distance-retract*(i+1)/retract_steps
            n = step("release", dx, distance-retract*(i+1)/retract_steps,
                     viewer, i==retract_steps-1)
            if not n and release_time is None:
                release_time = float(data.time)
                capture("contact_release", dx, force=True)
                break
        if release_time is None:
            raise RuntimeError("Finger-flex contact still active after retract")
        final_x = dx
        observe_steps = round(float(action["post_release_observation_s"])/dt)
        for i in range(observe_steps):
            step("post_release", final_x, viewer=viewer, last=i==observe_steps-1)
        return initial_after_settle

    if view:
        from mujoco import viewer as mj_viewer
        with mj_viewer.launch_passive(model, data) as viewer:
            viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = True
            initial_x = execute(viewer)
            print("Push episode complete. Close viewer to print the result.")
            while viewer.is_running():
                time.sleep(.1)
    else:
        initial_x = execute()

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        writer.writerows(rows)
    observed = current_observation(model, data, observation_scratch)
    final_center = np.mean(observed.flexvert_xpos, axis=0)
    goal_xy = initial_x[:2] + np.array([TARGET_TRANSLATION_M, 0.])
    error = np.linalg.norm(goal_xy-final_center[:2])
    summary = {"status": "development Push; r_pos and s_pos unresolved",
               "csv": str(output), "scene_config": str(scene_config),
               "command_push_distance_m": distance, "command_push_speed_m_s": speed,
               "actual_wrist_push_travel_m": push_end_actual_x-contact_actual_x,
               "first_contact_detected": first_contact_time is not None,
               "first_contact_time_s": first_contact_time,
               "contact_release_detected": release_time is not None,
               "release_time_s": release_time,
               "post_release_observation_s": float(data.time-release_time),
               "object_displacement_x_m": float(final_center[0]-initial_x[0]),
               "object_bottom_above_table_m": float(np.min(observed.flexvert_xpos[:,2])-table_top),
               "target_planar_error_m": float(error),
               "Q_pos": None, "score_pending": "r_pos and s_pos, off-table/tipping judgment",
               "simulated_seconds": float(data.time), "wall_seconds": time.perf_counter()-wall_start,
               **extrema}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=DEFAULT_ROBOT)
    parser.add_argument("--action", type=Path, default=DEFAULT_ACTION)
    parser.add_argument("--output", type=Path, default=ROOT/"results/development_push.csv")
    parser.add_argument("--view", action="store_true")
    args = parser.parse_args()
    run_push(args.robot, args.action, args.output, args.view)
