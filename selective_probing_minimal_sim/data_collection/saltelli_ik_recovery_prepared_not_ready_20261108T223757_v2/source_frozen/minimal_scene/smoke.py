"""Compile the development scene and perform a short table-contact check."""

from pathlib import Path
import json
import math

import mujoco


ROOT = Path(__file__).resolve().parent
config = json.loads((ROOT / "config/development.json").read_text(encoding="utf-8"))
model = mujoco.MjModel.from_xml_path(str(ROOT / "model/scene.xml"))
data = mujoco.MjData(model)

assert mujoco.__version__ == config["mujoco_version"], "MuJoCo version differs from config"
assert model.nflex == 1, "Expected one deformable block"
assert math.isclose(model.opt.timestep, config["timestep_s"])
mujoco.mj_forward(model, data)
initial_x = (float(min(data.flexvert_xpos[:, 0])), float(max(data.flexvert_xpos[:, 0])))
initial_z = float(min(data.flexvert_xpos[:, 2]))
assert -0.017 < initial_x[0] < -0.013 and 0.013 < initial_x[1] < 0.017
assert 0 <= initial_z < 0.002, "Block should start just above the table"

for _ in range(500):
    mujoco.mj_step(model, data)

assert math.isfinite(data.time)
assert all(math.isfinite(float(value)) for value in data.qpos)
print("MuJoCo:", mujoco.__version__)
print("flex count:", model.nflex)
print("simulated seconds:", f"{data.time:.3f}")
print("contacts at end:", data.ncon)
print("position values finite: yes")
