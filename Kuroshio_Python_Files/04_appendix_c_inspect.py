# -*- coding: utf-8 -*-
"""Inspect the existing GDP pickle/JSON outputs without changing them.

Place this file beside 01_data_processing.py and run it in the same Python
environment. A small HTML report, JSON summary and CSV tables are written to
a NEW folder. This script does not estimate or validate first-exit transitions.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import html
from importlib import metadata
import json
import math
from pathlib import Path
import platform
import sys

R = {"west": 124.0, "east": 148.0, "south": 27.0, "north": 36.0}
BASE = Path(__file__).resolve().parent
pd = None
np = None


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "item"):
        try:
            return json_safe(value.item())
        except (ValueError, AttributeError):
            pass
    return str(value)


def write_json(path, value):
    path.write_text(json.dumps(json_safe(value), ensure_ascii=False, indent=2,
                               allow_nan=False), encoding="utf-8")


def environment():
    packages = {}
    for name in ["pandas", "numpy", "clouddrift", "matplotlib", "xarray"]:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = "not installed in this interpreter"
    return {"python_executable": sys.executable, "python_version": platform.python_version(),
            "platform": platform.platform(), "packages": packages}


def resolve_data_dir(requested):
    if requested:
        path = Path(requested).expanduser().resolve()
        if not path.is_dir():
            raise ValueError(f"Data folder does not exist: {path}")
        return path
    # Prefer the exact output directory used by the supplied original scripts.
    for path in [BASE, BASE / "outputs" / "kuroshio_124_148_27_36"]:
        if (path / "regional.pkl").is_file():
            return path.resolve()
    candidates = sorted({p.parent.resolve() for p in (BASE / "outputs").glob("*/regional.pkl")})
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        choices = "\n".join(str(p) for p in candidates)
        raise ValueError("Multiple data folders found. Select one with --data-dir:\n" + choices)
    raise ValueError("Could not find regional.pkl. Place this script beside 01_data_processing.py "
                     "or pass --data-dir \"folder containing regional.pkl\".")


def new_output_dir(data_dir):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    for index in range(1000):
        suffix = "" if index == 0 else f"_{index}"
        path = data_dir / f"appendix_c_check_{stamp}{suffix}"
        try:
            path.mkdir()
            return path
        except FileExistsError:
            continue
    raise ValueError("Could not create a fresh inspection directory.")


def read_existing_json(data_dir, summary):
    existing = {}
    for path in sorted(data_dir.glob("*.json")):
        try:
            existing[path.name] = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            summary["warnings"].append(f"Could not read {path.name}: {exc}")
    summary["existing_json"] = existing
    for name in ["source_metadata.json", "processing_complete.json"]:
        item = existing.get(name)
        region = item.get("region") if isinstance(item, dict) else None
        if region is not None and region != R:
            summary["warnings"].append(f"The region in {name} differs from {R}. Verify the source before updating the proposal.")
    source = existing.get("source_metadata.json", {})
    if not isinstance(source, dict):
        source = {}
    attrs = source.get("variable_attributes", {})
    if not isinstance(attrs, dict):
        attrs = {}
    summary["source_checks"] = {
        "recorded_accessed_at_utc": source.get("accessed_at_utc"),
        "recorded_clouddrift_version": source.get("clouddrift_version"),
        "dataset_attributes": source.get("dataset_attributes", {}),
        "drogue_variable_attributes": {k: v for k, v in attrs.items() if "drogue" in k.lower()},
        "velocity_variable_attributes": {k: attrs.get(k) for k in ["ve", "vn"]},
        "note": "Source details come from the cache. Distinguish the CloudDrift version, file modification date and GDP release."
    }
    script_info = {}
    roots = [BASE, data_dir.parent, data_dir.parent.parent]
    for name in ["01_data_processing.py", "02_eda.py", "03_seven_day_pairs.py", "kuroshio_common.py"]:
        for root in roots:
            path = root / name
            if path.is_file():
                raw = path.read_bytes()
                text = raw.decode("utf-8-sig", errors="replace")
                interesting = [line.strip() for line in text.splitlines() if any(
                    key in line for key in ["GRID_DEG =", "default_rng(", "rng.choice(",
                                            "continuous =", "required =", "optional ="])]
                script_info[name] = {"path": str(path.resolve()), "sha256": hashlib.sha256(raw).hexdigest(),
                                     "selected_settings_lines": interesting}
                break
    summary["local_scripts"] = script_info


def save_csv(frame, path):
    # UTF-8 BOM helps Excel on Windows recognise text correctly.
    frame.to_csv(path, index=False, encoding="utf-8-sig")


def load_frame(path):
    print(f"Reading {path.name}", flush=True)
    frame = pd.read_pickle(path)
    if not isinstance(frame, pd.DataFrame):
        raise ValueError(f"Expected a pandas DataFrame in {path.name}. Found {type(frame).__name__}.")
    return frame


def inside_region(lon, lat):
    return ((lon >= R["west"]) & (lon < R["east"]) &
            (lat >= R["south"]) & (lat < R["north"]))


def utc_times(series):
    # Numeric epochs require a documented unit; never guess ns/seconds/days.
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError("Numeric timestamps require verified source units before conversion.")
    options = {"errors": "coerce", "utc": True}
    if int(pd.__version__.split(".")[0]) >= 2 and not pd.api.types.is_datetime64_any_dtype(series):
        options["format"] = "mixed"
    return pd.to_datetime(series, **options)


def prepare_view(frame, filename, summary):
    required = ["id", "time", "lon", "lat"]
    missing = [name for name in required if name not in frame.columns]
    if missing:
        raise ValueError(f"{filename} lacks fields {missing}. Check the source schema before mapping fields.")
    time = utc_times(frame["time"])
    lon = pd.to_numeric(frame["lon"], errors="coerce")
    lat = pd.to_numeric(frame["lat"], errors="coerce")
    valid = (frame["id"].notna() & time.notna() & np.isfinite(lon) & np.isfinite(lat) &
             lon.between(-180, 180) & lat.between(-90, 90))
    audit = {"stored_rows": len(frame), "stored_distinct_ids": int(frame["id"].nunique()),
             "invalid_id_time_or_position_rows": int((~valid).sum()),
             "duplicate_id_time_rows_including_all_copies": int(pd.DataFrame(
                 {"id": frame["id"], "time": time}).duplicated(["id", "time"], keep=False).sum()),
             "columns": {str(k): str(v) for k, v in frame.dtypes.items()},
             "missing_by_column": {str(k): int(v) for k, v in frame.isna().sum().items()},
             "memory_mb_in_python": round(float(frame.memory_usage(deep=True).sum()) / 1024**2, 2)}
    if getattr(frame["time"].dtype, "tz", None) is None:
        audit["time_interpretation"] = "Timestamps lack explicit timezone information. The original workflow assumes UTC. Verify against source attributes."
    view = frame.loc[valid, ["id", "time", "lon", "lat"]].copy()
    view["time"] = time.loc[valid]
    view["lon"] = lon.loc[valid]
    view["lat"] = lat.loc[valid]
    view["in_region_check"] = inside_region(view["lon"], view["lat"])
    audit["valid_rows_inside_final_R"] = int(view["in_region_check"].sum())
    audit["valid_rows_outside_final_R"] = int((~view["in_region_check"]).sum())
    summary[filename + "_audit"] = audit
    if audit["invalid_id_time_or_position_rows"] or audit["duplicate_id_time_rows_including_all_copies"]:
        summary["warnings"].append(f"{filename} contains invalid or duplicate ID/time keys. Inspect the original cache before interpreting the statistics.")
    return view


def counts(frame):
    return {"observations": len(frame), "distinct_drifters": int(frame["id"].nunique()),
            "time_start_utc": str(frame["time"].min()) if len(frame) else None,
            "time_end_utc": str(frame["time"].max()) if len(frame) else None}


def annual_table(frame):
    b = frame.assign(year=frame["time"].dt.year, day=frame["time"].dt.floor("D"))
    table = b.groupby("year").agg(observations=("id", "size"), distinct_drifters=("id", "nunique"),
                                   calendar_days_with_regional_obs=("day", "nunique"),
                                   first_obs_utc=("time", "min"), last_obs_utc=("time", "max"))
    table = table.reindex(range(int(b["year"].min()), int(b["year"].max()) + 1))
    for col in ["observations", "distinct_drifters", "calendar_days_with_regional_obs"]:
        table[col] = table[col].fillna(0).astype(int)
    return table.rename_axis("year").reset_index()


def grid_table(frame, degree):
    lon_edges = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
    lat_edges = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
    nx, ny = len(lon_edges) - 1, len(lat_edges) - 1
    b = frame[["id", "lon", "lat"]].copy()
    b["ix"] = np.searchsorted(lon_edges, b["lon"], side="right") - 1
    b["iy"] = np.searchsorted(lat_edges, b["lat"], side="right") - 1
    index = pd.MultiIndex.from_product([range(ny), range(nx)], names=["iy", "ix"])
    table = b.groupby(["iy", "ix"]).agg(records=("id", "size"), distinct_drifters=("id", "nunique"))
    table = table.reindex(index, fill_value=0).reset_index()
    table["west"] = lon_edges[table["ix"]]
    table["east"] = lon_edges[table["ix"] + 1]
    table["south"] = lat_edges[table["iy"]]
    table["north"] = lat_edges[table["iy"] + 1]
    return table, {"longitude_edges": lon_edges.tolist(), "latitude_edges": lat_edges.tolist(),
                   "total_possible_cells": len(table),
                   "occupied_cells": int(table["records"].gt(0).sum()),
                   "cells_with_at_least_20_distinct_ids": int(table["distinct_drifters"].ge(20).sum()),
                   "note": "The threshold of 20 is diagnostic. These counts use pooled data and precede first-exit and full-window drogue screening."}


def inspect_regional(data_dir, out, summary, sections):
    frame = load_frame(data_dir / "regional.pkl")
    view = prepare_view(frame, "regional.pkl", summary)
    if not view["in_region_check"].all():
        summary["warnings"].append("regional.pkl includes observations outside the region. Annual and grid summaries use valid in-region records.")
    view = view.loc[view["in_region_check"]]
    if view.empty:
        raise ValueError("No valid observations inside the final study region.")
    summary["regional_checked"] = counts(view)
    summary["regional_checked"]["drogue_filter_applied_by_inspector"] = False
    table = annual_table(view)
    save_csv(table, out / "annual_counts.csv")
    summary["annual_counts"] = table.to_dict(orient="records")
    sections.append(("C1. Annual sampling within the region", table.to_html(index=False, border=0)))
    last_year = int(view["time"].dt.year.max())
    start_year = last_year - 3
    selected = view.loc[view["time"].ge(pd.Timestamp(f"{start_year}-01-01", tz="UTC")) &
                        view["time"].lt(pd.Timestamp(f"{last_year+1}-01-01", tz="UTC"))]
    summary["candidate_four_calendar_year_window"] = {"start_year": start_year, "end_year": last_year,
        **counts(selected), "note": "Four calendar years ending in the last observed year. The final year may be incomplete. This is a candidate study period."}
    comparisons = {}
    for name in ["processing_complete.json", "region_summary.json"]:
        old = summary["existing_json"].get(name, {})
        if isinstance(old, dict):
            comparisons[name] = {"saved_regional_obs": old.get("regional_obs"),
                "saved_regional_drifters": old.get("regional_drifters"),
                "matches_stored_rows": old.get("regional_obs") == len(frame),
                "matches_stored_ids": old.get("regional_drifters") == frame["id"].nunique()}
    summary["saved_counts_comparison"] = comparisons
    sample = frame.head(100).copy()
    save_csv(sample, out / "regional_preview_100.csv")
    schema = pd.DataFrame({"column": frame.columns.astype(str), "dtype": frame.dtypes.astype(str).to_numpy(),
                           "missing": frame.isna().sum().to_numpy()})
    save_csv(schema, out / "regional_columns.csv")
    sections.append(("Fields and missing values", schema.to_html(index=False, border=0)))
    sections.append(("First 100 regional observations", sample.to_html(index=False, border=0)))
    if "drogue_status" in frame:
        status = frame["drogue_status"].value_counts(dropna=False).rename_axis("stored_drogue_value").reset_index(name="observations")
        save_csv(status, out / "drogue_value_counts.csv")
        summary["drogue_check"] = {"status_column_exists": True, "stored_value_counts": status.to_dict(orient="records"),
            "note": "Raw values require interpretation. Checking endpoints alone does not establish continuous attachment."}
        sections.append(("C5. Raw drogue values pending interpretation", status.to_html(index=False, border=0)))
    else:
        summary["drogue_check"] = {"status_column_exists": False,
            "other_drogue_columns": [str(c) for c in frame.columns if "drogue" in str(c).lower()],
            "note": "The cleaned table lacks drogue_status. The extractor retains selected fields. Check the original GDP drogue-loss metadata."}
        summary["warnings"].append("Full-window drogue screening requires drogue status. Inspect the source fields before updating extraction.")
    summary["observation_grid_checks"] = {}
    for degree in [1, 2]:
        grid, info = grid_table(view, degree)
        save_csv(grid, out / f"observation_grid_{degree}deg.csv")
        summary["observation_grid_checks"][str(degree)] = info
    return view["id"].iloc[0]


def inspect_old_pairs(data_dir, out, summary, sections):
    path = data_dir / "seven_day_pairs.pkl"
    if not path.exists():
        summary["existing_pairs"] = {"exists": False}
        return
    frame = load_frame(path)
    info = {"exists": True, "rows": len(frame), "columns": list(frame.columns),
            "first_exit_validated_by_this_tool": False,
            "note": "Existing pairs have not been screened for intervening gaps, drogue loss or first exits."}
    if "destination" in frame:
        info["stored_destination_counts"] = frame["destination"].value_counts(dropna=False).to_dict()
    if "valid_future" in frame and "id" in frame:
        valid = frame["valid_future"].eq(True)
        info["endpoint_matched_records"] = int(valid.sum())
        info["distinct_ids_with_endpoint_match"] = int(frame.loc[valid, "id"].nunique())
    summary["existing_pairs"] = info
    save_csv(frame.head(100), out / "existing_pairs_preview_100.csv")
    sections.append(("C3. Existing endpoint pairs pending first-exit checks", frame.head(30).to_html(index=False, border=0)))


def inspect_full(data_dir, out, summary, sections, example_id, requested_id):
    frame = load_frame(data_dir / "full_tracks_clean.pkl")
    view = prepare_view(frame, "full_tracks_clean.pkl", summary)
    summary["full_tracks_checked"] = counts(view)
    if len(view):
        # Sorting is necessary; a regional-only difference would wrongly count
        # time spent outside R as a missing-data gap.
        ordered = view.sort_values(["id", "time"])
        dt = ordered.groupby("id", sort=False)["time"].diff().dt.total_seconds() / 3600
        summary["full_tracks_checked"]["consecutive_gaps_over_1_hour"] = int(dt.gt(1).sum())
        intervals = dt.value_counts(dropna=False).rename_axis("interval_hours").reset_index(name="interval_count")
        save_csv(intervals, out / "full_track_time_intervals.csv")
    chosen = example_id
    if requested_id is not None:
        if pd.api.types.is_integer_dtype(frame["id"]):
            chosen = int(requested_id)
        elif pd.api.types.is_numeric_dtype(frame["id"]):
            chosen = float(requested_id)
        else:
            chosen = requested_id
    selected = frame.loc[frame["id"].eq(chosen)].copy()
    if selected.empty:
        summary["warnings"].append(f"Drifter ID {chosen} was absent from the full tracks.")
    else:
        selected["time"] = utc_times(selected["time"])
        selected = selected.sort_values("time")
        selected["in_region_check"] = inside_region(pd.to_numeric(selected["lon"], errors="coerce"),
                                                     pd.to_numeric(selected["lat"], errors="coerce"))
        save_csv(selected, out / "example_drifter_full_track.csv")
        summary["example_full_track"] = {"id": json_safe(chosen), "rows": len(selected),
            "outside_R_rows": int((~selected["in_region_check"]).sum())}
        sections.append(("First 100 observations for one drifter (full track saved as CSV)", selected.head(100).to_html(index=False, border=0)))


def write_report(out, summary, sections):
    notes = [
        "C1. Observations in the last year may cover only part of it. Check annual support for valid seven-day segments.",
        "C2. Count unique IDs across the full sample. A drifter can contribute to several years or cells.",
        "C3/C4. Endpoint pairs, observation coverage and valid first-exit segments use different denominators. Transition probabilities are estimated downstream.",
        "C5. Check source flag definitions before interpreting drogue status across the window.",
        "C6. Use the access date and source attributes recorded in source_metadata.json.",
        "C7. Use local_scripts to check the random seed, sampled track count and grid used to generate the figures.",
        "C8. Confirm the rubric, deadlines, study period and group roles separately."
    ]
    summary["interpretation_notes"] = notes
    write_json(out / "inspection_summary.json", summary)
    readable = json.dumps(json_safe(summary), ensure_ascii=False, indent=2, allow_nan=False)
    (out / "inspection_report.txt").write_text(readable, encoding="utf-8-sig")
    headline = {"Regional sample": summary.get("regional_checked"),
                "Candidate four-year window": summary.get("candidate_four_calendar_year_window"),
                "Drogue audit": summary.get("drogue_check"), "Existing pairs": summary.get("existing_pairs"),
                "Observation grids at 1 and 2 degrees": summary.get("observation_grid_checks"),
                "Python environment": summary["environment"]}
    blocks = [f"<h2>Overview</h2><pre>{html.escape(json.dumps(json_safe(headline), ensure_ascii=False, indent=2))}</pre>"]
    if summary.get("error"):
        blocks.insert(0, "<h2>Inspection incomplete</h2><pre>" + html.escape(summary["error"]) +
                      "</pre><p>See inspection_summary.json or the full terminal error.</p>")
    if summary["warnings"]:
        blocks.append("<h2>Warnings</h2><ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in summary["warnings"]) + "</ul>")
    blocks.append("<h2>Interpretation</h2><ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in notes) + "</ul>")
    for title, table in sections:
        blocks.append(f"<h2>{html.escape(title)}</h2><div class='scroll'>{table}</div>")
    blocks.append(f"<h2>C6. Source metadata from the cache</h2><pre>{html.escape(json.dumps(json_safe(summary['source_checks']), ensure_ascii=False, indent=2))}</pre>")
    blocks.append(f"<h2>Local script settings</h2><pre>{html.escape(json.dumps(summary['local_scripts'], ensure_ascii=False, indent=2))}</pre>")
    document = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>DATA3001 Appendix C audit</title>
<style>body{font:16px/1.65 'Segoe UI','Microsoft YaHei',sans-serif;margin:24px auto;padding:0 20px;max-width:1200px;color:#203040}
h1,h2{color:#184c76}h2{margin-top:34px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f8;padding:16px;border-radius:8px}
.scroll{overflow:auto;max-height:560px;border:1px solid #d2dce5}table{border-collapse:collapse;font-size:14px;width:100%}
td,th{padding:7px 10px;border:1px solid #dce3ea;text-align:left;white-space:nowrap}th{background:#e8eff5;position:sticky;top:0}
tr:nth-child(even){background:#f6f8fa}li{margin:6px 0}</style>
<h1>DATA3001 cleaned data and Appendix C audit</h1>
<p>Results from the local data audit are saved in a separate directory.</p>""" + "\n".join(blocks) + "</html>"
    (out / "inspection_report.html").write_text(document, encoding="utf-8")


