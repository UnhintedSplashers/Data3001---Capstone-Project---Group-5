# Kuroshio seven-day destinations and sea surface temperature

This branch contains the GDP data preparation, observed seven-day endpoint model and training-set exploratory analysis for Group 5. The [training results handoff](results/eda_train/EDA_RESULTS_HANDOFF.md) records sample counts, seasonal coverage, source hashes and the outstanding temperature quality review. The historical proposal follows this guide.

## Reproduce Kyle's analysis

Run the blocks in order from the repository root in **PowerShell**, using one session. A fresh run needs access to the CloudDrift hourly GDP archive and disk space for full trajectories. The reference run used CloudDrift 0.48.1 and GDP archive 2.01.1. Check source metadata when comparing counts across releases. Stop on a failed command before using its outputs. Choose a fresh run folder on repeat runs.

```powershell
py -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$k = "Kuroshio_Python_Files"
$e = "$k/eda_extension"
$m = "$k/endpoint_model"
$data = "$k/outputs/kuroshio_124_148_27_36"
$r = "$e/outputs/report_run"
$land = "$m/inputs/kuroshio_land_10m.geojson"
$split = "$m/inputs/drifter_split.csv"
& $py -m pip install -r "$k/requirements.txt" -r "$m/requirements_endpoint.txt" -r "$e/requirements.txt" "clouddrift==0.48.1"
& $py "$k/01_data_processing.py"
& $py "$k/02_eda.py"
```

### Seven-day movement and coastal states

Use the fixed whole-drifter split. Stage 05 tests positions, hourly continuity and drogue status through hour 168. Stage 06 assigns coastal water states and measures training support. Stage 07 fits and scores the endpoint model on validation drifters. Use the group's evaluation module for final held-out test scores. Add `--multihorizon` for the direct 7/14/28-day support scan. For the optional stage 09 first-exit comparison, supply `--first-exit-segments` with the output of the legacy first-exit diagnostics.

```powershell
& $py "$m/run_endpoint_analysis.py" --data-dir $data --land $land --split-file $split --output-dir "$r/endpoint"
$segments = "$r/endpoint/05_endpoint/endpoint_segments.pkl"
```

### Temperature, selection and report figures

The SST rebuild matches the hourly source to the cleaned tracks by exact ID and time and verifies coordinates. It writes the enriched cache and the configuration used below. For an existing historical cache, add `--compare-existing <path>` to the rebuild command to check equality. The candidate input is the **complete** stage-05 table, including failed starts. Its `endpoint_valid` field identifies the retained subset.

```powershell
& $py "$e/11_prepare_sst_source.py" --out "$r/sst_source"
$tracks = "$r/sst_source/full_tracks_with_sst.pkl"
$config = "$r/sst_source/eda_config.sst.local.json"
& $py "$e/12_endpoint_selection_eda.py" --tracks $tracks --segments $segments --candidates $segments --split-file $split --config $config --scope train --out "$r/selection_train"
& $py "$e/13_sst_transport_eda.py" --tracks $tracks --segments $segments --split-file $split --config $config --scope train --out "$r/sst_train"
& $py "$e/14_sst_seasonal_figures.py" --segments "$r/sst_train/sst_endpoint_segments.csv" --land $land --scope train --min-drifters 5 --out "$r/sst_followup_train"
& $py "$e/15_build_eda_handoff.py" --seasonal-results "$r/sst_followup_train" --sst-results "$r/sst_train" --selection-results "$r/selection_train" --sst-config $config --source-script "$e/11_prepare_sst_source.py" --out "$r/handoff_train_v2"
```

### Check the run and reuse the outputs

| Output under the run folder | Use or reference value |
|---|---|
| `selection_train/selection_summary.json` | 42,649 candidate starts, 12,593 movement-valid windows from 323 training drifters. |
| `endpoint/06_endpoint_coast/endpoint_model_segments_2deg.csv.gz` and `water_states_2deg.geojson` in the same folder | Coastal state assignments and geometry for downstream transport analysis. One movement-valid training window has an unassigned origin, leaving 12,592 assignable windows from 323 drifters. |
| `endpoint/07_endpoint_model/endpoint_transition_matrix_train_2deg.csv` | Seven-day probabilities by origin, including outside and unresolved destinations. |
| `sst_train/sst_endpoint_segments.csv` | 12,378 windows with paired SST from 315 drifters. Join to the endpoint records by drifter ID and exact start timestamp. |
| `sst_followup_train/` and `handoff_train_v2/` | Seasonal SST and distinct-drifter support maps, summary tables, flagged temperature changes and report handoff. The map display threshold is five drifters. Model origin support uses twenty. |

