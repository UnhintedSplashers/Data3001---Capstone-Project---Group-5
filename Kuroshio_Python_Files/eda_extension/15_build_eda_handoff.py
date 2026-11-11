"""Build an evidence-backed EDA handoff and optionally a code-only sharing archive."""
from pathlib import Path, PureWindowsPath
import argparse
import zipfile

import pandas as pd
from sst_followup_common import SEASONS, digest, prepare_out, read_json, read_segments, write_json


def relative_reference(path, code_dir):
    text = str(path)
    if "\\" in text and PureWindowsPath(text).drive and Path(text).name == text:
        parts = PureWindowsPath(text).parts
        if "Kuroshio_Python_Files" in parts:
            return "/".join(parts[parts.index("Kuroshio_Python_Files"):])
        return PureWindowsPath(text).name
    path = Path(path).resolve()
    # Strip personal machine prefixes from the human-readable group handoff.
    for parent in [code_dir.parent.parent, code_dir.parent, code_dir]:
        try:
            return path.relative_to(parent).as_posix()
        except ValueError:
            pass
    return path.name


def optional_json(path):
    return read_json(path) if Path(path).is_file() else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seasonal-results", required=True, help="Completed stage-14 output directory")
    p.add_argument("--sst-results", help="Actual stage-13 output directory; otherwise inferred from stage 14's input path")
    p.add_argument("--selection-results", help="Optional actual stage-12 output directory")
    p.add_argument("--code-dir", default=str(Path(__file__).resolve().parent))
    p.add_argument("--sst-config", help="Optional existing SST configuration; otherwise try eda_config.sst.local.json")
    p.add_argument("--source-script", action="append", default=[], help="Actual SST preparation source script(s) to include; repeat as needed")
    p.add_argument("--zip-code", action="store_true", help="Also make a code/README/example-only ZIP; excludes all results and local settings")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    code = Path(args.code_dir).resolve()
    seasonal = Path(args.seasonal_results).resolve()
    stage14 = read_json(seasonal / "run_manifest.json")
    summary = read_json(seasonal / "sst_followup_summary.json")
    sst_dir = Path(args.sst_results).resolve() if args.sst_results else Path(stage14["input_csv_path"]).parent
    csv = sst_dir / "sst_endpoint_segments.csv"
    if digest(csv) != stage14["input_csv_sha256"]:
        raise ValueError("Stage-13 CSV does not match the actual stage-14 source SHA256")
    frame, _ = read_segments(csv, summary["scope"])
    if len(frame) != summary["formal_endpoint_segments"] or int(frame.paired_sst.sum()) != summary["paired_sst_segments"]:
        raise ValueError("Stage-14 counts disagree with the actual source CSV")
    seasonal_table = pd.read_csv(seasonal / "sst_seasonal_summary.csv")
    if int(seasonal_table.endpoint_valid_segments.sum()) != len(frame):
        raise ValueError("Seasonal counts do not sum to the source sample")
    stage13_manifest = optional_json(sst_dir / "run_manifest.json")
    stage13_summary = optional_json(sst_dir / "sst_summary.json")
    if stage13_manifest and stage13_manifest.get("scope") != summary["scope"]:
        raise ValueError("Stage-13 and stage-14 scopes differ")
    if stage13_summary and (stage13_summary.get("endpoint_valid_segments") != len(frame) or stage13_summary.get("paired_sst_segments") != int(frame.paired_sst.sum())):
        raise ValueError("Stage-13 summary counts differ; check that outputs are from the same run")
    config_path = Path(args.sst_config) if args.sst_config else code / "eda_config.sst.local.json"
    config = stage13_manifest.get("config") if stage13_manifest else None
    if not config:
        config = optional_json(config_path)
    selection = None
    selection_dir = Path(args.selection_results).resolve() if args.selection_results else None
    if selection_dir:
        selection = read_json(selection_dir / "selection_summary.json")
        selection_manifest = optional_json(selection_dir / "run_manifest.json")
        if not selection_manifest or selection_manifest.get("scope") != summary["scope"]:
            raise ValueError("Selection handoff requires the same explicit scope as the SST run")
        if selection.get("endpoint_valid_starts") != len(frame):
            raise ValueError("Selection and SST formal sample counts differ")
    sources = [Path(name).resolve() for name in args.source_script]
    for path in sources:
        if not path.is_file() or path.suffix != ".py":
            raise ValueError(f"--source-script must name a real .py source file: {path}")
    out = prepare_out(args.out)
    lines = ["# Kuroshio EDA results handoff", "",
        f"Scope: **{summary['scope']}**. Exact 168-hour observed endpoints; fixed whole-drifter split.", "",
        "## Verified sample", "", "| Quantity | Value |", "|---|---:|",
        f"| Formal endpoint segments | {len(frame):,} |",
        f"| Paired SST segments | {summary['paired_sst_segments']:,} |",
        f"| Paired fraction | {summary['paired_fraction']:.4%} |",
        f"| Paired SST drifters | {summary['paired_sst_drifters']:,} |",
        f"| Unpaired segments | {summary['unpaired_segments']:,} |", ""]
    if selection:
        lines += [f"Selection: {selection['candidate_starts']:,} candidate starts, {selection['endpoint_valid_starts']:,} retained, "
                  f"{selection['excluded_starts']:,} excluded ({selection['retention_rate']:.2%} retained).", ""]
    lines += ["## Seasonal sample", "", "| Start season | Formal segments | Paired SST | Paired drifters | In-region day-7 SST records |", "|---|---:|---:|---:|---:|"]
    for name in SEASONS:
        row = seasonal_table.loc[seasonal_table.season.eq(name)].iloc[0]
        lines.append(f"| {name} | {int(row.endpoint_valid_segments):,} | {int(row.paired_sst_segments):,} | {int(row.paired_sst_drifters):,} | {int(row.end_sst_inside_segments):,} |")
    lines += ["", "## Temperature quality review", ""]
    for row in summary["tail_checks"]:
        lines.append(f"- Absolute seven-day change > {row['absolute_delta_gt_c']} C: {row['segments']} segments, {row['drifters']} drifters ({row['fraction_of_paired_segments']:.3%} of paired segments).")
    lines += ["", "**Review remains pending:** exported tail flags are checks, not confirmed bad observations. No rows have been removed. "
              "Check SST/QC along the original hourly series before deciding whether any temperature filtering needs revision. "
              "One anomalous observation can appear in multiple overlapping windows, including a decline and a subsequent rebound.", "",
              "## Inputs and reproducibility", "",
              f"- Stage-13 CSV: `{relative_reference(csv, code)}`.",
              f"- CSV SHA256: `{stage14['input_csv_sha256']}`.",
              f"- Land GeoJSON: `{Path(stage14['land_path']).name}`; SHA256 `{stage14['land_sha256']}`.",
              f"- Stage-14 output: `{relative_reference(seasonal, code)}`."]
    if config:
        lines += [f"- Source SST column: `{config.get('tracks',{}).get('sst')}`; input unit `{config.get('sst',{}).get('unit')}`; stage-13 output unit Celsius.",
                  f"- Source QC column: `{config.get('tracks',{}).get('sst_qc')}`; accepted source codes `{config.get('sst',{}).get('accepted_qc_values')}`.",
                  "- Source units/QC above are read from run configuration, not independently revalidated from the CSV."]
    else:
        lines.append("- Original source configuration was unavailable. Supply the real stage-13 manifest or SST config before documenting source units/QC as verified.")
    if stage13_manifest:
        tracks = stage13_manifest.get("sources", {}).get("tracks", {})
        if tracks.get("path"):
            lines.append(f"- Existing SST track cache: `{relative_reference(tracks['path'], code)}`.")
    if sources:
        lines += ["- SST preparation source files explicitly supplied: " + ", ".join(f"`{p.name}`" for p in sources) + ".",
                  "- Source-script inclusion does not verify its download command or source release; use the existing preparation instructions."]
    else:
        lines.append("- The SST preparation script was not explicitly supplied to this builder. Include the actual source script and its documented invocation for end-to-end regeneration; the prepared CSV remains usable directly.")
    lines += ["", "## Figure captions", "",
        f"- **Seasonal temperature:** mean observed day-7 SST in nominal 2-degree destination bins, grouped by UTC start season across years. "
        f"All four panels share a color scale. Means with fewer than {summary['min_distinct_sst_drifters_to_display_mean']} distinct SST drifters are hidden using a display-only rule; gray polygons are land and blank water has no available endpoint SST.",
        "- **Seasonal support:** distinct drifters with valid day-7 SST at the mapped destinations, using exactly the temperature-available subset. Counts in different cells/seasons overlap.",
        "- **Seasonal distributions:** matched start/day-7 SST and their differences on the same paired segments. Boxes/whiskers describe sample distributions, not confidence intervals. All extreme values remain included.", "",
        "## Handoff to model and interpretation work", "",
        "Join data by drifter ID and exact start timestamp. Preserve the original split, OUT outcomes and formal movement eligibility. "
        "Missing temperature is separate from movement eligibility. The CSV retains OUT; spatial destination panels cover only in-region endpoints.", "",
        "These data support transport-temperature context and model feasibility checks. They do not by themselves predict ambient warm-water density, "
        "debris abundance, fish availability or climate-change attribution. Model implementation, evaluation and inferential uncertainty remain downstream tasks.", "",
        "## Sharing", "",
        "The optional ZIP selects source code, README files, dependency lists and example configs. It does not select observations, results, local configs, personal notes or generated manifests. Review shared source files for hardcoded machine paths. "
        "Keep generated figures/tables in the agreed results channel and provide this handoff alongside them.", ""]
    (out / "EDA_RESULTS_HANDOFF.md").write_text("\n".join(lines), encoding="utf-8")
    allowed = ["12_endpoint_selection_eda.py", "13_sst_transport_eda.py", "eda_extension_common.py", "14_sst_seasonal_figures.py",
               "15_build_eda_handoff.py", "sst_followup_common.py", "README.md", "README_SST_FOLLOWUP.md", ".gitignore",
               "requirements.txt", "eda_config.example.json", "eda_config.sst.example.json"]
    share = {name:code/name for name in allowed if (code/name).is_file()}
    for path in sources:
        if path.name in share and digest(share[path.name]) != digest(path):
            raise ValueError(f"Source basename conflicts with a different file: {path.name}")
        share[path.name] = path
    inventory = [{"file":name, "sha256":digest(path)} for name,path in sorted(share.items())]
    write_json(out / "shared_code_inventory.json", inventory)
    if args.zip_code:
        with zipfile.ZipFile(out / "eda_extension_code_only.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for name, path in sorted(share.items()):
                archive.write(path, "eda_extension/" + name)
    print(f"Saved handoff: {out.resolve()}")
    print(f"Shared-code inventory: {len(share)} files; tail review remains pending")
    if not sources:
        print("SST preparation source not included: use --source-script with its actual filename if packaging end-to-end source.")


if __name__ == "__main__":
    main()
