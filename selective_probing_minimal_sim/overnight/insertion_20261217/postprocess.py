"""Verify the completed Insertion run, compute Sobol and fit Hurdle B."""
from collections import Counter
import csv
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import xml.etree.ElementTree as ET

import numpy as np

from selector_insertion import ARTIFACTS, BOUNDS, COLUMNS, ROOT, SHARED, TRAINER, UNITS, InsertionSelector
from models import BRANCHES, COMMON, FIT_SEED, HURDLE_SIZES, LEARNING_RATES, fit_model, load_model, save_model
from mlp import block_splits
from evaluate import action_groups, ranking, summarize
from selector_api import ActionSelector

HERE = Path(__file__).resolve().parent
MAIN = ROOT / "data_collection/insertion_saltelli_slot098_20261217"
PILOT = ROOT / "validation/insertion_slot098_pilot_20261217"
FROZEN = MAIN / "source_frozen/minimal_scene"
ESTIMATOR = ROOT / "analysis/lift_revision_resaltelli_20261122T105958Z/analyze_sobol.py"
SPLIT_SEED = 20261124
BOOTSTRAP_SEED = 20261116
BOOTSTRAP_RESAMPLES = 20000
REPORT_NAME = "INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md"
SCORE_VERSION = "fixed_initial_end_edges_min_depth_v1"
MIDPOINT = {"mass_kg": .105, "keff_N_mm": .65, "mu_table": .55}
sys.path.insert(0, str(FROZEN))
from collect_parallel import validate_episode_completion, verify_frozen
from collect_saltelli import atomic_json, digest
from run_policy import failure_reason, validate_result
from saltelli_design import assemble_rows
from research_spec import insertion_score


def read(path):
    return json.loads(path.read_text())


def require(predicate, message):
    if not predicate:
        raise ValueError(message)


def write_csv(path, records):
    if not records:
        return
    fields = list(dict.fromkeys(key for row in records for key in row))
    with path.open("x", newline="") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(records)


