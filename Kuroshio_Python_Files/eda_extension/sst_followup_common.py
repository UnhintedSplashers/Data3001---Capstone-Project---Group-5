"""Validation and plotting helpers for the existing stage-13 CSV handoff."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch

SEASONS = ("DJF", "MAM", "JJA", "SON")
MONTH_SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}
XEDGES = np.arange(124, 149, 2)
YEDGES = np.array([27, 29, 31, 33, 35, 36])
KEY = ["drifter_id", "start_time"]


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def inside(lon, lat):
    return lon.ge(124) & lon.lt(148) & lat.ge(27) & lat.lt(36)


def boolean(series, name):
    result = series.astype(str).str.strip().str.lower().map({"true": True, "false": False})
    if result.isna().any():
        raise ValueError(f"{name}: expected explicit true/false values with no missing entries")
    return result.astype(bool)


def read_segments(path, scope="train"):
    frame = pd.read_csv(path, dtype={"drifter_id": str})
    required = KEY + ["end_time", "split", "start_lon", "start_lat", "end_lon", "end_lat",
                      "start_sst_c", "end_sst_c", "start_sst_status", "end_sst_status", "paired_sst", "out_at_day7", "delta_sst_c"]
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"Stage-13 CSV is missing {sorted(missing)}")
    if frame.drifter_id.isna().any() or frame.drifter_id.str.strip().eq("").any():
        raise ValueError("Missing drifter IDs")
    if not frame.split.isin(["train", "validation", "test"]).all():
        raise ValueError("Unknown/missing split labels")
    source_rows = len(frame)
    if scope != "all":
        frame = frame.loc[frame.split.eq(scope)].copy()
    if frame.empty:
        raise ValueError(f"No rows in requested scope {scope}")
    for name in ["start_time", "end_time"]:
        frame[name] = pd.to_datetime(frame[name], utc=True, errors="raise", format="mixed")
        if frame[name].isna().any():
            raise ValueError(f"Missing {name}")
    if frame.duplicated(KEY).any():
        raise ValueError("Duplicate drifter/start-time segment keys")
    if not (frame.end_time - frame.start_time).eq(pd.Timedelta(hours=168)).all():
        raise ValueError("Every segment must have an exact 168-hour lag")
    for name in ["start_lon", "start_lat", "end_lon", "end_lat", "start_sst_c", "end_sst_c", "delta_sst_c"]:
        frame[name] = pd.to_numeric(frame[name], errors="raise")
        if np.isinf(frame[name]).any():
            raise ValueError(f"Infinite {name}")
    if not np.isfinite(frame[["start_lon", "start_lat", "end_lon", "end_lat"]]).all().all():
        raise ValueError("Nonfinite endpoint coordinates")
    if not frame.start_lon.between(-180, 180).all() or not frame.end_lon.between(-180, 180).all():
        raise ValueError("Expected longitudes normalized to [-180, 180]")
    if not frame.start_lat.between(-90, 90).all() or not frame.end_lat.between(-90, 90).all():
        raise ValueError("Latitude out of range")
    if not inside(frame.start_lon, frame.start_lat).all():
        raise ValueError("Start positions must be inside the project region")
    frame["paired_sst"] = boolean(frame.paired_sst, "paired_sst")
    frame["out_at_day7"] = boolean(frame.out_at_day7, "out_at_day7")
    expected_pair = frame.start_sst_c.notna() & frame.end_sst_c.notna()
    if not frame.paired_sst.eq(expected_pair).all():
        raise ValueError("paired_sst flag disagrees with available temperatures")
    if not frame.out_at_day7.eq(~inside(frame.end_lon, frame.end_lat)).all():
        raise ValueError("OUT flag disagrees with endpoint coordinates")
    for prefix in ["start", "end"]:
        if not frame[f"{prefix}_sst_status"].eq("available").eq(frame[f"{prefix}_sst_c"].notna()).all():
            raise ValueError(f"{prefix} SST status disagrees with numeric availability")
    expected_delta = (frame.end_sst_c - frame.start_sst_c).where(expected_pair)
    if not np.allclose(frame.delta_sst_c, expected_delta, equal_nan=True, atol=1e-4, rtol=0):
        raise ValueError("delta_sst_c disagrees with matched endpoint temperatures")
    derived_season = frame.start_time.dt.month.map(MONTH_SEASON)
    if "season" in frame and not frame.season.eq(derived_season).all():
        raise ValueError("Season labels disagree with UTC start dates")
    frame["season"] = derived_season
    return frame.reset_index(drop=True), {"source_csv_rows": source_rows, "analysed_rows": len(frame), "scope": scope}


def prepare_out(path):
    path = Path(path)
    if path.exists() and any(path.iterdir()):
        raise ValueError(f"Choose a fresh empty output directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def endpoint_observations(frame):
    pieces = []
    for side, time in [("start", "start_time"), ("end", "end_time")]:
        piece = frame[["drifter_id", time, f"{side}_lon", f"{side}_lat", f"{side}_sst_c", f"{side}_sst_status"]].copy()
        piece.columns = ["drifter_id", "time", "lon", "lat", "sst_c", "sst_status"]
        pieces.append(piece)
    joined = pd.concat(pieces, ignore_index=True)
    grouped = joined.groupby(["drifter_id", "time"], sort=False)
    for name in ["lon", "lat", "sst_c"]:
        span = grouped[name].max() - grouped[name].min()
        count = grouped[name].count()
        if span.gt(1e-4).any() or (count.gt(0) & count.lt(grouped.size())).any():
            raise ValueError(f"Repeated ID/time has conflicting {name} observations")
    if grouped.sst_status.nunique(dropna=False).gt(1).any():
        raise ValueError("Repeated ID/time has inconsistent SST QC status")
    return joined.drop_duplicates(["drifter_id", "time"]).sort_values(["drifter_id", "time"])


def season_stats(frame):
    rows = []
    for season in SEASONS:
        group = frame.loc[frame.season.eq(season)]
        paired = group.loc[group.paired_sst]
        end = group.loc[group.end_sst_c.notna()]
        end_sst_inside = end.loc[~end.out_at_day7]
        row = {"season": season, "endpoint_valid_segments": len(group), "distinct_drifters": group.drifter_id.nunique(),
               "paired_sst_segments": len(paired), "paired_sst_drifters": paired.drifter_id.nunique(),
               "paired_fraction": len(paired) / len(group) if len(group) else np.nan,
               "end_sst_segments": len(end), "end_sst_drifters": end.drifter_id.nunique(),
               "end_sst_inside_segments": len(end_sst_inside),
               "end_sst_inside_drifters": end_sst_inside.drifter_id.nunique(),
               "out_segments": int(group.out_at_day7.sum()),
               "paired_start_mean_c": paired.start_sst_c.mean(), "paired_end_mean_c": paired.end_sst_c.mean(),
               "delta_mean_c": paired.delta_sst_c.mean(), "delta_median_c": paired.delta_sst_c.median(),
               "delta_q05_c": paired.delta_sst_c.quantile(.05), "delta_q95_c": paired.delta_sst_c.quantile(.95)}
        rows.append(row)
    return pd.DataFrame(rows)


def seasonal_grid(frame):
    valid = frame.loc[~frame.out_at_day7 & frame.end_sst_c.notna()].copy()
    valid["lon_bin"] = 124 + np.floor((valid.end_lon - 124) / 2) * 2
    valid["lat_bin"] = 27 + np.floor((valid.end_lat - 27) / 2) * 2
    keys = ["season", "lon_bin", "lat_bin"]
    result = valid.groupby(keys).agg(end_sst_segments=("end_sst_c", "size"),
                                    end_sst_drifters=("drifter_id", "nunique"),
                                    mean_end_sst_c=("end_sst_c", "mean"), median_end_sst_c=("end_sst_c", "median"))
    per_drifter = valid.groupby(keys + ["drifter_id"]).end_sst_c.mean()
    result["mean_of_drifter_means_c"] = per_drifter.groupby(level=keys).mean()
    grid = pd.MultiIndex.from_product([SEASONS, XEDGES[:-1], YEDGES[:-1]], names=keys)
    result = result.reindex(grid)
    result[["end_sst_segments", "end_sst_drifters"]] = result[["end_sst_segments", "end_sst_drifters"]].fillna(0).astype(int)
    return result.reset_index()


def land_polygons(path):
    polygons = []
    def walk(obj):
        kind = obj.get("type")
        if kind == "FeatureCollection":
            for item in obj["features"]:
                walk(item)
        elif kind == "Feature":
            if obj.get("geometry"):
                walk(obj["geometry"])
        elif kind == "GeometryCollection":
            for item in obj["geometries"]:
                walk(item)
        elif kind == "Polygon":
            polygons.append(obj["coordinates"])
        elif kind == "MultiPolygon":
            polygons.extend(obj["coordinates"])
        else:
            raise ValueError(f"Expected land polygons; found {kind}")
    walk(read_json(path))
    if not polygons:
        raise ValueError("No land polygons found")
    return polygons


def draw_land(ax, polygons):
    # Nonzero winding: exterior CCW, holes CW. No geometry library is needed.
    for polygon in polygons:
        paths = []
        for index, ring in enumerate(polygon):
            xy = np.asarray(ring, dtype=float)[:, :2]
            if len(xy) < 4 or not np.isfinite(xy).all():
                raise ValueError("Invalid GeoJSON polygon ring")
            if not np.allclose(xy[0], xy[-1]):
                xy = np.vstack([xy, xy[0]])
            area = np.sum(xy[:-1, 0] * xy[1:, 1] - xy[1:, 0] * xy[:-1, 1])
            if (index == 0 and area < 0) or (index > 0 and area > 0):
                xy = xy[::-1]
            codes = np.full(len(xy), MplPath.LINETO, dtype=np.uint8)
            codes[0], codes[-1] = MplPath.MOVETO, MplPath.CLOSEPOLY
            paths.append(MplPath(xy, codes))
        ax.add_patch(PathPatch(MplPath.make_compound_path(*paths), facecolor="#d4d7dc", edgecolor="#555f6c", linewidth=.35, zorder=4))
    ax.set(xlim=(124, 148), ylim=(27, 36), xlabel="Longitude (E)", ylabel="Latitude (N)")
    ax.set_aspect(1 / np.cos(np.deg2rad(31.5)))


def grid_array(table, value, season):
    return table.loc[table.season.eq(season)].pivot(index="lat_bin", columns="lon_bin", values=value).reindex(index=YEDGES[:-1], columns=XEDGES[:-1]).to_numpy()
