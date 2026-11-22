# Kuroshio EDA results handoff

Scope: **train**. Exact 168-hour observed endpoints; fixed whole-drifter split.

## Verified sample

| Quantity | Value |
|---|---:|
| Formal endpoint segments | 12,593 |
| Paired SST segments | 12,378 |
| Paired fraction | 98.2927% |
| Paired SST drifters | 315 |
| Unpaired segments | 215 |

Selection: 42,649 candidate starts, 12,593 retained, 30,056 excluded (29.53% retained).

## Seasonal sample

| Start season | Formal segments | Paired SST | Paired drifters | In-region day-7 SST records |
|---|---:|---:|---:|---:|
| DJF | 3,492 | 3,408 | 116 | 3,126 |
| MAM | 2,373 | 2,316 | 97 | 2,001 |
| JJA | 3,147 | 3,114 | 132 | 2,513 |
| SON | 3,581 | 3,540 | 136 | 3,172 |

## Temperature quality review

- Absolute seven-day change > 5 C: 37 segments, 14 drifters (0.299% of paired segments).
- Absolute seven-day change > 10 C: 8 segments, 4 drifters (0.065% of paired segments).

**Review remains pending:** exported tail flags are checks, not confirmed bad observations. No rows have been removed. Check SST/QC along the original hourly series before deciding whether any temperature filtering needs revision. One anomalous observation can appear in multiple overlapping windows, including a decline and a subsequent rebound.

## Inputs and reproducibility

- Stage-13 CSV: `Kuroshio_Python_Files/eda_extension/outputs/sst_train/sst_endpoint_segments.csv`.
- CSV SHA256: `29c6721efee5cccd29a70421310ab33999d421df644a73c55ed69105d03a5710`.
- Land GeoJSON: `kuroshio_land_10m.geojson`; SHA256 `f256ff86dc54f392d4080d231f2b5c4ceaa4d8c5e74e768877537d8200a511a8`.
- Stage-14 output: `Kuroshio_Python_Files/eda_extension/outputs/sst_followup_train`.
- Source SST column: `sst`; input unit `K`; stage-13 output unit Celsius.
- Source QC column: `flg_sst`; accepted source codes `['5']`.
- Source units/QC above are read from run configuration, not independently revalidated from the CSV.
- Existing SST track cache: `Kuroshio_Python_Files/eda_extension/outputs/sst_source/full_tracks_with_sst.pkl`.
- SST preparation source files explicitly supplied: `11_prepare_sst_source.py`.
- Source-script inclusion does not verify its download command or source release; use the existing preparation instructions.

## Figure captions

- **Seasonal temperature:** mean observed day-7 SST in nominal 2-degree destination bins, grouped by UTC start season across years. All four panels share a color scale. Means with fewer than 5 distinct SST drifters are hidden using a display-only rule; gray polygons are land and blank water has no available endpoint SST.
- **Seasonal support:** distinct drifters with valid day-7 SST at the mapped destinations, using exactly the temperature-available subset. Counts in different cells/seasons overlap.
- **Seasonal distributions:** matched start/day-7 SST and their differences on the same paired segments. Boxes/whiskers describe sample distributions, not confidence intervals. All extreme values remain included.

## Handoff to model and interpretation work

Join data by drifter ID and exact start timestamp. Preserve the original split, OUT outcomes and formal movement eligibility. Missing temperature is separate from movement eligibility. The CSV retains OUT; spatial destination panels cover only in-region endpoints.

These data support transport-temperature context and model feasibility checks. They do not by themselves predict ambient warm-water density, debris abundance, fish availability or climate-change attribution. Model implementation, evaluation and inferential uncertainty remain downstream tasks.

## Sharing

The optional ZIP selects source code, README files, dependency lists and example configs. It does not select observations, results, local configs, personal notes or generated manifests. Review shared source files for hardcoded machine paths. Keep generated figures/tables in the agreed results channel and provide this handoff alongside them.
