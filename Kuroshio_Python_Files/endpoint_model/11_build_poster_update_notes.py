"""Create a compact Markdown handoff for updating the poster after an endpoint run.

This script does not calculate new science.  It reads the verified outputs of
stages 05–09 and writes one small file containing the exact numbers, wording
changes and figure paths needed for the poster conversation.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import json


def pct(x):
    return "N/A" if x is None else f"{100*x:.1f}%"


def f3(x):
    return "N/A" if x is None else f"{x:.3f}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--endpoint-summary", required=True, type=Path)
    p.add_argument("--coast-summary", required=True, type=Path)
    p.add_argument("--model-summary", required=True, type=Path)
    p.add_argument("--comparison-summary", type=Path)
    p.add_argument("--figures-dir", type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()

    e = json.loads(a.endpoint_summary.read_text(encoding="utf-8"))
    c = json.loads(a.coast_summary.read_text(encoding="utf-8"))
    m = json.loads(a.model_summary.read_text(encoding="utf-8"))
    q = json.loads(a.comparison_summary.read_text(encoding="utf-8")) if a.comparison_summary else None
    allv = e["windows"]["all_available"]
    g1, g2 = m["grids"]["1deg"], m["grids"]["2deg"]
    c1, c2 = c["grids"]["1deg"], c["grids"]["2deg"]

    lines = [
        "# DATA3001 poster endpoint update handoff",
        "",
        "> Generated from the endpoint pipeline outputs. These numbers supersede the old first-exit poster numbers only for the endpoint model.",
        "",
        "## 1. Endpoint sample",
        "",
        f"- Daily starts: **{allv['eligible_daily_starts']:,}**.",
        f"- Tracking-valid through hour 168: **{allv['tracking_valid_before_drogue']:,}**.",
        f"- Endpoint-valid after full-window drogue screening: **{allv['endpoint_valid_segments']:,}** from **{allv['endpoint_contributing_ids']:,} drifters**.",
        f"- Inside R at day 7: **{allv['day7_inside_segments']:,} ({pct(allv['day7_inside_segments']/allv['endpoint_valid_segments'] if allv['endpoint_valid_segments'] else None)})**.",
        f"- OUT at day 7: **{allv['day7_OUT_segments']:,} ({pct(allv['day7_OUT_fraction'])})**.",
        f"- Ever observed outside within 7 days: **{allv['ever_observed_outside_within_7d_segments']:,} ({pct(allv['ever_exit_fraction'])})**.",
        f"- Exited and back inside by day 7: **{allv['returned_by_day7_segments']:,} ({pct(allv['returned_by_day7_fraction'])})**.",
        "",
        "Recommended poster definition: **OUT means outside R at the exact day-seven endpoint. Intermediate exits do not change the endpoint label.**",
        "",
        "## 2. Grid/support update",
        "",
        "| Metric | 1° | 2° |",
        "|---|---:|---:|",
        f"| Water states after coastal splitting | {c1['water_states_after_splitting']} | {c2['water_states_after_splitting']} |",
        f"| Supported origin states | {g1['supported_origins']} | {g2['supported_origins']} |",
        f"| Training supported-origin coverage | {pct(g1['training_supported_coverage'])} | {pct(g2['training_supported_coverage'])} |",
        f"| Scored validation segments | {g1['validation'].get('scored_segments',0):,} | {g2['validation'].get('scored_segments',0):,} |",
        f"| Validation coverage | {pct(g1['validation'].get('scored_coverage'))} | {pct(g2['validation'].get('scored_coverage'))} |",
        "",
        "## 3. Validation update",
        "",
    ]
    if g2["validation"].get("scored_segments", 0):
        b = g2["validation"]["mean_brier"]
        lines.extend([
            f"- 2° endpoint transition model Brier: **{f3(b['transition'])}**.",
            f"- Pooled baseline: **{f3(b['pooled_marginal'])}**.",
            f"- Stay-in-origin baseline: **{f3(b['stay_in_origin'])}**.",
            f"- Scored on **{g2['validation']['scored_segments']:,} segments from {g2['validation']['scored_drifters']} validation drifters**; coverage **{pct(g2['validation']['scored_coverage'])}**.",
        ])
    else:
        lines.append("- No endpoint validation segments were scored; do not place a Brier result on the poster yet.")

    common = m.get("common_grid_validation", {})
    if common.get("common_scored_segments", 0):
        lines.extend([
            f"- Common-grid comparison: {common['common_scored_segments']:,} segments / {common['common_scored_drifters']} drifters.",
            f"- Common 2° outcome Brier: 1° = **{f3(common['mean_brier']['grid_1deg'])}**, 2° = **{f3(common['mean_brier']['grid_2deg'])}**.",
        ])

    lines.extend(["", "## 4. Release examples", ""])
    for name, rec in m.get("release_examples", {}).items():
        lines.extend([
            f"### {name} — `{rec['state_id']}`",
            f"- Training segments / drifters: **{rec['segments']:,} / {rec['drifters']}**.",
            f"- OUT at day 7: **{pct(rec['OUT_AT_DAY7_probability'])}**.",
            f"- Inside at day 7: **{pct(rec['inside_at_day7_probability'])}**.",
            f"- Same state at day 7: **{pct(rec['same_state_at_day7_probability'])}**.",
            f"- Ever exited within week: **{pct(rec['ever_exit_within_7d_fraction'])}**.",
            f"- Returned by day 7: **{pct(rec['returned_by_day7_fraction'])}**.",
            "",
        ])

    if q:
        r = q["rates_on_same_endpoint_valid_sample"]
        lines.extend([
            "## 5. First-exit versus endpoint comparison",
            "",
            f"- On the same endpoint-valid sample, ever-exit rate = **{pct(r['ever_exit'])}**.",
            f"- Day-seven OUT rate = **{pct(r['outside_at_day7'])}**.",
            f"- Exited then returned by day 7 = **{pct(r['returned_by_day7'])}**.",
            "- This is the cleanest quantitative explanation of why first-exit OUT and endpoint OUT are not interchangeable.",
            "",
        ])

    lines.extend([
        "## 6. Poster text that must change",
        "",
        "- Replace **‘leave the region first’** with **‘be outside the study region after seven days’** in the primary question.",
        "- Replace **‘follow until first exit or 168 hours’** with **‘follow the exact 168-hour endpoint’**.",
        "- Replace **‘OUT records the first departure’** with **‘OUT_AT_DAY7 records an endpoint outside R at hour 168’**.",
        "- Keep first-exit/return information only as a complementary diagnostic, not as the primary transition label.",
        "- Replace every old first-exit sample count, support count, destination map, interval and Brier score with the endpoint outputs above before presenting them as endpoint results.",
        "- Do not add an absorbing OUT row to the seven-day endpoint matrix. Multi-week re-entry is a separate modelling problem.",
        "",
        "## 7. Suggested English wording",
        "",
        "> For a particle starting in a chosen area, where could it be after seven days, and how likely is it to be outside the study region?",
        "",
        "> We assign the exact 168-hour position to a destination water state. If the day-seven endpoint lies outside R, it is labelled OUT_AT_DAY7. Intermediate departures are recorded separately and do not change the endpoint label.",
        "",
        "> A trajectory may leave R and return before day seven. We therefore report both endpoint occupancy and first-exit/return diagnostics, which answer different transport questions.",
        "",
        "## 8. Figure files",
        "",
    ])
    if a.figures_dir:
        lines.extend([
            f"- `{a.figures_dir / 'figure_endpoint_1_training_support.png'}`",
            f"- `{a.figures_dir / 'figure_endpoint_2A_destinations.png'}`",
            f"- `{a.figures_dir / 'figure_endpoint_2B_destinations.png'}`",
        ])
    else:
        lines.append("- Run stage 08 and supply its figure directory.")

    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(a.output)


if __name__ == "__main__":
    main()
