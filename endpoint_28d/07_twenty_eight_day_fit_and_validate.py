"""Fit twenty-eight-day endpoint transition models and evaluate validation drifters.

The primary model is a fixed-lag endpoint distribution:
    P(X_{t+672h}=j | X_t=i)
where i is an in-region water state and j is an in-region water state,
OUT_AT_DAY28, or UNRESOLVED.

OUT_AT_DAY28 is an outcome column only; it is deliberately NOT given an
absorbing origin row.  This prevents a one-step endpoint analysis from being
mistaken for a multi-week re-entry model.

Inputs are outputs of 06_endpoint_training_coast_check.py.  Test outcomes are
not scored or used for model choices.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
import pandas as pd

OUT_DAY28 = "OUT_AT_DAY28"
UNRESOLVED = "UNRESOLVED"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path: Path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")


def brier(probabilities: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """Unscaled multiclass Brier score, sum over classes; range [0, 2]."""
    return ((probabilities * probabilities).sum(axis=1) + 1 -
            2 * probabilities[np.arange(len(truth)), truth])


def clustered_interval(frame: pd.DataFrame, columns, ids, replicates: int, seed: int):
    """Percentile intervals from resampling complete contributing drifter IDs."""
    if frame.empty or not len(ids):
        return {}
    ids = list(map(str, ids))
    grouped = frame.groupby("id")[columns].sum().reindex(ids, fill_value=0).to_numpy(float)
    n = frame.groupby("id").size().reindex(ids, fill_value=0).to_numpy(float)
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(len(ids), np.full(len(ids), 1 / len(ids)), size=replicates)
    denominators = weights @ n
    keep = denominators > 0
    draws = (weights[keep] @ grouped) / denominators[keep, None]
    return {
        column: {
            "lower": float(np.quantile(draws[:, i], .025)),
            "upper": float(np.quantile(draws[:, i], .975)),
        }
        for i, column in enumerate(columns)
    }


def fit_grid(folder: Path, degree: int, threshold: int, split: pd.DataFrame):
    label = f"{degree}deg"
    frame = pd.read_csv(folder / f"endpoint_model_segments_{label}.csv.gz", dtype={"id": str})
    states_json = json.loads((folder / f"water_states_{label}.geojson").read_text(encoding="utf-8"))
    state_rows = [feature["properties"] for feature in states_json["features"]]
    states = sorted(row["state_id"] for row in state_rows)
    outcomes = states + [OUT_DAY28, UNRESOLVED]
    outcome_index = {value: i for i, value in enumerate(outcomes)}
    origin_index = {value: i for i, value in enumerate(states)}

    expected = frame.id.map(split.set_index("id")["split"])
    if not expected.notna().all() or not expected.eq(frame["split"]).all():
        raise ValueError("Model segments do not match the fixed split manifest.")
    if not frame.endpoint_valid.all() or frame.duplicated("segment_id").any():
        raise ValueError("Model segment file must contain unique endpoint-valid rows only.")

    support = pd.read_csv(folder / f"endpoint_water_state_support_train_{label}.csv")
    train = frame.loc[frame["split"].eq("train")].copy()
    recomputed = train.groupby("origin_state").id.nunique()
    expected_support = recomputed.reindex(states, fill_value=0)
    stored_support = support.set_index("state_id").train_valid_drifters.reindex(states, fill_value=0)
    if not stored_support.eq(expected_support).all():
        raise ValueError("Training support table disagrees with model segments.")
    supported = sorted(recomputed.loc[
        recomputed.ge(threshold) & recomputed.index.isin(states)
    ].index)
    stored_supported = set(support.loc[support.passes_count_threshold, "state_id"])
    if set(supported) != stored_supported:
        raise ValueError("Supported-origin set disagrees with the 06 audit.")

    counts_df = pd.crosstab(train.origin_state, train.destination_state).reindex(
        index=states, columns=outcomes, fill_value=0
    )
    counts = counts_df.to_numpy(int)
    probabilities = np.full(counts.shape, np.nan)
    for state in supported:
        i = origin_index[state]
        total = counts[i].sum()
        if total <= 0:
            raise ValueError(f"Supported state {state} has no training outcomes.")
        probabilities[i] = counts[i] / total
    finite = np.isfinite(probabilities).all(axis=1)
    if finite.any():
        if np.max(np.abs(probabilities[finite].sum(axis=1) - 1)) >= 1e-12:
            raise AssertionError("A fitted endpoint row does not sum to one.")
        if (probabilities[finite] < 0).any():
            raise AssertionError("Negative endpoint probability found.")
    if np.isfinite(probabilities[~finite]).any():
        raise AssertionError("Unsupported origin rows must remain entirely NaN.")

    marginal_counts = train.destination_state.value_counts().reindex(outcomes, fill_value=0).to_numpy(float)
    marginal = marginal_counts / marginal_counts.sum()
    return {
        "frame": frame,
        "states": states,
        "state_rows": state_rows,
        "outcomes": outcomes,
        "outcome_index": outcome_index,
        "origin_index": origin_index,
        "supported": supported,
        "counts": counts,
        "probabilities": probabilities,
        "marginal": marginal,
        "train": train,
        "support": support,
    }


def evaluate(model, replicates: int, seed: int):
    val = model["frame"].loc[model["frame"]["split"].eq("validation")].copy()
    supported = val.origin_state.isin(model["supported"])
    known = val.destination_state.ne(UNRESOLVED)
    scored = val.loc[supported & known].copy()
    if scored.empty:
        return {
            "retained_validation_segments": len(val),
            "supported_origin_segments": int(supported.sum()),
            "unresolved_truth_segments_with_supported_origin": int((supported & ~known).sum()),
            "scored_segments": 0,
            "scored_drifters": 0,
            "scored_coverage": 0.0 if len(val) else None,
        }, pd.DataFrame()

    oi = scored.origin_state.map(model["origin_index"]).to_numpy(int)
    di = scored.destination_state.map(model["outcome_index"]).to_numpy(int)
    p = model["probabilities"][oi]
    origin_as_outcome = scored.origin_state.map(model["outcome_index"]).to_numpy(int)
    losses = pd.DataFrame({
        "id": scored.id.astype(str),
        "segment_id": scored.segment_id,
        "transition": brier(p, di),
        "stay_in_origin": 2.0 * (origin_as_outcome != di),
        "pooled_marginal": brier(np.broadcast_to(model["marginal"], p.shape), di),
    })
    losses["transition_minus_stay"] = losses.transition - losses.stay_in_origin
    losses["transition_minus_pooled"] = losses.transition - losses.pooled_marginal
    cols = [
        "transition", "stay_in_origin", "pooled_marginal",
        "transition_minus_stay", "transition_minus_pooled",
    ]
    scored_ids = sorted(losses.id.unique())
    intervals = clustered_interval(losses, cols, scored_ids, replicates, seed)
    summary = {
        "retained_validation_segments": len(val),
        "supported_origin_segments": int(supported.sum()),
        "unresolved_truth_segments_with_supported_origin": int((supported & ~known).sum()),
        "scored_segments": len(scored),
        "scored_drifters": int(scored.id.nunique()),
        "scored_coverage": len(scored) / len(val) if len(val) else None,
        "score_definition": "mean unscaled multiclass Brier score; lower is better; theoretical range 0 to 2",
        "mean_brier": {c: float(losses[c].mean()) for c in cols[:3]},
        "drifter_bootstrap_95_percentile": intervals,
        "bootstrap_ids": "scored validation drifters only",
        "unweighted_mean_drifter_brier": {
            c: float(losses.groupby("id")[c].mean().mean()) for c in cols[:3]
        },
    }
    return summary, losses


def nominal_index(state: str) -> int:
    if state == OUT_DAY28:
        return 60
    if state == UNRESOLVED:
        return 61
    grid, row, col, _ = state.split("_")
    degree = float(grid[1:])
    iy = int(int(row[1:]) * degree // 2)
    ix = int(int(col[1:]) * degree // 2)
    return iy * 12 + ix


def aggregate_to_nominal(model, selected: pd.DataFrame):
    oi = selected.origin_state.map(model["origin_index"]).to_numpy(int)
    original = model["probabilities"][oi]
    coarse = np.zeros((len(selected), 62))
    for j, state in enumerate(model["outcomes"]):
        coarse[:, nominal_index(state)] += original[:, j]
    if len(coarse) and not np.allclose(coarse.sum(axis=1), 1):
        raise AssertionError("Aggregated probabilities do not sum to one.")
    return coarse


def compare_on_common_outcomes(models, replicates: int, seed: int):
    one = models[1]["frame"]
    two = models[2]["frame"]
    a = one.loc[
        one["split"].eq("validation") &
        one.origin_state.isin(models[1]["supported"]) &
        one.destination_state.ne(UNRESOLVED)
    ].set_index("segment_id")
    b = two.loc[
        two["split"].eq("validation") &
        two.origin_state.isin(models[2]["supported"]) &
        two.destination_state.ne(UNRESOLVED)
    ].set_index("segment_id")
    common = a.index.intersection(b.index).sort_values()
    a, b = a.loc[common], b.loc[common]
    if not a.id.eq(b.id).all():
        raise ValueError("Common 1°/2° rows do not refer to the same drifters.")
    truth = b.destination_state.map(nominal_index).to_numpy(int)
    if not np.array_equal(a.destination_state.map(nominal_index).to_numpy(int), truth):
        raise ValueError("1° and 2° endpoint truths disagree after nominal aggregation.")
    p1, p2 = aggregate_to_nominal(models[1], a), aggregate_to_nominal(models[2], b)
    losses = pd.DataFrame({
        "id": b.id.astype(str),
        "segment_id": common,
        "grid_1deg": brier(p1, truth),
        "grid_2deg": brier(p2, truth),
    })
    losses["difference_1deg_minus_2deg"] = losses.grid_1deg - losses.grid_2deg
    cols = ["grid_1deg", "grid_2deg", "difference_1deg_minus_2deg"]
    ids = sorted(losses.id.unique())
    return {
        "common_scored_segments": len(common),
        "common_scored_drifters": int(b.id.nunique()),
        "outcomes": "60 nominal 2-degree cells plus OUT_AT_DAY28 and explicit UNRESOLVED probability",
        "mean_brier": {c: float(losses[c].mean()) for c in cols[:2]} if len(losses) else {},
        "drifter_bootstrap_95_percentile": clustered_interval(losses, cols, ids, replicates, seed),
        "note": "Same endpoint-valid validation segments and common outcome classes; native 1°/2° scores on different samples should not be directly compared.",
    }, losses


def release_summary(model, state: str, replicates: int, seed: int):
    if state not in model["supported"]:
        return None
    train = model["train"].loc[model["train"].origin_state.eq(state)].copy()
    row = model["probabilities"][model["origin_index"][state]]
    indicators = pd.DataFrame({
        "id": train.id.astype(str),
        "OUT_AT_DAY28": train.destination_state.eq(OUT_DAY28).astype(float),
        "inside_at_day28": train.destination_state.isin(model["states"]).astype(float),
        "same_state_at_day28": train.destination_state.eq(state).astype(float),
        "ever_exit_within_28d": train.observed_outside_within_28d.astype(float),
        "returned_by_day28": train.returned_by_day28.astype(float),
        "stayed_inside_entire_28d": train.stayed_inside_entire_28d.astype(float),
    })
    ids = sorted(indicators.id.unique())
    inside = float(row[:len(model["states"])].sum())
    sorted_dest = sorted(
        [(state_j, float(row[j])) for j, state_j in enumerate(model["outcomes"])],
        key=lambda pair: -pair[1],
    )
    return {
        "state_id": state,
        "segments": len(train),
        "drifters": int(train.id.nunique()),
        "OUT_AT_DAY28_count": int(train.destination_state.eq(OUT_DAY28).sum()),
        "OUT_AT_DAY28_probability": float(row[model["outcome_index"][OUT_DAY28]]),
        "inside_at_day28_probability": inside,
        "unresolved_probability": float(row[model["outcome_index"][UNRESOLVED]]),
        "same_state_at_day28_probability": float(row[model["outcome_index"][state]]),
        "ever_exit_within_28d_fraction": float(train.observed_outside_within_28d.mean()),
        "returned_by_day28_fraction": float(train.returned_by_day28.mean()),
        "stayed_inside_entire_28d_fraction": float(train.stayed_inside_entire_28d.mean()),
        "top_outcomes": [
            {"destination": s, "probability": p} for s, p in sorted_dest[:6]
        ],
        "drifter_bootstrap_95_percentile": clustered_interval(
            indicators,
            ["OUT_AT_DAY28", "inside_at_day28", "same_state_at_day28",
             "ever_exit_within_28d", "returned_by_day28", "stayed_inside_entire_28d"],
            ids, replicates, seed,
        ),
        "interpretation": "Empirical training estimate for the exact day-twenty-eight endpoint. Ever-exit and return indicators are complementary process diagnostics, not alternative endpoint classes.",
    }


def parse_releases(values):
    if not values:
        return [("A", "g2_r00_c01_w01"), ("B", "g2_r03_c09_w01")]
    result = []
    for value in values:
        if "=" not in value:
            raise ValueError("--release must use NAME=STATE_ID, e.g. A=g2_r00_c01_w01")
        name, state = value.split("=", 1)
        result.append((name.strip(), state.strip()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--split-file", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261014)
    parser.add_argument("--release", action="append", help="Optional NAME=2deg_state_id; may be repeated")
    args = parser.parse_args()

    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise ValueError("Use a new empty output directory; existing results will not be overwritten.")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    audit = json.loads((args.model_dir / "endpoint_training_coast_summary.json").read_text(encoding="utf-8"))
    if (audit.get("completed") is not True or
            audit.get("analysis_target") != "exact twenty-eight-day endpoint" or
            audit.get("lag_hours") != 672):
        raise ValueError("Model directory is not a completed endpoint coastal audit.")
    if not all(grid["support_uses_training_only"] for grid in audit["grids"].values()):
        raise ValueError("Support tables are not training-only.")
    threshold = audit["support_threshold"]

    split = pd.read_csv(args.split_file, dtype={"id": str})
    if split.id.duplicated().any() or set(split["split"]) != {"train", "validation", "test"}:
        raise ValueError("Invalid split manifest.")
    test_ids = set(split.loc[split["split"].eq("test"), "id"])
    train_ids = set(split.loc[split["split"].eq("train"), "id"])
    val_ids = set(split.loc[split["split"].eq("validation"), "id"])
    if train_ids & val_ids or train_ids & test_ids or val_ids & test_ids:
        raise ValueError("Split manifest has overlapping drifter IDs.")

    models = {degree: fit_grid(args.model_dir, degree, threshold, split) for degree in [1, 2]}
    result = {
        "status": "initial endpoint training fit and preliminary validation; not final test evaluation",
        "primary_target": "exact location at t + 672 hours",
        "lag_hours": 672,
        "OUT_definition": "OUT_AT_DAY28 = endpoint outside R at exactly 672 hours",
        "OUT_row_policy": "no OUT_AT_DAY28 origin row is fitted; this one-step model is not an absorbing multi-week model",
        "support_threshold": threshold,
        "threshold_tuned_in_this_run": False,
        "test_set_scored": False,
        "fit_weighting": "each endpoint-valid segment has equal weight",
        "split_manifest_sha256": sha256(args.split_file),
        "source_coast_summary_sha256": sha256(args.model_dir / "endpoint_training_coast_summary.json"),
        "bootstrap": {
            "unit": "whole contributing drifter ID",
            "replicates": args.bootstrap,
            "seed": args.seed,
            "interval": "pointwise 95% percentile; conditional on fixed geometry and support rule",
        },
        "grids": {},
        "release_examples": {},
        "warnings": [],
        "limitations": [
            "No smoothing; unobserved destinations receive zero empirical probability.",
            "Unsupported origin rows are missing, not rows of zero probability.",
            "UNRESOLVED retains geometry-assignment uncertainty and is not relabelled OUT_AT_DAY28.",
            "Validation scores are conditional on supported origins with resolved observed outcomes.",
            "Bootstrap resamples whole drifters but does not include coastline, support-selection, deployment-bias or re-training uncertainty.",
            "The endpoint model is a one-step twenty-eight-day distribution; multi-week re-entry requires a separate external-state model or direct longer-horizon observations.",
            "Final test-set evaluation is not performed in this script.",
        ],
    }

    for degree, model in models.items():
        label = f"{degree}deg"
        validation, losses = evaluate(model, args.bootstrap, args.seed + degree)
        counts = pd.DataFrame(model["counts"], index=model["states"], columns=model["outcomes"])
        probabilities = pd.DataFrame(model["probabilities"], index=model["states"], columns=model["outcomes"])
        counts.to_csv(args.output_dir / f"endpoint_transition_counts_train_{label}.csv", index_label="origin_state")
        probabilities.to_csv(args.output_dir / f"endpoint_transition_matrix_train_{label}.csv", index_label="origin_state")
        losses.to_csv(args.output_dir / f"endpoint_validation_losses_{label}.csv", index=False)
        result["grids"][label] = {
            "water_states": len(model["states"]),
            "supported_origins": len(model["supported"]),
            "training_endpoint_valid_segments": len(model["train"]),
            "training_unassigned_origins": int(model["train"].origin_state.eq("UNASSIGNED").sum()),
            "training_unresolved_destinations": int(model["train"].destination_state.eq(UNRESOLVED).sum()),
            "training_supported_coverage": float(model["train"].origin_state.isin(model["supported"]).mean()),
            "validation": validation,
        }

    result["common_grid_validation"], common_losses = compare_on_common_outcomes(
        models, args.bootstrap, args.seed + 10
    )
    common_losses.to_csv(args.output_dir / "endpoint_validation_common_grid_losses.csv", index=False)

    releases = parse_releases(args.release)
    for i, (name, state) in enumerate(releases):
        rec = release_summary(models[2], state, args.bootstrap, args.seed + 100 + i)
        if rec is None:
            result["warnings"].append(
                f"Release {name} ({state}) does not meet the provisional 2° training support threshold."
            )
        else:
            result["release_examples"][name] = rec

    write_json(args.output_dir / "endpoint_model_summary.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
