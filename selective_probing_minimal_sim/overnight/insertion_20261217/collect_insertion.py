"""Drive the existing parallel collector for a 3-case pilot and 1,024 Insertion rows."""
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "overnight/insertion_20261217"
MAIN = ROOT / "data_collection/insertion_saltelli_slot098_20261217"
PILOT = ROOT / "validation/insertion_slot098_pilot_20261217"
HISTORY = ROOT / "data_collection/saltelli_main_20261115T052708Z"
SOURCE = MAIN / "source_frozen"


def read(path):
    return json.loads(path.read_text())


def replace_once(path, old, new):
    contents = path.read_text()
    if contents.count(old) != 1:
        raise ValueError(f"Cannot identify planned change in {path.name}: {old}")
    path.write_text(contents.replace(old, new, 1))


def freeze():
    if SOURCE.exists():
        return
    MAIN.mkdir()
    staged = MAIN / "source_preparing"
    python = staged / "minimal_scene"
    python.mkdir(parents=True)
    for path in (ROOT / "minimal_scene").glob("*.py"):
        shutil.copy2(path, python)
    shutil.copytree(ROOT / "minimal_scene/config", python / "config")
    robot = Path("robot_models/mujoco_menagerie/agilex_piper")
    shutil.copytree(ROOT / robot, staged / robot)
    replace_once(python / "research_spec.py", "INSERTION_SLOT_WIDTH_RATIO=.95", "INSERTION_SLOT_WIDTH_RATIO=.98")
    replace_once(python / "research_tasks.py", "Current approved insertion width ratio is .95", "Current approved insertion width ratio is .98")
    replace_once(python / "config/research_b3_b5.json", '"width_ratio": 0.95', '"width_ratio": 0.98')
    shutil.copy2(HERE / "run_policy.py", python)
    collector = python / "collect_parallel.py"
    replace_once(collector, "from saltelli_design import TASKS, assemble_rows",
                 "from saltelli_design import TASKS, assemble_rows\nfrom run_policy import archive_path, recover_external_rows, validate_result")
    replace_once(collector, "'execution_error','physical_stop'}", "'execution_error','physical_stop','geometry_blocked'}")
    replace_once(collector,
                 "if not report.exists():return dict(status='interrupted_calibration',J=None,error='Incomplete calibration retained; no automatic retry',task_executed=False)\n            if not identity.exists()",
                 "if not report.exists():archive_path(path,cache,key)\n        if cache.exists():\n            if not identity.exists()")
    replace_once(collector, "result=EpisodeExecutor(path)(row)",
                 "executor=EpisodeExecutor(path)\n                executor.child_lock_fds=(worker_lease.fileno(),row_lease.fileno())\n                result=executor(row)\n            validate_result(row,result)")
    old = """    with (path/'workers.lock').open('a') as barrier:
        try:fcntl.flock(barrier,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('Previous workers still active; wait for their exit before resume')
    records={};"""
    replace_once(collector, old, old.replace("    records={};", "        recover_external_rows(path,rows)\n    records={};"))
    replace_once(python / "collect_saltelli.py", "stdout=stream,stderr=subprocess.STDOUT).returncode",
                 "stdout=stream,stderr=subprocess.STDOUT,pass_fds=getattr(self,'child_lock_fds',())).returncode")
    staged.rename(SOURCE)


def load_design():
    import numpy as np
    from collect_saltelli import digest
    from saltelli_design import assemble_rows
    old = HISTORY / "design"
    manifest = read(old / "manifest.json")
    archive = old / "insertion.npz"
    if digest(archive) != manifest["insertion"]["npz_sha256"] or digest(old / "samples.jsonl") != manifest["samples_sha256"]:
        raise ValueError("Reference Saltelli design fingerprint differs")
    seed = manifest["insertion"]["seed"]
    with np.load(archive, allow_pickle=False) as data:
        rows = assemble_rows("insertion", data["A_unit"], data["B_unit"], seed)
        np.testing.assert_array_equal(np.array([r["values"] for r in rows]), data["X"])
    original = [json.loads(line) for line in (old / "samples.jsonl").read_text().splitlines()]
    if [row for row in original if row["task"] == "insertion"] != rows or len(rows) != 1024:
        raise ValueError("Insertion Saltelli design does not match reference structure")
    return rows, archive, manifest


