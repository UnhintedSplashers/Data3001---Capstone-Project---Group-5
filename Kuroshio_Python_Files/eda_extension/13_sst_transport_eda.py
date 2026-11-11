"""Describe observed SST on formal 168-hour segments; no warm-water or fish forecast."""
import numpy as np
import pandas as pd
from eda_extension_common import (
    add_calendar, base_parser, inside, load_inputs, plt, prepare_output, provenance, save_json,
)


def clean_sst(tracks, config):
    if "sst" not in tracks:
        raise ValueError("No SST field configured in tracks.sst. Inspect the cache; re-export SST if absent.")
    sc = config["sst"]
    unit = sc.get("unit")
    if unit not in {"C", "K"}:
        raise ValueError("SST unit must be explicitly C or K, verified from source_metadata.json.")
    numeric = pd.to_numeric(tracks.sst, errors="coerce").replace([np.inf, -np.inf], np.nan)
    celsius = numeric - 273.15 if unit == "K" else numeric
    reason = pd.Series("available", index=tracks.index)
    reason.loc[numeric.isna()] = "missing_or_nonnumeric"
    if "sst_qc" in tracks:
        allowed = {str(v).strip().lower() for v in sc.get("accepted_qc_values", [])}
        if not allowed:
            raise ValueError("SST QC field configured: explicitly set accepted_qc_values.")
        accepted = tracks.sst_qc.astype(str).str.strip().str.lower().isin(allowed)
        reason.loc[reason.eq("available") & ~accepted] = "source_qc_not_accepted"
    lo, hi = sc["review_min_c"], sc["review_max_c"]
    if not np.isfinite([lo, hi]).all() or lo >= hi:
        raise ValueError("Invalid explicit SST review bounds.")
    reason.loc[reason.eq("available") & ~celsius.between(lo, hi)] = "outside_review_range"
    return celsius.where(reason.eq("available")), reason


def summarize(frame, groups):
    result = frame.groupby(groups, dropna=False).agg(
        endpoint_valid_segments=("drifter_id", "size"), distinct_drifters=("drifter_id", "nunique"),
        start_sst_available=("start_sst_c", "count"), end_sst_available=("end_sst_c", "count"),
        paired_sst_segments=("paired_sst", "sum"), start_mean_c=("start_sst_c", "mean"),
        end_mean_c=("end_sst_c", "mean"), paired_start_mean_c=("paired_start_sst_c", "mean"),
        paired_end_mean_c=("paired_end_sst_c", "mean"), delta_mean_c=("delta_sst_c", "mean"),
        delta_median_c=("delta_sst_c", "median"))
    paired_drifters = frame.loc[frame.paired_sst].groupby(groups, dropna=False).drifter_id.nunique()
    result["paired_sst_drifters"] = paired_drifters.reindex(result.index, fill_value=0)
    result["paired_sst_fraction"] = result.paired_sst_segments / result.endpoint_valid_segments
    return result.reset_index()