def load_sealed_data():
    manifest = verify_frozen(MAIN)
    counts = read(MAIN / "progress.json")["counts"]
    require(manifest["tasks"] == ["insertion"] and manifest["slot_width_ratio"] == .98
            and manifest["score_version"] == SCORE_VERSION and manifest["timestep_s"] == .00025,
            "Unexpected collection version")
    require(counts["finished"] == 1024 and not any(counts[k] for k in ("pending","running","interrupted")),
            "A complete 1,024-row ledger is required")
    design = read(MAIN / "design/manifest.json")
    seed = design["insertion"]["seed"]
    rows = [json.loads(line) for line in (MAIN / "design/samples.jsonl").read_text().splitlines()]
    with np.load(MAIN / "design/insertion.npz", allow_pickle=False) as archive:
        require(rows == assemble_rows("insertion", archive["A_unit"], archive["B_unit"], seed), "Saltelli ordering drift")
        physical = archive["X"]
        np.testing.assert_array_equal(archive["columns"], COLUMNS)
    np.testing.assert_array_equal(physical, [r["values"] for r in rows])
    np.testing.assert_array_equal(design["insertion"]["bounds"], BOUNDS)
    with (MAIN / "results.csv").open(newline="") as stream:
        results_csv = list(csv.DictReader(stream))
    require(len(results_csv) == len(rows) == 1024, "Unexpected design/results count")
    require(len({row["sample_id"] for row in rows}) == 1024, "Duplicate Saltelli ID")
    records = []
    for row, csv_row in zip(rows, results_csv, strict=True):
        sid = row["sample_id"]
        ledger = read(MAIN / "rows" / f"{sid}.json")
        receipt = read(MAIN / "worker_results" / f"{sid}.json")
        require(row == ledger["sample"] == receipt["sample"] and receipt["source_fingerprints"] == manifest["source_fingerprints"],
                f"{sid} receipt or source mismatch")
        episode = MAIN / "episodes/insertion" / sid
        r = ledger["result"]
        j = r["J"]
        require(ledger["state"] == csv_row["state"] == "finished" and csv_row["sample_id"] == sid
                and (float(csv_row["J"]) if csv_row["J"] else None) == j == receipt["result"]["J"],
                f"{sid} score/ledger mismatch")
        validate_result(row, r)
        validate_episode_completion(MAIN, row, receipt["result"])
        cfg = read(episode / "configuration.json") if (episode / "configuration.json").is_file() else None
        summary = read(episode / "summary.json") if (episode / "summary.json").is_file() else {}
        physical_inputs = dict(zip(COLUMNS, row["values"]))
        if cfg:
            require(cfg["fixture"]["width_ratio"] == .98 and cfg["execution"]["timestep_s"] == .00025
                    and {**cfg["properties"], **cfg["actions"]["insertion"]} == physical_inputs,
                    f"{sid} episode inputs differ from the frozen design")
        replayable = (episode / "trajectory.npz").is_file() and (episode / "scene.xml").is_file()
        if replayable:
            xml = ET.parse(episode / "scene.xml")
            left, right = [xml.find(f".//geom[@name='insertion_wall_{side}']") for side in ("left", "right")]
            sides = [(float(g.get("pos").split()[1]), float(g.get("size").split()[1])) for g in (left,right)]
            gap = (sides[1][0] - sides[1][1]) - (sides[0][0] + sides[0][1])
            require(abs(gap - .0441) < 1e-9, f"{sid} collision gap mismatch")
        if j is not None:
            require(summary["J"] == j and summary["score_version"] == SCORE_VERSION
                    and ledger["valid_score_row"] and replayable, f"{sid} unverified observed J")
            expected = insertion_score(summary["evaluated_depth_m"], summary["max_compression_fraction"], summary["fully_out"])
            require(abs(j-expected) < 1e-12, f"{sid} stored J inconsistent with recorded terms")
        failure = failure_reason(r) if j is None else None
        records.append(dict(sample_id=sid, base_index=row["base_index"], matrix=row["matrix"], swap_index=row["swap_index"],
                            **physical_inputs, raw_J=j, derived_J=j if j is not None else 0.,
                            status=r["status"], failure_reason=failure or r.get("failure_reason"),
                            termination_phase=r.get("termination_phase"), Q_depth=summary.get("Q_depth"),
                            Q_shape=summary.get("Q_shape"), fully_out=summary.get("fully_out"),
                            evaluated_depth_m=summary.get("evaluated_depth_m"), numerical_valid=r.get("numerically_valid"),
                            numerical_failure=r["status"] == "numerical_invalid",
                            physical_stop=r["status"] in {"physical_stop","geometry_blocked"},
                            observed_zero=j == 0 if j is not None else None,
                            depth_target_reached=(summary["evaluated_depth_m"] >= .015 and not summary["fully_out"]) if j is not None else None,
                            evaluation_complete=r.get("evaluation_complete"), max_compression_fraction=summary.get("max_compression_fraction"),
                            wall_seconds=r.get("wall_seconds"), simulated_seconds=r.get("simulated_seconds"),
                            episode_path=str(episode), replayable=replayable))
    null = np.array([r["raw_J"] is None for r in records])
    raw = np.array([np.nan if r["raw_J"] is None else r["raw_J"] for r in records])
    y = np.where(null, 0., raw)
    x = (physical - BOUNDS[:,0]) / np.ptp(BOUNDS, axis=1)
    np.testing.assert_allclose(x, [r["normalized"] for r in rows], atol=1e-14, rtol=0)
    tally = dict(finished=len(y), raw_valid=int((~null).sum()), raw_null=int(null.sum()),
                 zero=int((raw==0).sum()), partial=int(((raw>0)&(raw<1)).sum()), one=int((raw==1).sum()),
                 positive=int((y>0).sum()), failure_reasons=dict(Counter(r["failure_reason"] for r in records if r["raw_J"] is None)),
                 failure_phases=dict(Counter(r["termination_phase"] or "calibration" for r in records if r["raw_J"] is None)))
    require(counts["valid"] == tally["raw_valid"], "Valid score count differs")
    data = dict(x=x, y=y, physical=physical, bounds=BOUNDS, columns=np.array(COLUMNS), raw_J=raw, null_mask=null,
                base_index=np.array([r["base_index"] for r in records]), sample_id=np.array([r["sample_id"] for r in records]))
    return data, records, tally, seed


def compute_sobol(stage, y, tally, seed):
    report = dict(task="insertion", N=128, D=6, calc_second_order=False, design_seed=seed,
                  source=str(MAIN), score_counts=tally, score_definition="Observed J and approved derived null zeros",
                  bootstrap_seed=BOOTSTRAP_SEED, bootstrap_resamples=BOOTSTRAP_RESAMPLES,
                  estimator_source=str(ESTIMATOR), estimator_sha256=digest(ESTIMATOR),
                  selected_C2_property=None, estimates=[])
    spec = importlib.util.spec_from_file_location("direct_sobol", ESTIMATOR)
    estimator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(estimator)
    try:
        result = estimator.estimates(y, seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES)
        invalid = 0
    except ValueError:
        # Match the published point estimator even when some bootstrap draws have zero variance.
        a, *ab, b = (y - y.mean()).reshape(128,8).T
        ab = np.array(ab).T
        variance = np.var(np.r_[a,b])
        if variance <= 0:
            report.update(status="undefined", reason="Zero variance in A/B scores")
            return report
        indices = np.random.default_rng(BOOTSTRAP_SEED).integers(0,128,size=(BOOTSTRAP_RESAMPLES,128))
        resampled = np.var(np.concatenate([a[indices], b[indices]], axis=1), axis=1)
        invalid = int((resampled <= 0).sum())
        if not invalid:
            raise
        result = dict(S1=np.mean(b[:,None]*(ab-a[:,None]),axis=0)/variance,
                      ST=.5*np.mean((a[:,None]-ab)**2,axis=0)/variance,
                      block_indices=indices)
    rank = np.argsort(-result["ST"][:3], kind="stable")
    first, second = rank[:2]
    estimates = [dict(variable=name, S1=float(result["S1"][i]), ST=float(result["ST"][i]),
                      S1_CI95=None if invalid else result["S1_CI"][:,i].tolist(),
                      ST_CI95=None if invalid else result["ST_CI"][:,i].tolist())
                 for i,name in enumerate(COLUMNS)]
    gap = float(result["ST"][first] - result["ST"][second])
    interval = None
    if not invalid:
        draws = result["ST_bootstrap"][:,first] - result["ST_bootstrap"][:,second]
        interval = np.quantile(draws, [.025,.975]).tolist()
    report.update(status="point_estimates_only" if invalid else "complete", estimates=estimates,
                  undefined_bootstrap_draws=invalid, selected_C2_property=COLUMNS[first],
                  property_ST_rank=[COLUMNS[i] for i in rank], top_minus_second_ST=gap,
                  top_minus_second_CI95=interval,
                  point_estimate_tie=gap == 0.,
                  uncertain_order=interval is None or interval[0] <= 0 <= interval[1])
    write_csv(stage / "sobol_indices.csv", [dict(variable=r["variable"], S1=r["S1"], ST=r["ST"],
                S1_CI95_low=r["S1_CI95"][0] if r["S1_CI95"] else None,
                S1_CI95_high=r["S1_CI95"][1] if r["S1_CI95"] else None,
                ST_CI95_low=r["ST_CI95"][0] if r["ST_CI95"] else None,
                ST_CI95_high=r["ST_CI95"][1] if r["ST_CI95"] else None) for r in estimates])
    np.savez_compressed(stage / "sobol_bootstrap.npz", Y=y, **result)
    return report


