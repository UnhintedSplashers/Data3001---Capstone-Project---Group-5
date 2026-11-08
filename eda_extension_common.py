"""Shared, explicit-schema adapters for the DATA3001 EDA extension."""
from pathlib import Path
import argparse
import json
import platform

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REGION = (124.0, 148.0, 27.0, 36.0)
KEY = ["drifter_id", "start_time"]


def read_table(path):
    path = Path(path)
    if path.suffix.lower() in {".pkl", ".pickle"}:
        frame = pd.read_pickle(path)
    elif path.suffix.lower() == ".csv":
        frame = pd.read_csv(path, dtype=str)
    else:
        raise ValueError("Use a pandas DataFrame .pkl or .csv; export other containers first.")
    if not isinstance(frame, pd.DataFrame):
        raise ValueError(f"{path}: expected a pandas DataFrame, got {type(frame).__name__}.")
    if any(name is not None for name in frame.index.names):
        frame = frame.reset_index()
    if frame.columns.duplicated().any():
        raise ValueError(f"{path}: duplicate column names.")
    return frame


def require(frame, columns, label):
    missing = [c for c in columns if c is None or c not in frame.columns]
    if missing:
        raise ValueError(f"{label}: missing configured columns {missing}; available: {list(frame.columns)}")


def ids(series):
    if series.isna().any():
        raise ValueError("Drifter IDs must not be missing.")
    if pd.api.types.is_float_dtype(series):
        values = series.to_numpy()
        if not np.isfinite(values).all() or (np.abs(values) > 2**53).any() or (values != np.floor(values)).any():
            raise ValueError("Float drifter IDs must be exact integers <= 2**53; export IDs as strings.")
        series = series.astype("int64")
    values = series.astype(str).str.strip()
    if values.eq("").any():
        raise ValueError("Drifter IDs must not be blank.")
    return values


def times(series, unit=None):
    if unit:
        result = pd.to_datetime(pd.to_numeric(series, errors="raise"), unit=unit, utc=True, errors="raise")
    else:
        if pd.api.types.is_numeric_dtype(series) or series.astype(str).str.fullmatch(r"[+-]?\d+(\.\d+)?").any():
            raise ValueError("Numeric timestamps require an explicit time_unit in the config.")
        result = pd.to_datetime(series, utc=True, errors="raise", format="mixed")
    if result.isna().any():
        raise ValueError("Timestamps must not be missing.")
    return result


def inside(lon, lat):
    west, east, south, north = REGION
    return lon.ge(west) & lon.lt(east) & lat.ge(south) & lat.lt(north)


