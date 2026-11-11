# Kuroshio endpoint EDA extension

Exploratory analysis for DATA3001 Group 5, using the existing formal seven-day endpoint sample and fixed whole-drifter split.

| File | Purpose |
|---|---|
| `12_endpoint_selection_eda.py` | Compare candidate daily starts with formal endpoint-valid starts by location, calendar group and start drogue status. |
| `13_sst_transport_eda.py` | Describe SST availability, exact start/day-7 temperatures, observed differences, and spatial/seasonal sampling. |
| `eda_extension_common.py` | Shared schema loading, inspection, split filtering and output helpers. |
| `eda_config.example.json` | Schema and temperature/QC configuration template. |
| `requirements.txt` | Runtime dependencies. |

## Inputs

Reuse outputs from the existing pipeline:

- `full_tracks_clean.pkl`: a pandas DataFrame of complete trajectories, including positions outside the study region.
- `endpoint_segments.pkl`: formal 168-hour segment records from stage 05, with a validity field if invalid candidates are also present.
- `drifter_split.csv`: the existing whole-drifter training/validation/test manifest.
- Source metadata to verify SST units, drogue coding and temperature QC semantics.

The region is `124 <= lon < 148`, `27 <= lat < 36`. Input tables may be pandas DataFrame pickles or CSV files. Other container types need an explicit export/adapter. IDs must match across files. Duplicate observation keys are rejected.

## Setup and schema inspection

Run the following from the repository root with the intended Python environment active. Requires Python 3.9+ and the listed dependencies.

```powershell
python -m pip install -r .\eda_extension\requirements.txt

$tracks = "D:\YOUR_DATA\full_tracks_clean.pkl"
$segments = "D:\YOUR_ENDPOINT_OUTPUT\endpoint_segments.pkl"
$splitFile = "D:\YOUR_MODEL_OUTPUT\drifter_split.csv"

python .\eda_extension\eda_extension_common.py --inspect $tracks
python .\eda_extension\eda_extension_common.py --inspect $segments
python .\eda_extension\eda_extension_common.py --inspect $splitFile

Copy-Item .\eda_extension\eda_config.example.json .\eda_extension\eda_config.local.json
```

Edit `eda_config.local.json` using verified input fields. This local configuration is ignored by Git.

| Configuration | Meaning |
|---|---|
| `tracks.id/time/lon/lat` | Actual observation column names. |
| `tracks.time_unit`, `segments.time_unit` | Null for datetime/ISO timestamps; specify e.g. `s` for numeric epochs using source metadata. |
| `tracks.drogue` | Drogue column, or null to omit the optional start-status audit. |
| `drogue.attached_values/detached_values` | Explicit disjoint source codes; e.g. `true/false` only if those are the actual codes. |
| `tracks.sst` | Temperature column. Stage 13 stops if it is null. |
| `tracks.sst_qc` | Temperature QC column, or null when unavailable. |
| `sst.unit` | Explicitly `C` or `K`, verified from metadata. |
| `sst.accepted_qc_values` | Accepted source QC codes when a QC column is supplied. |
| `sst.review_min_c/review_max_c` | Configurable Celsius review bounds, not a replacement for source QC. |
| `segments.id/start_time` | Actual formal segment key columns. |
| `segments.valid_col/valid_values` | Formal endpoint eligibility column and accepted values if the file also includes invalid rows. |
| `split.id/label/labels` | Actual ID/split columns and explicit mapping of source labels to `train`, `validation`, `test`. |
| `candidates.id/start_time` | Keys for an optional original stage-05 candidate-start export. |

If the segment table contains **only formally endpoint-valid rows**, leave `valid_col` null and add `--affirm-valid-segments` to both run commands after verifying the original output. Otherwise configure its validity flag; do not use the affirmation to include invalid candidates.

If SST is absent, selection EDA can still run. Temperature analysis requires an aligned SST export from the same GDP release, with source units and QC preserved. No data are downloaded by these scripts.

## Run

### Sample-selection analysis

