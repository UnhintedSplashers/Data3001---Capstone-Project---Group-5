# -*- coding: utf-8 -*-
"""Read full cleaned GDP tracks and audit seven-day first-observed-exit records.

No download, no cache replacement, no transition-matrix fitting. Default
diagnostics compare all available daily starts with two calendar windows.
The conservative baseline requires exact hourly follow-up and drogue presence
until the first observed exit, or until the exact 168-hour endpoint if retained.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
from importlib import metadata
import json
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

R = {"west": 124.0, "east": 148.0, "south": 27.0, "north": 36.0}
BASE = Path(__file__).resolve().parent
HOUR_NS = 3_600_000_000_000
DAY_NS = 24 * HOUR_NS
LAG_NS = 168 * HOUR_NS


def safe_json(value):
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if np.isfinite(value) else None
    if hasattr(value, "item"):
        try:
            return safe_json(value.item())
        except (AttributeError, ValueError):
            pass
    return str(value)


def write_json(path, value):
    path.write_text(json.dumps(safe_json(value), ensure_ascii=False, indent=2,
                               allow_nan=False), encoding="utf-8")


def csv(frame, path):
    frame.to_csv(path, index=False, encoding="utf-8-sig")


def utc_times(series):
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError("Numeric timestamps require verified source units before conversion.")
    options = {"errors": "coerce", "utc": True}
    if int(pd.__version__.split(".")[0]) >= 2 and not pd.api.types.is_datetime64_any_dtype(series):
        options["format"] = "mixed"
    return pd.to_datetime(series, **options)


def resolve_data_dir(requested):
    if requested:
        path = Path(requested).expanduser()
        # Relative data paths refer to this script's folder, not terminal cwd.
        if not path.is_absolute():
            path = BASE / path
        return path.resolve()
    candidates = sorted((BASE / "outputs").glob("*/full_tracks_clean.pkl"))
    if len(candidates) == 1:
        return candidates[0].parent.resolve()
    if (BASE / "full_tracks_clean.pkl").is_file():
        return BASE
    raise ValueError("Use --data-dir to specify the directory containing full_tracks_clean.pkl and source_metadata.json. "
                     "Relative paths are resolved from the script directory.")


def new_folder(data_dir):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    for i in range(1000):
        path = data_dir / (f"first_exit_check_{stamp}" + (f"_{i}" if i else ""))
        try:
            path.mkdir()
            return path
        except FileExistsError:
            continue
    raise ValueError("Could not create a fresh results directory.")


def drogue_flags(source):
    attrs = source.get("variable_attributes", {}).get("drogue_status", {})
    values = attrs.get("flag_values", [])
    meanings = attrs.get("flag_meanings", [])
    if isinstance(values, str):
        values = re.split(r"[,\s]+", values.strip())
    if isinstance(meanings, str):
        meanings = re.split(r"[,\s]+", meanings.strip())
    if len(values) != len(meanings):
        raise ValueError("Drogue flag_values and flag_meanings differ in length. Inspect the source attributes.")
    mapping = {str(m).lower(): float(v) for v, m in zip(values, meanings)}
    if not {"drogued", "undrogued"}.issubset(mapping):
        raise ValueError("Source attributes do not identify the drogued and undrogued codes. Verify the flag definitions.")
    return mapping["drogued"], mapping["undrogued"]


def inside(lon, lat):
    return ((lon >= R["west"]) & (lon < R["east"]) &
            (lat >= R["south"]) & (lat < R["north"]))


def interval_count(prefix, start, end):
    # A prefix array includes a leading zero. Both endpoints are included.
    return prefix[end + 1] - prefix[start]


def classify_track(track, on_value=1.0, off_value=0.0):
    """Vectorised daily-start checks for ONE sorted drifter trajectory."""
    n = len(track)
    # pandas 3 may store datetime values at a different resolution. Explicitly
    # convert to ns before integer arithmetic to avoid unit-dependent matching.
    times = track["time"].dt.tz_convert("UTC").dt.tz_localize(None).to_numpy(dtype="datetime64[ns]").view("int64")
    lon = pd.to_numeric(track["lon"], errors="coerce").to_numpy(dtype=float)
    lat = pd.to_numeric(track["lat"], errors="coerce").to_numpy(dtype=float)
    valid_position = np.isfinite(lon) & np.isfinite(lat) & (abs(lon) <= 180) & (abs(lat) <= 90)
    in_r = valid_position & inside(lon, lat)
    starts = np.flatnonzero(in_r)
    if not len(starts):
        return None, {"records": n, "non_hourly_intervals": int((np.diff(times) != HOUR_NS).sum()),
                      "invalid_positions": int((~valid_position).sum())}
    days = times[starts] // DAY_NS
    starts = starts[np.r_[True, days[1:] != days[:-1]]]
    targets = times[starts] + LAG_NS

    # Find the first subsequent observed position outside R in O(n) time.
    outside_index = np.where(valid_position & ~in_r, np.arange(n), n)
    next_outside = np.minimum.accumulate(outside_index[::-1])[::-1]
    first_out = next_outside[starts]
    out_safe = np.minimum(first_out, n - 1)
    observed_out = (first_out < n) & (times[out_safe] <= targets)
    endpoint = np.searchsorted(times, targets, side="left")
    end_safe = np.minimum(endpoint, n - 1)
    exact_endpoint = (endpoint < n) & (times[end_safe] == targets)
    endpoint_in_r = exact_endpoint & in_r[end_safe]
    last_in_window = np.searchsorted(times, targets, side="right") - 1
    assessment = np.where(observed_out, out_safe, np.where(exact_endpoint, end_safe, last_in_window))

    # The gap immediately BEFORE the start must not exclude the new segment.
    gap_prefix = np.cumsum(np.r_[0, (np.diff(times) != HOUR_NS).astype(np.int64)])
    gap_count = gap_prefix[assessment] - gap_prefix[starts]
    invalid_prefix = np.r_[0, np.cumsum(~valid_position)]
    invalid_count = interval_count(invalid_prefix, starts, assessment)
    continuous = (gap_count == 0) & (invalid_count == 0)

    on = track["drogue_status"].eq(on_value).fillna(False).to_numpy(dtype=bool)
    off = track["drogue_status"].eq(off_value).fillna(False).to_numpy(dtype=bool)
    unknown = ~(on | off)
    off_count = interval_count(np.r_[0, np.cumsum(off)], starts, assessment)
    unknown_count = interval_count(np.r_[0, np.cumsum(unknown)], starts, assessment)
    drogue_ok = (off_count == 0) & (unknown_count == 0)

    outcome = np.full(len(starts), "censored", dtype=object)
    outcome[observed_out & continuous] = "OUT"
    outcome[~observed_out & endpoint_in_r & continuous] = "inside"
    reason = np.full(len(starts), "exact_day7_endpoint_missing", dtype=object)
    reason[observed_out & continuous] = "observed_exit_with_hourly_followup"
    reason[~observed_out & endpoint_in_r & continuous] = "complete_hourly_day7_destination"
    reason[invalid_count > 0] = "invalid_position_in_required_followup"
    reason[gap_count > 0] = "non_hourly_gap_in_required_followup"
    tracking_valid = outcome != "censored"
    baseline_valid = tracking_valid & drogue_ok
    baseline_label = outcome.copy()
    baseline_label[tracking_valid & ~drogue_ok] = "excluded_drogue"

    exit_times = np.full(len(starts), np.datetime64("NaT"), dtype="datetime64[ns]")
    exit_times[observed_out] = times[out_safe[observed_out]].astype("datetime64[ns]")
    result = pd.DataFrame({
        "id": track["id"].iloc[0],
        "start_time": pd.to_datetime(times[starts], unit="ns", utc=True),
        "target_time": pd.to_datetime(targets, unit="ns", utc=True),
        "start_lon": lon[starts], "start_lat": lat[starts],
        "first_observed_out_time": pd.to_datetime(exit_times, utc=True),
        "assessment_end_time": pd.to_datetime(times[assessment], unit="ns", utc=True),
        "observed_outside_within_7d": observed_out,
        "has_exact_day7_endpoint": exact_endpoint,
        "day7_endpoint_inside_R": endpoint_in_r,
        "day7_lon": np.where(exact_endpoint, lon[end_safe], np.nan),
        "day7_lat": np.where(exact_endpoint, lat[end_safe], np.nan),
        "outcome_before_drogue_filter": outcome,
        "observation_reason": reason,
        "non_hourly_intervals_to_assessment": gap_count,
        "invalid_positions_to_assessment": invalid_count,
        "undrogued_observations_to_assessment": off_count,
        "unknown_drogue_observations_to_assessment": unknown_count,
        "drogue_present_at_all_required_observations": drogue_ok,
        "tracking_valid": tracking_valid,
        "baseline_valid": baseline_valid,
        "baseline_label": baseline_label,
    })
    return result, {"records": n, "non_hourly_intervals": int((np.diff(times) != HOUR_NS).sum()),
                    "invalid_positions": int((~valid_position).sum())}


def support_table(segments, degree):
    lon_edges = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
    lat_edges = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
    nx, ny = len(lon_edges) - 1, len(lat_edges) - 1
    b = segments[["id", "start_lon", "start_lat"]].copy()
    b["ix"] = np.searchsorted(lon_edges, b["start_lon"], side="right") - 1
    b["iy"] = np.searchsorted(lat_edges, b["start_lat"], side="right") - 1
    index = pd.MultiIndex.from_product([range(ny), range(nx)], names=["iy", "ix"])
    grouped = b.groupby(["iy", "ix"]).agg(valid_segments=("id", "size"), contributing_ids=("id", "nunique"))
    table = grouped.reindex(index, fill_value=0).reset_index()
    table["west"] = lon_edges[table["ix"]]
    table["east"] = lon_edges[table["ix"] + 1]
    table["south"] = lat_edges[table["iy"]]
    table["north"] = lat_edges[table["iy"] + 1]
    info = {"longitude_edges": lon_edges.tolist(), "latitude_edges": lat_edges.tolist(),
            "total_possible_cells": len(table), "cells_with_valid_segments": int(table["valid_segments"].gt(0).sum()),
            "cells_with_at_least_20_contributing_ids": int(table["contributing_ids"].ge(20).sum()),
            "maximum_contributing_ids_in_a_cell": int(table["contributing_ids"].max()),
            "split": "pooled feasibility diagnostic; no training/validation/test selection",
            "support_threshold_20_is_diagnostic_only": True}
    return table, info


def summarise_window(segments, name, start, end, out):
    chosen = segments
    if start is not None:
        chosen = chosen.loc[chosen["start_time"].ge(start)]
    if end is not None:
        chosen = chosen.loc[chosen["start_time"].lt(end)]
    daily_starts_in_window = len(chosen)
    # For a fixed calendar window, keep the nominal seven-day horizon inside
    # that window. This rule does not depend on whether an early exit occurred.
    if end is not None:
        chosen = chosen.loc[chosen["target_time"].lt(end)]
    valid = chosen.loc[chosen["baseline_valid"]]
    tracking = chosen.loc[chosen["tracking_valid"]]
    info = {
        "start_utc_inclusive": str(start) if start is not None else None,
        "end_utc_exclusive": str(end) if end is not None else None,
        "daily_starts_in_start_window": daily_starts_in_window,
        "starts_removed_for_nominal_horizon_past_window_end": daily_starts_in_window - len(chosen),
        "eligible_daily_starts": len(chosen), "distinct_starting_ids": int(chosen["id"].nunique()),
        "tracking_valid_before_drogue_filter": len(tracking),
        "censored_by_observation_rule": int((~chosen["tracking_valid"]).sum()),
        "baseline_valid_segments": len(valid), "baseline_contributing_ids": int(valid["id"].nunique()),
        "baseline_inside_segments": int(valid["baseline_label"].eq("inside").sum()),
        "baseline_OUT_segments": int(valid["baseline_label"].eq("OUT").sum()),
        "tracking_valid_excluded_by_drogue": int((chosen["tracking_valid"] & ~chosen["baseline_valid"]).sum()),
        "known_early_OUT_retained_without_day7_endpoint": int((valid["baseline_label"].eq("OUT") & ~valid["has_exact_day7_endpoint"]).sum()),
        "OUT_despite_inside_day7_endpoint": int((valid["baseline_label"].eq("OUT") & valid["day7_endpoint_inside_R"]).sum()),
        "baseline_label_counts": chosen["baseline_label"].value_counts().to_dict(),
        "censoring_reasons": chosen.loc[~chosen["tracking_valid"], "observation_reason"].value_counts().to_dict(),
        "drogue_excluded_with_unknown_status": int((tracking["unknown_drogue_observations_to_assessment"] > 0).sum()),
        "drogue_excluded_with_undrogued_status": int((tracking["undrogued_observations_to_assessment"] > 0).sum()),
        "baseline_valid_start_time_min": str(valid["start_time"].min()) if len(valid) else None,
        "baseline_valid_start_time_max": str(valid["start_time"].max()) if len(valid) else None,
        "note": "These are pooled diagnostic counts, not a fitted transition operator or evaluation result."
    }
    info["grid_support"] = {}
    grids = []
    for degree in [1, 2]:
        table, grid_info = support_table(valid, degree)
        csv(table, out / f"{name}_baseline_support_{degree}deg.csv")
        info["grid_support"][str(degree)] = grid_info
        grids.append(table)
    annual = chosen.assign(year=chosen["start_time"].dt.year).groupby("year").agg(
        eligible_starts=("id", "size"), starting_ids=("id", "nunique"),
        tracking_valid_segments=("tracking_valid", "sum"), baseline_valid_segments=("baseline_valid", "sum"))
    ids = valid.assign(year=valid["start_time"].dt.year).groupby("year")["id"].nunique()
    annual["baseline_contributing_ids"] = ids.reindex(annual.index, fill_value=0)
    annual = annual.reset_index()
    csv(annual, out / f"{name}_annual_segment_counts.csv")
    info["annual_segment_counts"] = annual.to_dict(orient="records")
    return info, grids


def plot_support(grids, name, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    vmax = max(1, max(int(g["contributing_ids"].max()) for g in grids))
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.5), constrained_layout=True)
    for ax, degree, grid in zip(axes, [1, 2], grids):
        lon_edges = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
        lat_edges = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
        values = grid["contributing_ids"].to_numpy(dtype=float).reshape(len(lat_edges)-1, len(lon_edges)-1)
        values[values == 0] = np.nan
        mesh = ax.pcolormesh(lon_edges, lat_edges, values, shading="flat", cmap="viridis", norm=Normalize(0, vmax))
        ax.set(xlabel="Longitude (E)", ylabel="Latitude (N)", title=f"{degree} degree grid")
        ax.set_aspect(1 / np.cos(np.deg2rad(31.5)))
    fig.colorbar(mesh, ax=axes, shrink=.7, label="Distinct contributing drifters")
    fig.suptitle(name + ": hourly follow-up and drogue-filtered first-exit support", fontsize=11)
    fig.supxlabel("Shared colour scale. White = no valid segments; no land mask. Pooled feasibility diagnostic.", fontsize=9)
    fig.savefig(out / f"{name}_baseline_support.png", dpi=160)
    plt.close(fig)


def write_report(out, summary, segments=None):
    write_json(out / "first_exit_summary.json", summary)
    text = json.dumps(safe_json(summary), ensure_ascii=False, indent=2)
    blocks = ["<h1>DATA3001 seven-day first observed exit and drogue audit</h1>",
              "<p>These diagnostics describe sample feasibility before matrix fitting or split-based evaluation.</p>"]
    if summary.get("error"):
        blocks.append("<h2>Incomplete</h2><pre>" + html.escape(summary["error"]) + "</pre>")
    for name, info in summary.get("windows", {}).items():
        headline = {k: v for k, v in info.items() if k not in ["annual_segment_counts", "grid_support"]}
        blocks.extend([f"<h2>{html.escape(name)}</h2><pre>{html.escape(json.dumps(safe_json(headline), ensure_ascii=False, indent=2))}</pre>",
                       f"<img src='{name}_baseline_support.png' alt='1 and 2 degree support comparison'>" if (out / f"{name}_baseline_support.png").exists() else ""])
    if segments is not None:
        blocks.append("<h2>First 100 candidate segments</h2><div class='scroll'>" + segments.head(100).to_html(index=False, border=0) + "</div>")
    blocks.append("<h2>Summary, rules and metadata</h2><pre>" + html.escape(text) + "</pre>")
    page = """<!doctype html><html lang='zh-CN'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>DATA3001 first-exit audit</title><style>body{font:16px/1.65 'Segoe UI','Microsoft YaHei',sans-serif;max-width:1200px;margin:24px auto;padding:0 20px;color:#203040}
h1,h2{color:#184c76}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f8;padding:16px}img{max-width:100%}.scroll{overflow:auto;max-height:550px}
table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #dce3ea;padding:6px;white-space:nowrap}th{background:#e8eff5;position:sticky;top:0}</style>""" + "\n".join(blocks) + "</html>"
    (out / "first_exit_report.html").write_text(page, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Check seven-day first-exit and drogue feasibility on 1- and 2-degree GDP grids.")
    parser.add_argument("--data-dir", help="Data directory. Relative paths are resolved from the script directory.")
    parser.add_argument("--no-plots", action="store_true", help="Generate statistics and HTML only, skipping PNG output")
    parser.add_argument("--start-date", help="Inclusive start of the additional window (UTC YYYY-MM-DD)")
    parser.add_argument("--end-date", help="Exclusive end of the additional window (UTC YYYY-MM-DD)")
    args = parser.parse_args()
    summary = {"run_at_utc": datetime.now(timezone.utc).isoformat(), "region": R,
               "python_executable": sys.executable, "package_versions": {}, "windows": {}, "warnings": [],
               "rules": {
                   "lag_hours": 168, "daily_start": "first valid in-R observation per drifter per UTC day, chosen before drogue filtering",
                   "region_edges": "west/south inclusive; east/north exclusive",
                   "observation_rule": "exact hourly timestamps and valid positions from start through first observed exit, or through exact day-seven endpoint",
                   "OUT": "first observed outside location within 168h; absorbing, even if the drifter later returns",
                   "gaps": "conservative: a non-hourly interval before the required outcome causes censoring; no gap interpolation",
                   "drogue_rule": "present at every required observation until exit or retained day-seven endpoint; unknown/off excluded",
                   "early_exit": "a valid early OUT does not require a day-seven endpoint or drogue presence after that exit",
                   "fixed_window": "start within window and nominal target strictly before exclusive end, applied independently of outcome",
                   "interpretation": "first observed exit at hourly resolution; sub-hour exit/re-entry cannot be ruled out; overlapping segments are dependent",
                   "no_model_evaluation": "pooled support counts only; grid/threshold must later be selected using training and validation"
               }}
    for pkg in ["pandas", "numpy", "matplotlib"]:
        try:
            summary["package_versions"][pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            summary["package_versions"][pkg] = "not installed"
    out = None
    try:
        data_dir = resolve_data_dir(args.data_dir)
        if not data_dir.is_dir():
            raise ValueError(f"Data directory not found: {data_dir}")
        out = new_folder(data_dir)
        summary["data_directory"] = str(data_dir)
        print("Data directory:", data_dir, flush=True)
        print("New output directory:", out, flush=True)
        source = json.loads((data_dir / "source_metadata.json").read_text(encoding="utf-8-sig"))
        if source.get("region") != R:
            raise ValueError("The region in source_metadata.json differs from the study region.")
        on_value, off_value = drogue_flags(source)
        summary["source"] = source
        summary["drogue_codes"] = {"drogued": on_value, "undrogued": off_value}
        path = data_dir / "full_tracks_clean.pkl"
        print("[1/3] Reading cleaned tracks (approximately 530 MB) and checking timestamps and fields...", flush=True)
        raw = pd.read_pickle(path)
        if not isinstance(raw, pd.DataFrame):
            raise ValueError("Expected a pandas DataFrame in the cleaned tracks cache.")
        required = ["id", "time", "lon", "lat", "drogue_status"]
        missing = [key for key in required if key not in raw]
        if missing:
            raise ValueError(f"Missing full-track fields: {missing}")
        summary["full_cache_schema"] = {str(k): str(v) for k, v in raw.dtypes.items()}
        clean = raw[required].copy()
        del raw
        clean["time"] = utc_times(clean["time"])
        if clean["id"].isna().any() or clean["time"].isna().any():
            raise ValueError("Invalid ID/time keys in the full tracks. Correct the cache before evaluating continuity.")
        if clean.duplicated(["id", "time"]).any():
            raise ValueError("Duplicate ID/time keys found. Resolve the conflicting observations before proceeding.")
        clean = clean.sort_values(["id", "time"])
        in_r = inside(pd.to_numeric(clean["lon"], errors="coerce"), pd.to_numeric(clean["lat"], errors="coerce"))
        summary["full_cache_audit"] = {"rows": len(clean), "drifters": int(clean["id"].nunique()),
            "time_min_utc": str(clean["time"].min()), "time_max_utc": str(clean["time"].max()),
            "in_R_observations": int(in_r.sum()), "in_R_distinct_ids": int(clean.loc[in_r, "id"].nunique()),
            "non_hourly_intervals": 0, "invalid_positions": 0}
        ready_path = data_dir / "processing_complete.json"
        if ready_path.exists():
            ready = json.loads(ready_path.read_text(encoding="utf-8-sig"))
            if ready.get("region") != R or ready.get("regional_obs") != int(in_r.sum()) or ready.get("regional_drifters") != int(clean.loc[in_r, "id"].nunique()):
                raise ValueError("Full-track counts differ from processing_complete.json. Check that the files belong to the same run.")

        print("[2/3] Checking daily starts, first exits, hourly coverage and drogue status...", flush=True)
        parts = []
        for i, (_, track) in enumerate(clean.groupby("id", sort=False), start=1):
            records, audit = classify_track(track, on_value, off_value)
            if records is not None:
                parts.append(records)
            summary["full_cache_audit"]["non_hourly_intervals"] += audit["non_hourly_intervals"]
            summary["full_cache_audit"]["invalid_positions"] += audit["invalid_positions"]
            if i % 50 == 0:
                print(f"Checked {i} drifters...", flush=True)
        del clean
        if not parts:
            raise ValueError("No eligible in-region daily starts.")
        segments = pd.concat(parts, ignore_index=True)
        del parts
        segments.to_pickle(out / "first_exit_segments.pkl")
        csv(segments.head(100), out / "first_exit_segments_preview_100.csv")
        summary["all_daily_start_records"] = len(segments)
        windows = [("all_available", None, None),
                   ("2019_2022_partial", pd.Timestamp("2019-01-01", tz="UTC"), pd.Timestamp("2023-01-01", tz="UTC")),
                   ("2018_2021", pd.Timestamp("2018-01-01", tz="UTC"), pd.Timestamp("2022-01-01", tz="UTC"))]
        if args.start_date or args.end_date:
            start = pd.Timestamp(args.start_date, tz="UTC") if args.start_date else None
            end = pd.Timestamp(args.end_date, tz="UTC") if args.end_date else None
            if start is not None and end is not None and start >= end:
                raise ValueError("The custom start date must precede the end date.")
            windows.append(("custom_window", start, end))
        print("[3/3] Summarising candidate windows and computing statistics for both grids...", flush=True)
        for name, start, end in windows:
            info, grids = summarise_window(segments, name, start, end, out)
            summary["windows"][name] = info
            if not args.no_plots:
                try:
                    plot_support(grids, name, out)
                except Exception as exc:
                    summary["warnings"].append(f"Could not generate the {name} PNG. Statistics were saved. Details: {exc}")
        summary["completed"] = True
        write_report(out, summary, segments)
        print("\nComplete. Open:", out / "first_exit_report.html", flush=True)
        print("Summary file:", out / "first_exit_summary.json", flush=True)
        for name, info in summary["windows"].items():
            print(name, "valid drogued segments:", info["baseline_valid_segments"],
                  "contributing drifters:", info["baseline_contributing_ids"], flush=True)
        return 0
    except Exception as exc:
        summary["completed"] = False
        summary["error"] = f"{type(exc).__name__}: {exc}"
        if out is not None:
            write_report(out, summary)
            print("Diagnostic file:", out / "first_exit_summary.json", file=sys.stderr, flush=True)
        print("Incomplete:", summary["error"], file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
