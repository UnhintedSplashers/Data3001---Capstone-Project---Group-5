#!/usr/bin/env python3
"""Reconstructed SST preparation; not a recovered copy of the original command.

Run from the repository root. Existing inputs and output directories are never
overwritten. Requires the project's numpy, pandas and clouddrift environment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

EDA = Path("Kuroshio_Python_Files/eda_extension")
DATA = Path("Kuroshio_Python_Files/outputs/kuroshio_124_148_27_36(degree 1)")
SST_COLUMNS = ["sst", "flg_sst", "err_sst"]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def times(values):
    return pd.to_datetime(pd.Series(values), utc=True, errors="coerce").dt.tz_localize(None)


def decode_time(values, attrs):
    """Decode explicit CF units; never round or use a nearest-time match."""
    values = np.asarray(values)
    if np.issubdtype(values.dtype, np.datetime64):
        return times(values)
    calendar = attrs.get("calendar", "standard")
    if calendar not in {"standard", "gregorian", "proleptic_gregorian"}:
        raise ValueError(f"Unsupported calendar: {calendar}")
    match = re.fullmatch(r"(seconds?|minutes?|hours?|days?|milliseconds?|microseconds?|nanoseconds?) since (.+)",
                         str(attrs.get("units", "")).strip(), re.IGNORECASE)
    if not match:
        raise ValueError(f"Missing/unsupported numeric time units: {attrs}")
    unit = {"second": "s", "minute": "m", "hour": "h", "day": "D",
            "millisecond": "ms", "microsecond": "us", "nanosecond": "ns"}[match[1].lower().rstrip("s")]
    origin = pd.Timestamp(match[2])
    if origin.tzinfo is not None:
        origin = origin.tz_convert("UTC").tz_localize(None)
    # GDP fill values can overflow pandas before errors='coerce' takes effect.
    # Reject them numerically first; do not round valid observation times.
    scale = {"s": 1e9, "m": 60e9, "h": 3600e9, "D": 86400e9,
             "ms": 1e6, "us": 1e3, "ns": 1}[unit]
    numeric = values.astype(np.float64)
    low = (int(pd.Timestamp.min.value) - int(origin.value)) / scale
    high = (int(pd.Timestamp.max.value) - int(origin.value)) / scale
    valid = np.isfinite(numeric) & (numeric > low) & (numeric < high)
    safe = np.where(valid, numeric, np.nan)
    return times(pd.to_datetime(safe, unit=unit, origin=origin, errors="coerce"))


def keys(frame):
    ids = pd.to_numeric(frame["id"], errors="raise")
    if ids.isna().any() or not np.isfinite(ids).all() or (ids % 1 != 0).any():
        raise ValueError("IDs must be nonmissing integers")
    return pd.DataFrame({"id": ids.to_numpy(dtype=np.int64), "time": times(frame["time"]).to_numpy()})


def verify_metadata(ds, original):
    for dim, expected in original["dimensions"].items():
        if ds.sizes.get(dim) != expected:
            raise ValueError(f"Source dimension changed: {dim}: {ds.sizes.get(dim)} != {expected}")
    for name in ["doi", "history", "date_created"]:
        expected = original["dataset_attributes"].get(name)
        if expected is not None and ds.attrs.get(name) != expected:
            raise ValueError(f"Source attribute changed: {name}: {ds.attrs.get(name)!r} != {expected!r}")
    for name in ["id", "rowsize"]:
        if ds[name].dims != ("traj",):
            raise ValueError(f"Unexpected dimensions for {name}: {ds[name].dims}")
    for name in ["time", "lon", "lat"] + SST_COLUMNS:
        if ds[name].dims != ("obs",):
            raise ValueError(f"Unexpected dimensions for {name}: {ds[name].dims}")
    if str(ds["sst"].attrs.get("units", "")).strip().lower() not in {"k", "kelvin", "kelvins", "degree_kelvin", "degrees_kelvin"}:
        raise ValueError(f"SST unit is not explicitly Kelvin: {ds['sst'].attrs}")


def load_source(base, original):
    from clouddrift.datasets import gdp1h
    print("Opening CloudDrift GDP hourly source...", flush=True)
    ds = gdp1h(decode_times=False)
    try:
        required = ["id", "rowsize", "time", "lon", "lat"] + SST_COLUMNS
        missing = [name for name in required if name not in ds.variables]
        if missing:
            raise ValueError(f"Missing source variables: {missing}")
        verify_metadata(ds, original)
        ids = np.asarray(ds["id"].values)
        lengths_raw = np.asarray(ds["rowsize"].values)
        lengths = lengths_raw.astype(np.int64)
        if (lengths < 0).any() or not np.array_equal(lengths, lengths_raw):
            raise ValueError("Invalid ragged rowsize")
        if len(ids) != len(lengths) or len(np.unique(ids)) != len(ids) or lengths.sum() != ds.sizes["obs"]:
            raise ValueError("Invalid ragged structure or duplicate trajectory IDs")
        wanted = keys(base)["id"].unique()
        if not np.isin(wanted, ids).all():
            raise ValueError("Some cleaned-cache IDs are absent from the source")
        selected = np.flatnonzero(np.isin(ids, wanted))
        offsets = np.concatenate(([0], np.cumsum(lengths)))
        indices = np.concatenate([np.arange(offsets[i], offsets[i + 1], dtype=np.int64) for i in selected])
        print(f"Loading {len(selected):,} complete trajectories / {len(indices):,} source observations...", flush=True)
        names = ["time", "lon", "lat"] + SST_COLUMNS
        subset = ds[names].isel(obs=indices).load()
        source = pd.DataFrame({name: np.asarray(subset[name].values) for name in names})
        source["time"] = decode_time(source["time"], ds["time"].attrs)
        source.insert(0, "id", np.repeat(ids[selected], lengths[selected]))
        info = {"dataset_attributes": dict(ds.attrs), "dimensions": dict(ds.sizes),
                "variable_attributes": {name: dict(ds[name].attrs) for name in required},
                "selected_source_rows": len(source), "selected_source_drifters": len(selected)}
        return source, info
    finally:
        ds.close()


def enrich(base, source):
    if any(name in base.columns for name in SST_COLUMNS):
        raise ValueError("Input already has SST columns; use the original full_tracks_clean.pkl")
    left, right = keys(base), keys(source)
    if left.isna().any().any() or left.duplicated().any():
        raise ValueError("Invalid or duplicate cleaned-cache ID/time keys")
    keep = right.notna().all(axis=1)
    right = right.loc[keep]
    if right.duplicated().any():
        raise ValueError("Duplicate source ID/time keys")
    source_index = pd.MultiIndex.from_frame(right)
    target_index = pd.MultiIndex.from_frame(left)
    positions = source_index.get_indexer(target_index)
    if (positions < 0).any():
        raise ValueError(f"Unmatched cleaned-cache observations: {int((positions < 0).sum())}")
    matched = source.loc[keep].iloc[positions]
    lon_delta = (matched["lon"].to_numpy() - base["lon"].to_numpy() + 180) % 360 - 180
    lat_delta = matched["lat"].to_numpy() - base["lat"].to_numpy()
    if (not np.isfinite(lon_delta).all() or not np.isfinite(lat_delta).all()
            or np.abs(lon_delta).max() > 1e-6 or np.abs(lat_delta).max() > 1e-6):
        raise ValueError("Source coordinates disagree with the cleaned cache")
    result = base.copy()
    for name in SST_COLUMNS:
        result[name] = matched[name].to_numpy()
    pd.testing.assert_frame_equal(result[base.columns], base, check_exact=True)
    qc5 = np.isfinite(pd.to_numeric(result["sst"])) & (pd.to_numeric(result["flg_sst"]) == 5)
    return result, {"clean_rows": len(base), "clean_drifters": int(left["id"].nunique()),
                    "matched_rows": len(base), "finite_sst_qc5_rows": int(qc5.sum()),
                    "source_invalid_key_rows_ignored": int((~keep).sum()),
                    "max_longitude_difference_deg": float(np.abs(lon_delta).max()),
                    "max_latitude_difference_deg": float(np.abs(lat_delta).max())}


def compare_existing(result, existing):
    old = pd.read_pickle(existing)
    if len(old) != len(result):
        raise ValueError("Existing cache row count differs")
    old_keys, new_keys = keys(old), keys(result)
    if old_keys.isna().any().any() or old_keys.duplicated().any():
        raise ValueError("Existing cache has invalid or duplicate keys")
    order = pd.MultiIndex.from_frame(old_keys).get_indexer(pd.MultiIndex.from_frame(new_keys))
    if (order < 0).any():
        raise ValueError("Existing cache has different ID/time keys")
    aligned = old.iloc[order].reset_index(drop=True)
    # All original columns and all three added source fields must agree exactly.
    for name in result.columns:
        pd.testing.assert_series_equal(result[name].reset_index(drop=True), aligned[name],
                                       check_dtype=False, check_exact=True, check_names=False)
    return {"status": "EXACT", "compared_columns": list(result.columns),
            "path": str(Path(existing).resolve()), "sha256": sha256(existing)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracks", type=Path, default=DATA / "full_tracks_clean.pkl")
    parser.add_argument("--metadata", type=Path, default=DATA / "source_metadata.json")
    parser.add_argument("--config", type=Path, default=EDA / "eda_config.local.json")
    parser.add_argument("--compare-existing", type=Path)
    parser.add_argument("--out", type=Path, default=EDA / "outputs/sst_source_rebuilt")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Output already exists; choose a new --out: {args.out}")
    original = read_json(args.metadata)
    config = read_json(args.config)
    # Retain all existing segment, split and drogue settings.
    config["tracks"].update({"sst": "sst", "sst_qc": "flg_sst"})
    config["sst"].update({"unit": "K", "accepted_qc_values": ["5"]})
    base = pd.read_pickle(args.tracks)
    source, info = load_source(base, original)
    result, audit = enrich(base, source)
    del source
    audit["comparison"] = compare_existing(result, args.compare_existing) if args.compare_existing else {"status": "NOT_REQUESTED"}
    audit.update({"implementation": "Reconstructed source preparation; not recovered historical code",
                  "created_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
                  "clouddrift_version": version("clouddrift"),
                  "tracks_input": str(args.tracks.resolve()), "tracks_sha256": sha256(args.tracks),
                  "metadata_sha256": sha256(args.metadata),
                  "config_input": str(args.config.resolve()), "config_sha256": sha256(args.config),
                  "sst_unit_in_cache": "K", "downstream_qc_values": [5], "source": info})
    args.out.mkdir(parents=True, exist_ok=False)
    result.to_pickle(args.out / "full_tracks_with_sst.pkl")
    (args.out / "eda_config.sst.local.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    (args.out / "sst_preparation_audit.json").write_text(json.dumps(audit, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"Matched rows: {audit['matched_rows']:,} / {audit['clean_rows']:,}")
    print(f"Finite SST with QC=5: {audit['finite_sst_qc5_rows']:,}")
    print(f"Existing-cache comparison: {audit['comparison']['status']}")
    print(f"Saved to: {args.out.resolve()}")


if __name__ == "__main__":
    main()
