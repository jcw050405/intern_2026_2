"""Check independent effective flex-pad and flex-table sliding frictions.

This is a development contact check, not a measured slip coefficient or a
Push/Drag research trial. Geom contact priority overrides the flex friction.
"""

import argparse
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco


ROOT = Path(__file__).resolve().parent
config = json.loads((ROOT / "config/development.json").read_text(encoding="utf-8"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--mu-grip", type=float, default=config["mu_grip"])
parser.add_argument("--mu-table", type=float, default=config["mu_table"])
args = parser.parse_args()
if not all(math.isfinite(x) and x > 0 for x in (args.mu_grip, args.mu_table)):
    parser.error("Both development friction coefficients must be positive")

tree = ET.parse(ROOT / "model/scene.xml")
for name, mu in (("table", args.mu_table), ("left_pad", args.mu_grip),
                 ("right_pad", args.mu_grip)):
    geom = tree.find(f".//geom[@name='{name}']")
    if geom is None:
        raise RuntimeError(f"Missing geom: {name}")
    geom.set("priority", "1")
    geom.set("friction", f"{mu:.10g} 0.005 0.0001")
model = mujoco.MjModel.from_xml_string(ET.tostring(tree.getroot(), encoding="unicode"))
data = mujoco.MjData(model)
assert mujoco.__version__ == config["mujoco_version"]

table = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "table")
left = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "left_pad")
right = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "right_pad")
left_act = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "left_close")
right_act = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "right_close")
assert min(table, left, right, left_act, right_act) >= 0


def effective_sliding_friction(geom_ids):
    """Return coefficients for contacts involving one of the selected geoms."""
    return [float(data.contact[i].friction[0]) for i in range(data.ncon)
            if data.contact[i].geom1 in geom_ids or data.contact[i].geom2 in geom_ids]


dt = model.opt.timestep
motion = config["development_motion"]
for _ in range(round(motion["settle_s"] / dt)):
    mujoco.mj_step(model, data)
table_mu = effective_sliding_friction({table})

initial_gap = motion["initial_gap_m"]
target_gap = motion["target_gap_m"]
close_speed = motion["close_gap_speed_m_s"]
close_s = (initial_gap - target_gap) / close_speed
for step in range(round(close_s / dt)):
    commanded_gap = max(target_gap, initial_gap - close_speed * (step + 1) * dt)
    data.ctrl[left_act] = data.ctrl[right_act] = (initial_gap - commanded_gap) / 2
    mujoco.mj_step(model, data)
for _ in range(round(motion["hold_s"] / dt)):
    mujoco.mj_step(model, data)
pad_mu = effective_sliding_friction({left, right})

if not table_mu or not pad_mu:
    raise RuntimeError(f"Expected flex-table and flex-pad contacts; found table={len(table_mu)}, pad={len(pad_mu)}")
if not all(math.isclose(x, args.mu_table, abs_tol=1e-6) for x in table_mu):
    raise RuntimeError(f"Table contacts do not use mu_table={args.mu_table}: {table_mu}")
if not all(math.isclose(x, args.mu_grip, abs_tol=1e-6) for x in pad_mu):
    raise RuntimeError(f"Pad contacts do not use mu_grip={args.mu_grip}: {pad_mu}")

summary = {
    "status": "development_only_contact_coefficient_check",
    "mujoco_version": mujoco.__version__,
    "mu_table_configured": args.mu_table,
    "mu_grip_configured": args.mu_grip,
    "table_contact_count_after_settle": len(table_mu),
    "pad_contact_count_during_hold": len(pad_mu),
    "table_contact_sliding_mu": sorted(set(table_mu)),
    "pad_contact_sliding_mu": sorted(set(pad_mu)),
    "simulated_seconds": data.time,
}
out_dir = ROOT / "results"
out_dir.mkdir(exist_ok=True)
output = out_dir / f"development_friction_grip{args.mu_grip:g}_table{args.mu_table:g}.json"
output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print("mu_table configured / effective:", args.mu_table, "/", summary["table_contact_sliding_mu"])
print("mu_grip configured / effective:", args.mu_grip, "/", summary["pad_contact_sliding_mu"])
print("table / pad contact counts:", len(table_mu), "/", len(pad_mu))
print("simulated seconds:", round(data.time, 3))
print("JSON:", output)
