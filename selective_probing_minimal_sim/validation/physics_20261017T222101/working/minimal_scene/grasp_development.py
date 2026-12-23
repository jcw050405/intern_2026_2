"""One repeatable development Grasp episode with PiPER and a 3D flex block.

The episode uses approved action bounds. Its single action and model values are
provisional. Observability and hold judgment are unresolved, so J is not issued.
"""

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


DEFAULT_ACTION = ROOT / "config/grasp_development.json"


def shape_score(max_compression_fraction: float) -> float:
    """Approved normalized sigmoid with 10% tolerance, r=.08, s=.03."""
    excess = max(0., max_compression_fraction - 0.10)
    return min(1., (1 + math.exp(-0.08/0.03)) /
               (1 + math.exp((excess-0.08)/0.03)))


def solve_vertical_pose(model, start_q, wrist_origin, wrist_orientation, offset_m):
    """Damped least-squares IK: fixed wrist x/y/orientation, changed world z."""
    state = mujoco.MjData(model)
    link = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "link6")
    goal = wrist_origin + np.array([0, 0, offset_m])
    q = np.array(start_q, dtype=float).copy()
    for _ in range(60):
        state.qpos[:6] = q
        mujoco.mj_forward(model, state)
        current = state.xmat[link].reshape(3, 3)
        rotation_error = 0.5 * sum(
            (np.cross(current[:, i], wrist_orientation[:, i]) for i in range(3)),
            np.zeros(3))
        error = np.r_[goal - state.xpos[link], rotation_error]
        if np.linalg.norm(error) < 1e-5:
            return q
        jacp = np.zeros((3, model.nv))
        jacr = np.zeros((3, model.nv))
        mujoco.mj_jacBody(model, state, jacp, jacr, link)
        jac = np.vstack([jacp[:, :6], jacr[:, :6]])
        change = jac.T @ np.linalg.solve(jac @ jac.T + 1e-5 * np.eye(6), error)
        q = np.clip(q + np.clip(change, -0.1, 0.1),
                    model.jnt_range[:6, 0] + 1e-5, model.jnt_range[:6, 1] - 1e-5)
    raise RuntimeError(f"IK could not reach wrist vertical offset {offset_m:.4f} m")