def main():
    p = base_parser(__doc__)
    args = p.parse_args()
    tracks, segments, config, counts = load_inputs(args)
    tracks["sst_c"], tracks["sst_status"] = clean_sst(tracks, config)
    frame = segments.copy()
    frame["end_time"] = frame.start_time + pd.Timedelta(hours=168)
    obs = tracks[["drifter_id", "time", "lon", "lat", "sst_c", "sst_status"]]
    for prefix, time_col in [("start", "start_time"), ("end", "end_time")]:
        rename = {"time": time_col, "lon": f"{prefix}_lon", "lat": f"{prefix}_lat",
                  "sst_c": f"{prefix}_sst_c", "sst_status": f"{prefix}_sst_status"}
        frame = frame.merge(obs.rename(columns=rename), on=["drifter_id", time_col], how="left", validate="many_to_one")
        if frame[f"{prefix}_sst_status"].isna().any() or not np.isfinite(frame[[f"{prefix}_lon", f"{prefix}_lat"]]).all().all():
            raise ValueError("Formal valid segments lack exact valid start/end observations. Check source versions and configured timestamps.")
    if not inside(frame.start_lon, frame.start_lat).all():
        raise ValueError("Formal segment starts must be inside R.")
    frame["out_at_day7"] = ~inside(frame.end_lon, frame.end_lat)
    frame["paired_sst"] = frame.start_sst_c.notna() & frame.end_sst_c.notna()
    frame["paired_start_sst_c"] = frame.start_sst_c.where(frame.paired_sst)
    frame["paired_end_sst_c"] = frame.end_sst_c.where(frame.paired_sst)
    frame["delta_sst_c"] = frame.paired_end_sst_c - frame.paired_start_sst_c
    frame = add_calendar(frame)
    frame["origin_lon_bin"] = 124 + np.floor((frame.start_lon - 124) / 2) * 2
    frame["origin_lat_bin"] = 27 + np.floor((frame.start_lat - 27) / 2) * 2
    out = prepare_output(args)
    frame.to_csv(out / "sst_endpoint_segments.csv", index=False)
    tables = {}
    for name, groups in [("month", ["month"]), ("season", ["season"]), ("year", ["year"]),
                         ("origin_grid", ["origin_lon_bin", "origin_lat_bin"]), ("day7_outcome", ["out_at_day7"])]:
        tables[name] = summarize(frame, groups)
        tables[name].to_csv(out / f"sst_by_{name}.csv", index=False)
    summarize(frame, ["drifter_id"]).to_csv(out / "sst_by_drifter.csv", index=False)
    # Counts at observed destinations: descriptive samples, never ambient water density.
    dest = frame.loc[~frame.out_at_day7].copy()
    dest["destination_lon_bin"] = 124 + np.floor((dest.end_lon - 124) / 2) * 2
    dest["destination_lat_bin"] = 27 + np.floor((dest.end_lat - 27) / 2) * 2
    destination_table = summarize(dest, ["destination_lon_bin", "destination_lat_bin"])
    destination_table.to_csv(out / "sst_by_destination_grid.csv", index=False)
    quality = pd.concat([frame.start_sst_status.value_counts().rename("start_count"), frame.end_sst_status.value_counts().rename("end_count")], axis=1).fillna(0).astype(int)
    quality.rename_axis("sst_status").reset_index().to_csv(out / "sst_availability.csv", index=False)
    paired = int(frame.paired_sst.sum())
    save_json(out / "sst_summary.json", {"endpoint_valid_segments": len(frame), "paired_sst_segments": paired,
        "paired_sst_fraction": paired/len(frame), "paired_sst_drifters": int(frame.loc[frame.paired_sst, "drifter_id"].nunique()),
        "source_qc_applied": "sst_qc" in tracks,
        "caution": "Observed SST differences along selected moving drifters are not warming trends, conserved heat transport, ambient warm-water density, fish abundance or debris counts. SST availability does not alter formal endpoint membership. Segment-weighted summaries contain dependent overlapping windows; no inferential uncertainty is estimated."})
    save_json(out / "run_manifest.json", provenance(args, config, counts))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5), constrained_layout=True)
    axes[0].bar(["Formal valid", "Start SST", "End SST", "Paired SST"], [len(frame), int(frame.start_sst_c.notna().sum()), int(frame.end_sst_c.notna().sum()), paired], color="#168a8a")
    axes[0].tick_params(axis="x", labelrotation=25)
    axes[0].set(ylabel="Segments", title=f"SST availability ({args.scope})")
    good = frame.loc[frame.paired_sst]
    if paired:
        axes[1].hist(good.delta_sst_c, bins=min(30, max(3, int(np.sqrt(paired)))), color="#278da1", edgecolor="white")
        axes[1].axvline(0, color="#475569", linewidth=1)
        axes[2].scatter(good.start_sst_c, good.end_sst_c, s=12, alpha=0.35, color="#168a8a")
        lo = float(min(good.start_sst_c.min(), good.end_sst_c.min())) - .5
        hi = float(max(good.start_sst_c.max(), good.end_sst_c.max())) + .5
        axes[2].plot([lo, hi], [lo, hi], "--", color="#475569")
    else:
        for ax in axes[1:]:
            ax.text(.5, .5, "No paired SST available", ha="center", transform=ax.transAxes)
    axes[1].set(xlabel="Day-7 minus start SST (C)", ylabel="Segments", title="Observed along-track difference")
    axes[2].set(xlabel="Start SST (C)", ylabel="Day-7 SST (C)", title="Paired observations")
    fig.savefig(out / "sst_overview.png", dpi=200)
    plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5), constrained_layout=True)
    for ax, data, x, y, value, title, label, limits in [
        (axes[0], tables["origin_grid"], "origin_lon_bin", "origin_lat_bin", "paired_sst_fraction", "Paired SST availability by origin", "Paired / endpoint-valid segments", (0, 1)),
        (axes[1], destination_table, "destination_lon_bin", "destination_lat_bin", "end_mean_c", "Observed day-7 SST by destination", "Mean observed SST (C)", (None, None)),
        (axes[2], destination_table, "destination_lon_bin", "destination_lat_bin", "distinct_drifters", "Sampling support at destinations", "Distinct drifters (all valid segments)", (0, None)),
    ]:
        grid = data.pivot(index=y, columns=x, values=value).reindex(index=[27, 29, 31, 33, 35], columns=range(124, 148, 2))
        mesh = ax.pcolormesh(list(range(124, 149, 2)), [27, 29, 31, 33, 35, 36], grid.to_numpy(),
                             cmap="viridis", vmin=limits[0], vmax=limits[1], shading="flat")
        ax.set(xlabel="Longitude (E)", ylabel="Latitude (N)", title=title)
        fig.colorbar(mesh, ax=ax, label=label)
    fig.suptitle(f"Descriptive nominal bins; no coastline mask ({args.scope})", fontsize=11)
    fig.savefig(out / "sst_spatial_overview.png", dpi=200)
    plt.close(fig)
    print(f"Saved SST EDA: {out.resolve()} ({paired}/{len(frame)} paired; scope={args.scope})")


if __name__ == "__main__":
    main()
