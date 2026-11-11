# -*- coding: utf-8 -*-
"""步骤 1：提取完整轨迹、审查和清洗，并保存供后续步骤读取的数据。"""
import json
from importlib.metadata import version
import numpy as np
import pandas as pd
from kuroshio_common import R, OUT, CACHE, META, CLEAN_CACHE, REGIONAL_CACHE, READY, in_box, save_json

def main():
    READY.unlink(missing_ok=True)
    print("[1/2] Extract or load complete trajectories", flush=True)
    if CACHE.exists():
        if not META.exists():
            raise FileNotFoundError("发现原始缓存但没有源信息文件，请检查输出文件夹。")
        print("Using cached raw trajectories:", CACHE, flush=True)
        raw = pd.read_pickle(CACHE)
        source = json.loads(META.read_text(encoding="utf-8"))
        assert source["region"] == R, "缓存区域不匹配，请换输出目录。"
    else:
        print("Connecting to GDP; first regional scan can take several minutes...", flush=True)
        from clouddrift.datasets import gdp1h
        from clouddrift.ragged import subset
        ds = gdp1h()
        required = ["id", "rowsize", "time", "lon", "lat"]
        missing = [v for v in required if v not in ds.variables]
        if missing:
            raise ValueError(f"Missing required GDP variables: {missing}")
        optional = [v for v in ["ve", "vn", "drogue_status"] if v in ds.variables]
        source = {
            "region": R, "accessed_at_utc": str(pd.Timestamp.now(tz="UTC")),
            "clouddrift_version": version("clouddrift"),
            "dimensions": dict(ds.sizes), "dataset_attributes": dict(ds.attrs),
            "variable_attributes": {v: dict(ds[v].attrs) for v in required + optional},
        }
        full = subset(
            ds[required + optional],
            {("lon", "lat"): in_box},
            row_dim_name="traj", obs_dim_name="obs", full_rows=True,
        ).load()
        row_sizes = full["rowsize"].values.astype(np.int64)
        ids = full["id"].values
        assert row_sizes.sum() == full.sizes["obs"]
        assert len(np.unique(ids)) == len(ids), "发现重复轨迹 ID，需要先检查。"
        obs_vars = [v for v in ["time", "lon", "lat"] + optional if full[v].dims == ("obs",)]
        if set(optional) - set(obs_vars):
            raise ValueError("可选变量维度与预期不符，请检查源数据结构。")
        raw = pd.DataFrame({v: full[v].values for v in obs_vars})
        raw.insert(0, "id", np.repeat(ids, row_sizes))
        raw.to_pickle(CACHE)
        save_json(source, META.name)
        del full

    print("Source version:", source["dataset_attributes"].get("history", "See source_metadata.json"))
    print("Full-track observations (including outside R):", len(raw))
    print("Selected drifters:", raw["id"].nunique())
    print("Columns:", raw.columns.tolist())
    print(raw.head())

    print("[2/2] Check and clean records", flush=True)
    clean = raw.copy()
    clean["time"] = pd.to_datetime(clean["time"], errors="coerce")
    valid = (clean["id"].notna() & clean["time"].notna() &
             np.isfinite(clean["lon"]) & np.isfinite(clean["lat"]) &
             clean["lat"].between(-90, 90) & clean["lon"].between(-180, 360))
    qc = {"raw_full_track_rows": len(clean), "invalid_key_or_position_rows": int((~valid).sum())}
    clean = clean.loc[valid].copy()
    clean["lon"] = (clean["lon"] + 180) % 360 - 180
    qc["exact_duplicate_rows"] = int(clean.duplicated().sum())
    clean = clean.drop_duplicates()
    conflict = clean.duplicated(["id", "time"], keep=False)
    qc["conflicting_id_time_rows"] = int(conflict.sum())
    save_json(qc, "quality_audit.json")
    if conflict.any():
        clean.loc[conflict].to_pickle(OUT / "conflicting_records.pkl")
        raise ValueError("同一浮标同一时间有冲突记录：请先检查 conflicting_records.pkl。")

    clean = clean.sort_values(["id", "time"]).reset_index(drop=True)
    clean["dt_hours"] = clean.groupby("id")["time"].diff().dt.total_seconds() / 3600
    clean["in_region"] = in_box(clean["lon"], clean["lat"])
    if {"ve", "vn"}.issubset(clean.columns):
        clean["speed"] = np.hypot(clean["ve"], clean["vn"])
    regional = clean.loc[clean["in_region"]].copy()
    if regional.empty:
        raise ValueError("区域内没有有效记录，请核对经纬度与数据版本。")
    qc["time_intervals_over_1_hour"] = int((clean["dt_hours"] > 1).sum())
    qc["regional_missing_by_column"] = regional.isna().sum().astype(int).to_dict()
    qc["clean_full_track_rows"] = len(clean)
    save_json(qc, "quality_audit.json")
    print(qc)
    print("Within-drifter time intervals, hours:")
    print(clean["dt_hours"].value_counts().head(10))

    # Persist both tables so the other scripts can run independently.
    clean.to_pickle(CLEAN_CACHE)
    regional.to_pickle(REGIONAL_CACHE)
    save_json({"region": R, "regional_obs": len(regional),
               "regional_drifters": int(regional.id.nunique())}, READY.name)
    print("Processing complete. Regional observations:", len(regional))
    print("Regional drifters:", regional.id.nunique())
    print("Output folder:", OUT)
    print("Next: python 02_eda.py")


if __name__ == "__main__":
    main()
