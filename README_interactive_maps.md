# Kuroshio Interactive Probability Maps

Two standalone interactive maps for the DATA3001 Kuroshio drifter project. Both visualise transition probabilities between coastal water grids in the study area **124°E–148°E, 27°N–36°N**. They use existing processed model outputs, rather than reprocessing the raw Global Drifter Program tracks.

## Files

| Python script | Generated HTML | Model |
|---|---|---|
| `direct_interactive_map.py` | `interactive_direct_map.html` | **Direct endpoint:** independently estimated 7-, 14-, and 28-day endpoint probabilities (P₇, P₁₄, P₂₈) |
| `markov_interactive_map.py` | `interactive_markov_map.html` | **Markov iteration:** P₇, P₇² and P₇³, corresponding to 7, 14 and 21 days, calculated from the *same* 7-day transition matrix |

Keep both `.py` scripts in `Kuroshio_Python_Files/ivy_model/`. The HTML files are created in that folder by default. The maps run locally in a web browser and do not need a web server.

## Requirements

- Python 3.9+ (the scripts use the Python standard library; no extra packages are required to build the maps).
- An existing `Kuroshio_Python_Files/` project directory.
- Generated model files for each required horizon, including `water_states_1deg.geojson`, `water_states_2deg.geojson`, `endpoint_water_state_support_train_1deg.csv`, `endpoint_water_state_support_train_2deg.csv`, `endpoint_transition_matrix_train_1deg.csv`, `endpoint_transition_matrix_train_2deg.csv`, `endpoint_transition_counts_train_1deg.csv`, `endpoint_transition_counts_train_2deg.csv`, and `endpoint_model_summary.json` in their corresponding 06/07 output directories.
- The coastal land layer: `assets/kuroshio_land_10m.geojson` (relative to `Kuroshio_Python_Files/`).

**Important:** The folder names below match the project runs previously used. If the 06/07 pipelines are rerun, replace the corresponding input paths with the newly generated folders.

## 1. Direct endpoint map (P₇, P₁₄, P₂₈)

This map uses **three separately fitted endpoint models**. It reports where a drifter is observed at exactly 7, 14 or 28 days, given its starting water grid. These are not powers of the 7-day matrix.

Open Windows CMD in the **`Kuroshio_Python_Files` root folder** and run this as one line:

```cmd
python ivy_model\direct_interactive_map.py --model-dir-7 outputs\kuroshio_124_148_27_36\endpoint_check_20261108_161853Z\endpoint_training_coast_check_20261108_162621_763269Z --results-dir-7 outputs\kuroshio_124_148_27_36\ivy_baseline_7d --model-dir-14 outputs\kuroshio_124_148_27_36\endpoint_check_14d_standard\endpoint_training_coast_check_20261110_105644_218793Z --results-dir-14 outputs\kuroshio_124_148_27_36\ivy_baseline_14d_standard --model-dir-28 outputs\kuroshio_124_148_27_36\endpoint_check_28d_standard\endpoint_training_coast_check_20261110_103055_383546Z --results-dir-28 outputs\kuroshio_124_148_27_36\ivy_baseline_28d_standard
```

Open the resulting HTML:

```cmd
start "" "ivy_model\interactive_direct_map.html"
```

## 2. Markov iteration map (P₇, P₇², P₇³)

This map uses **only the fitted 7-day transition matrix**. Repeated matrix multiplication gives the predicted distributions at 14 and 21 days under a first-order, time-homogeneous Markov assumption. Its 14-day prediction is not the same thing as the independently fitted P₁₄ in the direct map.

From the same CMD working directory:

```cmd
python ivy_model\markov_interactive_map.py --model-dir outputs\kuroshio_124_148_27_36\endpoint_check_20261108_161853Z\endpoint_training_coast_check_20261108_162621_763269Z --results-dir outputs\kuroshio_124_148_27_36\ivy_baseline_7d
```

Open the resulting HTML:

```cmd
start "" "ivy_model\interactive_markov_map.html"
```

## Using the maps

1. Choose the time horizon and either **1° × 1°** or **2° × 2°** grid resolution.
2. Click a water grid to select the **origin**.
3. Read the destination probabilities from the colours, map labels and sorted destination report.
4. Check the separately reported **OUT** and **UNRESOLVED** probability masses. These are categories, not geographical cells.
5. Light-grey origin cells indicate insufficient supported training data; a destination may still have positive probability even when it is not usable as an origin.

The direct map displays observed training counts for its independently fitted endpoints. The Markov map's 14-/21-day panels are **model projections** and do not represent newly observed 14-/21-day endpoint pairs.

## Interpretation and limitations

- **OUT_AT_DAY7 / OUT_AT_DAY14 / OUT_AT_DAY28** means the drifter lies outside the specified region **at that endpoint**, not that the drifter has ever crossed the boundary earlier. This is not a first-exit-time model.
- The Markov map treats `OUT_AT_DAY7` as an **absorbing state during iteration**. Consequently, once probability enters OUT, the projection does not model a subsequent return to the study region. This is a modelling choice and should be distinguished from direct endpoint observations.
- `UNRESOLVED` represents unestimated/unknown transitions. In the Markov iteration it remains absorbing. If probability reaches a water grid without an estimated outgoing transition row, it enters UNRESOLVED at the following step.
- Origins are screened using the training-support threshold recorded in the 7-day baseline summary (in the existing project this is **20 distinct training drifters**, not 20 endpoint pairs). The direct map also requires a fitted row for the selected horizon.
- All probability maps describe distributions across discrete coastal water states, **not actual continuous drifter trajectories**.
- A Markov projection assumes stationary transition probabilities and conditional dependence only on the current state. Its longer-horizon results should be assessed against independently observed endpoints before treating them as validated forecasts.

## Troubleshooting

- **`can't open file`**: confirm CMD is in `Kuroshio_Python_Files` and both scripts are under `ivy_model/` with the filenames shown above.
- **`Input not found` / `Missing expected ... output`**: verify the listed model/result directory names and required CSV/GeoJSON files. Time-stamped output folders change between runs.
- **Land file missing**: check `assets/kuroshio_land_10m.geojson`, or pass `--land` with the real land GeoJSON path.
- **Old map still visible**: refresh the browser or reopen the newly regenerated HTML file.
- To see the command-line options, run `python ivy_model\direct_interactive_map.py --help` or `python ivy_model\markov_interactive_map.py --help`.
