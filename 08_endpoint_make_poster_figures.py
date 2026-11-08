"""Create poster-ready figures for the seven-day endpoint model.

Figure 0 shows the study region with the selected release boxes A and B.
Figure 1 shows training support. Figure 2 maps exact day-seven destination
probabilities for selected release states. The summary text beneath each
map separates endpoint occupancy from within-week first-exit behaviour.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import json

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, LinearSegmentedColormap
from matplotlib.patches import Polygon, Patch
from matplotlib.collections import PatchCollection
from matplotlib.ticker import PercentFormatter
from shapely.geometry import shape

NAVY = "#17394c"
LAND = "#d9d5cc"
UNSUPPORTED = "#e5e9ec"
ORANGE = "#b34820"
GRIDLINE = "#b7c2c9"


def polygons(geom):
    if geom.geom_type == "Polygon":
        yield geom
    elif hasattr(geom, "geoms"):
        for part in geom.geoms:
            yield from polygons(part)


def add_geom(ax, geom, **kwargs):
    patches = [Polygon(np.asarray(p.exterior.coords), closed=True) for p in polygons(geom)]
    if patches:
        ax.add_collection(PatchCollection(patches, **kwargs))


def base(land, height=117, bottom=0.28, axes_height=0.67):
    fig = plt.figure(figsize=(270 / 25.4, height / 25.4), facecolor="white")
    ax = fig.add_axes([.075, bottom, .90, axes_height])
    ax.set_facecolor("white")
    for geom in land:
        add_geom(ax, geom, facecolor=LAND, edgecolor="#948f87", linewidth=.35, zorder=3)
    ax.set_xlim(124, 148)
    ax.set_ylim(27, 36)
    ax.set_aspect(1 / np.cos(np.radians(31.5)))
    ax.set_xticks([124, 130, 136, 142, 148], labels=["124°E", "130°E", "136°E", "142°E", "148°E"])
    ax.set_yticks([27, 30, 33, 36], labels=["27°N", "30°N", "33°N", "36°N"])
    ax.tick_params(axis="both", labelsize=15, length=3, pad=5, colors=NAVY)
    ax.grid(True, color=GRIDLINE, linewidth=.55, alpha=.8, zorder=0)
    for spine in ax.spines.values():
        spine.set_linewidth(.8)
        spine.set_color("#8093a0")
    ax.text(135.6, 35.38, "Japan", fontsize=17, color="#655c4d", zorder=5,
            ha="center", bbox=dict(facecolor=LAND, edgecolor="none", pad=1))
    ax.text(138.7, 27.9, "North Pacific", fontsize=16, color="#607887", style="italic", zorder=5)
    ax.text(124.35, 35.4, "China", fontsize=15, color="#655c4d", zorder=5)
    return fig, ax


def save(fig, stem: Path):
    pdf = str(stem) + ".pdf"
    png = str(stem) + ".png"
    fig.savefig(pdf, facecolor="white")
    try:
        import fitz
        doc = fitz.open(pdf)
        doc[0].get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72)).save(png)
        doc.close()
    except ImportError:
        fig.savefig(png, dpi=300, facecolor="white")
    plt.close(fig)
    print(stem)


def draw_release_boxes(ax, states, summary, outline_only=False):
    for name, rec in summary.get("release_examples", {}).items():
        feature = next((f for f in states if f["properties"]["state_id"] == rec["state_id"]), None)
        if feature is None:
            continue
        geom = shape(feature["geometry"])
        add_geom(ax, geom, facecolor="none", edgecolor=ORANGE, linewidth=1.8 if outline_only else 2.2, zorder=6)
        rp = geom.representative_point()
        ax.text(rp.x, rp.y, name, ha="center", va="center", fontsize=16, weight="bold",
                color="white" if not outline_only else ORANGE,
                bbox=dict(facecolor=ORANGE if not outline_only else "white", edgecolor="none", pad=2 if not outline_only else 1), zorder=7)


def stat_line(fig, x, y, left_label, left_value, right_label, right_value, *, left_weight="bold", right_weight="bold", fontsize=12.2, dx=0.335):
    fig.text(x, y, f"{left_label}: {left_value}", fontsize=fontsize, color=NAVY, weight=left_weight, va="center")
    fig.text(x + dx, y, f"{right_label}: {right_value}", fontsize=fontsize, color=NAVY, weight=right_weight, va="center")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True,
                        help="06 endpoint coastal/support output directory")
    parser.add_argument("--results-dir", type=Path, required=True,
                        help="07 endpoint fit/validation output directory")
    parser.add_argument("--land", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "svg.fonttype": "none"})
    land = [shape(f["geometry"]) for f in json.loads(args.land.read_text(encoding="utf-8"))["features"]]
    states = json.loads((args.model_dir / "water_states_2deg.geojson").read_text(encoding="utf-8"))["features"]
    support = pd.read_csv(args.model_dir / "endpoint_water_state_support_train_2deg.csv").set_index("state_id")
    prob = pd.read_csv(args.results_dir / "endpoint_transition_matrix_train_2deg.csv", index_col=0)
    summary = json.loads((args.results_dir / "endpoint_model_summary.json").read_text(encoding="utf-8"))

    cmap = LinearSegmentedColormap.from_list(
        "ocean_probability", ["#edf5f8", "#78bac4", "#197b8e", "#123d5b"]
    )
    scmap = LinearSegmentedColormap.from_list(
        "ocean_support", ["#d2e9eb", "#58a7b7", "#1b6b82", "#173b52"]
    )

    # Figure 0: clean study-region overview for the poster.
    # Keep the image itself minimal: the poster caption explains R and A/B.
    # Removing duplicated explanatory text lets the map occupy more of the figure.
    fig, ax = base(land, 92, bottom=.13, axes_height=.82)

    for feature in states:
        add_geom(
        ax,
        shape(feature["geometry"]),
        facecolor="#eef3f5",
        edgecolor="#c6d0d6",
        linewidth=.35,
        zorder=1
    )

    draw_release_boxes(ax, states, summary, outline_only=True)

    save(fig, args.output_dir / "figure_endpoint_0_region_and_boxes")

    # Figure 1: support map.
    fig, ax = base(land, 125)
    threshold = summary["support_threshold"]
    norm = Normalize(threshold, float(support.train_valid_drifters.max()))
    for feature in states:
        state_id = feature["properties"]["state_id"]
        n = int(support.loc[state_id, "train_valid_drifters"])
        add_geom(
            ax, shape(feature["geometry"]),
            facecolor=scmap(norm(n)) if n >= threshold else UNSUPPORTED,
            edgecolor="#a6b7c0", linewidth=.3, zorder=1,
        )
    cax = fig.add_axes([.28, .12, .58, .035])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=scmap), cax=cax, orientation="horizontal")
    cb.set_label("Distinct endpoint-valid training drifters per supported origin", fontsize=15, color=NAVY, labelpad=2)
    cb.ax.tick_params(labelsize=14)
    cb.outline.set_visible(False)
    fig.legend(handles=[Patch(facecolor=UNSUPPORTED, label=f"<{threshold} drifters")],
               loc="lower left", bbox_to_anchor=(.062, .05), frameon=False, fontsize=14)
    draw_release_boxes(ax, states, summary, outline_only=False)
    save(fig, args.output_dir / "figure_endpoint_1_training_support")

    # Figure 2A / 2B: destination maps with a more compact lower panel.
    for name, rec in summary.get("release_examples", {}).items():
        fig, ax = base(land, 132, bottom=.30)
        norm = Normalize(0, .5)
        for feature in states:
            state = feature["properties"]["state_id"]
            value = float(prob.loc[rec["state_id"], state])
            add_geom(
                ax, shape(feature["geometry"]),
                facecolor=cmap(norm(value)) if value > 0 else "white",
                edgecolor="#b9c8cd", linewidth=.35, zorder=1,
            )
        origin_feature = next(f for f in states if f["properties"]["state_id"] == rec["state_id"])
        origin = shape(origin_feature["geometry"])
        add_geom(ax, origin, facecolor="none", edgecolor=ORANGE, linewidth=2.3, zorder=6)
        rp = origin.representative_point()
        ax.text(rp.x, rp.y, name, ha="center", va="center", fontsize=15.5, weight="bold", color=ORANGE,
                bbox=dict(facecolor="white", edgecolor="none", pad=1), zorder=7)

        # More compact summary text with smaller fonts and tighter spacing.
        stat_line(fig, .075, .204, "OUT at day 7", f"{rec['OUT_AT_DAY7_probability']:.1%}",
                  "Inside at day 7", f"{rec['inside_at_day7_probability']:.1%}", fontsize=12.6, dx=.34)
        stat_line(fig, .075, .165, "Exited during week", f"{rec['ever_exit_within_7d_fraction']:.1%}",
                  "Returned by day 7", f"{rec['returned_by_day7_fraction']:.1%}", left_weight="normal", right_weight="normal", fontsize=11.6, dx=.34)

        # Colour bar on the right, with its title above the bar instead of below it.
        cax = fig.add_axes([.50, .078, .40, .022])
        cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
        cb.set_ticks([0, .1, .2, .3, .4, .5])
        cb.formatter = PercentFormatter(1, decimals=0)
        cb.update_ticks()
        cb.ax.tick_params(labelsize=11)
        cb.outline.set_visible(False)
        cb.ax.set_title("Probability of location at day 7", fontsize=11.8, color=NAVY, pad=5)
        save(fig, args.output_dir / f"figure_endpoint_2{name}_destinations")


if __name__ == "__main__":
    main()
