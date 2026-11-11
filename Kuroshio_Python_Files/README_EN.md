# Kuroshio Region: Data Processing and Exploratory Data Analysis

Study region: **124–148°E, 27–36°N**.

These Python scripts convert the earlier notebook workflow into standalone files for use in VS Code. They use CloudDrift's hourly Global Drifter Program (GDP) dataset to prepare regional observations, explore data coverage, and assess support for seven-day transport analysis in Project 2.

## Running the scripts in VS Code

1. Extract the project archive and open the `Kuroshio_Python_Files` folder in VS Code.
2. Keep all four `.py` files in the same folder, including `kuroshio_common.py`.
3. Use **Python: Select Interpreter** to select your existing `.venv`. You do not need to recreate the environment or install Jupyter or ipykernel to run these scripts.
4. In a terminal with that environment activated, run:

```bash
python 01_data_processing.py
python 02_eda.py
python 03_seven_day_pairs.py
```

Alternatively, open each main script in order and select **Run Python File in Terminal**. Start with Steps 1 and 2 for initial processing and EDA. Step 3 checks data availability for seven-day transport analysis.

If you encounter `ModuleNotFoundError`, first check that VS Code is using the intended interpreter. If dependencies are missing, install them in the same environment:

```bash
python -m pip install -r requirements.txt
```

You can run these scripts directly; you do not need to copy them into your existing script. Step 1 calls `gdp1h()` itself.

## File guide

| File | Purpose |
|---|---|
| `01_data_processing.py` | Load complete trajectories that intersect the region, check duplicates, missing values and time intervals, and save cleaned complete trajectories and regional observations. |
| `02_eda.py` | Produce regional summary statistics, annual sampling and spatial coverage summaries, sample trajectory plots, and speed distributions. |
| `03_seven_day_pairs.py` | Select one regional starting observation per drifter per UTC day, match its exact seven-day endpoint, and classify it as `inside`, `outside`, or `missing_future`. |
| `kuroshio_common.py` | Define the region, output paths, spatial grid, and shared helper functions. This file does not need to be run separately. |
| `requirements.txt` | List the required Python packages. |

## Output location and caching

All outputs are saved relative to the directory containing the Python scripts:

```text
outputs/kuroshio_124_148_27_36/
```

This location is independent of the terminal's current working directory. Figures are saved as PNG files without opening blocking plot windows; open them from the VS Code file explorer.

**Step 1 outputs**

- `source_metadata.json`
- `quality_audit.json`
- `full_tracks_raw.pkl`
- `full_tracks_clean.pkl`
- `regional.pkl`
- `processing_complete.json`

**Step 2 outputs**

- `region_summary.json`
- Annual and grid statistics in JSON format
- `01_annual_coverage.png`
- `02_spatial_coverage.png`
- `03_sample_tracks.png`
- `04_speed_distribution.png`, when velocity data are available

**Step 3 outputs**

- `seven_day_summary.json`
- `seven_day_pairs.pkl`
- `seven_day_grid_support.json`
- `05_seven_day_support.png`

The first run scans global longitude and latitude observations and loads complete trajectories for drifters that enter the region. Runtime depends partly on network performance. Later runs of Step 1 reuse the raw cache. Steps 2 and 3 read the processed files saved by Step 1 and do not reconnect to GDP. Step 3 can run without first running Step 2.

If you have already run the notebook, copy **both** `full_tracks_raw.pkl` and `source_metadata.json` from that workflow into the output directory above to reuse the cache. When changing the source dataset release, configure a fresh output directory in `kuroshio_common.py` so that releases are not mixed.

## Data definitions and interpretation

- **Complete and regional tracks:** `full_tracks_clean.pkl` retains observations outside the box for drifters that intersect it, allowing future positions to be found. `regional.pkl` contains only observations inside the box.
- **Region boundaries:** Longitude uses `124 <= lon < 148`; latitude uses `27 <= lat < 36`.
- **Sampling support:** Count distinct drifter IDs within each cell. Hourly observations are repeated measurements and should not be treated as independent drifters.
- **Spatial grid:** The grid uses 2° cells, except for the final latitude band at 35–36°N, which is 1° high. There are 12 × 5 = 60 cells. No coastline mask is applied, so an empty cell may contain land or unsampled ocean.
- **Duplicate conflicts:** If records share the same ID and timestamp but contain conflicting values, processing stops and saves the conflicting records for inspection rather than silently choosing one.
- **Missing velocity:** Observations with valid positions are retained even when velocity values are missing.
- **Speed and gaps:** High speeds are not automatically removed, and long temporal gaps are not automatically interpolated.
- **Drogue status:** The primary analysis retains all drogue states and also reports coverage for drogued observations. The seven-day pairing step checks drogue status at the two endpoints only; this does not establish that the drogue was attached throughout the intervening period.
- **Seven-day matching:** Endpoints are matched using the same drifter ID and the exact timestamp `t + 7 days`. The scripts do not use `shift(-168)` on a filtered observation table.
- **Endpoint classes:** `inside` and `outside` both require an observed position at the exact target time. If that position is unavailable, the pair is classified as `missing_future`. A missing endpoint is not evidence that the drifter left the region.
- **Dependence between pairs:** Selecting one start per day still produces overlapping seven-day intervals. Subsequent model development should split training and validation data by complete drifter ID to reduce leakage between trajectories.

## Assessing regional feasibility

Use the generated outputs to assess whether the selected region supports the intended analysis:

1. Review `quality_audit.json` for data quality issues, duplicate conflicts, and temporal gaps.
2. Examine annual and spatial coverage, paying attention to distinct drifter counts rather than observation counts alone.
3. Inspect sample trajectories and speed distributions to understand the observations represented in the region.
4. Review `seven_day_summary.json` and the seven-day support map for endpoint availability and its spatial distribution. Interpret inside/outside proportions together with the missing-endpoint fraction.

These diagnostics describe data availability and sampling. They do not, by themselves, establish that every grid cell has adequate support for a particular model. GDP drifter velocities describe drifter motion; they are not wind measurements. Wind-related analysis requires a separate wind dataset and appropriate spatial and temporal matching.

## Validation and included data

The distributed code was checked using small synthetic trajectories to verify data transfer between independently executed scripts, retention of endpoints outside the region, and classification of missing endpoints. These checks are software validation, not empirical findings about the study region.

No precomputed GDP observations or regional results are included in the code package. Run the scripts against your selected dataset release to generate the analysis outputs.

## GitHub

Commit the four `.py` files, this README, `requirements.txt`, and any small result figures or JSON summaries needed for the project. Keep large `.pkl` caches out of Git commits. Dataset version, access date, and variable units are recorded in `source_metadata.json`.