## Historical proposal

# Seven-Day Surface Transport in the Kuroshio Region

DATA3001 Term 3 2026  |  Group 5  |  Project 2

[Download the Word proposal](docs/proposal/DATA3001_Group5_Proposal.docx)

## Research questions and objectives

**Research question:** For drifter-like particles starting in selected cells of the Kuroshio study region, what are their seven-day destination probabilities within the region and their probability of first leaving it during that period?

**Objectives:** Build a reusable seven-day transition operator; describe destinations from several supported release cells; quantify retention, export and connections between subregions; and assess data support, held-out performance and uncertainty. Additional horizons and animations are optional extensions.

## Dataset and region description

We use NOAA’s Global Drifter Program hourly product through CloudDrift. It provides interpolated positions, current velocities, sea-surface temperature and error estimates (Elipot et al., 2016, 2022). We use position, UTC time, drifter ID and drogue status. R = 124°E–148°E, 27°N–36°N covers the Kuroshio from the East China Sea to the start of the Kuroshio Extension east of Japan, alongside marginal seas and land. Loaded metadata report version 2.01.1; data were accessed on 1 October 2026.

The cleaned regional subset contains 1,421,181 hourly observations from 785 distinct drifters, spanning 11 March 1990 to 31 October 2022. We will pool this historical record for the initial operator; 2022 is incomplete. First-exit diagnostics favour a nominal 2° grid, with 1° retained for sensitivity analysis. Training and validation data will determine final support settings.

## Problem significance

Kuroshio transport matters for marine pollution, drifting debris and coastal–offshore connectivity. These results may inform future maritime search-and-recovery research. Application to specific incidents would require incident-specific environmental data and object-specific drift modelling. Mean currents alone do not show destination probabilities or regional export. Drogued drifters follow near-surface currents at about 15 m (Elipot et al., 2016); floating debris is additionally affected by wind and wave-induced Stokes drift (Bosi et al., 2021). Our model therefore describes current-driven transport of drifter-like particles. It will map seven-day destinations, retention and export, with sampling support and uncertainty.

## Background research and existing studies

Sun et al. (2022) used 29 surface drifters to study Kuroshio circulation and intrusions in 2019. McAdam and van Sebille (2018) used drifter-based transition matrices to study connectivity and transport barriers, including sensitivity to grid and time-step choices. Miron et al. (2017) used a Markov-chain representation to identify attraction zones and connectivity in the Gulf of Mexico. These studies support our approach; our regional contribution is an interpretable seven-day transport operator with explicit sampling support and uncertainty.

## Proposed method

**1  Data preparation.** We have checked coordinates, duplicate ID–timestamp records, timestamp order and gaps, and retained full tracks for drifters entering R, including observations outside it. For the current-following model, the drogue must be attached at every required observation through the outcome. Unknown or undrogued cases are excluded. We do not fill further gaps in the hourly product and will report the sample loss from each filter.

**2  Spatial discretisation.** Use a nominal 2° longitude–latitude grid initially and 1° cells for sensitivity analysis. Clip edges to R; the top row is 2° × 1° (35–36°N). Count valid records and distinct contributing drifters per origin cell. Mark unsupported rows and distinguish land from unobserved ocean on final maps. Validation will determine the support rule and whether further coarsening is needed.

**3  Seven-day segments and exit state.** Select the first valid in-region observation per drifter per UTC day before drogue filtering. Follow the track for 168 hours. The first observed outside position enters an absorbing OUT state, even after subsequent re-entry; a valid early exit needs no day-seven endpoint. Otherwise, use the position exactly 168 hours after the start. Require valid positions and exact hourly intervals through exit or that endpoint. Missing follow-up or a gap before the outcome causes censoring, not an OUT label.

**4  Transition estimation and transport analysis.** Count outcomes by origin cell and normalise each supported row across destination cells and OUT; make OUT absorbing. Pool years and seasons for the initial operator. For supported release cells, map destinations, retention and export and compare connections between subregions. Describe transport of a specified initial distribution. Iterating the operator gives longer-horizon projections only under additional Markov and time-homogeneity assumptions. If a later step requires an unsupported transition row, its probability mass will be reported as unresolved, separately from retention and OUT.

**5  Evaluation and uncertainty.** Assign each drifter wholly to training, validation or test data. Estimate on training data, tune settings and support thresholds on validation data, and use the test set once after choices are fixed. Compare multiclass Brier scores with stay-in-cell and pooled marginal baselines. The marginal uses training-only destination frequencies, including OUT, and predicts the same distribution for every origin. Report coverage and performance by support level; bootstrap whole drifters for uncertainty. Compare grids and filters. For cross-grid scoring, aggregate 1° destination probabilities to common nominal 2° cells, retain OUT, and compare the same validation segments supported by both models; report coverage separately. Seasonal models depend on adequate support.

