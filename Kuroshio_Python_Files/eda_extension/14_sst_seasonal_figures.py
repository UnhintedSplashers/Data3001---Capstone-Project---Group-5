"""Validate stage-13 SST records, export tail checks, and draw seasonal SST maps."""
from pathlib import Path
import argparse
import platform

import numpy as np
import pandas as pd
from matplotlib import colors
from matplotlib.patches import Patch, Rectangle

from sst_followup_common import (
    SEASONS, XEDGES, YEDGES, digest, draw_land, endpoint_observations, grid_array,
    land_polygons, plt, prepare_out, read_segments, season_stats, seasonal_grid, write_json,
)


def plot_maps(grid, stats, land, out, minimum, scope):
    supported = grid.end_sst_drifters.ge(minimum) & grid.mean_end_sst_c.notna()
    values = grid.loc[supported, "mean_end_sst_c"]
    lo = float(np.floor(values.min())) if len(values) else 0.0
    hi = float(np.ceil(values.max())) if len(values) else 1.0
    if hi <= lo:
        hi = lo + 1
    norm = colors.Normalize(lo, hi)
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad("white")
    for mode in ["temperature", "support"]:
        fig = plt.figure(figsize=(14, 7.4))
        axes = np.array([[fig.add_axes([.065, .54, .38, .325]), fig.add_axes([.52, .54, .38, .325])],
                         [fig.add_axes([.065, .12, .38, .325]), fig.add_axes([.52, .12, .38, .325])]])
        cax = fig.add_axes([.925, .12, .016, .745])
        if mode == "support":
            support_max = max(int(grid.end_sst_drifters.max()), 1)
            active_norm = colors.Normalize(0, support_max)
        else:
            active_norm = norm
        for ax, season in zip(axes.ravel(), SEASONS):
            count = grid_array(grid, "end_sst_drifters", season)
            if mode == "temperature":
                value = grid_array(grid, "mean_end_sst_c", season)
                value = np.ma.masked_where((count < minimum) | ~np.isfinite(value), value)
            else:
                value = np.ma.masked_where(count == 0, count)
            mesh = ax.pcolormesh(XEDGES, YEDGES, value, cmap=cmap, norm=active_norm, shading="flat", rasterized=True)
            if mode == "temperature":
                for yi, xi in np.argwhere((count > 0) & (count < minimum)):
                    ax.add_patch(Rectangle((XEDGES[xi], YEDGES[yi]), XEDGES[xi+1]-XEDGES[xi], YEDGES[yi+1]-YEDGES[yi],
                                           facecolor="#f0f0f0", edgecolor="#aaa", hatch="///", linewidth=.2, zorder=3))
            draw_land(ax, land)
            s = stats.loc[stats.season.eq(season)].iloc[0]
            ax.set_title(f"{season}: {int(s.end_sst_inside_segments):,} in-region SST records, {int(s.end_sst_inside_drifters):,} drifters", fontsize=10)
            ax.set_xticks([124, 130, 136, 142, 148])
            ax.set_yticks([27, 30, 33, 36])
        label = "Mean observed day-7 SST (C)" if mode == "temperature" else "Distinct drifters with valid day-7 SST"
        fig.colorbar(mesh, cax=cax, label=label)
        if mode == "temperature":
            title = f"Day-7 SST by start season ({scope}) | shared color scale"
            legend = [Patch(facecolor="#d4d7dc", edgecolor="#555f6c", label="Land"),
                      Patch(facecolor="white", edgecolor="#aaa", label="No valid endpoint SST"),
                      Patch(facecolor="#f0f0f0", edgecolor="#aaa", hatch="///", label=f"1-{minimum-1} SST drifters; mean hidden" if minimum > 1 else "No low-count masking")]
        else:
            title = f"SST sampling by start season ({scope}) | counts use the mapped temperatures"
            legend = [Patch(facecolor="#d4d7dc", edgecolor="#555f6c", label="Land"), Patch(facecolor="white", edgecolor="#aaa", label="No valid endpoint SST")]
        fig.suptitle(title + "\nNominal 2-degree bins; daily windows overlap; OUT retained in tables", fontsize=12, y=.98)
        fig.legend(handles=legend, loc="lower center", bbox_to_anchor=(.49, .012), ncol=len(legend), fontsize=8, frameon=False)
        fig.savefig(out / f"sst_seasonal_{mode}.png", dpi=230, bbox_inches="tight")
        plt.close(fig)


