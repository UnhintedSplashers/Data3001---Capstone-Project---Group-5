# DATA3001 Group 5 — endpoint-model code update

This package changes the **primary seven-day transition model** from a first-exit absorbing definition to an **exact day-seven endpoint definition**:

\[
P_{ij}=P(X_{t+168h}\in j\mid X_t\in i).
\]

For a start inside the Kuroshio study region `R = 124–148°E, 27–36°N`:

- an endpoint inside `R` is assigned to its water state;
- an endpoint outside `R` is `OUT_AT_DAY7`;
- leaving `R` and re-entering before day seven **does not** change the endpoint label;
- first exit and return are still recorded as separate diagnostics.

The old first-exit pipeline should be kept for comparison. Do **not** overwrite it.

## What changed

| Existing stage | Decision | Endpoint update |
|---|---|---|
| `01_data_processing.py` | Keep | No data redownload is needed if `full_tracks_clean.pkl` still exists. It already retains full trajectories outside R. |
| `02_eda.py` | Keep | Regional EDA is independent of the outcome definition. |
| `03_seven_day_pairs.py` | Keep as lightweight diagnostic | Its exact endpoint idea is correct, but it only checks drogue status at the two endpoints, so it is not the formal endpoint model. |
| `04_appendix_c_inspect.py` | Keep | Audit-only script; no model-definition change needed. |
| old `05_first_exit_diagnostics.py` | Keep as legacy/secondary analysis | New formal endpoint stage is `05_seven_day_endpoint_diagnostics.py`. |
| old `06_training_coast_check.py` | Keep for first-exit reproduction | New endpoint version is `06_endpoint_training_coast_check.py`. |
| old `07_fit_and_validate.py` | Keep for first-exit reproduction | New endpoint version is `07_endpoint_fit_and_validate.py`. |
| old `08_make_poster_figures.py` | Keep for first-exit reproduction | New endpoint version is `08_endpoint_make_poster_figures.py`. |

## New scripts

### `05_seven_day_endpoint_diagnostics.py`

Reads `full_tracks_clean.pkl` and applies the strict endpoint rule. For every drifter and UTC day it takes the first valid in-region start and requires:

1. an exact observation 168 hours later;
2. hourly continuity from start to hour 168;
3. valid positions through hour 168;
4. the drogue attached at every required observation through hour 168.

Outputs include:

- `endpoint_segments.pkl`
- `endpoint_summary.json`
- endpoint support CSVs for 1° and 2°
- annual endpoint support
- `endpoint_report.html`

It also records `observed_outside_within_7d`, `returned_by_day7`, and `stayed_inside_all_week` as **secondary** process diagnostics.

### `06_endpoint_training_coast_check.py`

Reuses the fixed whole-drifter split, Natural Earth land geometry, 1°/2° grids and coastal water-state splitting. It assigns each endpoint-valid record to:

- a day-seven water state,
- `OUT_AT_DAY7`, or
- `UNRESOLVED` if an in-region endpoint cannot be cleanly assigned to the coastal geometry.

It recalculates training support from the **new endpoint-valid sample**. Therefore the old 37/82, 48/250, 79.9%, 41.0% support numbers must not be assumed to remain unchanged.

### `07_endpoint_fit_and_validate.py`

Fits the empirical endpoint distribution and scores validation drifters with the same general framework used before:

- multiclass Brier score;
- pooled training marginal baseline;
- stay-in-origin baseline;
- whole-drifter bootstrap intervals;
- 1° vs 2° comparison on common nominal 2° outcomes.

A key change is deliberate: **there is no absorbing `OUT_AT_DAY7` origin row**. The exported endpoint matrix is rectangular: in-region origin states × (in-region destination states + `OUT_AT_DAY7` + `UNRESOLVED`). This prevents a one-step endpoint model from being mistaken for a multi-week re-entry model.

### `08_endpoint_make_poster_figures.py`

Creates poster-ready endpoint figures. Destination maps now report both:

- `OUT at day 7` / `Inside at day 7` — the primary endpoint outcome;
- `Exited during week` / `Returned by day 7` — complementary trajectory diagnostics.

### `09_compare_first_exit_endpoint.py`

This is a new comparison analysis. On the same endpoint-valid sample it quantifies:

- probability of ever exiting during the week;
- probability of being outside at day seven;
- probability of exiting and being back inside by day seven.

On a complete endpoint-valid sample:

`ever-exit rate − day-seven OUT rate = returned-by-day-seven rate`.

If the old `first_exit_segments.pkl` is supplied, the script also reports how much sample size is lost when quality checking is extended from the early exit all the way to hour 168.

### `10_multihorizon_endpoint_support.py`

Optional research extension. It checks direct **7-, 14- and 28-day observed endpoints** using the same strict tracking/drogue rule. It does **not** multiply the seven-day matrix. Use it to decide whether longer-horizon endpoint analysis is supported before attempting a more complicated outside-state/re-entry model.

### `11_build_poster_update_notes.py`

After stages 05–09 have been run on the real data, this script produces one small Markdown handoff containing the exact new:

- sample counts;
- day-seven OUT and return rates;
- 1°/2° support;
- validation Brier scores;
- A/B release probabilities;
- poster wording replacements.

This file is the easiest thing to bring into the later poster-editing conversation.

## Recommended run order

Keep your existing `full_tracks_clean.pkl`, `source_metadata.json`, original `drifter_split.csv`, and `kuroshio_land_10m.geojson`.

From the folder containing the new scripts, either run the wrapper:

```powershell
python run_endpoint_analysis.py `
  --data-dir "PATH_TO_THE_FOLDER_WITH_full_tracks_clean.pkl" `
  --land "PATH_TO_kuroshio_land_10m.geojson" `
  --split-file "PATH_TO_drifter_split.csv" `
  --first-exit-segments "PATH_TO_first_exit_segments.pkl" `
  --output-dir "endpoint_results"
```

Add `--multihorizon` only if you also want the 7/14/28-day feasibility scan. It rereads the full-track cache and therefore takes longer.

Or run the main stages separately:

```powershell
python 05_seven_day_endpoint_diagnostics.py --data-dir "PATH_TO_DATA" --output-dir "endpoint_05"

python 06_endpoint_training_coast_check.py `
  --segments "endpoint_05" `
  --land "PATH_TO_kuroshio_land_10m.geojson" `
  --split-file "PATH_TO_drifter_split.csv" `
  --output-dir "endpoint_06"

python 07_endpoint_fit_and_validate.py `
  --model-dir "endpoint_06" `
  --split-file "PATH_TO_drifter_split.csv" `
  --output-dir "endpoint_07"

python 08_endpoint_make_poster_figures.py `
  --model-dir "endpoint_06" `
  --results-dir "endpoint_07" `
  --land "PATH_TO_kuroshio_land_10m.geojson" `
  --output-dir "endpoint_08"

python 09_compare_first_exit_endpoint.py `
  --endpoint-segments "endpoint_05" `
  --first-exit-segments "PATH_TO_OLD_first_exit_segments.pkl" `
  --output-dir "endpoint_09"
```

Then create the poster handoff:

```powershell
python 11_build_poster_update_notes.py `
  --endpoint-summary "endpoint_05/endpoint_summary.json" `
  --coast-summary "endpoint_06/endpoint_training_coast_summary.json" `
  --model-summary "endpoint_07/endpoint_model_summary.json" `
  --comparison-summary "endpoint_09/first_exit_vs_endpoint_summary.json" `
  --figures-dir "endpoint_08" `
  --output "poster_endpoint_update.md"
```

## What must be regenerated before the poster uses endpoint numbers

Do not copy old first-exit numbers into the endpoint poster. The following must come from the new run:

- tracking-valid and endpoint-valid sample counts;
- contributing drifter count;
- day-seven inside/OUT counts and rates;
- supported 1°/2° water states and supported-origin coverage;
- A/B destination probabilities and bootstrap intervals;
- validation coverage and all Brier scores;
- common-grid 1° vs 2° comparison.

The following can remain unchanged unless the underlying input data or region changes:

- study region `124–148°E, 27–36°N`;
- GDP source metadata;
- raw regional observation count and distinct drifter count;
- Natural Earth coastal geometry;
- the fixed train/validation/test drifter manifest;
- the general EDA figures from stages 01–04.

## Important interpretation rule

The endpoint model answers **“where is it after seven days?”**.

The old first-exit model answers **“has it left R at any point within seven days?”**.

Both can be useful, but they are different statistical quantities. For the endpoint transition matrix, never drop `OUT_AT_DAY7` and renormalise the inside states. Also do not make `OUT_AT_DAY7` absorbing for multi-week projections unless you intentionally return to a first-exit/absorbing-state model.