**6  Reusable outputs.** Deliver the transition matrix, cell definitions and support summaries, probability maps, uncertainty estimates, and documented code with a repository README. Keep region bounds, grid size and lag configurable so the pipeline can be reused for another R. Distinguish observed seven-day results from multi-step model projections.

## Expected contribution and limitations

Transport estimates are conditional on observed, drogued segments; deployments and overlapping segments affect sampling and dependence. Censoring may be informative: beaching or signal loss can remove nearshore outcomes, and drogue loss can alter spatial and temporal sampling. OUT means first departure from R. Exit probabilities depend on the chosen boundaries, especially 36°N near the variable Kuroshio Extension and the clipped 35–36°N row. Pooling may conceal temporal change; hourly sampling may miss sub-hour exits and re-entry. Unsupported cells and uncertainty will accompany the maps.

## Initial analysis and visualisation

The audited regional record has no duplicate ID–timestamp pairs or invalid positions. Sampling is richer from 2003 onwards, with incomplete 2022 coverage (Figure A1). Of 62,437 daily starts, 8,126 were censored, leaving 54,311 tracking-valid candidates. Drogue screening removed 35,562 (65.5% of tracking-valid candidates). The 18,749 retained segments from 478 drifters contain 15,696 inside outcomes and 3,053 observed exits.

At the pooled diagnostic threshold of 20 distinct contributing drifters, 48/60 nominal 2° cells and 100/216 1° cells qualify (Figure A2). Denominators include all rectangular cells, including land-containing cells. The 2019–2022 and 2018–2021 windows yield 3,124 and 4,205 valid segments but only 5 and 8 qualifying 2° cells (Table A1). This favours the longer record and initial 2° grid. Training and validation will determine the final support threshold.

First-exit screening retains 104 valid early exits without a day-seven endpoint and identifies 436 exits whose day-seven endpoints are back inside R. Endpoint-only pairing would miss these distinctions. Figures A3 and A4 show visitation and illustrative pathways, not transition probabilities. These are pooled feasibility diagnostics; estimation and held-out evaluation remain planned work.

## Timeline and plan

The proposal and poster are joint tasks. The allocation below covers subsequent implementation and analysis; responsibilities will be reviewed weekly.

| **Weeks** | **Task and planned output** |
| --- | --- |
| 1–3 | Select R, clean data and run EDA/first-exit audits; document feasibility. |
| 4 | Finalise proposal and README; split drifters and fit the initial operator. |
| 5 | Prepare poster and initial transport maps; present preliminary operator. |
| 6 | Tune on validation data and bootstrap drifters; produce uncertainty intervals. |
| 7 | Analyse destinations, retention, export and connectivity; produce probability maps. |
| 8 | Compare grids and filters; report sensitivity and assess temporal support. |
| 9 | Freeze settings, evaluate held-out drifters and draft the report. |
| 10 / Exam | Deliver Week 10 presentation; submit final report and code in the exam period. |

### Task allocation

| **Member** | **Primary responsibilities** |
| --- | --- |
| **Kyle**<br>(COMP) | **Visualisation and sensitivity implementation:** destination probability maps and comparisons of 1° and 2° grids. |
| **Ivy**<br>(COMP) | **Transition model implementation:** construct transition matrices and organise the modelling pipeline. |
| **Kaleb**<br>(QUANT) | **Model evaluation:** training, validation and test methodology; Brier scores; baseline comparison and performance interpretation. |
| **Hennie**<br>(QUANT) | **Transport and uncertainty analysis:** retention, export and subregion connectivity; bootstrap uncertainty; seasonal analysis if support permits. |

## Appendix A Preliminary analysis

Region R is 124°E–148°E, 27°N–36°N. Regional observations span 11 March 1990 to 31 October 2022. Figures A1–A4 and Table A1 summarise sampling, transition support and illustrative pathways.

### A.1 Sampling and transition support

![Figure A1 Annual sampling and valid seven-day support](docs/proposal/figures/figure-a1.png)

Figure A1. Annual sampling and valid seven-day support. The first panel counts regional observations before segment filtering; the lower panels apply the hourly follow-up and drogue rules. Years without observations have zero counts. \*2022 ends on 31 October. Annual drifter counts must not be added to obtain a unique total.

![Figure A2 Pooled support on 1 degree and nominal 2 degree grids](docs/proposal/figures/figure-a2.png)