def prepare(path, rows, archive, design_manifest):
    from collect_parallel import fingerprints, verify_frozen, calibration_identity
    from collect_saltelli import atomic_json, digest
    if (path / "collection_manifest.json").exists():
        verify_frozen(path)
        return
    from research_spec import INSERTION_SLOT_WIDTH_RATIO
    if INSERTION_SLOT_WIDTH_RATIO != .98:
        raise ValueError("Wrong Insertion slot version")
    design = path / "design"
    design.mkdir(parents=True)
    for name in ("rows", "worker_results", "row_locks", "calibration_locks", "calibrations"):
        (path / name).mkdir()
    base = read(HISTORY / "base_config.json")
    base["fixture"]["width_ratio"] = .98
    atomic_json(path / "base_config.json", base)
    samples = design / "samples.jsonl"
    samples.write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in rows))
    if archive is not None:
        shutil.copy2(archive, design / "insertion.npz")
        shutil.copy2(archive.with_suffix(".csv"), design / "insertion.csv")
        fields = {key: design_manifest[key] for key in ("N", "D", "order", "distribution", "generator", "calc_second_order")}
        fields["insertion"] = design_manifest["insertion"]
        atomic_json(design / "manifest.json", dict(fields, samples_sha256=digest(samples), reference=str(archive)))
    manifest = dict(mode="insertion_slot098_20261217", tasks=["insertion"], planned_total=len(rows),
                    planned_per_task=len(rows), slot_width_ratio=.98, prior_slot_width_ratio=.95,
                    N=128 if archive else None, D=6, calc_second_order=False,
                    score_version="fixed_initial_end_edges_min_depth_v1", timestep_s=.00025,
                    source_fingerprints=fingerprints(), base_config_sha256=digest(path / "base_config.json"),
                    design_fingerprints={p.name:digest(p) for p in design.iterdir()},
                    source_frozen=str(SOURCE), collection_started=False, workers_max=6,
                    reused_episodes=0, allowed_null_policy="See frozen minimal_scene/run_policy.py")
    atomic_json(path / "collection_manifest.json", manifest)
    reused = {}
    seen = set()
    for row in rows:
        key, identity = calibration_identity(path, row)
        if key in seen:
            continue
        seen.add(key)
        old_cache = HISTORY / "calibrations"
        report = old_cache / key / "calibration.json"
        sidecar = old_cache / f"{key}.identity.json"
        if not report.is_file() or not sidecar.is_file():
            continue
        old_id = read(sidecar)
        excluded = {"frozen_source_sha256", "base_config_sha256"}
        if any(v != old_id.get(k) for k,v in identity.items() if k not in excluded):
            continue
        value = read(report)
        p = value["profile"]
        if not (
            value["status"] == "virtual_calibrated" and value["source_sha256"] == identity["calibration_source"]
            and value["mujoco"] == identity["mujoco"] and p["mass_kg"] == identity["mass_kg"]
            and p["dimensions_xyz_m"] == identity["dimensions"] and value["target_keff_N_mm"] == identity["keff_N_mm"]
            and abs(value["keff_N_mm"] / value["target_keff_N_mm"] - 1) < .05
        ):
            continue
        destination = path / "calibrations" / key / "calibration.json"
        destination.parent.mkdir()
        shutil.copy2(report, destination)
        atomic_json(path / "calibrations" / sidecar.name, identity)
        reused[key] = dict(source=str(report), sha256=digest(destination))
    atomic_json(path / "calibration_reuse.json", {"reused": reused, "count": len(reused)})
    print(f"{path.name}: {len(rows)} inputs, {len(reused)} exact archived virtual calibrations", flush=True)


