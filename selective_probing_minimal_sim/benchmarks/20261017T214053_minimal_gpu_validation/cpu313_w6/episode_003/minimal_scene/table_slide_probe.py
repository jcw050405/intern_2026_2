"""Development-only single-finger push on a fixed table.

The prescribed finger motion and CSV use MuJoCo truth state. This is not the
approved Push task, and the servo output is not a measured contact force.
"""

import argparse
import csv
import json
import math
from pathlib import Path
from time import perf_counter
from xml.etree import ElementTree as ET

import mujoco


ROOT = Path(__file__).resolve().parent
config = json.loads((ROOT / "config/development.json").read_text(encoding="utf-8"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--mu-table", type=float, default=config["mu_table"])
parser.add_argument("--mu-pad", type=float, default=config["mu_grip"])
args = parser.parse_args()
if not all(math.isfinite(x) and x > 0 for x in (args.mu_table, args.mu_pad)):
    parser.error("Development contact friction coefficients must be positive")

scene = ET.parse(ROOT / "model/scene.xml")
table = scene.find(".//geom[@name='table']")
pad = scene.find(".//geom[@name='left_pad']")
worldbody = scene.find("worldbody")
right = scene.find(".//body[@name='right_finger']")
actuators = scene.find("actuator")
right_actuator = scene.find(".//position[@name='right_close']")
joint = scene.find(".//joint[@name='left_slide']")
left_actuator = scene.find(".//position[@name='left_close']")
if any(x is None for x in (table, pad, worldbody, right, actuators,
                           right_actuator, joint, left_actuator)):
    raise RuntimeError("Expected finger/table elements are missing from scene")

# Keep the table fixed. One finger pushes from the left; remove the opposing
# finger only in this in-memory development model so it cannot trap the block.
worldbody.remove(right)
actuators.remove(right_actuator)
joint.set("range", "0 0.05")
left_actuator.set("ctrlrange", "0 0.05")
left_actuator.set("kp", "100")
for geom, mu in ((table, args.mu_table), (pad, args.mu_pad)):
    geom.set("priority", "1")
    geom.set("friction", f"{mu:.10g} 0.005 0.0001")

model = mujoco.MjModel.from_xml_string(ET.tostring(scene.getroot(), encoding="unicode"))
data = mujoco.MjData(model)
assert mujoco.__version__ == config["mujoco_version"]
table_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "table")
pad_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "left_pad")
joint_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "left_slide")
actuator_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "left_close")
assert min(table_id, pad_id, joint_id, actuator_id) >= 0

dt = model.opt.timestep
rows = []
start_wall = perf_counter()


def advance(phase, duration_s, position_command):
    for step in range(round(duration_s / dt)):
        local_t = (step + 1) * dt
        target = position_command(local_t)
        data.ctrl[actuator_id] = target
        mujoco.mj_step(model, data)
        if (step + 1) % 10:
            continue
        verts = data.flexvert_xpos
        center_x = float(verts[:, 0].mean())
        if not math.isfinite(center_x) or not math.isfinite(float(data.qpos[model.jnt_qposadr[joint_id]])):
            raise RuntimeError(f"Nonfinite position at t={data.time:.4f}s, phase={phase}")
        table_contacts = [data.contact[i] for i in range(data.ncon)
                          if table_id in (data.contact[i].geom1, data.contact[i].geom2)]
        pad_contacts = [data.contact[i] for i in range(data.ncon)
                        if pad_id in (data.contact[i].geom1, data.contact[i].geom2)]
        rows.append({
            "time_s": round(data.time, 6),
            "phase": phase,
            "mu_table": args.mu_table,
            "mu_pad": args.mu_pad,
            "command_finger_travel_m": round(target, 7),
            "actual_finger_travel_m": round(float(data.qpos[model.jnt_qposadr[joint_id]]), 7),
            "block_center_x_m": round(center_x, 7),
            "block_width_x_m": round(float(verts[:, 0].max() - verts[:, 0].min()), 7),
            "left_actuator_force_N": round(float(data.actuator_force[actuator_id]), 6),
            "table_contact_count": len(table_contacts),
            "pad_contact_count": len(pad_contacts),
            "minimum_table_contact_dist_m": round(min((float(c.dist) for c in table_contacts), default=math.nan), 7),
        })


# All times and displacements are development-only; the research Push
# trajectory, score, and termination criteria are not selected here.
advance("settle", 0.5, lambda t: 0.0)
settled_x = rows[-1]["block_center_x_m"]
advance("approach", 1.0, lambda t: min(0.010, 0.010 * t))
advance("push", 2.0, lambda t: min(0.030, 0.010 + 0.010 * t))
advance("hold", 0.3, lambda t: 0.030)
advance("retract", 1.5, lambda t: max(0.0, 0.030 - 0.020 * t))
advance("rest", 0.5, lambda t: 0.0)

push_rows = [r for r in rows if r["phase"] == "push" and r["pad_contact_count"] > 0]
if not push_rows or not any(r["table_contact_count"] > 0 for r in push_rows):
    raise RuntimeError("Expected simultaneous block-pad and block-table contacts during push")

output_dir = ROOT / "results"
output_dir.mkdir(exist_ok=True)
output = output_dir / f"development_slide_table{args.mu_table:g}_pad{args.mu_pad:g}.csv"
with output.open("w", encoding="utf-8", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("MuJoCo:", mujoco.__version__)
print("development mu_table / mu_pad:", args.mu_table, "/", args.mu_pad)
print("block center x at settle / push end / rest (mm):",
      *(round(x * 1000, 3) for x in (settled_x,
        next(r["block_center_x_m"] for r in reversed(rows) if r["phase"] == "push"),
        rows[-1]["block_center_x_m"])))
print("mean abs servo output during pad contact in push (N):",
      round(sum(abs(r["left_actuator_force_N"]) for r in push_rows) / len(push_rows), 4))
print("last push command / actual travel (mm):",
      round(next(r["command_finger_travel_m"] for r in reversed(rows) if r["phase"] == "push") * 1000, 3),
      round(next(r["actual_finger_travel_m"] for r in reversed(rows) if r["phase"] == "push") * 1000, 3))
print("simulated / wall seconds:", round(data.time, 3), "/", round(perf_counter() - start_wall, 3))
print("CSV:", output)
