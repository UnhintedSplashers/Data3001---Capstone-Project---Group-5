# -*- coding: utf-8 -*-
"""Prepare endpoint-valid segments for spatial transition modelling.

Inputs come from 05_twenty_eight_day_endpoint_diagnostics.py.  This script freezes or
reuses a whole-drifter split, separates land-disconnected waters into distinct
states, assigns start/end points to those states, measures training support on
1° and 2° grids, and exports model-ready endpoint segments.

The day-twenty-eight outside outcome is named OUT_AT_DAY28.  It is an endpoint class,
not an absorbing physical state.  This script does not fit probabilities,
score validation/test data, or make multi-step projections.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import html
from importlib import metadata
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
try:
    import shapely
    from shapely.geometry import box, mapping, shape
    from shapely.ops import unary_union
except ImportError as exc:
    raise SystemExit("Missing shapely. Install the endpoint requirements first.") from exc

BASE = Path(__file__).resolve().parent
UNASSIGNED = "UNASSIGNED"
UNRESOLVED = "UNRESOLVED"
OUT_DAY28 = "OUT_AT_DAY28"
HOURS = 672


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def save_csv(frame: pd.DataFrame, path: Path):
    frame.to_csv(path, index=False, encoding="utf-8-sig")


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def local_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    return (BASE / path).resolve() if not path.is_absolute() else path.resolve()


def find_endpoint_segments(requested: str | None) -> Path:
    if requested:
        path = local_path(requested)
        if path.is_dir():
            path = path / "endpoint_segments.pkl"
        if not path.is_file():
            raise ValueError(f"Cannot find endpoint_segments.pkl: {path}")
        return path
    candidates = set()
    for pattern in [
        "endpoint_segments.pkl",
        "endpoint_check_*/endpoint_segments.pkl",
        "outputs/*/endpoint_check_*/endpoint_segments.pkl",
    ]:
        candidates.update(BASE.glob(pattern))
    complete = []
    for path in candidates:
        summary_path = path.parent / "endpoint_summary.json"
        if summary_path.is_file():
            source = json.loads(summary_path.read_text(encoding="utf-8-sig"))
            if source.get("completed") is True:
                complete.append(path)
    if len(complete) != 1:
        choices = "\n".join(str(p) for p in sorted(complete)) or "(none found)"
        raise ValueError("Specify one 05 endpoint result with --segments. Candidates:\n" + choices)
    return complete[0].resolve()


def in_region(lon, lat, region):
    return ((lon >= region["west"]) & (lon < region["east"]) &
            (lat >= region["south"]) & (lat < region["north"]))


def load_segments(path: Path):
    source_path = path.parent / "endpoint_summary.json"
    if not source_path.is_file():
        raise ValueError("Keep endpoint_summary.json beside endpoint_segments.pkl.")
    source = json.loads(source_path.read_text(encoding="utf-8-sig"))
    rules = source.get("rules", {})
    if source.get("completed") is not True or rules.get("lag_hours") != HOURS:
        raise ValueError("The endpoint run must be complete and use a 672-hour lag.")
    if rules.get("analysis_target") != "exact twenty-eight-day endpoint":
        raise ValueError("Unexpected endpoint analysis target.")
    region = source["region"]
    frame = pd.read_pickle(path)
    required = [
        "id", "start_time", "target_time", "start_lon", "start_lat",
        "day28_lon", "day28_lat", "day28_endpoint_inside_R",
        "observed_outside_within_28d", "returned_by_day28",
        "tracking_valid", "endpoint_valid", "endpoint_label",
    ]
    if not isinstance(frame, pd.DataFrame) or not set(required).issubset(frame.columns):
        raise ValueError("Endpoint segment table does not have the expected 05 schema.")
    frame = frame.copy().reset_index(drop=True)
    if frame["id"].isna().any():
        raise ValueError("Missing drifter IDs.")
    frame["id"] = frame["id"].astype(str)
    for name in ["start_time", "target_time"]:
        frame[name] = pd.to_datetime(frame[name], utc=True, errors="raise")
    if not frame["target_time"].sub(frame["start_time"]).eq(pd.Timedelta(hours=HOURS)).all():
        raise ValueError("Every endpoint target must be exactly 672 hours after the start.")
    if frame.duplicated(["id", "start_time"]).any():
        raise ValueError("Duplicate ID/start_time records found.")
    for name in ["tracking_valid", "endpoint_valid", "day28_endpoint_inside_R",
                 "observed_outside_within_28d", "returned_by_day28"]:
        if not pd.api.types.is_bool_dtype(frame[name]) or frame[name].isna().any():
            raise ValueError(f"{name} must be boolean without missing values.")
    allowed = {"inside", OUT_DAY28, "censored", "excluded_drogue"}
    if not frame["endpoint_label"].isin(allowed).all():
        raise ValueError("Unexpected endpoint labels.")
    if not frame["endpoint_valid"].eq(frame["endpoint_label"].isin(["inside", OUT_DAY28])).all():
        raise ValueError("endpoint_valid and endpoint_label disagree.")
    if (frame["endpoint_valid"] & ~frame["tracking_valid"]).any():
        raise ValueError("An endpoint-valid record is not tracking-valid.")
    for name in ["start_lon", "start_lat", "day28_lon", "day28_lat"]:
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
    if not in_region(frame.start_lon, frame.start_lat, region).all():
        raise ValueError("A daily start lies outside the declared region.")
    inside = frame["endpoint_label"].eq("inside")
    if not in_region(frame.loc[inside, "day28_lon"], frame.loc[inside, "day28_lat"], region).all():
        raise ValueError("An inside endpoint lacks a valid in-region day-twenty-eight position.")
    outside = frame["endpoint_label"].eq(OUT_DAY28)
    if in_region(frame.loc[outside, "day28_lon"], frame.loc[outside, "day28_lat"], region).any():
        raise ValueError("An OUT_AT_DAY28 record has an in-region endpoint.")
    if (frame.loc[outside, "observed_outside_within_28d"] == False).any():  # noqa: E712
        raise ValueError("A valid outside endpoint is missing its observed-exit flag.")
    frame.insert(0, "segment_id", np.arange(len(frame), dtype=np.int64))
    return frame, source


def split_drifters(ids, seed, fractions, split_file=None):
    ids = np.array(sorted(set(str(v) for v in ids)), dtype=object)
    if split_file:
        result = pd.read_csv(split_file, dtype={"id": str, "split": str})
        if not {"id", "split"}.issubset(result.columns):
            raise ValueError("Split file must contain id and split columns.")
        result = result[["id", "split"]].copy()
        if result.id.duplicated().any():
            raise ValueError("Split file contains duplicate IDs.")
        if not set(ids).issubset(set(result.id)):
            missing = sorted(set(ids) - set(result.id))[:10]
            raise ValueError(f"Split file is missing endpoint-segment IDs, e.g. {missing}")
        # Keep only IDs represented in the current segment table.  Normally this
        # is the same 785-drifter manifest used by the first-exit model.
        result = result.loc[result.id.isin(ids)].copy()
        if set(result.id) != set(ids):
            raise ValueError("Split manifest does not match the endpoint segment IDs.")
        if not result["split"].isin(["train", "validation", "test"]).all():
            raise ValueError("Split values must be train, validation or test.")
        if set(result["split"]) != {"train", "validation", "test"}:
            raise ValueError("Each split must contain at least one drifter.")
        return result.sort_values("id").reset_index(drop=True)
    if len(fractions) != 3 or any(x <= 0 for x in fractions) or not np.isclose(sum(fractions), 1):
        raise ValueError("Supply three positive split fractions that sum to one.")
    n_train, n_val = int(len(ids) * fractions[0]), int(len(ids) * fractions[1])
    if min(n_train, n_val, len(ids) - n_train - n_val) < 1:
        raise ValueError("Too few drifters for three non-empty partitions.")
    perm = np.random.default_rng(seed).permutation(ids)
    labels = ["train"] * n_train + ["validation"] * n_val + ["test"] * (len(ids) - n_train - n_val)
    return pd.DataFrame({"id": perm, "split": labels}).sort_values("id").reset_index(drop=True)


def polygons(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type in ["MultiPolygon", "GeometryCollection"]:
        return [p for g in geometry.geoms for p in polygons(g)]
    return []


def region_box(region):
    return box(region["west"], region["south"], region["east"], region["north"])


def load_land(path: Path, region):
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    coverage = payload.get("coverage_bbox")
    if not coverage or not box(*coverage).covers(region_box(region)):
        raise ValueError("Land GeoJSON coverage_bbox must cover the full study region.")
    if payload.get("type") != "FeatureCollection":
        raise ValueError("Land file must be a WGS84 polygon FeatureCollection.")
    parts = []
    for feature in payload["features"]:
        geom = shape(feature["geometry"])
        if geom.geom_type not in ["Polygon", "MultiPolygon"] or not geom.is_valid:
            raise ValueError("Invalid/non-polygon geometry in land file.")
        parts.append(geom.intersection(region_box(region)))
    land = unary_union(parts)
    return land, payload.get("source", {})


def build_grid(region, degree, land):
    x = np.r_[np.arange(region["west"], region["east"], degree), region["east"]]
    y = np.r_[np.arange(region["south"], region["north"], degree), region["north"]]
    cells, states, geometries = [], [], {}
    for iy in range(len(y) - 1):
        for ix in range(len(x) - 1):
            cell_id = f"g{degree:g}_r{iy:02d}_c{ix:02d}"
            rectangle = box(x[ix], y[iy], x[ix+1], y[iy+1])
            water = rectangle.difference(land)
            components = sorted(polygons(water), key=lambda p: (-p.area, *p.bounds))
            cells.append({
                "cell_id": cell_id, "ix": ix, "iy": iy,
                "west": x[ix], "east": x[ix+1], "south": y[iy], "north": y[iy+1],
                "water_components": len(components),
                "contains_land": bool(rectangle.intersection(land).area > 0),
                "land_separates_water": len(components) > 1,
            })
            for k, polygon in enumerate(components, start=1):
                state_id = f"{cell_id}_w{k:02d}"
                point = polygon.representative_point()
                states.append({
                    "state_id": state_id, "cell_id": cell_id, "component": k,
                    "components_in_cell": len(components),
                    "representative_lon": point.x, "representative_lat": point.y,
                })
                geometries[state_id] = polygon
    if not states:
        raise ValueError("No water states found with the supplied land mask.")
    return pd.DataFrame(cells), pd.DataFrame(states), geometries, x, y


def assign_points(lon, lat, region, land, cells, states, geometries, x, y):
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    result = np.full(len(lon), UNASSIGNED, dtype=object)
    reasons = np.full(len(lon), "outside_region_or_invalid", dtype=object)
    nominal = np.full(len(lon), UNASSIGNED, dtype=object)
    regional = np.isfinite(lon) & np.isfinite(lat) & in_region(lon, lat, region)
    loc = np.flatnonzero(regional)
    if not len(loc):
        return result, reasons, nominal
    points = shapely.points(lon[loc], lat[loc])
    on_land = shapely.covers(land, points)
    reasons[loc] = np.where(on_land, "on_or_inside_land_mask", "no_water_component")
    ix = np.searchsorted(x, lon, side="right") - 1
    iy = np.searchsorted(y, lat, side="right") - 1
    on_land_full = np.zeros(len(lon), dtype=bool)
    on_land_full[loc] = on_land
    grouped_states = {key: group for key, group in states.groupby("cell_id", sort=False)}
    for cell in cells.itertuples(index=False):
        selected = np.flatnonzero(regional & (ix == cell.ix) & (iy == cell.iy))
        nominal[selected] = cell.cell_id
        eligible = selected[~on_land_full[selected]]
        if not len(eligible) or cell.cell_id not in grouped_states:
            continue
        pts = shapely.points(lon[eligible], lat[eligible])
        hits = np.zeros(len(eligible), dtype=int)
        chosen = np.full(len(eligible), UNASSIGNED, dtype=object)
        for state_id in grouped_states[cell.cell_id].state_id:
            mask = shapely.covers(geometries[state_id], pts)
            hits += mask
            chosen[mask] = state_id
        unique = hits == 1
        result[eligible[unique]] = chosen[unique]
        reasons[eligible[unique]] = "assigned"
        reasons[eligible[hits > 1]] = "ambiguous_water_boundary"
    return result, reasons, nominal


def annotate_segments(frame, region, land, grid):
    cells, states, geometries, x, y = grid
    result = frame.copy()
    origin, reason, nominal = assign_points(
        frame.start_lon, frame.start_lat, region, land, cells, states, geometries, x, y
    )
    result["origin_cell"] = nominal
    result["origin_state"] = origin
    result["origin_geometry_status"] = reason
    result["destination_state"] = "NOT_MODELLED"
    result["destination_geometry_status"] = "not_endpoint_valid"

    valid = result.endpoint_valid
    out = valid & result.endpoint_label.eq(OUT_DAY28)
    result.loc[out, "destination_state"] = OUT_DAY28
    result.loc[out, "destination_geometry_status"] = "outside_R_at_day28"

    inside = valid & result.endpoint_label.eq("inside")
    dest, why, _ = assign_points(
        result.loc[inside, "day28_lon"], result.loc[inside, "day28_lat"],
        region, land, cells, states, geometries, x, y
    )
    result.loc[inside, "destination_state"] = np.where(dest == UNASSIGNED, UNRESOLVED, dest)
    result.loc[inside, "destination_geometry_status"] = why
    return result


def counts(frame, key, prefix):
    return frame.groupby(key).agg(**{
        prefix + "_segments": ("id", "size"),
        prefix + "_drifters": ("id", "nunique"),
    })


def training_support(frame, cells, states, threshold):
    train = frame.loc[frame["split"].eq("train")]
    valid = train.loc[train.endpoint_valid]
    nominal = cells.merge(
        counts(valid, "origin_cell", "train_valid"), left_on="cell_id", right_index=True, how="left"
    ).fillna({"train_valid_segments": 0, "train_valid_drifters": 0})
    nominal["passes_count_threshold"] = nominal.train_valid_drifters.ge(threshold)

    result = states.copy().set_index("state_id")
    for selected, prefix in [
        (train, "train_start"),
        (train.loc[train.tracking_valid], "train_tracking"),
        (valid, "train_valid"),
    ]:
        result = result.join(counts(selected.loc[selected.origin_state.ne(UNASSIGNED)], "origin_state", prefix))

    masks = {
        "train_inside_day28_outcomes": valid.endpoint_label.eq("inside"),
        "train_OUT_AT_DAY28_outcomes": valid.endpoint_label.eq(OUT_DAY28),
        "train_ever_exit_outcomes": valid.observed_outside_within_28d,
        "train_returned_by_day28_outcomes": valid.returned_by_day28,
        "train_unresolved_destinations": valid.destination_state.eq(UNRESOLVED),
    }
    for label, mask in masks.items():
        result[label] = valid.loc[mask].groupby("origin_state").size()
    count_columns = [name for name in result if name.startswith("train_")]
    result[count_columns] = result[count_columns].fillna(0).astype(int)
    result["drogue_removed_segments"] = result.train_tracking_segments - result.train_valid_segments
    result["passes_count_threshold"] = result.train_valid_drifters.ge(threshold)
    result["needs_coast_review"] = result.components_in_cell.gt(1)
    result["support_basis"] = "training-only endpoint-valid segments"
    result["release_status"] = np.where(
        result.passes_count_threshold,
        "candidate_pending_geographic_and_scientific_review",
        "unsupported_at_this_threshold",
    )
    result = result.reset_index()
    for name in ["train_valid_segments", "train_valid_drifters"]:
        nominal[name] = nominal[name].astype(int)
    return result, nominal


def annual_screening(frame):
    train = frame.loc[frame["split"].eq("train")].assign(year=lambda x: x.start_time.dt.year)
    first, last = int(frame.start_time.dt.year.min()), int(frame.start_time.dt.year.max())
    result = pd.DataFrame(index=pd.Index(range(first, last + 1), name="year"))
    for selected, prefix in [
        (train, "eligible"),
        (train.loc[train.tracking_valid], "tracking"),
        (train.loc[train.endpoint_valid], "retained"),
    ]:
        result = result.join(counts(selected, "year", prefix))
    return result.fillna(0).astype(int).reset_index()


def export_geojson(path, states, geometries, region):
    features = [
        {"type": "Feature", "properties": row, "geometry": mapping(geometries[row["state_id"]])}
        for row in states.to_dict(orient="records")
    ]
    write_json(path, {
        "type": "FeatureCollection", "region": region,
        "coordinate_reference_system": "WGS84 longitude latitude in degrees",
        "features": features,
    })


def polygon_patch(polygon, **kwargs):
    from matplotlib.path import Path as MplPath
    from matplotlib.patches import PathPatch
    from shapely.geometry.polygon import orient
    polygon = orient(polygon, sign=1.0)
    vertices, codes = [], []
    for ring in [polygon.exterior, *polygon.interiors]:
        xy = np.asarray(ring.coords)
        vertices.extend(xy)
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(xy) - 2) + [MplPath.CLOSEPOLY])
    return PathPatch(MplPath(vertices, codes), **kwargs)


def make_plots(out, region, land, grid, support, annual, threshold, label):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    from matplotlib.cm import ScalarMappable
    from matplotlib.patches import Rectangle

    cells, states, geometries, _, _ = grid

    def background(ax):
        for polygon in polygons(land):
            ax.add_patch(polygon_patch(polygon, facecolor="#d8d8d8", edgecolor="#666666", linewidth=.35, zorder=3))
        ax.set(xlim=(region["west"], region["east"]), ylim=(region["south"], region["north"]),
               xlabel="Longitude (E)", ylabel="Latitude (N)")
        ax.set_aspect(1 / np.cos(np.deg2rad((region["south"] + region["north"]) / 2)))

    cmap = plt.get_cmap("viridis")
    norm = Normalize(0, max(1, int(support.train_valid_drifters.max())))
    fig, axes = plt.subplots(2, 1, figsize=(11, 9), constrained_layout=True)
    for state in states.itertuples(index=False):
        axes[0].add_patch(polygon_patch(geometries[state.state_id], facecolor="#e4f0f5", edgecolor="#8ca4af", linewidth=.4))
    for cell in cells.itertuples(index=False):
        axes[0].add_patch(Rectangle(
            (cell.west, cell.south), cell.east-cell.west, cell.north-cell.south,
            facecolor="none", edgecolor="#d55e00" if cell.land_separates_water else "#9a9a9a",
            linewidth=1.6 if cell.land_separates_water else .5, zorder=4
        ))
    for row in support.itertuples(index=False):
        color = cmap(norm(row.train_valid_drifters)) if row.train_valid_drifters else "#f4f4f4"
        axes[1].add_patch(polygon_patch(geometries[row.state_id], facecolor=color, edgecolor="#888888", linewidth=.3))
    for ax in axes:
        background(ax)
    axes[0].set_title(f"{label}: orange outlines identify land-separated water components")
    axes[1].set_title(f"Endpoint-valid training drifters per water state; threshold {threshold} is provisional")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes[1], shrink=.75,
                 label="Distinct endpoint-valid training drifters")
    fig.supxlabel("Grey = land. Unsampled water = pale grey. No fitted probabilities.", fontsize=9)
    fig.savefig(out / f"endpoint_coast_and_training_support_{label}.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True, constrained_layout=True)
    for ax, suffix, ylabel in zip(axes, ["segments", "drifters"], ["Segments", "Distinct drifters"]):
        ax.plot(annual.year, annual["tracking_" + suffix], label="Complete tracking to day 28")
        ax.plot(annual.year, annual["retained_" + suffix], label="After full-window drogue screening")
        ax.set_ylabel(ylabel)
        ax.grid(alpha=.2)
        ax.legend()
    axes[-1].set_xlabel("Start year; final year may be incomplete")
    fig.suptitle("Training coverage for exact twenty-eight-day endpoints")
    fig.savefig(out / "endpoint_annual_train.png", dpi=160)
    plt.close(fig)


def write_html(out, summary):
    blocks = [
        "<h1>Endpoint training support and coastal grid audit</h1>",
        "<p>This report uses exact day-twenty-eight endpoint labels. OUT_AT_DAY28 is not an absorbing physical state.</p>",
        "<p>The support threshold is provisional. Test outcomes are not inspected here.</p>",
    ]
    for name in summary.get("grids", {}):
        filename = f"endpoint_coast_and_training_support_{name}.png"
        if (out / filename).exists():
            blocks.append(f"<h2>{html.escape(name)}</h2><img src='{filename}'>")
    if (out / "endpoint_annual_train.png").exists():
        blocks.append("<h2>Training coverage by year</h2><img src='endpoint_annual_train.png'>")
    blocks.append("<h2>Audit summary</h2><pre>" + html.escape(json.dumps(summary, ensure_ascii=False, indent=2)) + "</pre>")
    (out / "endpoint_training_coast_report.html").write_text(
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>Endpoint training support</title>"
        "<style>body{font:16px/1.55 Arial,sans-serif;max-width:1100px;margin:30px auto;padding:0 20px;color:#202020}"
        "img{max-width:100%}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}</style>" +
        "\n".join(blocks) + "</html>", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segments", help="05 endpoint output folder or endpoint_segments.pkl")
    parser.add_argument("--land", default="kuroshio_land_10m.geojson", help="WGS84 land polygon GeoJSON")
    parser.add_argument("--split-file", help="Reuse the fixed drifter_split.csv")
    parser.add_argument("--output-dir", help="Optional new empty output directory")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--fractions", type=float, nargs=3, default=[.70, .15, .15], metavar=("TRAIN", "VAL", "TEST"))
    parser.add_argument("--min-drifters", type=int, default=20, help="Provisional training support threshold")
    parser.add_argument("--grids", type=float, nargs="+", default=[1., 2.])
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    summary = {"completed": False, "run_at_utc": datetime.now(timezone.utc).isoformat(), "grids": {}, "warnings": []}
    out = None
    try:
        if args.min_drifters < 1 or any(not np.isfinite(g) or g <= 0 for g in args.grids):
            raise ValueError("Grid sizes and minimum drifter count must be positive.")
        path = find_endpoint_segments(args.segments)
        print("[1/4] Reading endpoint segments:", path, flush=True)
        frame, source = load_segments(path)
        region = source["region"]

        if args.output_dir:
            out = local_path(args.output_dir)
            if out.exists() and any(out.iterdir()):
                raise ValueError("Use a new empty --output-dir.")
            out.mkdir(parents=True, exist_ok=True)
        else:
            out = path.parent / ("endpoint_training_coast_check_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%fZ"))
            out.mkdir()

        summary.update({
            "analysis_target": "exact twenty-eight-day endpoint",
            "lag_hours": HOURS,
            "input_segments": str(path),
            "input_sha256": file_hash(path),
            "region": region,
            "source_05_summary": str(path.parent / "endpoint_summary.json"),
            "pooled_endpoint_valid_segments": int(frame.endpoint_valid.sum()),
            "pooled_endpoint_contributing_drifters": int(frame.loc[frame.endpoint_valid, "id"].nunique()),
            "support_threshold": args.min_drifters,
            "threshold_is_provisional": True,
            "OUT_definition": "OUT_AT_DAY28 = exact 672-hour endpoint outside R",
            "package_versions": {n: metadata.version(n) for n in ["pandas", "numpy", "shapely", "matplotlib"]},
        })

        split_path = local_path(args.split_file) if args.split_file else None
        split = split_drifters(frame.id, args.seed, args.fractions, split_path)
        save_csv(split, out / "drifter_split.csv")
        frame = frame.merge(split, on="id", how="left", validate="many_to_one")
        summary["split"] = {
            "method": "reused manifest" if split_path else "seeded permutation of sorted complete drifter IDs",
            "source_manifest": str(split_path) if split_path else None,
            "seed": None if split_path else args.seed,
            "requested_fractions": None if split_path else args.fractions,
            "drifters": {k: int(v) for k, v in split["split"].value_counts().items()},
            "test_outcomes_used_for_model_selection": False,
        }
        summary["training_counts"] = {
            "candidate_segments": int(frame["split"].eq("train").sum()),
            "tracking_valid_segments": int((frame["split"].eq("train") & frame.tracking_valid).sum()),
            "endpoint_valid_segments": int((frame["split"].eq("train") & frame.endpoint_valid).sum()),
            "endpoint_contributing_drifters": int(frame.loc[frame["split"].eq("train") & frame.endpoint_valid, "id"].nunique()),
        }

        print("[2/4] Splitting coastal waters and assigning endpoint states...", flush=True)
        land_path = local_path(args.land)
        land, land_source = load_land(land_path, region)
        summary["land"] = {"file": str(land_path), "sha256": file_hash(land_path), "source": land_source}
        annual = annual_screening(frame)
        save_csv(annual, out / "endpoint_screening_annual_train.csv")

        for degree in sorted(set(args.grids)):
            name = f"{degree:g}deg"
            grid = build_grid(region, degree, land)
            cells, states, geometries, _, _ = grid
            assigned = annotate_segments(frame, region, land, grid)
            support, nominal = training_support(assigned, cells, states, args.min_drifters)
            save_csv(cells, out / f"coast_cells_{name}.csv")
            save_csv(nominal, out / f"endpoint_nominal_support_train_{name}.csv")
            save_csv(support, out / f"endpoint_water_state_support_train_{name}.csv")
            candidates = support.loc[support.passes_count_threshold].sort_values(
                ["train_valid_drifters", "train_valid_segments", "state_id"], ascending=[False, False, True]
            ).copy()
            candidates["scientific_role"] = ""
            candidates["selection_reason"] = ""
            save_csv(candidates, out / f"endpoint_release_candidates_{name}.csv")
            export_geojson(out / f"water_states_{name}.geojson", states, geometries, region)

            valid = assigned.loc[assigned.endpoint_valid].copy()
            valid.to_pickle(out / f"endpoint_model_segments_{name}.pkl")
            valid.to_csv(out / f"endpoint_model_segments_{name}.csv.gz", index=False, compression="gzip")

            training = valid.loc[valid["split"].eq("train")]
            issues = training.loc[
                training.origin_state.eq(UNASSIGNED) | training.destination_state.eq(UNRESOLVED)
            ]
            save_csv(issues, out / f"endpoint_geometry_issues_train_{name}.csv")
            supported_states = set(support.loc[support.passes_count_threshold, "state_id"])
            ginfo = {
                "rectangular_cells": len(cells),
                "land_only_cells": int(cells.water_components.eq(0).sum()),
                "cells_with_land_separated_waters": int(cells.land_separates_water.sum()),
                "water_states_after_splitting": len(states),
                "nominal_cells_passing_training_count_threshold": int(nominal.passes_count_threshold.sum()),
                "water_states_passing_training_count_threshold": int(support.passes_count_threshold.sum()),
                "training_valid_segments_with_unassigned_origin": int(training.origin_state.eq(UNASSIGNED).sum()),
                "training_inside_endpoints_with_unresolved_destination": int(training.destination_state.eq(UNRESOLVED).sum()),
                "training_supported_origin_segment_fraction": float(training.origin_state.isin(supported_states).mean()) if len(training) else None,
                "training_day28_OUT_segments": int(training.destination_state.eq(OUT_DAY28).sum()),
                "training_returned_by_day28_segments": int(training.returned_by_day28.sum()),
                "support_uses_training_only": True,
            }
            summary["grids"][name] = ginfo
            if not args.no_plots:
                make_plots(out, region, land, grid, support, annual, args.min_drifters, name)
            print(name, ":", ginfo["water_states_passing_training_count_threshold"],
                  "water states pass the provisional endpoint support threshold.", flush=True)

        print("[3/4] Writing audit summary...", flush=True)
        summary["interpretation"] = [
            "Counts are training-only diagnostics; no fitted probabilities or test-set scores are produced here.",
            "OUT_AT_DAY28 is determined only by the exact day-twenty-eight endpoint. A trajectory may leave R and return before day twenty-eight.",
            "returned_by_day28 is retained as a separate process diagnostic rather than changing the endpoint destination class.",
            "UNASSIGNED origins cannot define a fitted row. UNRESOLVED inside endpoints remain explicit and are never relabelled OUT.",
            "The whole-drifter split is frozen; validation tunes later choices and the test split remains untouched.",
            "Passing the provisional support threshold is not an accuracy guarantee.",
        ]
        summary["completed"] = True
        write_json(out / "endpoint_training_coast_summary.json", summary)
        write_html(out, summary)
        print("[4/4] Complete:", out, flush=True)
        print("Next use 07_endpoint_fit_and_validate.py with this folder.", flush=True)
        return 0
    except Exception as exc:
        summary["error"] = f"{type(exc).__name__}: {exc}"
        if out:
            write_json(out / "endpoint_training_coast_summary.json", summary)
            write_html(out, summary)
        print("Stopped:", summary["error"], file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
