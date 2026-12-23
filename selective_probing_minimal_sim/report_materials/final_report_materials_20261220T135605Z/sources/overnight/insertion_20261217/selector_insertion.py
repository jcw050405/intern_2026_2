"""Select Insertion actions using the common projected Adam and Hurdle product."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "analysis/insertion_slot098_20261218"
SHARED = ROOT / "deployment/lift_push_selector_unified_hurdle_20261208"
TRAINER = ROOT / "analysis/lift_mlp_comparison_20261206T075350Z"
sys.path.insert(0, str(SHARED))
sys.path.insert(0, str(TRAINER))
from models import load_model
from selector_api import DEFAULT_SEED, SETTINGS, base, input_gradient

COLUMNS = ["mass_kg", "keff_N_mm", "mu_table", "grip_force_N", "height_ratio", "tilt_deg"]
UNITS = ["kg", "N/mm", "dimensionless", "N (bilateral sum)", "H ratio", "degree"]
BOUNDS = np.array([[.01,.2], [.3,1.], [.1,1.], [3.,6.], [.5,.9], [-15.,15.]])


class InsertionCheckpoint(base.FrozenModel):
    def __init__(self, folder):
        self.checkpoint = folder / "insertion_hurdle_final.npz"
        self.bounds = BOUNDS.copy()
        self.bounds.setflags(write=False)
        normal = json.loads((folder / "normalization.json").read_text())
        metadata = json.loads((folder / "final_training.json").read_text())
        self.checkpoint_sha256 = base.sha256(self.checkpoint)
        if (normal["columns"] != COLUMNS or normal["units"] != UNITS
                or not np.array_equal(normal["bounds"], self.bounds)
                or normal["formula"] != "(physical_input-low)/(high-low)"
                or self.checkpoint_sha256 != metadata["checkpoint_sha256"]):
            raise ValueError("Insertion checkpoint or normalization differs from its verified metadata")
        self.model = load_model(self.checkpoint, self.bounds, COLUMNS)

    def score_input_gradient(self, normalized):
        x = base._matrix(normalized, 6, "Normalized MLP inputs")
        gate, dg = input_gradient(self.model.gate, x)
        quality, dq = input_gradient(self.model.quality, x)
        return gate * quality, quality[:,None] * dg + gate[:,None] * dq


class InsertionSelector:
    def __init__(self, folder=ARTIFACTS):
        folder = Path(folder)
        self.frozen = InsertionCheckpoint(folder)
        sobol = json.loads((folder / "sobol_summary.json").read_text())
        self.c2_property = sobol.get("selected_C2_property")

    def select(self, condition, estimates=None, seed=DEFAULT_SEED):
        # C0 and C1 can still run if C2 is scientifically undefined.
        if condition == "C2" and self.c2_property is None:
            raise ValueError("Insertion C2 requires a defined direct Sobol selection")
        grid = base.property_grid(condition, estimates, self.frozen.bounds[:3],
                                  self.c2_property or COLUMNS[0])
        objective = base.ExpectedScore(self.frozen, grid)
        start = perf_counter()
        optimum = base.multistart_adam(objective, seed, SETTINGS)
        seconds = perf_counter() - start
        normalized = np.array([optimum["action"]])
        physical = self.frozen.denormalize_actions(normalized)[0]
        score = float(objective(normalized)[0][0])
        np.testing.assert_allclose(score, optimum["score"], rtol=0, atol=1e-14)
        return dict(task="insertion", condition=condition, input_estimates=estimates or {},
                    c2_property=self.c2_property, property_combinations=len(grid),
                    action_normalized=dict(zip(COLUMNS[3:], normalized[0].tolist())),
                    action_physical=dict(zip(COLUMNS[3:], physical.tolist())),
                    action_units=dict(zip(COLUMNS[3:], UNITS[3:])),
                    predicted_expected_score=score, actual_task_score=None, selector_elapsed_s=seconds,
                    seed=seed, settings=asdict(SETTINGS),
                    selected_start=optimum["selected_start"], selected_step=optimum["selected_step"],
                    checkpoint_sha256=self.frozen.checkpoint_sha256,
                    score_formula="mean(gate * quality) over the fixed property grid")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("condition", choices=["C0", "C1", "C2"])
    parser.add_argument("--estimates", type=json.loads, default={})
    parser.add_argument("--artifacts", type=Path, default=ARTIFACTS)
    args = parser.parse_args()
    print(json.dumps(InsertionSelector(args.artifacts).select(args.condition, args.estimates), indent=2))
