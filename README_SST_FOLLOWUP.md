# Seasonal SST figures and EDA handoff

These additive stages consume the **actual stage-13 CSV**, not a new download or refit. Keep existing stages 12/13 and the already-working local configuration. Place these files in `Kuroshio_Python_Files/eda_extension/`.

| File | Role |
|---|---|
| `14_sst_seasonal_figures.py` | Validate the CSV, export large-temperature-change records, produce seasonal maps and distributions. |
| `15_build_eda_handoff.py` | Validate matching output runs, generate an English results handoff and optional source-only archive. |
| `sst_followup_common.py` | Shared validation, seasonal statistics and offline GeoJSON drawing. |
| `eda_config.sst.example.json` | Shared schema example for the existing augmented SST cache; no personal paths. |
| `.gitignore` | Permit direct Python source, shared READMEs, requirements and example configs; exclude local settings/data/outputs. |

No new Python dependencies are needed beyond pandas, NumPy and Matplotlib. Coastlines are read directly from the existing GeoJSON; no Cartopy, GeoPandas, Shapely or online map download is used.

## Run stage 14

Run from the repository root in the existing environment:

```powershell
python .\Kuroshio_Python_Files\eda_extension\14_sst_seasonal_figures.py `
  --segments .\Kuroshio_Python_Files\eda_extension\outputs\sst_train\sst_endpoint_segments.csv `
  --land .\Kuroshio_Python_Files\endpoint_model\inputs\kuroshio_land_10m.geojson `
  --scope train `
  --min-drifters 5 `
  --out .\Kuroshio_Python_Files\eda_extension\outputs\sst_followup_train
```

Use the actual stage-13 output directory if it differs from `sst_train`. Stage 14 requires a fresh empty output directory. On a repeat run, change the output folder to e.g. `sst_followup_train_v2`; keep the matching folder in stage 15 too. The input is already Celsius, so there is **no second Kelvin conversion**.

Validation checks IDs, duplicate keys, exact 168-hour timestamps, region/OUT semantics, UTC season labels, temperature/status consistency, paired availability, and arithmetic agreement of the exported differences. It also checks that a repeated ID/timestamp has the same SST and coordinates when used in multiple windows.

### Figure outputs

- `sst_seasonal_temperature.png`: four start-season destination maps with one common color scale, the existing land geometry, low-count hatching, and sample counts per panel.
- `sst_seasonal_support.png`: matching four-panel counts of **distinct drifters with valid endpoint SST**, not all movement-valid drifters.
- `sst_seasonal_distributions.png`: matched start/day-7 SST and seven-day differences, with the full range and all tails retained.

Seasons are Northern Hemisphere DJF/MAM/JJA/SON defined by the **start UTC month**, pooled across years. These are release cohorts; day-7 observations can cross a month/season boundary. Spatial figures cover in-region day-7 endpoints only; OUT remains in the CSV-based seasonal summary and distribution figures. Maps use nominal 2-degree bins (35-36 N final latitude band), not coast-split model states or an interpolated ambient SST field.

`--min-drifters 5` is a **display rule only**: means with 1-4 distinct SST drifters are hatched/hidden; empty water is white and land gray. It is not the model's minimum training-origin requirement, an accuracy guarantee, or an inferential criterion. The underlying means/counts remain in the CSV. The table also supplies `mean_of_drifter_means_c`, giving one weight per drifter within a season/cell, for comparison with segment-weighted means; neither weighting guarantees a representative ocean-wide mean.

### Tables and quality-review outputs

- `sst_seasonal_summary.csv`: seasonal formal/paired counts, unique drifters, matched means, observed delta medians and 5th/95th sample quantiles. The quantiles are not confidence intervals.
- `sst_seasonal_destination_grid.csv`: all 240 nominal season/cell combinations, actual temperature-support counts, segment-weighted and per-drifter-weighted temperature means.
- `sst_largest_changes.csv`: largest 20 absolute paired changes.
- `sst_review_abs_delta_gt5.csv`, `sst_review_abs_delta_gt10.csv`: records exceeding the indicated diagnostic thresholds.
- `sst_review_observations.csv`: unique start/end observations to look up in the original hourly temperature cache.
- `sst_review_by_drifter.csv`, `sst_tail_counts.csv`: concentration of flagged windows by drifter and threshold.
- `sst_followup_summary.json`, `run_manifest.json`: exact source/sample settings and hashes.

**Tail export does not finish the sensor-quality review.** Source QC acceptance and broad physical-range screening can leave suspicious points. Check the flagged IDs/times in the existing `outputs/sst_source/full_tracks_with_sst.pkl`, including adjacent hourly temperatures and source QC. A single observation may create both a decline and a rebound in separate windows. The stage does not delete flagged values or change movement eligibility. No temperature-climate attribution or fish/debris prediction is made.

For the supplied 5 November training CSV, the checked values were 12,593 formal segments; 12,378 paired segments (315 drifters); 37 windows above 5 C absolute change (14 drifters); and 8 above 10 C (4 drifters). These figures describe that specific input, not fixed assertions for later releases.

## Run stage 15

```powershell
python .\Kuroshio_Python_Files\eda_extension\15_build_eda_handoff.py `
  --seasonal-results .\Kuroshio_Python_Files\eda_extension\outputs\sst_followup_train `
  --selection-results .\Kuroshio_Python_Files\eda_extension\outputs\selection_train `
  --zip-code `
  --out .\Kuroshio_Python_Files\eda_extension\outputs\handoff_train
