"""Development motion: settle, close, hold, release, observe recovery.

All measurements are MuJoCo truth state. Actuator force is the servo output,
not a calibrated specimen contact force.
"""

import argparse
import csv
import json
import math
import time
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter

import mujoco


parser = argparse.ArgumentParser(description="Development compression/recovery probe")
parser.add_argument("--view", action="store_true", help="show the motion at one-quarter real time")
args = parser.parse_args()
if args.view:
    import mujoco.viewer


ROOT = Path(__file__).resolve().parent
config = json.loads((ROOT / "config/development.json").read_text(encoding="utf-8"))
motion = config["development_motion"]
model = mujoco.MjModel.from_xml_path(str(ROOT / "model/scene.xml"))
data = mujoco.MjData(model)
assert mujoco.__version__ == config["mujoco_version"]
assert model.nflex == 1

left_joint = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "left_slide")
right_joint = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "right_slide")
left_act = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "left_close")
right_act = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "right_close")
assert min(left_joint, right_joint, left_act, right_act) >= 0

initial_gap = motion["initial_gap_m"]
target_gap = motion["target_gap_m"]
dt = model.opt.timestep
assert initial_gap > target_gap > 0
rows = []
every = int(motion["record_every_steps"])
total_steps = 0
viewer = None
start_wall = 0.0


def advance(phase, duration_s, gap_at_time):
    global total_steps
    if viewer is not None:
        print("phase:", phase, flush=True)
    steps = round(duration_s / dt)
    for step in range(steps):
        local_time = min((step + 1) * dt, duration_s)
        command_gap = gap_at_time(local_time)
        command_joint = (initial_gap - command_gap) / 2
        data.ctrl[left_act] = command_joint
        data.ctrl[right_act] = command_joint
        mujoco.mj_step(model, data)
        total_steps += 1
        if viewer is not None and total_steps % 10 == 0:
            if not viewer.is_running():
                raise RuntimeError("The viewer closed before the motion finished")
            viewer.sync()
            time.sleep(max(0.0, 4 * data.time - (perf_counter() - start_wall)))
        if not all(math.isfinite(float(x)) for x in data.qpos):
            raise RuntimeError(f"Nonfinite position at t={data.time:.4f}s in {phase}")
        if total_steps % every:
            continue

        verts = data.flexvert_xpos
        width = float(max(verts[:, 0]) - min(verts[:, 0]))
        height = float(max(verts[:, 2]) - min(verts[:, 2]))
        q_left = float(data.qpos[model.jnt_qposadr[left_joint]])
        q_right = float(data.qpos[model.jnt_qposadr[right_joint]])
        actual_gap = initial_gap - q_left - q_right
        min_contact_dist = min((float(data.contact[i].dist) for i in range(data.ncon)), default=math.nan)
        rows.append({
            "time_s": round(data.time, 6),
            "phase": phase,
            "command_gap_m": round(command_gap, 7),
            "actual_gap_m": round(actual_gap, 7),
            "block_width_m": round(width, 7),
            "block_height_m": round(height, 7),
            "left_actuator_force_N": round(float(data.actuator_force[left_act]), 6),
            "right_actuator_force_N": round(float(data.actuator_force[right_act]), 6),
            "contact_count": data.ncon,
            "min_contact_dist_m": round(min_contact_dist, 7),
        })


view_context = mujoco.viewer.launch_passive(model, data) if args.view else nullcontext()
with view_context as viewer:
    if viewer is not None:
        with viewer.lock():
            viewer.cam.lookat[:] = (0, 0, 0.017)
            viewer.cam.distance = 0.14
            viewer.cam.azimuth = 135
            viewer.cam.elevation = -25
            viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = 1
        viewer.sync()
    start_wall = perf_counter()
    advance("settle", motion["settle_s"], lambda t: initial_gap)
    close_s = (initial_gap - target_gap) / motion["close_gap_speed_m_s"]
    advance("close", close_s, lambda t: max(target_gap, initial_gap - motion["close_gap_speed_m_s"] * t))
    advance("hold", motion["hold_s"], lambda t: target_gap)
    open_s = (initial_gap - target_gap) / motion["open_gap_speed_m_s"]
    advance("open", open_s, lambda t: min(initial_gap, target_gap + motion["open_gap_speed_m_s"] * t))
    advance("recovery", motion["recovery_s"], lambda t: initial_gap)
    elapsed_wall = perf_counter() - start_wall

    result_dir = ROOT / "results"
    result_dir.mkdir(exist_ok=True)
    output = result_dir / "development_compression.csv"
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    settled = next(row for row in reversed(rows) if row["phase"] == "settle")
    held = next(row for row in reversed(rows) if row["phase"] == "hold")
    recovered = rows[-1]
    print("MuJoCo:", mujoco.__version__)
    print("settled block width (mm):", round(settled["block_width_m"] * 1000, 3))
    print("held block width (mm):", round(held["block_width_m"] * 1000, 3))
    print("recovered block width (mm):", round(recovered["block_width_m"] * 1000, 3))
    print("held commanded / actual gap (mm):", round(held["command_gap_m"] * 1000, 3), "/", round(held["actual_gap_m"] * 1000, 3))
    print("simulated / wall seconds:", round(data.time, 3), "/", round(elapsed_wall, 3))
    print("CSV:", output, flush=True)
    if viewer is not None:
        print("Motion finished; close the viewer window when done inspecting.", flush=True)
        while viewer.is_running():
            time.sleep(0.1)