def run_grasp(robot: Path, action_file: Path, output: Path,
              view=False, preview_speed: float = 1) -> dict:
    if preview_speed not in (1, 5):
        raise ValueError("Only the approved 1x action or development 5x preview is supported")
    action_file = Path(action_file)
    action = json.loads(action_file.read_text(encoding="utf-8"))
    scene_config_path = action_file.parent / action["scene_config"]
    material = load_config(scene_config_path)
    ratio = float(action["final_gap_ratio_W0"])
    height_ratio = float(action["grasp_height_ratio_H0"])
    close_speed = float(action["closing_gap_speed_m_s"])
    assert 0.8 <= ratio <= 1 and 0.3 <= height_ratio <= 0.7
    assert 0.004 <= close_speed <= 0.010
    assert abs(float(action["lift_speed_m_s"]) - 0.02) < 1e-12
    assert abs(float(action["hold_s"]) - 4) < 1e-12
    assert abs(float(action["object_bottom_target_above_table_m"]) - 0.05) < 1e-12
    target_gap = ratio * float(material["block_depth_m"])
    opening = 2 * float(material["piper_scene_development_only"]["initial_gripper_joint7_m"])
    if not target_gap < opening:
        raise ValueError("Target gap must be smaller than initial opening")

    scene = build_scene(robot, scene_config_path, ROOT / "model/generated_grasp_development.xml")
    model = mujoco.MjModel.from_xml_path(str(scene))
    data = mujoco.MjData(model)
    observation_scratch = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data,
        mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "development_open"))
    mujoco.mj_forward(model, data)
    dt = model.opt.timestep
    effective_close_speed = close_speed * preview_speed
    effective_lift_speed = float(action["lift_speed_m_s"]) * preview_speed
    close_steps = round((opening-target_gap)/effective_close_speed/dt)
    grip = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "gripper")
    j7 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint7")]
    j8 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint8")]
    table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "research_table")
    fingers = {mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM,
                f"link{side}_collision_{i}") for side in (7, 8) for i in (0, 1)}
    pad = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "link7_collision_0")
    wrist = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "link6")
    table_top = (material["piper_scene_development_only"]["table_center_m"][2] +
                 material["piper_scene_development_only"]["table_halfsize_m"][2])
    wrist_origin = data.xpos[wrist].copy()
    wrist_orientation = data.xmat[wrist].reshape(3, 3).copy()
    home_q = data.qpos[:6].copy()
    # The collision pad center sets the approved relative grasp height.
    prepose_offset = table_top + height_ratio * float(material["block_height_m"]) - data.geom_xpos[pad, 2]
    prepose_q = solve_vertical_pose(model, home_q, wrist_origin, wrist_orientation, prepose_offset)
    lift_distance = float(action["object_bottom_target_above_table_m"])
    samples = np.linspace(0, lift_distance, 101)
    lift_poses = np.array([solve_vertical_pose(model, prepose_q,
                             wrist_origin + np.array([0, 0, prepose_offset]),
                             wrist_orientation, float(z)) for z in samples])

    columns = ["phase", "time_s", "command_gap_m", "actual_joint_gap_m",
               "command_wrist_z_m", "actual_wrist_z_m", "actual_pad_height_above_table_m",
               "object_bottom_above_table_m", "object_center_x_m", "object_center_y_m",
               "object_center_z_m", "block_width_y_m", "gripper_actuator_force_N",
               "finger_flex_contacts", "table_flex_contacts", "robot_table_contacts",
               "min_contact_dist_m", "max_abs_arm_joint_error_rad", "actuator_output_time_s"]
    rows = []
    extrema = {"max_finger_flex_contacts": 0, "max_robot_table_contacts": 0,
               "max_penetration_m": 0, "max_epsilon": 0.0}
    initial_width = None
    wall_start = time.perf_counter()
    stride = int(action["record_every_steps"])
    if stride <= 0:
        raise ValueError("record_every_steps must be positive")
    step_number = 0

    def capture(phase, command_wrist_z, force_record=False):
        nonlocal step_number, initial_width
        observed = current_observation(model, data, observation_scratch)
        verts = np.asarray(observed.flexvert_xpos)
        width = float(np.ptp(verts[:, 1]))
        if phase == "settle":
            initial_width = width
        if initial_width is not None and phase in ("close", "lift", "hold"):
            extrema["max_epsilon"] = max(extrema["max_epsilon"], max(0, (initial_width-width)/initial_width))
        finger_count = table_count = robot_count = 0
        min_dist = math.inf
        for i in range(observed.ncon):
            c = observed.contact[i]
            pair = {c.geom1, c.geom2}
            finger_count += -1 in pair and bool(pair & fingers)
            table_count += table in pair and -1 in pair
            robot_count += table in pair and -1 not in pair
            min_dist = min(min_dist, c.dist)
        extrema["max_finger_flex_contacts"] = max(extrema["max_finger_flex_contacts"], finger_count)
        extrema["max_robot_table_contacts"] = max(extrema["max_robot_table_contacts"], robot_count)
        if observed.ncon:
            extrema["max_penetration_m"] = max(extrema["max_penetration_m"], -min_dist)
        if force_record or step_number % stride == 0:
            values = [phase, observed.time, 2 * observed.ctrl[grip], observed.qpos[j7]-observed.qpos[j8],
                      command_wrist_z,
                      observed.xpos[wrist, 2], observed.geom_xpos[pad, 2]-table_top,
                      float(np.min(verts[:, 2]))-table_top, *np.mean(verts, axis=0), width,
                      observed.actuator_force[grip], finger_count, table_count, robot_count,
                      min_dist if observed.ncon else float("nan"),
                      np.max(np.abs(observed.qpos[:6]-observed.ctrl[:6]))]
            rows.append(dict(zip(columns, values)))
            rows[-1]["actuator_output_time_s"] = max(0.0, data.time - dt)

    def advance(phase, arm_q, gap, wrist_z, viewer=None, last=False):
        nonlocal step_number
        data.ctrl[:6] = arm_q
        data.ctrl[grip] = gap / 2
        mujoco.mj_step(model, data)
        step_number += 1
        if not np.isfinite(data.qpos).all() or not np.isfinite(data.flexvert_xpos).all():
            raise RuntimeError(f"Nonfinite state at step {step_number}")
        capture(phase, wrist_z, last)
        if viewer is not None:
            viewer.sync()
            time.sleep(dt)

    def execute(viewer=None):
        capture("initial", wrist_origin[2], True)
        for i in range(round(float(action["settle_s"])/dt)):
            advance("settle", home_q, opening, wrist_origin[2], viewer,
                    i == round(float(action["settle_s"])/dt)-1)
        # Prepose speed is a development-only approach setting, not a research action.
        prepose_steps = max(1, round(abs(prepose_offset)/(0.02*preview_speed)/dt))
        for i in range(prepose_steps):
            alpha = (i+1)/prepose_steps
            advance("prepose", home_q*(1-alpha)+prepose_q*alpha, opening,
                    wrist_origin[2]+prepose_offset*alpha, viewer, i == prepose_steps-1)
        for i in range(close_steps):
            fraction = (i+1)/close_steps
            advance("close", prepose_q, opening+(target_gap-opening)*fraction,
                    wrist_origin[2]+prepose_offset, viewer, i == close_steps-1)
        lift_steps = round(lift_distance/effective_lift_speed/dt)
        for i in range(lift_steps):
            fraction = (i+1)/lift_steps*(len(samples)-1)
            before = min(int(fraction), len(samples)-2)
            q = lift_poses[before]*(1-(fraction-before)) + lift_poses[before+1]*(fraction-before)
            advance("lift", q, target_gap,
                    wrist_origin[2]+prepose_offset+lift_distance*(i+1)/lift_steps,
                    viewer, i == lift_steps-1)
        for i in range(round(float(action["hold_s"])/dt)):
            advance("hold", lift_poses[-1], target_gap,
                    wrist_origin[2]+prepose_offset+lift_distance,
                    viewer, i == round(float(action["hold_s"])/dt)-1)

    if view:
        from mujoco import viewer as mj_viewer
        with mj_viewer.launch_passive(model, data) as viewer:
            viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = True
            execute(viewer)
            print("Episode complete. Close the viewer to print the result.")
            while viewer.is_running():
                time.sleep(0.1)
    else:
        execute()

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        writer.writerows(rows)
    epsilon = extrema["max_epsilon"]
    after_lift = next(row for row in reversed(rows) if row["phase"] == "lift")
    after_hold = next(row for row in reversed(rows) if row["phase"] == "hold")
    summary = {"status": ("fast development preview; outside approved action speed"
                          if preview_speed == 5 else "development episode; hold judgment unresolved"),
               "preview_speed_factor": preview_speed,
               "assessment_eligible": False,
               "assessment_reason": ("speed outside approved range" if preview_speed == 5
                                     else "hold judgment and model calibration unresolved"),
               "config": str(action_file), "scene_config": str(scene_config_path),
               "csv": str(output), "model": str(scene),
               "command_final_gap_m": target_gap,
               "command_close_gap_speed_m_s": (opening-target_gap)/(close_steps*dt),
               "command_lift_speed_m_s": effective_lift_speed,
               "command_grasp_height_above_table_m": height_ratio*float(material["block_height_m"]),
               "command_lift_height_m": lift_distance, "command_hold_s": float(action["hold_s"]),
               "actual_gripper_lift_m": float(current_observation(model, data, observation_scratch).xpos[wrist,2]-wrist_origin[2]-prepose_offset),
               "actual_object_bottom_after_lift_m": float(after_lift["object_bottom_above_table_m"]),
               "actual_object_bottom_after_hold_m": float(after_hold["object_bottom_above_table_m"]),
               "hold_object_height_drop_m": (float(after_lift["object_bottom_above_table_m"]) -
                                             float(after_hold["object_bottom_above_table_m"])),
               "actual_joint_gap_m": float(data.qpos[j7]-data.qpos[j8]),
               "simulated_seconds": float(data.time),
               "wall_seconds": time.perf_counter()-wall_start,
               "W0_measured_after_settle_m": initial_width,
               "max_epsilon": epsilon, "Q_shape": shape_score(epsilon),
               "R_hold": None, "J_grasp": None,
               "score_pending": "hold state/observability, target tolerance and shape filtering",
               **extrema}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=DEFAULT_ROBOT)
    parser.add_argument("--action", type=Path, default=DEFAULT_ACTION)
    parser.add_argument("--output", type=Path, default=ROOT / "results/development_grasp.csv")
    parser.add_argument("--view", action="store_true")
    parser.add_argument("--fast-preview", action="store_true",
                        help="5x movement speed for development viewing only; not an approved task action")
    args = parser.parse_args()
    destination = (ROOT / "results/development_grasp_fast_preview.csv"
                   if args.fast_preview and args.output == ROOT / "results/development_grasp.csv"
                   else args.output)
    run_grasp(args.robot, args.action, destination, args.view,
              preview_speed=5 if args.fast_preview else 1)
