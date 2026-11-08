# -*- coding: utf-8 -*-
"""共享设置与小工具。保持与三个主文件在同一文件夹；无需单独运行。"""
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
    """读取第一步写出的数据；后两步可以在新的 Python 进程中独立运行。"""
    required = [META, CLEAN_CACHE, REGIONAL_CACHE, READY]
    if not all(path.exists() for path in required):
        raise FileNotFoundError("请先完整运行 01_data_processing.py，再运行当前文件。")
    source = json.loads(META.read_text(encoding="utf-8"))
    ready = json.loads(READY.read_text(encoding="utf-8"))
    if source["region"] != R or ready["region"] != R:
        raise ValueError("输出数据与当前区域不一致，请重新运行第一步。")
    clean = pd.read_pickle(CLEAN_CACHE)
    regional = pd.read_pickle(REGIONAL_CACHE)
    return clean, regional, source

