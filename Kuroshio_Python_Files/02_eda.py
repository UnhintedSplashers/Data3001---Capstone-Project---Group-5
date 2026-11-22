# -*- coding: utf-8 -*-
"""Summarise regional sampling, annual and spatial coverage, tracks and speeds. Save figures as PNGs."""
import json
import numpy as np
import matplotlib.pyplot as plt
from kuroshio_common import R, OUT, load_processed, save_json, support_table, map_values

def main():
    clean, regional, source = load_processed()
    print("Running EDA on", len(regional), "regional records...", flush=True)

    summary = {
        "region": R, "regional_obs": len(regional),
        "regional_drifters": int(regional["id"].nunique()),
        "time_start_utc": str(regional["time"].min()),
        "time_end_utc": str(regional["time"].max()),
        "median_hours_per_drifter_in_region": float(regional.groupby("id").size().median()),
    }
    if "drogue_status" in regional:
        print("Drogue attributes:", source["variable_attributes"].get("drogue_status"))
        print("Drogue observation shares:", regional["drogue_status"].value_counts(dropna=False, normalize=True))
        summary["drogued_regional_drifters"] = int(regional.loc[regional["drogue_status"].eq(1), "id"].nunique())
    save_json(summary, "region_summary.json")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    regional["year"] = regional["time"].dt.year
    annual = regional.groupby("year").agg(obs=("id", "size"), drifters=("id", "nunique"))
    annual = annual.reindex(range(int(regional.year.min()), int(regional.year.max()) + 1), fill_value=0)
    annual.to_json(OUT / "annual_coverage.json", orient="index", indent=2)
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    annual["obs"].plot.bar(ax=axes[0], color="#347ca5")
    annual["drifters"].plot.bar(ax=axes[1], color="#308b78")
    axes[0].set_ylabel("Hourly observations"); axes[1].set_ylabel("Distinct drifters")
    fig.suptitle("Annual sampling coverage within R (UTC)")
    fig.tight_layout(); fig.savefig(OUT / "01_annual_coverage.png", dpi=160); plt.close(fig)

    coverage = support_table(regional)
    coverage.reset_index().to_json(OUT / "grid_coverage.json", orient="records", indent=2)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    map_values(axes[0], coverage["obs"], "log10(hourly observations)", log=True)
    map_values(axes[1], coverage["drifters"], "Distinct drifters")
    fig.tight_layout(); fig.savefig(OUT / "02_spatial_coverage.png", dpi=160); plt.close(fig)
    print("Occupied cells:", int((coverage.drifters > 0).sum()))
    print("Cells with >=20 distinct drifters:", int((coverage.drifters >= 20).sum()))
    print("Cells with >=40 distinct drifters:", int((coverage.drifters >= 40).sum()))
    if "drogue_status" in regional:
        drogued_coverage = support_table(regional.loc[regional.drogue_status.eq(1)])
        drogued_coverage.reset_index().to_json(OUT / "grid_coverage_drogued.json", orient="records", indent=2)

    rng = np.random.default_rng(2026)
    chosen = rng.choice(regional["id"].unique(), size=min(40, regional["id"].nunique()), replace=False)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for drifter_id, track in clean.loc[clean.id.isin(chosen)].groupby("id", sort=False):
        continuous = track["dt_hours"].eq(1) & track["in_region"] & track["in_region"].shift(fill_value=False)
        parts = (~continuous).cumsum()
        for _, segment in track.loc[track.in_region].groupby(parts.loc[track.in_region]):
            ax.plot(segment.lon, segment.lat, lw=.7, alpha=.55)
    ax.set(xlim=(R["west"], R["east"]), ylim=(R["south"], R["north"]), xlabel="Longitude (E)", ylabel="Latitude (N)", title="Sampled drifter segments within R")
    ax.set_aspect(1 / np.cos(np.deg2rad((R["south"] + R["north"]) / 2)))
    fig.tight_layout(); fig.savefig(OUT / "03_sample_tracks.png", dpi=160); plt.close(fig)

    if "speed" in regional:
        finite_speed = regional.loc[np.isfinite(regional.speed), "speed"]
        print("Velocity units:", source["variable_attributes"].get("ve", {}).get("units", "not provided"))
        print(finite_speed.describe(percentiles=[.5, .9, .99, .999]))
        if len(finite_speed):
            fig, ax = plt.subplots(figsize=(8, 3.5))
            ax.hist(finite_speed, bins=80, log=True)
            ax.set(xlabel="Speed (source velocity units)", ylabel="Hourly observations (log scale)", title="Speed distribution; all finite values retained")
            fig.tight_layout(); fig.savefig(OUT / "04_speed_distribution.png", dpi=160); plt.close(fig)

    print("EDA complete. Open the PNG charts in:", OUT)
    print("Next, if needed: python 03_seven_day_pairs.py")


if __name__ == "__main__":
    main()
