"""Insertion row eligibility and recovery; this module adds no physics."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil

from collect_saltelli import atomic_json


class ExternalInterruption(RuntimeError):
    pass


def failure_reason(result):
    if result.get("J") is not None:
        return None
    status = result["status"]
    reason = result.get("failure_reason") or result.get("engineering_result")
    if status == "numerical_invalid" and result.get("error_kind") == "numerical":
        return "tetrahedron_inversion" if "tetrahedron inversion" in (result.get("error") or "") else "numerical_invalid"
    if status == "physical_stop" and reason in {
        "release_not_observed", "early_fixture_contact_transport", "robot_environment_contact",
    }:
        return reason
    if status == "geometry_blocked" and (reason or "").startswith("geometry_blocked_"):
        return reason
    if status == "execution_error" and result.get("error_kind") == "ik" and "Restricted Insertion IK:" in (result.get("error") or ""):
        return "restricted_path_ik"
    return None


def validate_result(row, result):
    status = result["status"]
    error = result.get("error") or ""
    if status in {"interrupted_episode", "interrupted_calibration"} or (
        status == "execution_error" and any(tag in error for tag in (
            "OSError(", "IOError(", "PermissionError(", "FileNotFoundError(", "FileExistsError(",
        ))
    ):
        raise ExternalInterruption(error or status)
    if result.get("input_verified") is not True and result.get("stage") != "calibration":
        raise RuntimeError(f"{row['sample_id']} input verification failed")
    if result.get("J") is None:
        if failure_reason(result) is None:
            raise RuntimeError(f"{row['sample_id']} has no approved score or failure: {status}: {error}")
    elif not (result.get("score_valid") and result.get("evaluation_complete") and result.get("numerically_valid")):
        raise RuntimeError(f"{row['sample_id']} has inconsistent evaluation flags")


def archive_path(root, source, label):
    if source.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        destination = root / "interrupted_attempts" / label / stamp / source.relative_to(root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, destination)
        return destination
    return None


def recover_external_rows(root, rows):
    """Called with exclusive coordinator and worker locks before reconciliation."""
    root = Path(root)
    for row in rows:
        sid = row["sample_id"]
        ledger = root / "rows" / f"{sid}.json"
        if not ledger.exists() or (root / "worker_results" / f"{sid}.json").exists():
            continue
        record = json.loads(ledger.read_text())
        if record["sample"] != row or record["state"] not in {"running", "interrupted"}:
            continue
        result = record.get("result", {})
        error = result.get("error") or ""
        if error and not any(t in error for t in (
            "ExternalInterruption(", "BrokenProcessPool(", "No durable completion receipt", "interrupted",
        )):
            raise RuntimeError(f"Investigate {sid} before retrying: {error}")
        episode = root / "episodes" / "insertion" / sid
        summary = episode / "summary.json"
        complete = False
        if summary.is_file():
            try:
                saved = json.loads(summary.read_text())
                complete = saved.get("status") in {
                    "completed", "completed_physical_failure", "numerical_invalid", "physical_stop", "geometry_blocked",
                } or failure_reason(saved) == "restricted_path_ik"
                if saved.get("status") in {"completed", "completed_physical_failure"}:
                    complete = complete and (episode / "trajectory.npz").is_file()
            except (ValueError, KeyError):
                pass
        if not complete:
            archive_path(root, episode, sid)
            archive_path(root, root / "logs" / f"{sid}.log", sid)
        archive_path(root, ledger, sid)
        atomic_json(ledger, {"state": "pending", "sample": row, "valid_score_row": False})