def base_parser(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--tracks", required=True, help="Existing full_tracks_clean.pkl, including outside-R positions")
    p.add_argument("--segments", required=True, help="Existing formal seven-day endpoint DataFrame")
    p.add_argument("--split-file", required=True, help="Existing fixed whole-drifter split; never recreated")
    p.add_argument("--config", required=True, help="Verified column mapping JSON")
    p.add_argument("--scope", choices=["train", "validation", "all"], default="train")
    p.add_argument("--affirm-valid-segments", action="store_true", help="Confirm every segment row is formally endpoint-valid if valid_col is null")
    p.add_argument("--out", required=True, help="Use a fresh output directory")
    return p


def load_inputs(args):
    config = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    raw = read_table(args.tracks)
    tc = config["tracks"]
    require(raw, [tc[k] for k in ("id", "time", "lon", "lat")], "tracks")
    tracks = pd.DataFrame({
        "drifter_id": ids(raw[tc["id"]]),
        "time": times(raw[tc["time"]], tc.get("time_unit")),
        "lon": pd.to_numeric(raw[tc["lon"]], errors="coerce"),
        "lat": pd.to_numeric(raw[tc["lat"]], errors="coerce"),
    })
    # Explicit longitude normalization supports either common source convention.
    tracks["lon"] = (tracks.lon.where(tracks.lon.between(-180, 360)) + 180) % 360 - 180
    tracks.loc[~tracks.lat.between(-90, 90), "lat"] = np.nan
    if tracks.duplicated(["drifter_id", "time"]).any():
        raise ValueError("Duplicate ID/time observations; resolve them in the existing processing stage first.")
    for field in ("drogue", "sst", "sst_qc"):
        col = tc.get(field)
        if col is not None:
            require(raw, [col], f"tracks.{field}")
            tracks[field] = raw[col].to_numpy()

    raw_seg = read_table(args.segments)
    sc = config["segments"]
    require(raw_seg, [sc["id"], sc["start_time"]], "segments")
    valid_col = sc.get("valid_col")
    if valid_col is not None:
        require(raw_seg, [valid_col], "segments.valid_col")
        allowed = [str(v).strip().lower() for v in sc.get("valid_values", [])]
        if not allowed:
            raise ValueError("Configure nonempty segments.valid_values.")
        raw_seg = raw_seg.loc[raw_seg[valid_col].astype(str).str.strip().str.lower().isin(allowed)]
    elif not args.affirm_valid_segments:
        raise ValueError("Set segments.valid_col/valid_values, or verify valid-only input and pass --affirm-valid-segments.")
    segments = pd.DataFrame({"drifter_id": ids(raw_seg[sc["id"]]),
                             "start_time": times(raw_seg[sc["start_time"]], sc.get("time_unit"))})
    if segments.empty or segments.duplicated(KEY).any():
        raise ValueError("Formal endpoint-valid segment keys must be nonempty and unique.")

    raw_split = read_table(args.split_file)
    sp = config["split"]
    require(raw_split, [sp["id"], sp["label"]], "split")
    mapping = {str(k).strip().lower(): v for k, v in sp["labels"].items()}
    split = pd.DataFrame({"drifter_id": ids(raw_split[sp["id"]]),
                          "split": raw_split[sp["label"]].astype(str).str.strip().str.lower().map(mapping)})
    if split.drifter_id.duplicated().any() or split.split.isna().any() or not split.split.isin(["train", "validation", "test"]).all():
        raise ValueError("Split must have unique IDs and explicitly mapped train/validation/test labels.")
    if not segments.drifter_id.isin(split.drifter_id).all():
        raise ValueError("Some formal endpoint-valid drifters are absent from the fixed split manifest.")
    segments = segments.merge(split, on="drifter_id", validate="many_to_one")
    tracks = tracks.merge(split, on="drifter_id", how="left", validate="many_to_one")
    counts = {"source_observations": len(tracks), "formal_valid_segments_all_splits": len(segments),
              "source_drifters_without_split": int(tracks.loc[tracks.split.isna(), "drifter_id"].nunique())}
    if args.scope != "all":
        tracks = tracks.loc[tracks.split.eq(args.scope)].copy()
        segments = segments.loc[segments.split.eq(args.scope)].copy()
    if segments.empty:
        raise ValueError(f"No formal endpoint-valid segments in scope {args.scope!r}.")
    return tracks, segments, config, counts


def daily_candidates(tracks):
    candidates = tracks.loc[inside(tracks.lon, tracks.lat)].sort_values(["drifter_id", "time"]).copy()
    candidates["utc_day"] = candidates.time.dt.floor("D")
    candidates = candidates.drop_duplicates(["drifter_id", "utc_day"])
    return candidates.rename(columns={"time": "start_time", "lon": "start_lon", "lat": "start_lat"})


def season(month):
    return month.map({12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"})


def add_calendar(frame):
    frame = frame.copy()
    frame["year"] = frame.start_time.dt.year
    frame["month"] = frame.start_time.dt.month
    frame["season"] = season(frame.month)
    return frame


def prepare_output(args):
    path = Path(args.out)
    if path.exists() and any(path.iterdir()):
        raise ValueError("Output directory is not empty. Choose a fresh --out to avoid mixing runs.")
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def provenance(args, config, counts):
    sources = {}
    for name in ("tracks", "segments", "split_file", "config", "candidates"):
        filename = getattr(args, name, None)
        if filename:
            path = Path(filename).resolve()
            sources[name] = {"path": str(path), "size_bytes": path.stat().st_size,
                             "mtime_utc": pd.Timestamp(path.stat().st_mtime, unit="s", tz="UTC").isoformat()}
    return {"created_utc": pd.Timestamp.now(tz="UTC").isoformat(), "scope": args.scope,
            "region_half_open": list(REGION), "horizon_hours": 168,
            "sources": sources, "config": config, "input_counts": counts,
            "versions": {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__},
            "interpretation": "Descriptive EDA; no fit, model selection, prediction, Brier evaluation or confidence intervals.",
            "scope_note": "all includes test observations and unassigned candidate drifters for descriptive auditing only" if args.scope == "all" else "Only the requested existing split is used; default train protects held-out outcomes."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Inspect schema before editing eda_config.json")
    p.add_argument("--inspect", required=True)
    args = p.parse_args()
    frame = read_table(args.inspect)
    print(json.dumps({"rows": len(frame), "columns": {str(k): str(v) for k, v in frame.dtypes.items()}}, indent=2))
