# -*- coding: utf-8 -*-
"""Build rigorous twenty-eight-day endpoint segments from the cleaned GDP full tracks.

This is the endpoint-based companion to the original first-exit diagnostic.
It keeps the same daily start rule, but the primary outcome is the exact
position 672 hours after the start:

- inside: the day-twenty-eight endpoint is inside R;
- OUT_AT_DAY28: the day-twenty-eight endpoint is outside R;
- censored: an exact/continuous valid endpoint cannot be established;
- excluded_drogue: tracking is valid but the drogue is not attached for the
  whole required 672-hour follow-up.

Intermediate exits do NOT change the endpoint label. They are retained as
secondary diagnostics through observed_outside_within_28d and returned_by_day28.
The original cache and old first-exit outputs are never overwritten.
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
LAG_HOURS = 672
LAG_NS = LAG_HOURS * HOUR_NS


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


def write_json(path: Path, value):
    path.write_text(json.dumps(safe_json(value), ensure_ascii=False, indent=2,
                               allow_nan=False), encoding="utf-8")


def save_csv(frame: pd.DataFrame, path: Path):
    frame.to_csv(path, index=False, encoding="utf-8-sig")


def utc_times(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError("time is numeric; verify the source unit before converting it.")
    options = {"errors": "coerce", "utc": True}
    if int(pd.__version__.split(".")[0]) >= 2 and not pd.api.types.is_datetime64_any_dtype(series):
        options["format"] = "mixed"
    return pd.to_datetime(series, **options)


def resolve_data_dir(requested: str | None) -> Path:
    if requested:
        path = Path(requested).expanduser()
        if not path.is_absolute():
            path = BASE / path
        return path.resolve()
    candidates = sorted((BASE / "outputs").glob("*/full_tracks_clean.pkl"))
    if len(candidates) == 1:
        return candidates[0].parent.resolve()
    if (BASE / "full_tracks_clean.pkl").is_file():
        return BASE
    raise ValueError(
        "Use --data-dir to specify the folder containing full_tracks_clean.pkl "
        "and source_metadata.json."
    )


def make_output_dir(data_dir: Path, requested: str | None) -> Path:
    if requested:
        out = Path(requested).expanduser()
        if not out.is_absolute():
            out = (BASE / out).resolve()
        if out.exists() and any(out.iterdir()):
            raise ValueError("Use a new empty --output-dir; existing results are not overwritten.")
        out.mkdir(parents=True, exist_ok=True)
        return out
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    for i in range(1000):
        out = data_dir / (f"endpoint_check_{stamp}" + (f"_{i}" if i else ""))
        try:
            out.mkdir()
            return out
        except FileExistsError:
            continue
    raise ValueError("Could not create a new endpoint result folder.")


def drogue_flags(source: dict) -> tuple[float, float]:
    attrs = source.get("variable_attributes", {}).get("drogue_status", {})
    values = attrs.get("flag_values", [])
    meanings = attrs.get("flag_meanings", [])
    if isinstance(values, str):
        values = re.split(r"[,\s]+", values.strip())
    if isinstance(meanings, str):
        meanings = re.split(r"[,\s]+", meanings.strip())
    if len(values) != len(meanings):
        raise ValueError("drogue flag_values and flag_meanings do not match.")
    mapping = {str(m).lower(): float(v) for v, m in zip(values, meanings)}
    if not {"drogued", "undrogued"}.issubset(mapping):
        raise ValueError("Source metadata does not explicitly identify drogued/undrogued codes.")
    return mapping["drogued"], mapping["undrogued"]


def in_region(lon, lat):
    return ((lon >= R["west"]) & (lon < R["east"]) &
            (lat >= R["south"]) & (lat < R["north"]))


def interval_count(prefix: np.ndarray, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    """Count boolean events on inclusive [start, end] intervals."""
    return prefix[end + 1] - prefix[start]


def classify_track(track: pd.DataFrame, on_value: float, off_value: float):
    """Create endpoint records for one sorted drifter trajectory."""
    n = len(track)
    times = (track["time"].dt.tz_convert("UTC").dt.tz_localize(None)
             .to_numpy(dtype="datetime64[ns]").view("int64"))
    lon = pd.to_numeric(track["lon"], errors="coerce").to_numpy(float)
    lat = pd.to_numeric(track["lat"], errors="coerce").to_numpy(float)
    valid_position = np.isfinite(lon) & np.isfinite(lat) & (np.abs(lon) <= 180) & (np.abs(lat) <= 90)
    in_r = valid_position & in_region(lon, lat)

    starts = np.flatnonzero(in_r)
    if not len(starts):
        return None, {
            "records": n,
            "non_hourly_intervals": int((np.diff(times) != HOUR_NS).sum()),
            "invalid_positions": int((~valid_position).sum()),
        }
    days = times[starts] // DAY_NS
    starts = starts[np.r_[True, days[1:] != days[:-1]]]
    targets = times[starts] + LAG_NS

    endpoint = np.searchsorted(times, targets, side="left")
    end_safe = np.minimum(endpoint, n - 1)
    exact_endpoint = (endpoint < n) & (times[end_safe] == targets)
    endpoint_inside = exact_endpoint & in_r[end_safe]

    # First observed exit remains useful as a secondary diagnostic, but it does
    # not define the endpoint outcome.
    outside_index = np.where(valid_position & ~in_r, np.arange(n), n)
    next_outside = np.minimum.accumulate(outside_index[::-1])[::-1]
    first_out = next_outside[starts]
    out_safe = np.minimum(first_out, n - 1)
    observed_out = (first_out < n) & (times[out_safe] <= targets)

    # Quality is assessed through the exact 672-hour endpoint.  A segment that
    # exits early is not allowed to stop quality checking at the boundary.
    gap_prefix = np.cumsum(np.r_[0, (np.diff(times) != HOUR_NS).astype(np.int64)])
    gap_count = np.zeros(len(starts), dtype=np.int64)
    exact_idx = np.flatnonzero(exact_endpoint)
    if len(exact_idx):
        gap_count[exact_idx] = gap_prefix[end_safe[exact_idx]] - gap_prefix[starts[exact_idx]]

    invalid_prefix = np.r_[0, np.cumsum(~valid_position)]
    invalid_count = np.zeros(len(starts), dtype=np.int64)
    if len(exact_idx):
        invalid_count[exact_idx] = interval_count(invalid_prefix, starts[exact_idx], end_safe[exact_idx])

    on = track["drogue_status"].eq(on_value).fillna(False).to_numpy(bool)
    off = track["drogue_status"].eq(off_value).fillna(False).to_numpy(bool)
    unknown = ~(on | off)
    off_prefix = np.r_[0, np.cumsum(off)]
    unknown_prefix = np.r_[0, np.cumsum(unknown)]
    off_count = np.zeros(len(starts), dtype=np.int64)
    unknown_count = np.zeros(len(starts), dtype=np.int64)
    if len(exact_idx):
        off_count[exact_idx] = interval_count(off_prefix, starts[exact_idx], end_safe[exact_idx])
        unknown_count[exact_idx] = interval_count(unknown_prefix, starts[exact_idx], end_safe[exact_idx])

    tracking_valid = exact_endpoint & (gap_count == 0) & (invalid_count == 0)
    drogue_ok = exact_endpoint & (off_count == 0) & (unknown_count == 0)
    endpoint_valid = tracking_valid & drogue_ok

    before_drogue = np.full(len(starts), "censored", dtype=object)
    before_drogue[tracking_valid & endpoint_inside] = "inside"
    before_drogue[tracking_valid & ~endpoint_inside] = "OUT_AT_DAY28"
    endpoint_label = before_drogue.copy()
    endpoint_label[tracking_valid & ~drogue_ok] = "excluded_drogue"

    reason = np.full(len(starts), "exact_day28_endpoint_missing", dtype=object)
    reason[exact_endpoint] = "complete_exact_day28_endpoint"
    reason[exact_endpoint & (invalid_count > 0)] = "invalid_position_in_672h_followup"
    reason[exact_endpoint & (gap_count > 0)] = "non_hourly_gap_in_672h_followup"
    reason[tracking_valid & ~drogue_ok] = "drogue_not_attached_through_day28"
    reason[endpoint_valid] = "valid_day28_endpoint"

    exit_times = np.full(len(starts), np.datetime64("NaT"), dtype="datetime64[ns]")
    exit_times[observed_out] = times[out_safe[observed_out]].astype("datetime64[ns]")

    returned_by_day28 = endpoint_valid & observed_out & endpoint_inside
    stayed_inside_entire_28d = endpoint_valid & ~observed_out & endpoint_inside
    outside_at_day28 = endpoint_valid & ~endpoint_inside
    # A fully observed outside endpoint must imply that an outside observation
    # occurred within the twenty-eight-day window (possibly exactly at hour 672).
    if np.any(outside_at_day28 & ~observed_out):
        raise AssertionError("A valid outside endpoint was not captured by the first-exit audit.")

    result = pd.DataFrame({
        "id": track["id"].iloc[0],
        "start_time": pd.to_datetime(times[starts], unit="ns", utc=True),
        "target_time": pd.to_datetime(targets, unit="ns", utc=True),
        "start_lon": lon[starts],
        "start_lat": lat[starts],
        "has_exact_day28_endpoint": exact_endpoint,
        "day28_lon": np.where(exact_endpoint, lon[end_safe], np.nan),
        "day28_lat": np.where(exact_endpoint, lat[end_safe], np.nan),
        "day28_endpoint_inside_R": endpoint_inside,
        "observed_outside_within_28d": observed_out,
        "first_observed_out_time": pd.to_datetime(exit_times, utc=True),
        "returned_by_day28": returned_by_day28,
        "stayed_inside_entire_28d": stayed_inside_entire_28d,
        "outside_at_day28": outside_at_day28,
        "non_hourly_intervals_to_day28": gap_count,
        "invalid_positions_to_day28": invalid_count,
        "undrogued_observations_to_day28": off_count,
        "unknown_drogue_observations_to_day28": unknown_count,
        "drogue_present_through_day28": drogue_ok,
        "tracking_valid": tracking_valid,
        "endpoint_valid": endpoint_valid,
        "endpoint_label_before_drogue": before_drogue,
        "endpoint_label": endpoint_label,
        "observation_reason": reason,
    })
    return result, {
        "records": n,
        "non_hourly_intervals": int((np.diff(times) != HOUR_NS).sum()),
        "invalid_positions": int((~valid_position).sum()),
    }


def support_table(valid_segments: pd.DataFrame, degree: float):
    lon_edges = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
    lat_edges = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
    nx, ny = len(lon_edges) - 1, len(lat_edges) - 1
    b = valid_segments[["id", "start_lon", "start_lat"]].copy()
    b["ix"] = np.searchsorted(lon_edges, b["start_lon"], side="right") - 1
    b["iy"] = np.searchsorted(lat_edges, b["start_lat"], side="right") - 1
    index = pd.MultiIndex.from_product([range(ny), range(nx)], names=["iy", "ix"])
    grouped = b.groupby(["iy", "ix"]).agg(
        valid_segments=("id", "size"), contributing_ids=("id", "nunique")
    )
    table = grouped.reindex(index, fill_value=0).reset_index()
    table["west"] = lon_edges[table["ix"]]
    table["east"] = lon_edges[table["ix"] + 1]
    table["south"] = lat_edges[table["iy"]]
    table["north"] = lat_edges[table["iy"] + 1]
    info = {
        "longitude_edges": lon_edges.tolist(),
        "latitude_edges": lat_edges.tolist(),
        "total_possible_cells": len(table),
        "cells_with_valid_segments": int(table["valid_segments"].gt(0).sum()),
        "cells_with_at_least_20_contributing_ids": int(table["contributing_ids"].ge(20).sum()),
        "maximum_contributing_ids_in_a_cell": int(table["contributing_ids"].max()),
        "split": "pooled endpoint feasibility diagnostic; no train/validation/test selection",
        "support_threshold_20_is_diagnostic_only": True,
    }
    return table, info


def summarise_window(segments: pd.DataFrame, name: str, start, end, out: Path):
    chosen = segments
    if start is not None:
        chosen = chosen.loc[chosen["start_time"].ge(start)]
    if end is not None:
        chosen = chosen.loc[chosen["start_time"].lt(end)]
    daily_starts = len(chosen)
    if end is not None:
        chosen = chosen.loc[chosen["target_time"].lt(end)]
    valid = chosen.loc[chosen["endpoint_valid"]]
    tracking = chosen.loc[chosen["tracking_valid"]]

    endpoint_counts = valid["endpoint_label"].value_counts().to_dict()
    ever_exit = int(valid["observed_outside_within_28d"].sum())
    returned = int(valid["returned_by_day28"].sum())
    outside = int(valid["outside_at_day28"].sum())
    inside = int(valid["day28_endpoint_inside_R"].sum())
    info = {
        "start_utc_inclusive": str(start) if start is not None else None,
        "end_utc_exclusive": str(end) if end is not None else None,
        "daily_starts_in_start_window": daily_starts,
        "starts_removed_for_target_past_window_end": daily_starts - len(chosen),
        "eligible_daily_starts": len(chosen),
        "distinct_starting_ids": int(chosen["id"].nunique()),
        "tracking_valid_before_drogue": len(tracking),
        "censored_by_endpoint_observation_rule": int((~chosen["tracking_valid"]).sum()),
        "endpoint_valid_segments": len(valid),
        "endpoint_contributing_ids": int(valid["id"].nunique()),
        "day28_inside_segments": inside,
        "day28_OUT_segments": outside,
        "ever_observed_outside_within_28d_segments": ever_exit,
        "returned_by_day28_segments": returned,
        "stayed_inside_entire_28d_segments": int(valid["stayed_inside_entire_28d"].sum()),
        "day28_OUT_fraction": float(outside / len(valid)) if len(valid) else None,
        "ever_exit_fraction": float(ever_exit / len(valid)) if len(valid) else None,
        "returned_by_day28_fraction": float(returned / len(valid)) if len(valid) else None,
        "tracking_valid_excluded_by_drogue": int((chosen["tracking_valid"] & ~chosen["endpoint_valid"]).sum()),
        "endpoint_label_counts": endpoint_counts,
        "all_candidate_label_counts": chosen["endpoint_label"].value_counts().to_dict(),
        "censoring_and_exclusion_reasons": chosen.loc[~chosen["endpoint_valid"], "observation_reason"].value_counts().to_dict(),
        "endpoint_valid_start_time_min": str(valid["start_time"].min()) if len(valid) else None,
        "endpoint_valid_start_time_max": str(valid["start_time"].max()) if len(valid) else None,
        "note": "Endpoint results require the exact 672-hour endpoint plus continuous valid tracking and drogue presence through hour 672.",
    }
    # On the common fully followed sample, first-exit probability must be at
    # least as large as day-twenty-eight OUT probability; the difference is exactly
    # the share that exited but was back inside at day twenty-eight.
    if len(valid):
        if ever_exit < outside:
            raise AssertionError("Day-twenty-eight OUT count exceeds ever-exit count.")
        if ever_exit - outside != returned:
            raise AssertionError("Ever-exit minus day-twenty-eight OUT does not equal returned-by-day28 count.")

    info["grid_support"] = {}
    grids = []
    for degree in [1, 2]:
        table, grid_info = support_table(valid, degree)
        save_csv(table, out / f"{name}_endpoint_support_{degree}deg.csv")
        info["grid_support"][str(degree)] = grid_info
        grids.append(table)

    annual = chosen.assign(year=chosen["start_time"].dt.year).groupby("year").agg(
        eligible_starts=("id", "size"),
        starting_ids=("id", "nunique"),
        tracking_valid_segments=("tracking_valid", "sum"),
        endpoint_valid_segments=("endpoint_valid", "sum"),
    )
    ids = valid.assign(year=valid["start_time"].dt.year).groupby("year")["id"].nunique()
    annual["endpoint_contributing_ids"] = ids.reindex(annual.index, fill_value=0)
    annual = annual.reset_index()
    save_csv(annual, out / f"{name}_annual_endpoint_counts.csv")
    info["annual_endpoint_counts"] = annual.to_dict(orient="records")
    return info, grids


def plot_support(grids, name: str, out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize

    vmax = max(1, max(int(g["contributing_ids"].max()) for g in grids))
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.5), constrained_layout=True)
    for ax, degree, grid in zip(axes, [1, 2], grids):
        lon_edges = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
        lat_edges = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
        values = grid["contributing_ids"].to_numpy(float).reshape(len(lat_edges)-1, len(lon_edges)-1)
        values[values == 0] = np.nan
        mesh = ax.pcolormesh(lon_edges, lat_edges, values, shading="flat",
                             cmap="viridis", norm=Normalize(0, vmax))
        ax.set(xlabel="Longitude (E)", ylabel="Latitude (N)", title=f"{degree} degree grid")
        ax.set_aspect(1 / np.cos(np.deg2rad(31.5)))
    fig.colorbar(mesh, ax=axes, shrink=.7, label="Distinct drifters with valid twenty-eight-day endpoints")
    fig.suptitle(name + ": full 672-hour endpoint support", fontsize=11)
    fig.supxlabel("Shared scale. White = no valid segments; no land mask. Pooled feasibility diagnostic.", fontsize=9)
    fig.savefig(out / f"{name}_endpoint_support.png", dpi=160)
    plt.close(fig)


def write_report(out: Path, summary: dict, segments: pd.DataFrame | None = None):
    write_json(out / "endpoint_summary.json", summary)
    text = json.dumps(safe_json(summary), ensure_ascii=False, indent=2)
    blocks = [
        "<h1>DATA3001 twenty-eight-day endpoint diagnostic</h1>",
        "<p>The original cache is unchanged. OUT_AT_DAY28 means the exact 672-hour endpoint is outside R; intermediate departures are tracked separately.</p>",
    ]
    if summary.get("error"):
        blocks.append("<h2>Not completed</h2><pre>" + html.escape(summary["error"]) + "</pre>")
    for name, info in summary.get("windows", {}).items():
        headline = {k: v for k, v in info.items() if k not in ["annual_endpoint_counts", "grid_support"]}
        blocks.extend([
            f"<h2>{html.escape(name)}</h2><pre>{html.escape(json.dumps(safe_json(headline), ensure_ascii=False, indent=2))}</pre>",
            f"<img src='{name}_endpoint_support.png' alt='1 and 2 degree endpoint support'>"
            if (out / f"{name}_endpoint_support.png").exists() else "",
        ])
    if segments is not None:
        blocks.append("<h2>First 100 candidate segments</h2><div class='scroll'>" +
                      segments.head(100).to_html(index=False, border=0) + "</div>")
    blocks.append("<h2>Full rules and metadata</h2><pre>" + html.escape(text) + "</pre>")
    page = """<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>DATA3001 endpoint diagnostic</title><style>body{font:16px/1.6 Arial,sans-serif;max-width:1200px;margin:24px auto;padding:0 20px;color:#203040}
h1,h2{color:#184c76}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f8;padding:16px}img{max-width:100%}.scroll{overflow:auto;max-height:550px}
table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #dce3ea;padding:6px;white-space:nowrap}th{background:#e8eff5;position:sticky;top:0}</style>""" + "\n".join(blocks) + "</html>"
    (out / "endpoint_report.html").write_text(page, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", help="Folder containing full_tracks_clean.pkl and source_metadata.json")
    parser.add_argument("--output-dir", help="New empty result folder; default is created inside data-dir")
    parser.add_argument("--no-plots", action="store_true")
    parser.add_argument("--start-date", help="Optional extra UTC window start YYYY-MM-DD (inclusive)")
    parser.add_argument("--end-date", help="Optional extra UTC window end YYYY-MM-DD (exclusive)")
    args = parser.parse_args()

    summary = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "region": R,
        "python_executable": sys.executable,
        "package_versions": {},
        "windows": {},
        "warnings": [],
        "rules": {
            "analysis_target": "exact twenty-eight-day endpoint",
            "lag_hours": LAG_HOURS,
            "daily_start": "first valid in-R observation per drifter per UTC day, selected before drogue filtering",
            "region_edges": "west/south inclusive; east/north exclusive",
            "tracking_rule": "exact hourly timestamps and valid positions from start through the exact 672-hour endpoint",
            "OUT_AT_DAY28": "endpoint at exactly 672 hours lies outside R; intermediate exits do not change this label",
            "gaps": "conservative: any non-hourly interval in the full 672-hour follow-up causes censoring; no interpolation",
            "drogue_rule": "drogue present at every required observation through hour 672; unknown/off excluded",
            "secondary_first_exit": "ever-observed exit and return-by-day28 are recorded separately on endpoint-valid segments",
            "no_model_evaluation": "pooled support counts only; model fitting and validation occur in later scripts",
        },
    }
    for pkg in ["pandas", "numpy", "matplotlib"]:
        try:
            summary["package_versions"][pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            summary["package_versions"][pkg] = "not installed"

    out = None
    try:
        data_dir = resolve_data_dir(args.data_dir)
        if not data_dir.is_dir():
            raise ValueError(f"Data directory does not exist: {data_dir}")
        out = make_output_dir(data_dir, args.output_dir)
        summary["data_directory"] = str(data_dir)
        print("Data directory:", data_dir, flush=True)
        print("New endpoint result directory:", out, flush=True)

        source_path = data_dir / "source_metadata.json"
        source = json.loads(source_path.read_text(encoding="utf-8-sig"))
        if source.get("region") != R:
            raise ValueError("source_metadata.json region does not match the final study region.")
        on_value, off_value = drogue_flags(source)
        summary["source"] = source
        summary["drogue_codes"] = {"drogued": on_value, "undrogued": off_value}

        path = data_dir / "full_tracks_clean.pkl"
        print("[1/3] Reading full cleaned trajectories...", flush=True)
        raw = pd.read_pickle(path)
        if not isinstance(raw, pd.DataFrame):
            raise ValueError("full_tracks_clean.pkl is not a pandas DataFrame.")
        required = ["id", "time", "lon", "lat", "drogue_status"]
        missing = [name for name in required if name not in raw.columns]
        if missing:
            raise ValueError(f"Full-track cache is missing required columns: {missing}")
        clean = raw[required].copy()
        del raw
        clean["time"] = utc_times(clean["time"])
        if clean["id"].isna().any() or clean["time"].isna().any():
            raise ValueError("Full-track cache contains invalid ID/time values.")
        if clean.duplicated(["id", "time"]).any():
            raise ValueError("Duplicate ID/time records found; resolve them before endpoint modelling.")
        clean = clean.sort_values(["id", "time"])
        in_r = in_region(pd.to_numeric(clean["lon"], errors="coerce"),
                         pd.to_numeric(clean["lat"], errors="coerce"))
        summary["full_cache_audit"] = {
            "rows": len(clean),
            "drifters": int(clean["id"].nunique()),
            "time_min_utc": str(clean["time"].min()),
            "time_max_utc": str(clean["time"].max()),
            "in_R_observations": int(in_r.sum()),
            "in_R_distinct_ids": int(clean.loc[in_r, "id"].nunique()),
            "non_hourly_intervals": 0,
            "invalid_positions": 0,
        }
        ready_path = data_dir / "processing_complete.json"
        if ready_path.exists():
            ready = json.loads(ready_path.read_text(encoding="utf-8-sig"))
            if (ready.get("region") != R or ready.get("regional_obs") != int(in_r.sum()) or
                    ready.get("regional_drifters") != int(clean.loc[in_r, "id"].nunique())):
                raise ValueError("Full-track cache disagrees with processing_complete.json.")

        print("[2/3] Building exact twenty-eight-day endpoint segments...", flush=True)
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
            raise ValueError("No in-region daily starts were found.")
        segments = pd.concat(parts, ignore_index=True)
        del parts
        segments.to_pickle(out / "endpoint_segments.pkl")
        save_csv(segments.head(100), out / "endpoint_segments_preview_100.csv")
        summary["all_daily_start_records"] = len(segments)

        windows = [
            ("all_available", None, None),
            ("2019_2022_partial", pd.Timestamp("2019-01-01", tz="UTC"), pd.Timestamp("2023-01-01", tz="UTC")),
            ("2018_2021", pd.Timestamp("2018-01-01", tz="UTC"), pd.Timestamp("2022-01-01", tz="UTC")),
        ]
        if args.start_date or args.end_date:
            start = pd.Timestamp(args.start_date, tz="UTC") if args.start_date else None
            end = pd.Timestamp(args.end_date, tz="UTC") if args.end_date else None
            if start is not None and end is not None and start >= end:
                raise ValueError("Custom window start must be earlier than end.")
            windows.append(("custom_window", start, end))

        print("[3/3] Summarising endpoint support...", flush=True)
        for name, start, end in windows:
            info, grids = summarise_window(segments, name, start, end, out)
            summary["windows"][name] = info
            if not args.no_plots:
                try:
                    plot_support(grids, name, out)
                except Exception as exc:
                    summary["warnings"].append(f"{name} support plot failed: {exc}")
        summary["completed"] = True
        write_report(out, summary, segments)
        print("\nComplete. Open:", out / "endpoint_report.html", flush=True)
        print("Return these files for review:", out / "endpoint_summary.json", "and", out / "endpoint_segments.pkl", flush=True)
        headline = summary["windows"]["all_available"]
        print("Endpoint-valid segments:", headline["endpoint_valid_segments"],
              "; contributing drifters:", headline["endpoint_contributing_ids"], flush=True)
        print("Day-28 OUT:", headline["day28_OUT_segments"],
              "; exited then back inside by day 28:", headline["returned_by_day28_segments"], flush=True)
        return 0
    except Exception as exc:
        summary["completed"] = False
        summary["error"] = f"{type(exc).__name__}: {exc}"
        if out is not None:
            write_report(out, summary)
            print("Diagnostic file:", out / "endpoint_summary.json", file=sys.stderr, flush=True)
        print("Stopped:", summary["error"], file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
