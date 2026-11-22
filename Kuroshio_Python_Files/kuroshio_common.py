# -*- coding: utf-8 -*-
"""Shared settings and helpers for the regional analysis scripts."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

R = {"west": 124.0, "east": 148.0, "south": 27.0, "north": 36.0}
BASE = Path(__file__).resolve().parent
REGION_TAG = "_".join(f"{R[k]:g}" for k in ["west", "east", "south", "north"])
OUT = BASE / "outputs" / f"kuroshio_{REGION_TAG}"
OUT.mkdir(parents=True, exist_ok=True)
CACHE = OUT / "full_tracks_raw.pkl"
META = OUT / "source_metadata.json"
CLEAN_CACHE = OUT / "full_tracks_clean.pkl"
REGIONAL_CACHE = OUT / "regional.pkl"
READY = OUT / "processing_complete.json"

# Spatial grid resolution in degrees.
GRID_DEG = 1.0
LON_EDGES = np.r_[np.arange(R["west"], R["east"], GRID_DEG), R["east"]]
LAT_EDGES = np.r_[np.arange(R["south"], R["north"], GRID_DEG), R["north"]]

def in_box(lon, lat):
    return ((lon >= R["west"]) & (lon < R["east"]) &
            (lat >= R["south"]) & (lat < R["north"]))

def save_json(value, name):
    (OUT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

NX, NY = len(LON_EDGES)-1, len(LAT_EDGES)-1
CELL_INDEX = pd.MultiIndex.from_product([range(NY), range(NX)], names=["iy", "ix"])

def with_cells(frame):
    result = frame.copy()
    result["ix"] = np.searchsorted(LON_EDGES, result["lon"], side="right") - 1
    result["iy"] = np.searchsorted(LAT_EDGES, result["lat"], side="right") - 1
    return result

def support_table(frame):
    b = with_cells(frame)
    return b.groupby(["iy", "ix"]).agg(obs=("id", "size"), drifters=("id", "nunique")).reindex(CELL_INDEX, fill_value=0)

def map_values(ax, series, title, log=False):
    a = series.reindex(CELL_INDEX).to_numpy().reshape(NY, NX).astype(float)
    a[a == 0] = np.nan
    if log:
        a = np.log10(a)
    mesh = ax.pcolormesh(LON_EDGES, LAT_EDGES, a, shading="flat", cmap="viridis")
    ax.set(xlabel="Longitude (E)", ylabel="Latitude (N)", title=title)
    ax.set_aspect(1 / np.cos(np.deg2rad((R["south"] + R["north"]) / 2)))
    plt.colorbar(mesh, ax=ax, shrink=.75)



def load_processed():
    """Read stage 01 outputs for use by subsequent stages in separate processes."""
    required = [META, CLEAN_CACHE, REGIONAL_CACHE, READY]
    if not all(path.exists() for path in required):
        raise FileNotFoundError("Run 01_data_processing.py to completion first.")
    source = json.loads(META.read_text(encoding="utf-8"))
    ready = json.loads(READY.read_text(encoding="utf-8"))
    if source["region"] != R or ready["region"] != R:
        raise ValueError("Cached outputs use a different region. Rerun stage 01.")
    clean = pd.read_pickle(CLEAN_CACHE)
    regional = pd.read_pickle(REGIONAL_CACHE)
    return clean, regional, source
