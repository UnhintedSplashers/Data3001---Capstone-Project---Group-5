# -*- coding: utf-8 -*-
"""Assess direct endpoint support at 7, 14 and 28 days.

This is a feasibility extension, not a Markov projection.  For each requested
horizon it applies the same conservative rule used by the seven-day endpoint
analysis: exact hourly follow-up, valid positions and drogue presence for the
entire interval.  It reports endpoint-valid sample size, day-H OUT rate,
within-horizon first-exit rate and return-by-endpoint rate.

Use this before deciding whether longer-horizon endpoint maps are supported by
the data.  It deliberately does not square/multiply the seven-day matrix.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import re

import numpy as np
import pandas as pd

R = {"west": 124.0, "east": 148.0, "south": 27.0, "north": 36.0}
HOUR_NS = 3_600_000_000_000
DAY_NS = 24 * HOUR_NS


def utc_times(series):
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError("time is numeric; verify source units before conversion.")
    options = {"errors": "coerce", "utc": True}
    if int(pd.__version__.split(".")[0]) >= 2 and not pd.api.types.is_datetime64_any_dtype(series):
        options["format"] = "mixed"
    return pd.to_datetime(series, **options)


def drogue_flags(source):
    attrs = source.get("variable_attributes", {}).get("drogue_status", {})
    values, meanings = attrs.get("flag_values", []), attrs.get("flag_meanings", [])
    if isinstance(values, str):
        values = re.split(r"[,\s]+", values.strip())
    if isinstance(meanings, str):
        meanings = re.split(r"[,\s]+", meanings.strip())
    mapping = {str(m).lower(): float(v) for v, m in zip(values, meanings)}
    if not {"drogued", "undrogued"}.issubset(mapping):
        raise ValueError("Cannot identify drogue codes from source metadata.")
    return mapping["drogued"], mapping["undrogued"]


def in_region(lon, lat):
    return ((lon >= R["west"]) & (lon < R["east"]) &
            (lat >= R["south"]) & (lat < R["north"]))


def classify_horizon(track, horizon_hours, on_value, off_value):
    times = (track.time.dt.tz_convert("UTC").dt.tz_localize(None)
             .to_numpy(dtype="datetime64[ns]").view("int64"))
    lon = pd.to_numeric(track.lon, errors="coerce").to_numpy(float)
    lat = pd.to_numeric(track.lat, errors="coerce").to_numpy(float)
    valid_position = np.isfinite(lon) & np.isfinite(lat) & (np.abs(lon) <= 180) & (np.abs(lat) <= 90)
    in_r = valid_position & in_region(lon, lat)
    starts = np.flatnonzero(in_r)
    if not len(starts):
        return None
    days = times[starts] // DAY_NS
    starts = starts[np.r_[True, days[1:] != days[:-1]]]
    targets = times[starts] + horizon_hours * HOUR_NS
    endpoint = np.searchsorted(times, targets, side="left")
    end_safe = np.minimum(endpoint, len(times) - 1)
    exact = (endpoint < len(times)) & (times[end_safe] == targets)

    gap_prefix = np.cumsum(np.r_[0, (np.diff(times) != HOUR_NS).astype(np.int64)])
    gap_count = np.zeros(len(starts), dtype=np.int64)
    idx = np.flatnonzero(exact)
    if len(idx):
        gap_count[idx] = gap_prefix[end_safe[idx]] - gap_prefix[starts[idx]]

    invalid_prefix = np.r_[0, np.cumsum(~valid_position)]
    invalid_count = np.zeros(len(starts), dtype=np.int64)
    if len(idx):
        invalid_count[idx] = invalid_prefix[end_safe[idx] + 1] - invalid_prefix[starts[idx]]

    on = track.drogue_status.eq(on_value).fillna(False).to_numpy(bool)
    off = track.drogue_status.eq(off_value).fillna(False).to_numpy(bool)
    unknown = ~(on | off)
    off_prefix = np.r_[0, np.cumsum(off)]
    unknown_prefix = np.r_[0, np.cumsum(unknown)]
    off_count = np.zeros(len(starts), dtype=np.int64)
    unknown_count = np.zeros(len(starts), dtype=np.int64)
    if len(idx):
        off_count[idx] = off_prefix[end_safe[idx] + 1] - off_prefix[starts[idx]]
        unknown_count[idx] = unknown_prefix[end_safe[idx] + 1] - unknown_prefix[starts[idx]]

    tracking_valid = exact & (gap_count == 0) & (invalid_count == 0)
    valid = tracking_valid & (off_count == 0) & (unknown_count == 0)
    endpoint_inside = exact & in_r[end_safe]

    outside_index = np.where(valid_position & ~in_r, np.arange(len(times)), len(times))
    next_outside = np.minimum.accumulate(outside_index[::-1])[::-1]
    first_out = next_outside[starts]
    safe = np.minimum(first_out, len(times) - 1)
    ever_exit = (first_out < len(times)) & (times[safe] <= targets)

    return pd.DataFrame({
        "id": str(track.id.iloc[0]),
        "start_time": pd.to_datetime(times[starts], unit="ns", utc=True),
        "start_lon": lon[starts],
        "start_lat": lat[starts],
        "tracking_valid": tracking_valid,
        "valid": valid,
        "inside_at_endpoint": valid & endpoint_inside,
        "outside_at_endpoint": valid & ~endpoint_inside,
        "ever_exit": valid & ever_exit,
        "returned_by_endpoint": valid & ever_exit & endpoint_inside,
    })


def nominal_origin(frame, degree=2.0):
    x = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
    y = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
    ix = np.searchsorted(x, frame.start_lon.to_numpy(float), side="right") - 1
    iy = np.searchsorted(y, frame.start_lat.to_numpy(float), side="right") - 1
    return [f"r{r:02d}_c{c:02d}" for r, c in zip(iy, ix)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--days", type=int, nargs="+", default=[7, 14, 28])
    p.add_argument("--no-plot", action="store_true")
    a = p.parse_args()
    if a.output_dir.exists() and any(a.output_dir.iterdir()):
        raise ValueError("Use a new empty output directory.")
    a.output_dir.mkdir(parents=True, exist_ok=True)

    source = json.loads((a.data_dir / "source_metadata.json").read_text(encoding="utf-8-sig"))
    if source.get("region") != R:
        raise ValueError("Source region does not match the final study region.")
    on_value, off_value = drogue_flags(source)
    raw = pd.read_pickle(a.data_dir / "full_tracks_clean.pkl")
    required = ["id", "time", "lon", "lat", "drogue_status"]
    if not set(required).issubset(raw.columns):
        raise ValueError("full_tracks_clean.pkl lacks required columns.")
    clean = raw[required].copy()
    del raw
    clean.time = utc_times(clean.time)
    if clean.duplicated(["id", "time"]).any():
        raise ValueError("Duplicate ID/time records found.")
    clean = clean.sort_values(["id", "time"])

    summary = {
        "analysis": "direct observed endpoint support at multiple horizons",
        "days": a.days,
        "rules": "exact hourly follow-up + valid positions + drogue attached for the full horizon",
        "note": "These are direct observed endpoints, not powers of the seven-day transition matrix.",
        "horizons": {},
    }
    rows = []
    tracks = list(clean.groupby("id", sort=False))
    for days in a.days:
        hours = days * 24
        parts = []
        for i, (_, track) in enumerate(tracks, start=1):
            rec = classify_horizon(track, hours, on_value, off_value)
            if rec is not None:
                parts.append(rec)
            if i % 100 == 0:
                print(f"{days}d: checked {i} drifters...", flush=True)
        frame = pd.concat(parts, ignore_index=True)
        valid = frame.loc[frame.valid].copy()
        if len(valid):
            assert int(valid.ever_exit.sum()) - int(valid.outside_at_endpoint.sum()) == int(valid.returned_by_endpoint.sum())
        info = {
            "daily_starts": len(frame),
            "tracking_valid_before_drogue": int(frame.tracking_valid.sum()),
            "valid_segments": len(valid),
            "valid_drifters": int(valid.id.nunique()),
            "inside_at_endpoint": int(valid.inside_at_endpoint.sum()),
            "outside_at_endpoint": int(valid.outside_at_endpoint.sum()),
            "ever_exit": int(valid.ever_exit.sum()),
            "returned_by_endpoint": int(valid.returned_by_endpoint.sum()),
            "outside_at_endpoint_fraction": float(valid.outside_at_endpoint.mean()) if len(valid) else None,
            "ever_exit_fraction": float(valid.ever_exit.mean()) if len(valid) else None,
            "returned_by_endpoint_fraction": float(valid.returned_by_endpoint.mean()) if len(valid) else None,
        }
        summary["horizons"][f"{days}d"] = info
        rows.append({"days": days, **info})

        valid["origin_nominal_2deg"] = nominal_origin(valid)
        by = valid.groupby("origin_nominal_2deg").agg(
            segments=("id", "size"), drifters=("id", "nunique"),
            endpoint_OUT_rate=("outside_at_endpoint", "mean"),
            ever_exit_rate=("ever_exit", "mean"),
            return_rate=("returned_by_endpoint", "mean"),
        ).reset_index()
        by.to_csv(a.output_dir / f"multihorizon_{days}d_by_origin_2deg.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame(rows).to_csv(a.output_dir / "multihorizon_summary.csv", index=False, encoding="utf-8-sig")
    (a.output_dir / "multihorizon_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")

    if not a.no_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        table = pd.DataFrame(rows)
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.plot(table.days, table.valid_segments, marker="o", label="Endpoint-valid segments")
        ax.plot(table.days, table.valid_drifters, marker="o", label="Contributing drifters")
        ax.set(xlabel="Endpoint horizon (days)", ylabel="Count", title="Direct endpoint support by horizon")
        ax.grid(alpha=.2)
        ax.legend()
        fig.tight_layout()
        fig.savefig(a.output_dir / "multihorizon_support.png", dpi=180)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.plot(table.days, table.ever_exit_fraction, marker="o", label="Ever exited within horizon")
        ax.plot(table.days, table.outside_at_endpoint_fraction, marker="o", label="Outside at endpoint")
        ax.plot(table.days, table.returned_by_endpoint_fraction, marker="o", label="Exited then back inside")
        ax.set(xlabel="Endpoint horizon (days)", ylabel="Fraction of valid segments", title="Exit and return diagnostics by horizon")
        ax.grid(alpha=.2)
        ax.legend()
        fig.tight_layout()
        fig.savefig(a.output_dir / "multihorizon_exit_return.png", dpi=180)
        plt.close(fig)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
