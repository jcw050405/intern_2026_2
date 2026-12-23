"""Small one-variable-at-a-time physics checks in the integrated PiPER scene."""

import argparse
import contextlib
import copy
import csv
import io
import json
import tempfile
from pathlib import Path

import mujoco

from build_piper_scene import DEFAULT_ROBOT, ROOT, VISUAL_CONFIG, load_config
from drag_development import DEFAULT_ACTION as DRAG_ACTION, run_drag
from piper_integration_probe import run as run_compression


DEFAULT_CASES = ROOT / "config/integrated_material_check.json"
DEFAULT_OUTPUT = ROOT / "results/integrated_material_check"
PARAMETERS = ("young_pa", "elasticity_damping_s", "mu_grip", "mu_table")


def read_rows(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def last(rows, phase):
    return next(row for row in reversed(rows) if row["phase"] == phase)


def compression_metrics(rows):
    settle, hold, recovery = (last(rows, phase) for phase in ("settle", "hold", "recovery"))
    open_rows = [r for r in rows if r["phase"] == "open"]
    def near_open_time(seconds):
        target = float(open_rows[0]["time_s"])+seconds
        return min(open_rows, key=lambda r: abs(float(r["time_s"])-target))
    return {
        "settled_width_y_m": float(settle["block_width_y_m"]),
        "held_width_y_m": float(hold["block_width_y_m"]),
        "compression_y_m": float(settle["block_width_y_m"])-float(hold["block_width_y_m"]),
        "recovered_width_y_m": float(recovery["block_width_y_m"]),
        "held_gripper_actuator_force_N": float(hold["gripper_actuator_force_N"]),
        "width_y_open_approx_0p1s_m": float(near_open_time(.1)["block_width_y_m"]),
        "width_y_open_approx_0p3s_m": float(near_open_time(.3)["block_width_y_m"]),
        "joint7_open_approx_0p1s_m": float(near_open_time(.1)["actual_joint7_m"]),
        "joint7_open_approx_0p3s_m": float(near_open_time(.3)["actual_joint7_m"]),
    }


def drag_metrics(rows, summary):
    dragging = [r for r in rows if r["phase"] == "drag"]
    return {
        "object_displacement_x_m": summary["object_displacement_x_m"],
        "max_relative_shift_m": summary["max_relative_object_in_gripper_shift_m"],
        "two_sided_contact_fraction_diagnostic":
            summary["two_sided_contact_fraction_during_drag_diagnostic"],
        "mean_arm_actuator_force_norm_Nm_during_drag":
            sum(float(r["arm_actuator_force_norm_Nm"]) for r in dragging)/len(dragging),
        "mean_abs_gripper_actuator_force_N_during_drag":
            sum(abs(float(r["gripper_actuator_force_N"])) for r in dragging)/len(dragging),
        "block_width_y_at_drag_start_m": float(last(rows, "drag_start")["block_width_y_m"]),
        "max_pad_height_error_during_drag_m": summary["max_pad_height_error_during_drag_m"],
    }


def run_checks(robot=DEFAULT_ROBOT, cases_file=DEFAULT_CASES, output_dir=DEFAULT_OUTPUT):
    plan = json.loads(Path(cases_file).read_text(encoding="utf-8"))
    compress_base = load_config(VISUAL_CONFIG)
    drag_base = load_config(ROOT / "config/drag_scene_development.json")
    drag_action = json.loads(DRAG_ACTION.read_text(encoding="utf-8"))
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    with tempfile.TemporaryDirectory(prefix="integrated_mj_") as tmp:
        for case in plan["cases"]:
            name, kind = case["name"], case["episode"]
            change = case["change"]
            if kind not in ("compress", "drag") or len(change) > 1 or any(
                    key not in PARAMETERS for key in change):
                raise ValueError(f"Invalid independent material case: {name}")
            if Path(name).parts != (name,) or name in (".", ".."):
                raise ValueError("Case name must be a simple filename")
            settings = copy.deepcopy(compress_base if kind == "compress" else drag_base)
            settings.update(change)
            scene = Path(tmp) / f"{name}_scene.json"
            scene.write_text(json.dumps(settings, indent=2), encoding="utf-8")
            csv_path = output_dir / f"{name}.csv"
            report = {"case": name, "episode": kind, "changed": change,
                      "parameters": {key: settings[key] for key in PARAMETERS},
                      "csv": str(csv_path)}
            print(f"Running {name} ...", flush=True)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    if kind == "compress":
                        raw = run_compression(robot, scene, csv_path)
                    else:
                        action = dict(drag_action, scene_config=str(scene))
                        action_path = Path(tmp) / f"{name}_action.json"
                        action_path.write_text(json.dumps(action), encoding="utf-8")
                        raw = run_drag(robot, action_path, csv_path)
                rows = read_rows(csv_path)
                report["metrics"] = (compression_metrics(rows) if kind == "compress"
                                     else drag_metrics(rows, raw))
                report["checks"] = {
                    "finite_state": True,  # the episode raises if nonfinite
                    "robot_table_clear": raw.get("peak_robot_table_contacts",
                                                  raw.get("max_robot_table_contacts")) == 0,
                    "penetration_below_5mm": raw["max_penetration_m"] < .005,
                }
                report["max_penetration_m"] = raw["max_penetration_m"]
                report["wall_seconds"] = raw["wall_seconds"]
                report["status"] = "completed"
                print(f"  completed; {report['wall_seconds']:.1f} wall seconds", flush=True)
            except (RuntimeError, ValueError) as exc:
                report["status"] = "episode_error"
                report["error"] = str(exc)
                print(f"  episode_error: {exc}", flush=True)
            reports.append(report)
    result = {
        "status": "development-only one-variable material check; no score or calibration",
        "mujoco_version": mujoco.__version__,
        "robot_model": str(robot),
        "case_config": str(cases_file),
        "truth_only": True,
        "cases": reports,
    }
    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Summary: {summary_path}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=DEFAULT_ROBOT)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    run_checks(args.robot, args.cases, args.output_dir)