def main():
    global pd, np
    parser = argparse.ArgumentParser(description="Inspect processed GDP data and export an Appendix C audit report.")
    parser.add_argument("--data-dir", help="Directory containing regional.pkl and source_metadata.json")
    parser.add_argument("--metadata-only", action="store_true", help="Inspect the environment and JSON only, without loading pickle files or requiring pandas")
    parser.add_argument("--full", action="store_true", help="Also inspect the full trajectory cache (approximately 530 MB)")
    parser.add_argument("--drifter-id", help="With --full, export a selected drifter track. Defaults to an example ID.")
    args = parser.parse_args()
    if args.drifter_id and not args.full:
        parser.error("--drifter-id requires --full.")
    summary = {"inspected_at_utc": datetime.now(timezone.utc).isoformat(),
               "expected_region": R, "environment": environment(), "warnings": [],
               "inspection_mode": "metadata_only" if args.metadata_only else ("regional_and_full" if args.full else "regional"),
               "first_exit_validated_by_this_tool": False}
    out = None
    sections = []
    try:
        data_dir = resolve_data_dir(args.data_dir)
        summary["data_directory"] = str(data_dir)
        summary["input_files"] = [{"name": p.name, "bytes": p.stat().st_size} for p in sorted(data_dir.iterdir()) if p.is_file()]
        out = new_output_dir(data_dir)
        print("Python executable:", sys.executable, flush=True)
        print("Data directory:", data_dir, flush=True)
        print("Writing new results to:", out, flush=True)
        read_existing_json(data_dir, summary)
        if not args.metadata_only:
            try:
                import pandas as pandas_module
                import numpy as numpy_module
                pd, np = pandas_module, numpy_module
            except ImportError as exc:
                raise ValueError("This Python environment lacks pandas or numpy. Use the project environment. "
                                 "To install the dependencies, run python -m pip install pandas numpy. "
                                 "For a JSON-only audit, use --metadata-only.") from exc
            example_id = inspect_regional(data_dir, out, summary, sections)
            inspect_old_pairs(data_dir, out, summary, sections)
            if args.full:
                inspect_full(data_dir, out, summary, sections, example_id, args.drifter_id)
        summary["completed"] = True
        write_report(out, summary, sections)
        print("\nInspection complete. Open:", out / "inspection_report.html", flush=True)
        print("Summary file:", out / "inspection_summary.json", flush=True)
        if "regional_checked" in summary:
            print("Regional observations / drifters:", summary["regional_checked"]["observations"], "/",
                  summary["regional_checked"]["distinct_drifters"], flush=True)
            print("Regional time range:", summary["regional_checked"]["time_start_utc"], "to",
                  summary["regional_checked"]["time_end_utc"], flush=True)
        return 0
    except Exception as exc:
        summary["completed"] = False
        summary["error"] = f"{type(exc).__name__}: {exc}"
        if out is not None:
            # Keep an actionable report even if a pickle cannot be loaded.
            summary.setdefault("source_checks", {})
            summary.setdefault("local_scripts", {})
            write_report(out, summary, sections)
        print("\nIncomplete:", summary["error"], file=sys.stderr, flush=True)
        if out is not None:
            print("Diagnostic file:", out / "inspection_summary.json", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
