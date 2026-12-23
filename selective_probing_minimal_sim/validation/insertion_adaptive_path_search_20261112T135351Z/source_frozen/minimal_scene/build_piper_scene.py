"""Generate a local development scene from the unmodified Menagerie PiPER MJCF.

The generated XML refers to this machine's Menagerie assets by absolute path;
regenerate it on each computer. Its dimensions and movements are provisional.
"""

import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
DEFAULT_ROBOT = ROOT.parent / "robot_models/mujoco_menagerie/agilex_piper"
DEFAULT_CONFIG = ROOT / "config/development.json"
DEFAULT_OUTPUT = ROOT / "model/generated_piper_scene.xml"
VISUAL_CONFIG = ROOT / "config/piper_visual_demo.json"


def vec(values):
    return " ".join(f"{float(value):.9g}" for value in values)


def load_config(path: Path) -> dict:
    path = Path(path)
    settings = json.loads(path.read_text(encoding="utf-8"))
    if "base" in settings:
        base = json.loads((path.parent / settings.pop("base")).read_text(encoding="utf-8"))
        base["piper_scene_development_only"].update(settings.pop("piper_scene_development_only", {}))
        base.update(settings)
        settings = base
    return settings


def build_scene(robot: Path, config: Path, output: Path) -> Path:
    robot, config, output = Path(robot).resolve(), Path(config), Path(output)
    if not (robot / "piper.xml").is_file() or not (robot / "assets").is_dir():
        raise FileNotFoundError(f"Expected Menagerie agilex_piper/piper.xml and assets at {robot}")
    settings = load_config(config)
    dev = settings["piper_scene_development_only"]
    tree = ET.parse(robot / "piper.xml")
    root = tree.getroot()
    root.set("model", "piper_development_flex")
    root.find("compiler").set("meshdir", str((robot / "assets").resolve()))
    option = root.find("option")
    option.set("integrator", "discrete")  # implicitfast excludes 3D flex dynamics
    option.set("timestep", vec([settings["timestep_s"]]))
    ET.SubElement(root, "size", memory="20M")
    world = root.find("worldbody")
    table = ET.SubElement(world, "geom", name="research_table", type="box",
                          pos=vec(dev["table_center_m"]), size=vec(dev["table_halfsize_m"]),
                          rgba="0.65 0.65 0.65 1", friction=f'{settings["mu_table"]} 0.005 0.0001',
                          priority="1")
    block = ET.SubElement(world, "flexcomp", name="block", type="grid", dim="3",
                          count=" ".join(map(str, settings["mesh_grid"])),
                          spacing=vec([settings["block_width_m"] / (settings["mesh_grid"][0] - 1),
                                       settings["block_depth_m"] / (settings["mesh_grid"][1] - 1),
                                       settings["block_height_m"] / (settings["mesh_grid"][2] - 1)]),
                          pos=vec(dev["block_center_m"]), mass=vec([settings["block_mass_kg"]]),
                          radius="0.0003", rgba="0.2 0.65 0.8 0.9")
    ET.SubElement(block, "contact", condim="3",
                  friction="0.5 0.005 0.0001", selfcollide="none",
                  solref="0.01 1", solimp="0.95 0.99 0.0001")
    ET.SubElement(block, "elasticity", young=vec([settings["young_pa"]]),
                  poisson=vec([settings["poisson_ratio"]]),
                  damping=vec([settings["elasticity_damping_s"]]))

    # Menagerie boxes have no names; mark the collision pads for contact reports.
    for body_name in ("link7", "link8"):
        finger = world.find(f".//body[@name='{body_name}']")
        boxes = [g for g in finger.findall("geom") if g.get("type") == "box"]
        for index, geom in enumerate(boxes):
            geom.set("name", f"{body_name}_collision_{index}")
            geom.set("friction", f'{settings["mu_grip"]} 0.005 0.0001')
            geom.set("priority", "1")

    # Explicit research-only compliance override; legacy configs stay unchanged.
    # Priority-one rigid surfaces determine these flex contact parameters.
    contact_model = settings.get("contact_model", {})
    if "impratio" in contact_model:
        option.set("impratio", vec([contact_model["impratio"]]))
    if "solref" in contact_model:
        for geom in world.findall(".//geom"):
            if geom.get("name", "").startswith(("link7_collision_", "link8_collision_")) or geom is table:
                geom.set("solref", vec(contact_model["solref"]))

    if "gripper_position_kp_N_per_m" in dev:
        # Development-only actuator override; Menagerie piper.xml is untouched.
        root.find("actuator/position[@name='gripper']").set(
            "kp", vec([dev["gripper_position_kp_N_per_m"]]))

    key = root.find("keyframe").find("key[@name='home']")
    qpos = key.get("qpos").split()
    ctrl = key.get("ctrl").split()
    opening = float(dev["initial_gripper_joint7_m"])
    qpos[-2:] = [vec([opening]), vec([-opening])]
    ctrl[-1] = vec([opening])
    ET.SubElement(root.find("keyframe"), "key", name="development_open",
                  qpos=" ".join(qpos), ctrl=" ".join(ctrl))
    if 'initial_arm_qpos' in settings:
        arm=settings['initial_arm_qpos']
        if len(arm)!=6 or not all(math.isfinite(float(q)) for q in arm):
            raise ValueError('Six finite initial arm angles required')
        ET.SubElement(root.find('keyframe'),'key',name='research_initial',
                      qpos=vec([*arm,opening,-opening]),ctrl=vec([*arm,opening]))
    output.parent.mkdir(parents=True, exist_ok=True)
    tree.write(output, encoding="unicode", xml_declaration=True)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=DEFAULT_ROBOT)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(build_scene(args.robot, args.config, args.output))