```powershell
python .\eda_extension\12_endpoint_selection_eda.py `
  --tracks $tracks `
  --segments $segments `
  --split-file $splitFile `
  --config .\eda_extension\eda_config.local.json `
  --scope train `
  --out .\eda_extension\outputs\selection_train
```

Default candidates are reconstructed as the first position-valid in-region observation per drifter per UTC day. Verify this denominator against the original stage 05 on the same scope. A valid-key membership check alone does not establish identical candidate selection. If the original rule/count differs, export the complete candidate keys before quality screening and add `--candidates "PATH_TO_candidate_starts.csv"`. Do not supply a retained-only table as candidates.

Start drogue status describes the first observation; it does not diagnose the reason for a failed full-window quality check.

### Observed SST analysis

```powershell
python .\eda_extension\13_sst_transport_eda.py `
  --tracks $tracks `
  --segments $segments `
  --split-file $splitFile `
  --config .\eda_extension\eda_config.local.json `
  --scope train `
  --out .\eda_extension\outputs\sst_train
```

The scripts read the original fixed split. `--scope train` is the default. `validation` and `all` are available for explicit descriptive audits; `all` includes test observations and must not guide model/threshold selection. Use a fresh empty output directory for each run.

## Outputs and reuse

Stage 12 writes:

- `candidate_selection.csv`: candidate keys, locations, split, formal membership and calendar/bin fields.
- `selection_by_*.csv`: candidate/retained/excluded counts, unique drifters, retention rates and composition shares.
- `selection_summary.json`, `selection_overview.png`, `run_manifest.json`.

Stage 13 writes:

- `sst_endpoint_segments.csv`: keys, exact times, split, coordinates, day-7 OUT, available SST, QC status and paired differences.
- `sst_availability.csv`, `sst_by_*.csv`: availability, calendar/grid/outcome and per-drifter summaries.
- `sst_summary.json`, `sst_overview.png`, `sst_spatial_overview.png`, `run_manifest.json`.

Consumers should join using drifter ID and exact start time and preserve the original split. Start/end SST means may use different available observations; use `paired_start_mean_c` and `paired_end_mean_c` for matched comparisons. OUT records remain in the main SST handoff even when omitted from in-region destination maps. A missing SST value does not change formal movement eligibility. Run manifests record inputs, schema, scope and software versions.

Outputs and local settings are ignored by this folder's `.gitignore`. The committed files provide code and instructions; collaborators generate outputs locally or obtain them through the group's agreed data-sharing channel. Local absolute paths in run manifests should be reviewed before sharing them separately.

## Interpretation and validation

- Movement eligibility remains authoritative from stage 05: exact observed endpoint at +168 h, required continuity/valid positions, and drogue attached throughout the window.
- Summaries are descriptive and segment-weighted. Overlapping daily windows are dependent; unique drifters in different groups cannot be added as independent observations.
- Spatial summaries use nominal 2-degree bins with the final latitude band 35-36 N, without coastal water-state masks. They are not model support classifications.
- SST is matched exactly, with no nearest-time substitution. Source QC and review-range exclusions are reported separately.
- Along-track temperature differences are not estimates of long-term warming, conserved heat transport or ambient warm-water density. These outputs alone do not estimate debris counts or fish abundance.
- Existing model fitting, baselines, Brier scores, common-grid comparison, bootstrap and final testing remain in their existing stages.
- Runtime logic passed 10 synthetic integration checks in the initial extension package. Compatibility and results with the actual project cache must be verified during the first real run; no empirical results are bundled here.

The `.gitignore` allows only the seven shared runtime/documentation files currently listed. If adding another shared source file later, update its allowlist entry as well.

## Seasonal SST follow-up

See [README_SST_FOLLOWUP.md](README_SST_FOLLOWUP.md) for stages 14–15: seasonal SST maps, temperature-specific sampling support, tail-review tables, and the EDA results handoff.

See [README_SST_SOURCE.md](README_SST_SOURCE.md) for SST source preparation and comparison with the existing cache.