def verify_pilot(rows):
    import math
    import mujoco
    import numpy as np
    from collect_saltelli import atomic_json
    from collect_parallel import validate_episode_completion
    from research_spec import insertion_score
    cases = []
    for row in rows:
        record = read(PILOT / "rows" / f"{row['sample_id']}.json")
        result = record["result"]
        validate_episode_completion(PILOT, row, result)
        episode = Path(result["episode_path"])
        summary = read(episode / "summary.json")
        action = read(episode / "action.json")
        cfg = read(episode / "scene_config.json")
        model = mujoco.MjModel.from_xml_path(str(episode / "scene.xml"))
        wall_ids = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, f"insertion_wall_{side}") for side in ("left", "right")]
        left, right = wall_ids
        y = model.geom_pos[:,1]
        w = model.geom_size[:,1]
        gap = (y[right] - w[right]) - (y[left] + w[left])
        np.testing.assert_allclose(gap, .98 * cfg["block_depth_m"], rtol=0, atol=1e-9)
        np.testing.assert_allclose((y[left] + y[right]) / 2, action["fixture"]["mouth_world_m"][1], rtol=0, atol=1e-9)
        np.testing.assert_allclose(model.geom_size[wall_ids, :], [[.014,.0025,.010]] * 2, rtol=0, atol=1e-9)
        for geom in wall_ids:
            np.testing.assert_allclose(model.geom_friction[geom], [.5,.005,.0001], rtol=0, atol=1e-9)
        if not result["input_verified"]:
            raise ValueError("Pilot input verification failed")
        with np.load(episode / "trajectory.npz", allow_pickle=False) as trajectory:
            frame_count = len(trajectory["time_s"])
        if not frame_count:
            raise ValueError("Empty pilot trajectory")
        if summary["J"] is not None:
            q = insertion_score(summary["evaluated_depth_m"], summary["max_compression_fraction"], summary["fully_out"])
            if not math.isclose(q, summary["J"], abs_tol=1e-12):
                raise ValueError("Pilot score did not reproduce")
        cases.append(dict(sample_id=row["sample_id"], status=summary["status"], J=summary["J"],
                          termination_phase=summary["termination_phase"], phases=list(summary.get("phase_end", {})),
                          gap_mm=gap * 1000, trajectory_frames=frame_count, episode_path=str(episode),
                          mass_kg=result.get("actual_mass_kg"), actual_keff_N_mm=result.get("calibrated_keff_N_mm"),
                          mu_table=result.get("actual_mu_table"), action=action["action"],
                          Q_depth=summary.get("Q_depth"), Q_shape=summary.get("Q_shape"), fully_out=summary.get("fully_out")))
    if (not any(case["J"] is not None for case in cases)
        and len({case["termination_phase"] for case in cases}) == 1
        and cases[0]["termination_phase"] in {"setup", "initialization", "initial"}):
        raise RuntimeError("All pilot cases ended at initialization; inspect code and stored error")
    atomic_json(PILOT / "verified_pilot.json", {"cases": cases, "score_evaluated_count": sum(case["J"] is not None for case in cases)})
    print(json.dumps(cases, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "pilot", "main"])
    stage = parser.parse_args().stage
    if stage == "prepare":
        freeze()
    sys.path.insert(0, str(SOURCE / "minimal_scene"))
    from collect_parallel import run_coordinator
    rows, archive, reference = load_design()
    pilots = [dict(rows[i], sample_id=f"pilot_{n:02d}", row_index=n, base_index=None, matrix="pilot", swap_index=None, swap_variable=None)
              for n,i in enumerate((265, 405, 208), 1)]
    pilots[2]["values"] = [.18, .4, .9, 6., .5, -15.]
    pilots[2]["normalized"] = None
    if stage == "prepare":
        prepare(MAIN, rows, archive, reference)
        prepare(PILOT, pilots, None, None)
        return
    path, selected, workers = (PILOT, pilots, 3) if stage == "pilot" else (MAIN, rows, 6)
    if stage == "main" and not (PILOT / "verified_pilot.json").is_file():
        raise RuntimeError("Expected verification of three pilot episodes before main collection")
    # Only an external signal is eligible for this unattended restart.
    # STOP_REQUESTED from an explicit operator stop remains effective.
    marker = path / "STOP_REQUESTED.json"
    if marker.is_file():
        reason = read(marker).get("reason")
        if reason == "signal_15":
            import fcntl
            from run_policy import archive_path
            with (path / "collector.lock").open("a") as lock, (path / "workers.lock").open("a") as barrier:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(barrier, fcntl.LOCK_EX | fcntl.LOCK_NB)
                archive_path(path, marker, "external_signal")
        else:
            raise RuntimeError(f"Operator or unclassified stop retained: {reason}")
    saved = path / "progress.json"
    report = read(saved) if saved.is_file() else None
    if not report or report["counts"]["finished"] != len(selected):
        report = run_coordinator(path, selected, workers=workers, estimated_episode_bytes=106*1024**2)
    if report["counts"]["finished"] != len(selected):
        raise RuntimeError(f"Incomplete {stage}: {report}")
    if stage == "pilot":
        verify_pilot(pilots)
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
