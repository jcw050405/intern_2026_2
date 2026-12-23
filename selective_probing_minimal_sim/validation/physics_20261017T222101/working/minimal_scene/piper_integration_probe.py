"""Development-only PiPER grasp contact probe; no approved task or score."""

import argparse
import csv
import json
import math
import time
from pathlib import Path

import mujoco
from physics_measurements import current_observation
import numpy as np

from build_piper_scene import (DEFAULT_CONFIG, DEFAULT_OUTPUT, DEFAULT_ROBOT,
                               VISUAL_CONFIG, build_scene, load_config)


ROOT = Path(__file__).resolve().parent


def run(robot: Path, config: Path, output: Path, view: bool = False) -> dict:
    cfg = load_config(config)
    dev = cfg["piper_scene_development_only"]
    scene_path = (ROOT / "model/generated_piper_visual_demo.xml"
                  if Path(config).resolve() == VISUAL_CONFIG.resolve() else DEFAULT_OUTPUT)
    scene = build_scene(robot, config, scene_path)
    model = mujoco.MjModel.from_xml_path(str(scene))
    data = mujoco.MjData(model)
    observation_scratch = mujoco.MjData(model)
    key = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "development_open")
    mujoco.mj_resetDataKeyframe(model, data, key)
    mujoco.mj_forward(model, data)
    table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "research_table")
    fingers = {mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM,
                f"link{link}_collision_{index}") for link in (7, 8) for index in (0, 1)}
    joint7 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint7")]
    joint8 = model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "joint8")]
    gripper = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "gripper")
    initial = float(dev["initial_gripper_joint7_m"])
    target = float(dev["close_command_joint7_m"])
    dt = model.opt.timestep
    stages = [("settle", float(dev["settle_s"]), initial, initial),
              ("close", float(dev["close_s"]), initial, target),
              ("hold", float(dev["hold_s"]), target, target),
              ("open", float(dev["reopen_s"]), target, initial),
              ("recovery", float(dev["settle_s"]), initial, initial)]
    total_steps = sum(round(duration / dt) for _, duration, _, _ in stages)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    columns = ["phase", "time_s", "command_joint7_m", "actual_joint7_m", "actual_joint8_m",
               "finger_inner_gap_approx_m", "gripper_actuator_force_N", "block_center_x_m",
               "block_center_y_m", "block_center_z_m", "block_width_x_m", "block_width_y_m",
               "block_height_z_m", "table_flex_contacts", "finger_flex_contacts",
               "robot_table_contacts", "min_contact_dist_m", "max_abs_arm_joint_error_rad", "actuator_output_time_s"]
    all_rows = []
    wall_start = time.perf_counter()

    def capture(phase):
        observed = current_observation(model, data, observation_scratch)
        verts = np.asarray(observed.flexvert_xpos)
        widths = np.ptp(verts, axis=0)
        center = np.mean(verts, axis=0)
        table_flex = finger_flex = robot_table = 0
        minimum = math.inf
        for i in range(observed.ncon):
            contact = observed.contact[i]
            pair = {contact.geom1, contact.geom2}
            minimum = min(minimum, contact.dist)
            table_flex += (table in pair and -1 in pair)
            finger_flex += (-1 in pair and bool(pair & fingers))
            robot_table += (table in pair and -1 not in pair)
        all_rows.append(dict(zip(columns, [
            phase, observed.time, observed.ctrl[gripper], observed.qpos[joint7], observed.qpos[joint8],
            observed.qpos[joint7] - observed.qpos[joint8], observed.actuator_force[gripper],
            *center, *widths, table_flex, finger_flex, robot_table,
            minimum if observed.ncon else float("nan"),
            np.max(np.abs(observed.qpos[:6] - np.array([0, 1.57, -1.3485, 0, 0, 0])))])))
        all_rows[-1]["actuator_output_time_s"] = max(0.0, data.time - dt)

    def execute(viewer=None):
        capture("initial")
        record_every = int(cfg["development_motion"]["record_every_steps"])
        step_count = 0
        for phase, duration, start, end in stages:
            steps = round(duration / dt)
            for index in range(steps):
                ratio = (index + 1) / steps
                data.ctrl[gripper] = start + (end - start) * ratio
                mujoco.mj_step(model, data)
                step_count += 1
                if not np.isfinite(data.qpos).all() or not np.isfinite(data.flexvert_xpos).all():
                    raise RuntimeError(f"Nonfinite state at step {step_count}")
                if step_count % record_every == 0 or index == steps - 1:
                    capture(phase)
                if viewer is not None:
                    viewer.sync()
                    time.sleep(dt)
        assert step_count == total_steps

    if view:
        from mujoco import viewer as mj_viewer
        with mj_viewer.launch_passive(model, data) as viewer:
            viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = True
            execute(viewer)
            print("Simulation done. Close the viewer window to return to the terminal.")
            while viewer.is_running():
                time.sleep(0.1)
    else:
        execute()

    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(all_rows)
    summary = {"scene": str(scene), "config": str(config), "csv": str(output),
               "young_pa": cfg["young_pa"],
               "gripper_kp_N_per_m": float(model.actuator_gainprm[gripper, 0]),
               "simulated_seconds": data.time,
               "wall_seconds": time.perf_counter() - wall_start,
               "peak_finger_flex_contacts": max(row["finger_flex_contacts"] for row in all_rows),
               "peak_robot_table_contacts": max(row["robot_table_contacts"] for row in all_rows),
               "max_penetration_m": max(0, -min(row["min_contact_dist_m"] for row in all_rows
                                           if math.isfinite(row["min_contact_dist_m"]))),
               "final_block_center_m": [float(v) for v in np.mean(current_observation(model, data, observation_scratch).flexvert_xpos, axis=0)],
               "final_block_widths_m": [float(v) for v in np.ptp(current_observation(model, data, observation_scratch).flexvert_xpos, axis=0)]}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=DEFAULT_ROBOT)
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument("--config", type=Path, default=None)
    selector.add_argument("--visual-demo", action="store_true",
                          help="Use separate, uncalibrated values to show deformation")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--view", action="store_true")
    args = parser.parse_args()
    selected = VISUAL_CONFIG if args.visual_demo else (args.config or DEFAULT_CONFIG)
    destination = args.output or ROOT / ("results/development_piper_visual_demo.csv"
                                         if args.visual_demo else "results/development_piper_integration.csv")
    run(args.robot, selected, destination, args.view)