Figure A2. Pooled support on 1° and nominal 2° grids. Labels give qualifying / all rectangular cells, including land-containing cells (216 at 1°; 60 at nominal 2°). The 2° grid has a 2° × 1° top row. No land mask is applied. Twenty contributing drifters is a diagnostic threshold, not a final support rule or accuracy measure. \*2022 is incomplete.

### A.2 Spatial coverage and sampled pathways

![Figure A3 Regional visitation on a 1 degree grid](docs/proposal/figures/figure-a3.png)

Figure A3. Regional visitation on a 1° grid, before seven-day and drogue screening. Observation counts sum to 1,421,181; 212 of 216 rectangular cells contain observations. The right panel counts distinct visitors within each cell. White cells have no observations; no land mask is applied. Visitation does not measure valid transition support.

![Figure A4 Illustrative regional tracks for 40 drifters](docs/proposal/figures/figure-a4.png)

Figure A4. Illustrative regional tracks for 40 drifters sampled without replacement using seed 2026. The EDA connects consecutive hourly observations within R and breaks at gaps or departures. This figure precedes drogue screening for transport segments. Lines have no directional arrows, so the plot illustrates pathways without establishing flow direction or retention probabilities.

### A.3 Numerical feasibility summary

Table A1. First-exit support after hourly follow-up and drogue screening. Supported cells have at least 20 distinct contributing drifters. Denominators include all rectangular cells, including land-containing cells. The nominal 2° grid has 60 cells, with a 2° × 1° top row.

| **Window** | **Valid<br>segments** | **Contributing<br>drifters** | **1° supported<br>cells** | **2° supported<br>cells** |
| --- | --- | --- | --- | --- |
| 1990–2022\* | 18,749 | 478 | 100 / 216 | 48 / 60 |
| 2018–2021 | 4,205 | 89 | 2 / 216 | 8 / 60 |
| 2019–2022\* | 3,124 | 75 | 1 / 216 | 5 / 60 |

\*Regional observations end on 31 October 2022. Fixed shorter windows require the nominal 168-hour target to fall before the window end; this excludes 34 starts from 2018–2021. Segments can overlap, and contributors can recur across windows. Counts are feasibility diagnostics, not fitted probabilities or independent sample sizes.

## Appendix B References

Bosi, S., Broström, G., & Roquet, F. (2021). The role of Stokes drift in the dispersal of North Atlantic surface marine debris. *Frontiers in Marine Science, 8*, Article 697430. [https://doi.org/10.3389/fmars.2021.697430](https://doi.org/10.3389/fmars.2021.697430)

Elipot, S., Lumpkin, R., Perez, R. C., Lilly, J. M., Early, J. J., & Sykulski, A. M. (2016). A global surface drifter data set at hourly resolution. *Journal of Geophysical Research: Oceans, 121*(5), 2937–2966. [https://doi.org/10.1002/2016JC011716](https://doi.org/10.1002/2016JC011716)

Elipot, S., Sykulski, A., Lumpkin, R., Centurioni, L., & Pazos, M. (2022). *Hourly location, current velocity, and temperature collected from Global Drifter Program drifters world-wide*. NOAA National Centers for Environmental Information. Dataset. [https://doi.org/10.25921/x46c-3620](https://doi.org/10.25921/x46c-3620) Loaded archive metadata: version 2.01.1. Subset: 124°E–148°E, 27°N–36°N; regional record 11 March 1990–31 October 2022. Accessed 1 October 2026 through CloudDrift 0.48.1.

McAdam, R., & van Sebille, E. (2018). Surface connectivity and interocean exchanges from drifter-based transition matrices. *Journal of Geophysical Research: Oceans, 123*(1), 514–532. [https://doi.org/10.1002/2017JC013363](https://doi.org/10.1002/2017JC013363)

Miron, P., Beron-Vera, F. J., Olascoaga, M. J., Sheinbaum, J., Pérez-Brunius, P., & Froyland, G. (2017). Lagrangian dynamical geography of the Gulf of Mexico. *Scientific Reports, 7*, 7021. [https://doi.org/10.1038/s41598-017-07177-w](https://doi.org/10.1038/s41598-017-07177-w)

Sun, Z., Hu, J., Lin, H., Chen, Z., Zhu, J., Yang, L., Hu, Z., Chen, X., & Wu, X. (2022). Lagrangian observation of the Kuroshio Current by surface drifters in 2019. *Journal of Marine Science and Engineering, 10*(8), 1027. [https://doi.org/10.3390/jmse10081027](https://doi.org/10.3390/jmse10081027)