```

Stage 15 infers the **actual stage-13 CSV location** from stage 14's recorded source path, so it does not require you to re-enter that folder. It verifies the CSV hash and counts, checks matching selection/SST scopes, and reads the original stage-13 manifest/config when present. Missing source units/QC provenance is reported rather than invented.

Outputs:

- `EDA_RESULTS_HANDOFF.md`: group-facing English sample counts, seasonal sample table, captions, input hashes, source units/QC when recorded, and explicit pending tail-review status.
- `shared_code_inventory.json`: selected shared source/documentation files and their hashes.
- `eda_extension_code_only.zip` with `--zip-code`: selected scripts, two shared READMEs, requirements, example configs and ignore rules. No observations, PNGs, local configs, caches, personal notes or generated handoff results are included.

Use `--sst-results PATH` only to override the inferred source directory; a mismatched CSV fails the hash check. Use `--sst-config PATH` if the local SST configuration has another name. The default configuration fallback is `eda_config.sst.local.json` beside the scripts. Run manifests stay local and may contain machine paths; the human handoff strips those prefixes.

### Include the actual SST preparation source

The existing augmented cache is `Kuroshio_Python_Files/eda_extension/outputs/sst_source/full_tracks_with_sst.pkl`. The shared example assumes columns `sst` (K) and `flg_sst`, accepted source code `5`, alongside the existing observation fields. Verify against the actual preparation metadata when using another release. The example describes the known run; it is not a definition of QC codes for every dataset.

The scripts here do not recreate the earlier SST extraction step. Keep the actual already-used extraction script and its invocation with the shared source code. If building a source ZIP, append `--source-script "PATH_TO_THE_ACTUAL_PREPARATION_SCRIPT.py"` to the stage-15 command (repeat for extra source helpers). A missing source file fails; no preparation filename or download method is guessed. Without this option, the handoff explicitly notes that end-to-end SST source regeneration is not covered by the archive. The prepared stage-13 CSV can still be consumed directly.

## README integration

Append this paragraph to the existing `README.md` so the main entrypoint points here:

```markdown
## Seasonal SST follow-up

See [README_SST_FOLLOWUP.md](README_SST_FOLLOWUP.md) for stages 14-15: seasonal SST maps with matching sample support, tail-review tables, and the EDA results handoff. These stages read the existing stage-13 CSV and retain all original segments.
```

## GitHub

The revised `.gitignore` allows Python files directly in this folder, including the actual SST preparation helper once placed here. Review the staged list: source files with personal experiments should remain outside the shared folder. Only the two named READMEs, requirements and two example configs are allowed alongside Python code. Existing stages 12/13 and working local configs are not overwritten by this patch package.

From the repository root on the `Kyle` branch:

```powershell
git add -- Kuroshio_Python_Files/eda_extension/
git diff --cached --name-only -- Kuroshio_Python_Files/eda_extension/
git commit --only -m "Add seasonal SST figures and EDA handoff" -- Kuroshio_Python_Files/eda_extension/
git push origin Kyle
```

If the old source preparation script is outside this directory, place its shared source/helper files here or stage their existing repository paths deliberately. The code ZIP includes extra source only when passed explicitly. Generated results remain local under ignored `outputs/`; distribute selected figures/tables and the generated handoff through the agreed results-sharing channel.

## Validation performed for this addition

Stage 14 was executed on the supplied real 12,593-row CSV with the project's existing Natural Earth land GeoJSON. All three final figure layouts were visually checked. Eleven checks passed for actual counts/tails, temperature-specific seasonal support, duplicate/lag/OUT/delta rejection, repeated-observation consistency, missing temperatures, mismatched-run rejection, and code-only packaging/personal-path redaction. These checks do not confirm that every extreme temperature is physically valid; hourly-series review remains outstanding. Stages 12/13 and the earlier SST preparation code are not replaced by this addition.