def rank_or_ties(y, pred, groups, null):
    if any(np.ptp(y[group]) > 0 for group in groups):
        return ranking(y, pred, groups, null)
    return dict(groups=len(groups), candidate_count=sum(map(len,groups)),
                groups_containing_raw_null=sum(bool(null[group].any()) for group in groups),
                mean_top1_regret=0., median_top1_regret=0., top1_optimal_fraction=1.,
                non_tied_actual_pairs=0, exact_actual_ties=sum(len(g)*(len(g)-1)//2 for g in groups),
                pairwise_accuracy=None, regret_by_group=[0.]*len(groups))


def train(stage, data):
    x,y,null,block = (data[k] for k in ("x","y","null_mask","base_index"))
    dev,held,folds = block_splits(block, SPLIT_SEED)
    require(len(dev)==816 and len(held)==208 and len(folds)==3 and not np.intersect1d(block[dev],block[held]).size,
            "Unexpected block split")
    positives = [dict(train=int((y[t]>0).sum()), validation=int((y[v]>0).sum())) for t,v in folds]
    metadata = dict(model="B", architecture=list(HURDLE_SIZES), parameters=1538, parameters_per_branch=769,
                    hidden_activation=["tanh","tanh"], output_activation="sigmoid", networks=2,
                    training_settings=COMMON, initialization_seed=FIT_SEED, shuffle_seed=FIT_SEED+1,
                    split_seed=SPLIT_SEED, development_rows=len(dev), heldout_rows=len(held),
                    development_positive_rows=int((y[dev]>0).sum()), heldout_positive_rows=int((y[held]>0).sum()),
                    all_positive_rows=int((y>0).sum()), fold_positive_rows=positives,
                    gate_target="Binary BCE + L2 on 1(J>0)", quality_target="Soft-label BCE + L2 on J>0")
    atomic_json(stage / "split.json", dict(development_rows=dev.tolist(), heldout_rows=held.tolist(),
                folds=[dict(train=t.tolist(),validation=v.tolist()) for t,v in folds]))
    if not all(p["train"] and p["validation"] for p in positives):
        return dict(metadata, status="quality_not_trainable", reason="One or more fixed CV folds have no positive Quality training or validation examples."), None, held
    start = perf_counter()
    trials = []
    oof_by_rate = {}
    for rate in LEARNING_RATES:
        oof = np.full(len(y), np.nan)
        fold_records = []
        for index,(tr,va) in enumerate(folds,1):
            then = perf_counter()
            model, history = fit_model("B",x[tr],y[tr],rate,validation=(x[va],y[va]))
            oof[va] = model.predict(x[va])
            fold_records.append(dict(fold=index, rmse=float(np.sqrt(np.mean((oof[va]-y[va])**2))),
                                     seconds=perf_counter()-then, branches=history))
        require(np.isfinite(oof[dev]).all(), "Incomplete CV predictions")
        pooled = float(np.sqrt(np.mean((oof[dev]-y[dev])**2)))
        trials.append(dict(lr=rate, pooled_oof_rmse=pooled, folds=fold_records))
        oof_by_rate[rate] = oof[dev]
    best = min(trials, key=lambda trial:trial["pooled_oof_rmse"])
    epochs = {branch:int(np.median([f["branches"][branch]["selected_epoch"] for f in best["folds"]]))
              for branch in BRANCHES["B"]}
    require(all(epochs.values()), "A branch had no valid CV epoch")
    selected = dict(lr=best["lr"], epochs=epochs, pooled_oof_rmse=best["pooled_oof_rmse"])
    atomic_json(stage / "selection.json", dict(selected=selected, trials=trials))
    cv_time = perf_counter()-start
    then = perf_counter()
    development, dev_log = fit_model("B",x[dev],y[dev],selected["lr"],epochs=epochs)
    dev_time = perf_counter()-then
    prediction = development.predict(x[held])
    groups = action_groups(data["physical"][held],block[held])
    require(len(groups)==26 and all(len(g)==4 for g in groups), "Unexpected heldout action groups")
    metrics = summarize(y[held],prediction,null[held])
    metrics["ranking"] = rank_or_ties(y[held],prediction,groups,null[held])
    gate,quality = development.components(x[held])
    np.savez_compressed(stage / "heldout_predictions.npz", sample_id=data["sample_id"][held], base_index=block[held],
                        raw_J=data["raw_J"][held], training_J=y[held], raw_null=null[held], prediction=prediction,
                        gate=gate,quality=quality,development_oof=oof_by_rate[selected["lr"]])
    save_model(stage / "insertion_hurdle_development.npz","B",development,BOUNDS,COLUMNS)
    then = perf_counter()
    final,history = fit_model("B",x,y,selected["lr"],epochs=epochs)
    final_time = perf_counter()-then
    checkpoint = stage / "insertion_hurdle_final.npz"
    save_model(checkpoint,"B",final,BOUNDS,COLUMNS)
    np.testing.assert_array_equal(load_model(checkpoint,BOUNDS,COLUMNS).predict(x),final.predict(x))
    require(all(v["parameter_count"] == 769 for v in history.values()), "Hurdle parameter count mismatch")
    return dict(metadata, status="complete", selected=selected, training_history=history,
                development_history=dev_log, timing_s=dict(cv=cv_time, development_refit=dev_time,
                                                          final_refit=final_time,total_training=cv_time+dev_time+final_time),
                heldout_metrics=metrics, development_oof=summarize(y[dev],oof_by_rate[selected["lr"]],null[dev]),
                training_metrics=summarize(y,final.predict(x),null), training_metrics_independent=False,
                checkpoint_sha256=digest(checkpoint)), prediction, held


def inference_benchmark(predict, x):
    predict(x)
    times = []
    for _ in range(7):
        start = perf_counter()
        for _ in range(50):
            predict(x)
        times.append((perf_counter()-start)/50)
    return float(np.median(times))


def model_comparison(stage, model, batch):
    lift_result = read(TRAINER / "evaluation.json")["models"]["B"]["scores"]["heldout"]
    lift_train = read(ROOT / "validation/lift_hurdle_push_20261206T081004Z/lift/final_training.json")
    push_train = read(ROOT / "analysis/unified_hurdle_20261208/artifacts/final_training.json")
    versions = {
        "Lift": (lift_result, lift_train["elapsed_s"], "mass_kg"),
        "Push": (push_train["heldout_metrics"], push_train["timing_s"]["final_refit"], push_train["c2_property"]),
        "Insertion": (model.get("heldout_metrics"), model.get("timing_s",{}).get("final_refit"), None),
    }
    records = []
    for task,(metrics,seconds,c2) in versions.items():
        if task != "Insertion":
            frozen = ActionSelector(task.lower()).frozen
            def predict(x):
                return frozen.networks["gate"].predict(x)*frozen.networks["quality"].predict(x)
            inference = inference_benchmark(predict,batch)
        elif metrics:
            checkpoint = load_model(stage / "insertion_hurdle_final.npz",BOUNDS,COLUMNS)
            inference = inference_benchmark(checkpoint.predict,batch)
        else:
            inference = None
        scores = metrics["overall"] if metrics else {}
        ranks = metrics["ranking"] if metrics else {}
        records.append(dict(task=task, R2=scores.get("R2"), MAE=scores.get("MAE"), RMSE=scores.get("RMSE"),
                            top1_regret=ranks.get("mean_top1_regret"), pairwise_accuracy=ranks.get("pairwise_accuracy"),
                            final_refit_s=seconds, inference_batch208_s=inference,
                            parameters=1538 if metrics else None, C2=c2))
    return records


def viewer_cases(records):
    valid = [r for r in records if r["replayable"]]
    partial = [r for r in valid if r["raw_J"] is not None and 0 < r["raw_J"] < 1]
    success = [r for r in valid if r["raw_J"] is not None and r["raw_J"] >= .9]
    if success:
        success = [max(success,key=lambda r:r["raw_J"])]
        partial = [r for r in partial if r["sample_id"] != success[0]["sample_id"]]
    zeros = [r for r in valid if r["raw_J"] == 0]
    errors = [r for r in valid if r["raw_J"] is None]
    return {
        "near_one": [r["episode_path"] for r in success],
        "zero": [r["episode_path"] for r in zeros[:1]],
        "partial": [min(partial,key=lambda r:abs(r["raw_J"]-.5))["episode_path"]] if partial else [],
        "raw_null": [r["episode_path"] for r in errors[:1]],
    }


def figures(stage, data, tally, sobol, prediction, held):
    os.environ.setdefault("MPLCONFIGDIR", str(HERE / "plot_cache"))
    sys.path.append(str(ROOT / "analysis/task_score_visualization_20261121T061936Z/plot_packages"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    color = "#275d86"

    def save(fig, filename):
        fig.savefig(stage / (filename + ".png"), dpi=160, bbox_inches="tight")
        plt.close(fig)

    if sobol["estimates"]:
        fig, axes = plt.subplots(2,1,figsize=(9,6),sharex=True,layout="constrained")
        labels = ["Mass","Stiffness","Table friction","Grip force","Grip height","Tilt"]
        for ax, name in zip(axes, ("S1", "ST")):
            ax.scatter(range(6), [r[name] for r in sobol["estimates"]], color=color)
            for i, row in enumerate(sobol["estimates"]):
                interval = row[f"{name}_CI95"]
                if interval:
                    ax.vlines(i, *interval, color=color)
            ax.axhline(0,color=".65",linewidth=.8)
            ax.set_ylabel(name)
            ax.grid(axis="y",alpha=.22)
        axes[1].set_xticks(range(6),labels,rotation=15)
        fig.suptitle("Insertion 0.98W · Direct Saltelli/Jansen sensitivity")
        save(fig,"01_sobol_indices")

    if prediction is not None:
        logs = read(stage / "selection.json")
        best = next(trial for trial in logs["trials"] if trial["lr"] == logs["selected"]["lr"])
        for branch, filename in (("gate","02_gate_loss"),("quality","03_quality_loss")):
            fig, ax = plt.subplots(figsize=(8,4))
            for i, fold in enumerate(best["folds"]):
                h = fold["branches"][branch]["history"]
                ax.plot([p["epoch"] for p in h],[p["train_loss"] for p in h],color=f"C{i}",label=f"Fold {i+1} train")
                ax.plot([p["epoch"] for p in h],[p["validation_loss"] for p in h],color=f"C{i}",linestyle="--",label=f"Fold {i+1} validation")
            ax.axvline(logs["selected"]["epochs"][branch],color=".35",linestyle=":",label="Refit epoch")
            ax.set(xlabel="Epoch",ylabel="BCE",title=f"Insertion {branch.capitalize()} · development CV")
            ax.legend(ncols=2,fontsize=8)
            save(fig,filename)
        y = data["y"][held]
        null = data["null_mask"][held]
        fig, ax = plt.subplots(figsize=(5.4,5))
        ax.plot([0,1],[0,1],"--",color=".6")
        ax.scatter(y[~null],prediction[~null],s=20,alpha=.65,color=color,label="Observed J")
        if null.any():
            ax.scatter(y[null],prediction[null],s=22,marker="x",color="#a33636",label="Approved derived zero")
        ax.set(xlabel="Observed J or derived zero",ylabel="Predicted J",xlim=(-.03,1.03),ylim=(-.03,1.03),aspect="equal")
        ax.legend(fontsize=8)
        save(fig,"04_heldout_scatter")
        fig, ax = plt.subplots(figsize=(7,4))
        ax.hist(prediction-y,bins=np.linspace(-1,1,41),color=color)
        ax.axvline(0,color=".4")
        ax.set(xlabel="Predicted J − evaluation target",ylabel="Rows",title="Heldout prediction errors")
        save(fig,"05_heldout_errors")

    fig, ax = plt.subplots(figsize=(7,4))
    ax.hist(data["raw_J"][~data["null_mask"]],bins=np.linspace(0,1,21),color=color)
    ax.set(xlabel="Observed J",ylabel="Rows",title=f"Observed Insertion scores · {tally['raw_null']} raw nulls shown separately")
    save(fig,"06_task_score_distribution")
    labels = ["J=1", "0<J<1", "J=0", *tally["failure_reasons"]]
    counts = [tally["one"],tally["partial"],tally["zero"],*tally["failure_reasons"].values()]
    fig, ax = plt.subplots(figsize=(8,max(3.5,len(labels)*.38)))
    bars = ax.barh(labels,counts,color=[color]*3+["#a33636"]*(len(labels)-3))
    ax.bar_label(bars,padding=3)
    ax.invert_yaxis()
    ax.set(xlabel="Rows",title="Observed scores and raw-null failure types")
    ax.set_xlim(0,max(counts)*1.13+1)
    save(fig,"07_failure_distribution")


def format_num(value, places=5):
    return "산출 불가" if value is None else f"{value:.{places}f}"


def commands(viewer):
    result = [
        "cd " + str(ROOT),
        "PY=/home/rllab/selective_probing_sim/.venv/bin/python",
    ]
    labels = {"near_one":"J가 1에 가까운 본수집 사례", "zero":"0점", "partial":"부분 점수", "raw_null":"원본 null"}
    for kind, paths in viewer.items():
        if paths:
            result.extend(["", "# " + labels[kind], '"$PY" -B minimal_scene/replay_episode.py ' +
                           " ".join(f'"{path}"' for path in paths)])
    return "\n".join(result) + "\n"


def build_report(stage, tally, sobol, fit, models, selections, viewer, seed):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    zone = ZoneInfo("Asia/Seoul")
    pilot = read(PILOT / "verified_pilot.json")
    runtime = read(MAIN / "runtime.json")
    start = datetime.fromtimestamp(runtime["started_at_unix"],zone).isoformat(timespec="seconds")
    end = datetime.fromtimestamp(runtime["ended_at_unix"],zone).isoformat(timespec="seconds")
    hours = (runtime["ended_at_unix"]-runtime["started_at_unix"])/3600
    gate = read(HERE / "analysis_allowed.json")
    reuse = read(MAIN / "calibration_reuse.json")["count"]
    quota = [json.loads(line) for line in (HERE / "logs/quota.jsonl").read_text().splitlines() if line.strip()]
    lines = [
        "# Insertion 최종 시뮬레이션과 Hurdle MLP", "",
        "## 실행 조건", "",
        "45 mm 시편의 벽 안쪽 충돌면 간격을 **0.95W (42.75 mm)에서 0.98W (44.10 mm)**로 변경했다. 같은 Box가 시각 형상과 충돌 형상에 쓰인다. 두 벽을 각각 0.675 mm 대칭 이동했고 벽 두께 5 mm, X 길이 28 mm, cavity 깊이 20 mm, 슬롯 중심과 표면 설정을 유지했다.", "",
        "| 구분 | 범위 |", "|---|---|",
        "| 질량 · 목표 유효강성 · 테이블 마찰 | 0.010–0.200 kg · 0.30–1.00 N/mm · 0.10–1.00. 독립 균등 |",
        "| 양쪽 패드 정상력 합 · 파지 높이 · J6 기울기 | 3.0–6.0 N · 0.50–0.90H · −15°–+15° |",
        "| 고정 설정 | 그리퍼 마찰 0.50 · 45 mm 시편 · 목표 깊이 15 mm · timestep 0.25 ms · MuJoCo 3.13.0 |", "",
        "J1·J4 명령 0, J2·J3·J5 제한 위치·피치 제어와 J6 기울기를 사용했다. 접근·파지, EE 78 mm 상승, 운반, 기울기, X 정렬, 명목 world −Z 하강의 0.6배(속도 10 mm/s), J6의 0 복귀, 해제 순서다. 연속 물체–로봇 비접촉 0.3초가 확인되면 평가했다.", "",
        "각 끝 깊이는 슬롯 입구 z에서 초기 world X 바닥 모서리의 고정 정점 중 가장 높은 실제 z를 뺀 값이다. 두 깊이의 최솟값을 15 mm로 나눠 0–1로 제한한 뒤 형상 항을 곱했다. 최대 폭 압축률 ε에 대해 δ=max(0, ε−0.10), Q_shape=min(1,(1+exp(−0.08/0.03))/(1+exp((δ−0.08)/0.03)))이다. 완전히 밖이면 J=0이다. 평가 미완료·수치 무효의 원본 null은 보존했다.", "",
        "## 파일럿과 정식 수집", "",
        "| 파일럿 | 실측 gap (mm) | J | 종료 단계 | 저장 프레임 |",
        "|---|---:|---:|---|---:|",
    ]
    for p in pilot["cases"]:
        lines.append(f"| {p['sample_id']} | {p['gap_mm']:.5f} | {format_num(p['J'])} | {p['termination_phase']} | {p['trajectory_frames']} |")
    lines += ["",
        f"입력 순서 {', '.join(COLUMNS)}. Seed {seed}, D=6, N=128, 블록별 A, AB₀…AB₅, B, 2차 지수 제외. 같은 동결 입력 좌표를 사용해 0.98W에서 1,024회 신규 실행했다. 파일럿 3회는 분석 표본에서 제외했다.", "",
        f"**정식 1,024행 종료** · 유효 {tally['raw_valid']} · 원본 null {tally['raw_null']} · 0점 {tally['zero']} · 부분 {tally['partial']} · 1점 {tally['one']}. 확인된 수치·물리 실패의 null만 파생 Sobol·학습에서 0으로 사용했다.", "",
        f"- 동일한 보정 소스·MuJoCo 버전·형상·질량·목표 강성을 대조한 기존 가상 강성 보정 보고서 {reuse}개를 재사용했다. 모든 에피소드 궤적과 J는 새로 수집했다.",
        f"- null 원인 {tally['failure_reasons']}",
        f"- null 종료 단계 {tally['failure_phases']}",
        f"- 마지막 코디네이터 시작 {start}, 종료 {end}, 경과 {hours:.2f}시간",
        "", "## 직접 Sobol 및 C2", "",
        "| 변수 | S1 | S1 95% CI | ST | ST 95% CI |",
        "|---|---:|---|---:|---|"]
    for row in sobol["estimates"]:
        def fmt_ci(ci):
            return "산출 불가" if ci is None else f"[{ci[0]:.5f}, {ci[1]:.5f}]"
        lines.append(f"| {row['variable']} | {row['S1']:.5f} | {fmt_ci(row['S1_CI95'])} | {row['ST']:.5f} | {fmt_ci(row['ST_CI95'])} |")
    lines += ["",f"**C2 물성** {sobol.get('selected_C2_property') or '미선정'}. 세 물성 ST 점추정으로 선정했다. "
              f"물성 1·2위 ST 차이는 {format_num(sobol.get('top_minus_second_ST'))}, 95% 구간은 {sobol.get('top_minus_second_CI95')}이다.",
              "Saltelli S1, Jansen ST, 전체 평균 중심화, 완전 블록 복원추출 20,000회, Bootstrap seed 20261116.",
              "", "## Hurdle Model B 및 평가", "",
              "Gate와 Quality는 각각 6→32→16→1, tanh·tanh·sigmoid, 769 파라미터다. Gate는 모든 개발 행의 1(J>0), Quality는 양수 J의 연속값을 BCE + L2로 학습한다. 예측은 g×q다. 정규화는 승인 범위의 min-max를 사용했다.",
              "", "Batch 64, Adam, 학습률 후보 0.001/0.003, β1=0.9, β2=0.999, ε=1e−8, L2=0.0001, 최대 2,000 epoch, 10 epoch 검증, patience 150. 블록 분할 seed 20261124, 초기화 20262124, 셔플 20262125.",
              "", f"개발 816행·102블록, 보류 208행·26블록. 개발 3-fold의 양수 학습/검증 표본 수는 {fit['fold_positive_rows']}였다."]
    if sobol["status"] != "complete":
        reason = sobol.get("reason", "일부 bootstrap 재표본의 A/B 분산이 0이었다. 공식 95% 구간을 산출할 수 없다.")
        lines += ["", f"Sobol 상태 {sobol['status']}. {reason}"]
    elif sobol["uncertain_order"]:
        lines += ["", "물성 1·2위의 ST 차이 신뢰구간이 0을 포함해, 점추정 순위의 불확실성이 남는다."]
    if fit["status"] == "complete":
        selected = fit["selected"]
        h = fit["training_history"]
        lines += ["", f"선택 학습률 {selected['lr']}. 최종 Gate {h['gate']['train_rows']}행·{selected['epochs']['gate']} epochs, "
                  f"Quality {h['quality']['train_rows']}행·{selected['epochs']['quality']} epochs. "
                  f"CV와 재학습 시간 합 {fit['timing_s']['total_training']:.2f}초. "
                  f"전체 학습행 적합도 R²/MAE/RMSE는 {format_num(fit['training_metrics']['overall']['R2'])} / "
                  f"{format_num(fit['training_metrics']['overall']['MAE'])} / {format_num(fit['training_metrics']['overall']['RMSE'])}."]
    else:
        lines += ["", "고정 분할의 일부 fold에서 양수 Quality 학습 또는 검증 표본이 없어 기존 프로토콜의 학습이 불가능했다. 배포 모델과 예측값은 미산출 상태다."]
    lines += ["", "| Task | 보류 R² | MAE | RMSE | Top-1 Regret | 순위 정확도 | 최종 재학습 (s) | 추론 208행 (ms) | 파라미터 | C2 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for row in models:
        values = [format_num(row[k]) for k in ("R2","MAE","RMSE","top1_regret","pairwise_accuracy","final_refit_s")]
        ms = row["inference_batch208_s"]
        lines.append("| " + " | ".join([row["task"],*values,format_num(ms*1000 if ms is not None else None,3),
                                         str(row["parameters"] or "산출 불가"),row["C2"] or "미선정"]) + " |")
    lines += ["", "보류 예측 지표는 Task별 208행 평가다. 순위는 물성이 동일한 네 행동 후보에서 실제 동률을 제외한 쌍으로 계산했다. 추론 시간은 동일 CPU에서 같은 208개 정규화 입력을 각 최종 모델에 전달해 측정했다.", "",
              "## C0/C1/C2 오프라인 선택", "",
              "대표 물성은 0.105 kg, 0.65 N/mm, 테이블 마찰 0.55다. 각 물성 조합에서 g×q를 계산한 뒤 평균을 구했다. 정규화 행동에 8 시작점, 50회 Adam ascent, 학습률 0.03, seed 20261124를 적용했다.", "",
              "| 조건 | 물성 조합 | 정상력 합 (N) | 높이/H | 기울기 (°) | 예측 기대 J | 계산 (ms) |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for cond, row in selections.items():
        action = row["action_physical"]
        lines.append(f"| {cond} | {row['property_combinations']} | {action['grip_force_N']:.5f} | {action['height_ratio']:.5f} | {action['tilt_deg']:.5f} | {row['predicted_expected_score']:.6f} | {row['selector_elapsed_s']*1000:.2f} |")
    if not selections:
        lines += ["", "배포 가능 모델이 없어 행동을 산출할 수 없었다."]
    fence = chr(96)*3
    lines += ["", "## MuJoCo Viewer", "", fence+"bash", commands(viewer).rstrip(), fence,"",
              "## 야간 재개와 산출물","",
              f"독립 수집 서비스 insertion-physics-20261217.service. 타이머 insertion-overnight-20261217.timer의 예정 시각은 2026-12-18 04:00 KST였다. "
              f"최초 조회에서 300분 잔여 {quota[0].get('remaining_percent','미확인')}%. 분석 재개 검사 {gate['checked_at_kst']}, 잔여 {gate['remaining_percent']}%.",
              f"- 수집 원본 {MAIN}",
              f"- 파일럿 {PILOT}",
              f"- 체크포인트·파생 점수·학습 로그·그래프 {ARTIFACTS}",
              f"- 타이머 및 재개 로그 {HERE / 'logs'}",
              "", "## 한계", "",
              "Gate 출력은 분석용 파생 점수가 양수가 될 가능성이다. 고정 X 모서리 깊이와 형상 항은 평가 시점의 관측이다. 실물 probing과 연속 선택 행동의 별도 물리 검증은 이번 연구 단계 이후에 수행한다."]
    (stage / REPORT_NAME).write_text("\n".join(lines) + "\n")


def finalize():
    result = read(ARTIFACTS / "summary.json")
    report = ARTIFACTS / REPORT_NAME
    tally = result["score_counts"]
    status = (f"0.98W Insertion Saltelli 1,024행을 별도로 종료했다. 유효 J {tally['raw_valid']}행, 원본 null {tally['raw_null']}행이다. "
              f"직접 Sobol C2는 {result['C2'] or '미선정'}, Hurdle B 상태는 {result['model_status']}이다. "
              f"[통합 보고서](../analysis/insertion_slot098_20261218/{REPORT_NAME})")
    heading = "## 2026-12-18 Insertion 0.98W 최종 수집 및 Hurdle"
    for name in ("RESEARCH_DECISIONS.md","SIMULATION_TECHNICAL_STATUS.md","CHAT_HANDOFF_LATEST.md"):
        path = ROOT / "docs" / name
        original = path.read_text()
        if heading not in original:
            first, rest = original.split("\n",1)
            tmp = path.with_name(f".{name}.insertion.tmp")
            tmp.write_text(f"{first}\n\n{heading}\n\n{status}\n" + rest)
            tmp.replace(path)
    atomic_json(HERE / "DONE.json", result)
    print(report.read_text(), flush=True)
    print(f"Final report: {report}", flush=True)


def main():
    if ARTIFACTS.exists():
        require((ARTIFACTS / REPORT_NAME).is_file(), "Existing analysis directory is incomplete")
        finalize()
        return
    hashes = {name:digest(MAIN / name) for name in ("base_config.json","results.csv","progress.json","collection_manifest.json")}
    data, records, tally, seed = load_sealed_data()
    with TemporaryDirectory(prefix="insertion_postprocess_",dir=ARTIFACTS.parent) as temp:
        stage = Path(temp) / "artifacts"
        stage.mkdir()
        write_csv(stage / "insertion_scores.csv",records)
        np.savez_compressed(stage / "insertion_data.npz",**data)
        atomic_json(stage / "normalization.json", dict(columns=COLUMNS,units=UNITS,bounds=BOUNDS.tolist(),
                        formula="(physical_input-low)/(high-low)",data_score_version=SCORE_VERSION,
                        score_policy="Only approved raw failures are derived zeros.",slot_width_ratio=.98))
        sobol = compute_sobol(stage,data["y"],tally,seed)
        atomic_json(stage / "sobol_summary.json",sobol)
        fit, prediction, held = train(stage,data)
        fit["input_collection_sha256"] = hashes
        fit["derived_data_sha256"] = digest(stage / "insertion_data.npz")
        fit["normalization_sha256"] = digest(stage / "normalization.json")
        atomic_json(stage / "final_training.json", fit)
        selections = {}
        if fit["status"] == "complete":
            selector = InsertionSelector(stage)
            selections = {"C0":selector.select("C0",{}), "C1":selector.select("C1",MIDPOINT)}
            if sobol["selected_C2_property"]:
                key = sobol["selected_C2_property"]
                selections["C2"] = selector.select("C2",{key:MIDPOINT[key]})
            require([r["property_combinations"] for r in selections.values()] == [1000,1,100][:len(selections)],
                    "Unexpected property grid")
        atomic_json(stage / "selection_c012.json", selections)
        models = model_comparison(stage,fit,data["x"][held])
        models[-1]["C2"] = sobol["selected_C2_property"]
        write_csv(stage / "model_comparison.csv",models)
        viewer = viewer_cases(records)
        atomic_json(stage / "viewer_cases.json",viewer)
        (stage / "replay_representatives.sh").write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + commands(viewer))
        (stage / "replay_representatives.sh").chmod(0o755)
        figures(stage,data,tally,sobol,prediction,held)
        build_report(stage,tally,sobol,fit,models,selections,viewer,seed)
        atomic_json(stage / "summary.json",dict(score_counts=tally,model_status=fit["status"],
                    sobol_status=sobol["status"],C2=sobol["selected_C2_property"],metrics=models[-1],
                    selections=selections,viewer=viewer,report=str(ARTIFACTS / REPORT_NAME)))
        require(all(digest(MAIN/name)==value for name,value in hashes.items()), "Collection changed during analysis")
        stage.rename(ARTIFACTS)
    finalize()


if __name__ == "__main__":
    main()
