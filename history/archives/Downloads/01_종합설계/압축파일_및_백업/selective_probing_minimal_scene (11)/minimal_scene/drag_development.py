"""PiPER Drag development episode; diagnostics use MuJoCo ground truth."""

import argparse
import csv
import json
import math
import time
from pathlib import Path

import mujoco
import numpy as np

from build_piper_scene import DEFAULT_ROBOT, ROOT, build_scene, load_config
from push_development import solve_offset


DEFAULT_ACTION = ROOT / "config/drag_development.json"
TARGET_TRANSLATION_M = .07  # approved fixed goal, separate from action distance
RELATIVE_SHIFT_SUSPICION_M = .005  # flag only; never an automatic grip-loss decision


def run_drag(robot: Path, action_file: Path, output: Path, view=False) -> dict:
    action_file = Path(action_file)
    action = json.loads(action_file.read_text(encoding="utf-8"))
    scene_config = action_file.parent / action["scene_config"]
    material = load_config(scene_config)
    ratio = float(action["final_gap_ratio_W0"])
    height_ratio = float(action["grasp_height_ratio_H0"])
    closing_speed = float(action["closing_gap_speed_m_s"])
    distance = float(action["drag_command_distance_m"])
    speed = float(action["drag_speed_m_s"])
    if not (.8 <= ratio <= 1 and height_ratio == .5 and closing_speed == .007
            and .05 <= distance <= .09 and .01 <= speed <= .05):
        raise ValueError("Drag action is outside approved bounds or fixed conditions")
    if abs(float(action["post_release_observation_s"])-.3) > 1e-12:
        raise ValueError("Drag final observation must be 0.3 s after actual release")
    if min(float(action[k]) for k in ("prepose_speed_m_s", "release_opening_gap_speed_m_s")) <= 0:
        raise ValueError("Development prepose and release speeds must be positive")
    stride = int(action["record_every_steps"])
    if stride <= 0:
        raise ValueError("record_every_steps must be positive")

    scene = build_scene(robot, scene_config, ROOT / "model/generated_drag_development.xml")
    model = mujoco.MjModel.from_xml_path(str(scene))
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data,
        mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "development_open"))
    mujoco.mj_forward(model, data)
    dt = model.opt.timestep
    grip = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "gripper")
    wrist = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "link6")
    pad = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "link7_collision_0")
    table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "research_table")
    sides = [{mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM,
              f"link{side}_collision_{i}") for i in (0, 1)} for side in (7, 8)]
    j7 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint7")]
    j8 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint8")]
    dev = material["piper_scene_development_only"]
    table_top = dev["table_center_m"][2] + dev["table_halfsize_m"][2]
    opening = 2*float(dev["initial_gripper_joint7_m"])
    target_gap = ratio*float(material["block_depth_m"])
    if target_gap >= opening:
        raise ValueError("Drag final gap must be less than initial opening")
    origin = data.xpos[wrist].copy()
    orientation = data.xmat[wrist].reshape(3, 3).copy()
    home_q = data.qpos[:6].copy()
    dz = table_top + height_ratio*float(material["block_height_m"]) - data.geom_xpos[pad, 2]
    # Keep wrist orientation and z fixed during the commanded horizontal move.
    offsets = np.linspace(0, distance, math.ceil(distance/.001)+1)
    poses = np.array([solve_offset(model, home_q, origin, orientation, float(x), dz)
                      for x in offsets])

    columns = ["phase", "time_s", "command_gap_m", "actual_joint_gap_m",
               "command_wrist_x_m", "actual_wrist_x_m", "actual_pad_height_above_table_m",
               "command_drag_distance_m", "object_center_x_m", "object_center_y_m",
               "object_center_z_m", "object_bottom_above_table_m", "block_width_y_m",
               "gripper_actuator_force_N", "arm_actuator_force_norm_Nm",
               "relative_object_in_gripper_shift_m", "shift_5mm_suspicion",
               "finger7_flex_contacts", "finger8_flex_contacts", "table_flex_contacts",
               "robot_table_contacts", "min_contact_dist_m", "max_abs_arm_joint_error_rad"]
    rows = []
    extrema = {"max_finger_flex_contacts": 0, "min_table_flex_contacts_during_drag": math.inf,
               "max_robot_table_contacts": 0, "max_penetration_m": 0,
               "max_relative_object_in_gripper_shift_m": 0,
               "max_pad_height_error_during_drag_m": 0}
    counter = 0
    two_sided_contact_steps = drag_steps_observed = 0
    reference_local = None
    initial_center = None
    drag_start_time = drag_end_time = release_time = None
    drag_start_actual_x = drag_end_actual_x = None
    first_shift_suspicion_time = None
    wall_start = time.perf_counter()

    def observe(phase, command_x, command_gap, distance_cmd=float("nan"), force=False):
        nonlocal counter, first_shift_suspicion_time, two_sided_contact_steps, drag_steps_observed
        vert = np.asarray(data.flexvert_xpos)
        center = np.mean(vert, axis=0)
        counts = [0, 0]
        table_count = robot_count = 0
        least = math.inf
        for i in range(data.ncon):
            c = data.contact[i]
            pair = {c.geom1, c.geom2}
            for side, ids in enumerate(sides):
                counts[side] += int(-1 in pair and bool(pair & ids) and c.dist <= 0)
            table_count += int(table in pair and -1 in pair)
            robot_count += int(table in pair and -1 not in pair)
            least = min(least, c.dist)
        local = data.xmat[wrist].reshape(3, 3).T @ (center-data.xpos[wrist])
        shift = float(np.linalg.norm(local-reference_local)) if reference_local is not None else float("nan")
        suspected = bool(phase == "drag" and shift >= RELATIVE_SHIFT_SUSPICION_M)
        if suspected and first_shift_suspicion_time is None:
            first_shift_suspicion_time = float(data.time)
        extrema["max_finger_flex_contacts"] = max(extrema["max_finger_flex_contacts"], sum(counts))
        extrema["max_robot_table_contacts"] = max(extrema["max_robot_table_contacts"], robot_count)
        if phase == "drag":
            drag_steps_observed += 1
            two_sided_contact_steps += int(all(counts))
            extrema["min_table_flex_contacts_during_drag"] = min(
                extrema["min_table_flex_contacts_during_drag"], table_count)
            extrema["max_relative_object_in_gripper_shift_m"] = max(
                extrema["max_relative_object_in_gripper_shift_m"], shift)
            extrema["max_pad_height_error_during_drag_m"] = max(
                extrema["max_pad_height_error_during_drag_m"],
                abs(data.geom_xpos[pad, 2]-table_top-height_ratio*material["block_height_m"]))
        if data.ncon:
            extrema["max_penetration_m"] = max(extrema["max_penetration_m"], -least)
        if force or counter % stride == 0:
            values = [phase, data.time, command_gap, data.qpos[j7]-data.qpos[j8],
                      origin[0]+command_x, data.xpos[wrist, 0], data.geom_xpos[pad, 2]-table_top,
                      distance_cmd, *center, float(np.min(vert[:, 2]))-table_top,
                      float(np.ptp(vert[:, 1])), float(data.actuator_force[grip]),
                      float(np.linalg.norm(data.actuator_force[:6])),
                      shift, int(suspected), *counts, table_count, robot_count,
                      least if data.ncon else float("nan"),
                      np.max(np.abs(data.qpos[:6]-data.ctrl[:6]))]
            rows.append(dict(zip(columns, values)))
        return counts

    def advance(phase, q, gap, dx, distance_cmd=float("nan"), viewer=None, last=False):
        nonlocal counter
        data.ctrl[:6] = q
        data.ctrl[grip] = gap/2
        mujoco.mj_step(model, data)
        counter += 1
        if not np.isfinite(data.qpos).all() or not np.isfinite(data.flexvert_xpos).all():
            raise RuntimeError(f"Nonfinite state at step {counter}")
        counts = observe(phase, dx, gap, distance_cmd, last)
        if viewer is not None:
            viewer.sync()
            time.sleep(dt)
        return counts

    def execute(viewer=None):
        nonlocal reference_local, initial_center, drag_start_time, drag_end_time
        nonlocal drag_start_actual_x, drag_end_actual_x, release_time
        observe("initial", 0, opening, force=True)
        n = round(float(action["settle_s"])/dt)
        for i in range(n):
            advance("settle", home_q, opening, 0, viewer=viewer, last=i==n-1)
        initial_center = np.mean(data.flexvert_xpos, axis=0).copy()
        n = max(1, round(abs(dz)/float(action["prepose_speed_m_s"])/dt))
        for i in range(n):
            alpha = (i+1)/n
            advance("prepose", home_q*(1-alpha)+poses[0]*alpha, opening, 0,
                    viewer=viewer, last=i==n-1)
        n = round((opening-target_gap)/closing_speed/dt)
        for i in range(n):
            gap = opening+(target_gap-opening)*(i+1)/n
            counts = advance("close", poses[0], gap, 0, viewer=viewer, last=i==n-1)
        if not all(counts):
            raise RuntimeError("Completed grasp without penetrative contact on both fingers")
        center = np.mean(data.flexvert_xpos, axis=0)
        reference_local = data.xmat[wrist].reshape(3, 3).T @ (center-data.xpos[wrist])
        drag_start_time = float(data.time)
        drag_start_actual_x = float(data.xpos[wrist, 0])
        observe("drag_start", 0, target_gap, 0, True)
        n = round(distance/speed/dt)
        for i in range(n):
            dx = distance*(i+1)/n
            fraction = dx/distance*(len(poses)-1)
            before = min(int(fraction), len(poses)-2)
            blend = min(max(fraction-before, 0.), 1.)
            q = poses[before]*(1-blend)+poses[before+1]*blend
            advance("drag", q, target_gap, dx, dx, viewer, i==n-1)
        drag_end_time = float(data.time)
        drag_end_actual_x = float(data.xpos[wrist, 0])
        release_steps = round((opening-target_gap)/float(action["release_opening_gap_speed_m_s"])/dt)
        candidate_release_time = None
        candidate_release_step = None
        confirmation_steps = max(1, round(.02/dt))  # development-only debounce
        # Open continuously until contacts have stayed clear for 20 ms; the
        # timestamp is the first contact-free step, not the confirmation step.
        for i in range(release_steps + confirmation_steps):
            gap = target_gap+(opening-target_gap)*min((i+1)/release_steps, 1)
            counts = advance("release", poses[-1], gap, distance, viewer=viewer,
                             last=i==release_steps+confirmation_steps-1)
            if not any(counts):
                if candidate_release_time is None:
                    candidate_release_time = float(data.time)
                    candidate_release_step = i
                if i-candidate_release_step+1 >= confirmation_steps:
                    release_time = candidate_release_time
                    observe("contact_release_confirmed", distance, gap, force=True)
                    break
            else:
                candidate_release_time = candidate_release_step = None
        if release_time is None:
            raise RuntimeError("Finger-flex contacts did not stay clear during opening")
        # Continue the same opening ramp. The observation clock began at
        # candidate_release_time, before the 20 ms confirmation window.
        remaining = round(float(action["post_release_observation_s"])/dt) - (i-candidate_release_step)
        for j in range(remaining):
            gap = target_gap+(opening-target_gap)*min((i+2+j)/release_steps, 1)
            counts = advance("post_release", poses[-1], gap, distance,
                             viewer=viewer, last=j==remaining-1)
            if any(counts):
                raise RuntimeError("Finger-flex contact returned after confirmed release")

    if view:
        from mujoco import viewer as mj_viewer
        with mj_viewer.launch_passive(model, data) as viewer:
            viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = True
            execute(viewer)
            print("Drag episode complete. Close viewer to print the result.")
            while viewer.is_running():
                time.sleep(.1)
    else:
        execute()

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        writer.writerows(rows)
    final_center = np.mean(data.flexvert_xpos, axis=0)
    error = np.linalg.norm(initial_center[:2]+np.array([TARGET_TRANSLATION_M, 0])-final_center[:2])
    summary = {
        "status": "development Drag; grip-loss rule and position coefficients unresolved",
        "assessment_eligible": False,
        "config": str(action_file), "scene_config": str(scene_config),
        "csv": str(output), "model": str(scene),
        "command_final_gap_m": target_gap,
        "command_grasp_height_above_table_m": height_ratio*material["block_height_m"],
        "command_closing_gap_speed_m_s": (opening-target_gap)/(round((opening-target_gap)/closing_speed/dt)*dt),
        "command_drag_distance_m": distance, "command_drag_speed_m_s": speed,
        "planned_drag_duration_s": distance/speed,
        "actual_drag_duration_s": drag_end_time-drag_start_time,
        "actual_wrist_drag_travel_m": drag_end_actual_x-drag_start_actual_x,
        "object_displacement_x_m": float(final_center[0]-initial_center[0]),
        "target_planar_error_m": float(error),
        "object_bottom_above_table_m": float(np.min(data.flexvert_xpos[:, 2])-table_top),
        "contact_release_detected": release_time is not None,
        "release_time_s": release_time,
        "post_release_observation_s": float(data.time-release_time),
        "relative_shift_5mm_suspicion": first_shift_suspicion_time is not None,
        "first_shift_suspicion_time_s": first_shift_suspicion_time,
        "two_sided_contact_fraction_during_drag_diagnostic":
            two_sided_contact_steps/drag_steps_observed,
        "Q_pos": None, "R_grip": None, "J_drag": None,
        "score_pending": "r_pos, s_pos, actual grip-loss observation and uncertain-period rule",
        "simulated_seconds": float(data.time),
        "wall_seconds": time.perf_counter()-wall_start,
        **extrema,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=DEFAULT_ROBOT)
    parser.add_argument("--action", type=Path, default=DEFAULT_ACTION)
    parser.add_argument("--output", type=Path, default=ROOT/"results/development_drag.csv")
    parser.add_argument("--view", action="store_true")
    args = parser.parse_args()
    run_drag(args.robot, args.action, args.output, args.view)
