"""Compare first-exit and exact day-seven endpoint definitions.

This script is designed for the research question created by the model change:
how often does "ever left R within seven days" differ from "outside R at day 7"?
It uses endpoint-valid records for a fair within-week comparison and, when the
old first_exit_segments.pkl is supplied, also audits how the stricter endpoint
eligibility changes the sample.

No test-set model score is computed here.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import json

import numpy as np
import pandas as pd

R = {"west": 124.0, "east": 148.0, "south": 27.0, "north": 36.0}


def resolve_segments(value: str, filename: str) -> Path:
    path = Path(value).expanduser().resolve()
    if path.is_dir():
        path = path / filename
    if not path.is_file():
        raise ValueError(f"Cannot find {filename}: {path}")
    return path


def write_json(path: Path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")


def bootstrap_indicator(frame: pd.DataFrame, columns, replicates: int, seed: int):
    if frame.empty:
        return {}
    ids = sorted(frame.id.astype(str).unique())
    grouped = frame.groupby("id")[columns].sum().reindex(ids, fill_value=0).to_numpy(float)
    n = frame.groupby("id").size().reindex(ids, fill_value=0).to_numpy(float)
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(len(ids), np.full(len(ids), 1 / len(ids)), size=replicates)
    den = weights @ n
    keep = den > 0
    draws = (weights[keep] @ grouped) / den[keep, None]
    return {
        col: {
            "lower": float(np.quantile(draws[:, i], .025)),
            "upper": float(np.quantile(draws[:, i], .975)),
        }
        for i, col in enumerate(columns)
    }


def add_nominal_origin(frame: pd.DataFrame, degree: float = 2.0) -> pd.DataFrame:
    result = frame.copy()
    x = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
    y = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
    ix = np.searchsorted(x, result.start_lon.to_numpy(float), side="right") - 1
    iy = np.searchsorted(y, result.start_lat.to_numpy(float), side="right") - 1
    result["origin_nominal_2deg"] = [f"r{r:02d}_c{c:02d}" for r, c in zip(iy, ix)]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--endpoint-segments", required=True,
                   help="endpoint_segments.pkl or its 05 output directory")
    p.add_argument("--first-exit-segments",
                   help="optional old first_exit_segments.pkl or its 05 output directory")
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--bootstrap", type=int, default=1000)
    p.add_argument("--seed", type=int, default=20261014)
    p.add_argument("--no-plot", action="store_true")
    a = p.parse_args()

    if a.output_dir.exists() and any(a.output_dir.iterdir()):
        raise ValueError("Use a new empty output directory.")
    a.output_dir.mkdir(parents=True, exist_ok=True)

    endpoint_path = resolve_segments(a.endpoint_segments, "endpoint_segments.pkl")
    endpoint = pd.read_pickle(endpoint_path).copy()
    endpoint["id"] = endpoint.id.astype(str)
    endpoint["start_time"] = pd.to_datetime(endpoint.start_time, utc=True)
    required = {
        "endpoint_valid", "endpoint_label", "observed_outside_within_7d",
        "returned_by_day7", "outside_at_day7", "day7_endpoint_inside_R",
        "start_lon", "start_lat",
    }
    if not required.issubset(endpoint.columns):
        raise ValueError("Endpoint segment table is missing comparison fields.")

    valid = endpoint.loc[endpoint.endpoint_valid].copy()
    indicators = pd.DataFrame({
        "id": valid.id,
        "ever_exit": valid.observed_outside_within_7d.astype(float),
        "outside_at_day7": valid.outside_at_day7.astype(float),
        "returned_by_day7": valid.returned_by_day7.astype(float),
        "inside_at_day7": valid.day7_endpoint_inside_R.astype(float),
        "stayed_inside_all_week": valid.stayed_inside_all_week.astype(float),
    })
    if not np.array_equal(
        indicators["ever_exit"].to_numpy() - indicators["outside_at_day7"].to_numpy(),
        indicators["returned_by_day7"].to_numpy(),
    ):
        raise AssertionError("Ever-exit minus day-seven OUT must equal return-by-day7 on valid endpoint records.")

    metrics = ["ever_exit", "outside_at_day7", "returned_by_day7", "inside_at_day7", "stayed_inside_all_week"]
    summary = {
        "analysis_target": "difference between first-exit and exact day-seven endpoint definitions",
        "endpoint_valid_segments": len(valid),
        "endpoint_valid_drifters": int(valid.id.nunique()),
        "rates_on_same_endpoint_valid_sample": {name: float(indicators[name].mean()) for name in metrics},
        "identity": "ever_exit_rate - outside_at_day7_rate = returned_by_day7_rate on the endpoint-valid sample",
        "drifter_bootstrap_95_percentile": bootstrap_indicator(indicators, metrics, a.bootstrap, a.seed),
        "bootstrap": {"unit": "whole contributing drifter", "replicates": a.bootstrap, "seed": a.seed},
        "old_first_exit_audit": None,
        "interpretation": [
            "Ever-exit and day-seven OUT answer different questions and should not be used as interchangeable labels.",
            "Returned-by-day7 trajectories are exactly the endpoint-valid observations that contribute to first-exit OUT but to an inside endpoint state.",
            "The endpoint-valid sample is stricter because tracking and drogue quality are checked through hour 168 even after an early exit.",
        ],
    }

    # Per-origin nominal 2° rates are useful for seeing whether the definition
    # change is concentrated near the study boundary.
    by = add_nominal_origin(valid)
    by_origin = by.groupby("origin_nominal_2deg").agg(
        segments=("id", "size"),
        drifters=("id", "nunique"),
        ever_exit_rate=("observed_outside_within_7d", "mean"),
        day7_OUT_rate=("outside_at_day7", "mean"),
        returned_by_day7_rate=("returned_by_day7", "mean"),
        inside_at_day7_rate=("day7_endpoint_inside_R", "mean"),
    ).reset_index()
    by_origin["first_exit_minus_day7_OUT"] = by_origin.ever_exit_rate - by_origin.day7_OUT_rate
    by_origin.to_csv(a.output_dir / "first_exit_vs_endpoint_by_origin_2deg.csv", index=False, encoding="utf-8-sig")

    if a.first_exit_segments:
        first_path = resolve_segments(a.first_exit_segments, "first_exit_segments.pkl")
        first = pd.read_pickle(first_path).copy()
        first["id"] = first.id.astype(str)
        first["start_time"] = pd.to_datetime(first.start_time, utc=True)
        if first.duplicated(["id", "start_time"]).any() or endpoint.duplicated(["id", "start_time"]).any():
            raise ValueError("Duplicate ID/start_time keys prevent a clean first-exit/endpoint audit.")
        keep = ["id", "start_time", "baseline_valid", "baseline_label", "has_exact_day7_endpoint"]
        missing = [name for name in keep if name not in first.columns]
        if missing:
            raise ValueError(f"Old first-exit table is missing {missing}")
        merged = endpoint.merge(first[keep], on=["id", "start_time"], how="outer", indicator=True,
                                suffixes=("_endpoint", "_first"))
        if not merged["_merge"].eq("both").all():
            summary.setdefault("warnings", []).append(
                f"Start-key mismatch: {(~merged['_merge'].eq('both')).sum()} rows were not present in both segment tables."
            )
        both = merged.loc[merged["_merge"].eq("both")].copy()
        old_valid = both.baseline_valid.fillna(False)
        new_valid = both.endpoint_valid.fillna(False)
        common = both.loc[old_valid & new_valid].copy()
        old_out = common.baseline_label.eq("OUT")
        new_out = common.endpoint_label.eq("OUT_AT_DAY7")
        confusion = pd.crosstab(old_out.map({False: "first_inside", True: "first_OUT"}),
                                new_out.map({False: "day7_inside", True: "day7_OUT"}))
        confusion.to_csv(a.output_dir / "first_exit_vs_endpoint_confusion.csv", encoding="utf-8-sig")
        summary["old_first_exit_audit"] = {
            "matched_daily_starts": len(both),
            "old_first_exit_valid_segments": int(old_valid.sum()),
            "endpoint_valid_segments": int(new_valid.sum()),
            "valid_in_both": int((old_valid & new_valid).sum()),
            "old_valid_but_endpoint_invalid": int((old_valid & ~new_valid).sum()),
            "endpoint_valid_but_old_invalid": int((new_valid & ~old_valid).sum()),
            "old_first_exit_OUT_on_common_sample": int(old_out.sum()),
            "day7_OUT_on_common_sample": int(new_out.sum()),
            "old_OUT_but_day7_inside_on_common_sample": int((old_out & ~new_out).sum()),
            "old_inside_but_day7_OUT_on_common_sample": int((~old_out & new_out).sum()),
            "expectation": "Endpoint-valid should normally be a subset of old first-exit-valid under the same daily-start and conservative quality rules.",
        }

    if not a.no_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        means = [summary["rates_on_same_endpoint_valid_sample"][k]
                 for k in ["ever_exit", "outside_at_day7", "returned_by_day7"]]
        labels = ["Ever exited\nwithin 7 days", "Outside\nat day 7", "Exited then back\ninside by day 7"]
        intervals = summary["drifter_bootstrap_95_percentile"]
        lower = [means[i] - intervals[k]["lower"] for i, k in enumerate(["ever_exit", "outside_at_day7", "returned_by_day7"])]
        upper = [intervals[k]["upper"] - means[i] for i, k in enumerate(["ever_exit", "outside_at_day7", "returned_by_day7"])]
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.bar(labels, means, yerr=np.array([lower, upper]), capsize=4)
        ax.set_ylabel("Fraction of endpoint-valid segments")
        ax.set_ylim(0, max(means + [0.01]) * 1.35)
        ax.set_title("First-exit versus day-seven endpoint outcomes")
        ax.grid(axis="y", alpha=.2)
        fig.tight_layout()
        fig.savefig(a.output_dir / "first_exit_vs_endpoint_overall.png", dpi=180)
        plt.close(fig)

    write_json(a.output_dir / "first_exit_vs_endpoint_summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