def plot_distributions(frame, out, scope):
    paired = frame.loc[frame.paired_sst]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), constrained_layout=True)
    for i, season in enumerate(SEASONS, 1):
        group = paired.loc[paired.season.eq(season)]
        if group.empty:
            continue
        for position, name, color in [(i-.16, "start_sst_c", "#1b8794"), (i+.16, "end_sst_c", "#cf8c30")]:
            bp = axes[0].boxplot([group[name].to_numpy()], positions=[position], widths=.25, patch_artist=True,
                                 manage_ticks=False, showfliers=True, flierprops={"markersize":2, "alpha":.35}, medianprops={"color":"#172b3a"})
            bp["boxes"][0].set_facecolor(color)
        axes[1].boxplot([group.delta_sst_c.to_numpy()], positions=[i], widths=.45, manage_ticks=False,
                         showfliers=True, flierprops={"markersize":2, "alpha":.4}, medianprops={"color":"#172b3a"})
    labels = [f"{s}\nn={int((paired.season == s).sum()):,}" for s in SEASONS]
    for ax in axes:
        ax.set_xticks(range(1, 5), labels)
        ax.set_xlim(.5, 4.5)
        ax.grid(axis="y", alpha=.18)
    axes[0].set(ylabel="Observed SST (C)", title="Same paired segments at start and day 7")
    axes[0].legend(handles=[Patch(facecolor="#1b8794", label="Start"), Patch(facecolor="#cf8c30", label="Day 7")], frameon=False)
    axes[1].axhline(0, color="#999", linewidth=.8)
    axes[1].set(ylabel="Day-7 minus start SST (C)", title="Observed differences; all tails retained")
    fig.suptitle(f"Start-season cohorts ({scope}); boxes show median/IQR, whiskers 1.5 IQR\nDistributions of dependent segments, not confidence intervals", fontsize=11)
    fig.savefig(out / "sst_seasonal_distributions.png", dpi=230)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segments", required=True, help="The actual stage-13 sst_endpoint_segments.csv")
    parser.add_argument("--land", required=True, help="Existing kuroshio_land_10m.geojson")
    parser.add_argument("--out", required=True)
    parser.add_argument("--scope", choices=["train", "validation", "all"], default="train")
    parser.add_argument("--min-drifters", type=int, default=5, help="Display-only cutoff; not the model's training-origin support rule")
    args = parser.parse_args()
    if args.min_drifters < 1:
        parser.error("--min-drifters must be positive")
    frame, inputs = read_segments(args.segments, args.scope)
    observations = endpoint_observations(frame)
    land = land_polygons(args.land)
    stats = season_stats(frame)
    grid = seasonal_grid(frame)
    grid["display_mean"] = grid.end_sst_drifters.ge(args.min_drifters)
    paired = frame.loc[frame.paired_sst].copy()
    out = prepare_out(args.out)
    ranked = paired.assign(abs_delta_sst_c=paired.delta_sst_c.abs()).sort_values("abs_delta_sst_c", ascending=False)
    ranked.head(20).to_csv(out / "sst_largest_changes.csv", index=False)
    ranked.loc[ranked.abs_delta_sst_c.gt(5)].to_csv(out / "sst_review_abs_delta_gt5.csv", index=False)
    ranked.loc[ranked.abs_delta_sst_c.gt(10)].to_csv(out / "sst_review_abs_delta_gt10.csv", index=False)
    rows = []
    for cutoff in [5, 10]:
        group = ranked.loc[ranked.abs_delta_sst_c.gt(cutoff)]
        rows.append({"absolute_delta_gt_c": cutoff, "segments": len(group), "drifters": int(group.drifter_id.nunique()),
                     "fraction_of_paired_segments": len(group)/len(paired) if len(paired) else 0})
    tail_counts = pd.DataFrame(rows)
    tail_counts.to_csv(out / "sst_tail_counts.csv", index=False)
    # Observations to look up in the original full hourly SST cache. No flag is a deletion rule.
    flags = ranked.loc[ranked.abs_delta_sst_c.gt(5)]
    points = pd.concat([flags[["drifter_id", "start_time"]].rename(columns={"start_time":"time"}),
                        flags[["drifter_id", "end_time"]].rename(columns={"end_time":"time"})]).drop_duplicates()
    points.merge(observations, on=["drifter_id", "time"], validate="one_to_one").to_csv(out / "sst_review_observations.csv", index=False)
    by_drifter = ranked.loc[ranked.abs_delta_sst_c.gt(5)].groupby("drifter_id").agg(
        flagged_segments=("abs_delta_sst_c", "size"), maximum_abs_delta_c=("abs_delta_sst_c", "max"))
    by_drifter.to_csv(out / "sst_review_by_drifter.csv")
    stats.to_csv(out / "sst_seasonal_summary.csv", index=False)
    grid.to_csv(out / "sst_seasonal_destination_grid.csv", index=False)
    summary = {**inputs, "formal_endpoint_segments": len(frame), "formal_drifters": int(frame.drifter_id.nunique()),
               "paired_sst_segments": len(paired), "paired_sst_drifters": int(paired.drifter_id.nunique()),
               "paired_fraction": len(paired)/len(frame), "unpaired_segments": int((~frame.paired_sst).sum()),
               "delta_min_c": float(paired.delta_sst_c.min()) if len(paired) else None,
               "delta_max_c": float(paired.delta_sst_c.max()) if len(paired) else None,
               "delta_quantiles_c": {str(p): float(paired.delta_sst_c.quantile(p)) for p in [.001,.01,.05,.5,.95,.99,.999]} if len(paired) else {},
               "tail_checks": rows, "review_status": "Tail records exported; original hourly SST/QC has not been rechecked by this script.",
               "removed_segments": 0, "season_definition": "UTC start-month cohorts: DJF/MAM/JJA/SON, pooled across years",
               "map_statistic": "Segment-weighted mean day-7 SST among valid in-region endpoint temperatures",
               "min_distinct_sst_drifters_to_display_mean": args.min_drifters,
               "display_cutoff_note": "Visualization rule only; not model support, validation, precision guarantee or independent sample size.",
               "interpretation": "Observed along-track SST, not a climate trend, heat flux, ambient warm-water density, debris count or fish prediction."}
    write_json(out / "sst_followup_summary.json", summary)
    write_json(out / "run_manifest.json", {"created_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "scope": args.scope, "input_csv_path": str(Path(args.segments).resolve()), "input_csv_sha256": digest(args.segments),
        "land_path": str(Path(args.land).resolve()), "land_sha256": digest(args.land),
        "code_sha256": {p.name:digest(p) for p in [Path(__file__), Path(__file__).with_name("sst_followup_common.py")]},
        "min_drifters": args.min_drifters, "python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__})
    plot_maps(grid, stats, land, out, args.min_drifters, args.scope)
    plot_distributions(frame, out, args.scope)
    print(f"Saved {out.resolve()}: {len(frame):,} formal / {len(paired):,} paired; no rows removed")
    print(tail_counts.to_string(index=False))


if __name__ == "__main__":
    main()
