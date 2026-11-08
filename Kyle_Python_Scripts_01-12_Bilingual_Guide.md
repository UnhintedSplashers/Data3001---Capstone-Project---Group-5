# Kyle's Kuroshio Python Scripts (01–12): Inputs, Outputs, and Dependencies

> **Source:** `Data3001---Capstone-Project---Group-5-Kyle.zip`, directory `Kuroshio_Python_Files/`.
> **Scope:** All numbered scripts **01 through 12**, including files with repeated numbers in different directories. Entries use the **exact filename and relative path**; they are not labelled “old/new.”
> **Status:** This guide is based on reading the Python source code. Listed outputs are the files the scripts **are designed to write when run successfully**, not a claim that those result files are included in the ZIP. Optional outputs depend on flags, source columns, available inputs, and successful execution.

## English version

### Repository layout and important conventions

- `Kuroshio_Python_Files/`: initial processing, EDA, first-exit screening, and associated checks (01–06).
- `Kuroshio_Python_Files/endpoint_model/`: exact seven-day endpoint workflow and analysis (05–11).
- `Kuroshio_Python_Files/eda_extension/`: SST and selection-coverage extensions (11 onward; script 12 is documented here).
- The principal region is **124°E–148°E, 27°N–36°N**.
- `kuroshio_common.py` defines the initial workflow's shared region, data paths, grid helpers, and `OUT` directory. It is a helper module, **not a numbered script**.
- For scripts 01–03, `OUT` means `Kuroshio_Python_Files/outputs/kuroshio_124_148_27_36/` according to `kuroshio_common.py`. Later scripts may create **their own timestamped subdirectories** or accept an explicit output directory.
- **Two definitions are deliberately distinct:** first-exit `OUT` means the drifter has **ever first crossed the regional boundary during the window**; `OUT_AT_DAY7` means its location **at exactly 168 hours** is outside the region. Do not interchange them. `UNRESOLVED` denotes outcomes that cannot be assigned reliably, rather than a confirmed exit.

### `01_data_processing.py`
**Path:** `Kuroshio_Python_Files/01_data_processing.py`

**Purpose:** Connect to CloudDrift GDP hourly data, select **complete tracks** for drifters visiting the Kuroshio region (including positions outside the region), clean and audit observations, and cache data for downstream scripts. Checks invalid coordinates/timestamps, duplicates, conflicting drifter–time pairs, and temporal gaps.

**Inputs:** CloudDrift `gdp1h()` / underlying GDP archive when no raw cache exists; otherwise `full_tracks_raw.pkl` and `source_metadata.json` from the output folder. Uses `kuroshio_common.py` for the region and paths.

**Outputs (in the initial `OUT` folder):**
- `full_tracks_raw.pkl` — raw extracted full-track cache.
- `source_metadata.json` — source version, access time, dataset and variable metadata.
- `full_tracks_clean.pkl` — cleaned full tracks, **including outside-region observations**.
- `regional.pkl` — subset of valid observations **within the study region**.
- `quality_audit.json` — record-quality and missingness audit.
- `processing_complete.json` — successful-processing marker and regional counts.
- `conflicting_records.pkl` — **only if** conflicting drifter/time rows are found; the run then stops for investigation.

**Downstream:** 02–03 and the later diagnostic/model pipelines use these caches.

### `02_eda.py`
**Path:** `Kuroshio_Python_Files/02_eda.py`

**Purpose:** Initial exploratory data analysis (EDA): regional observation counts, annual coverage, spatial coverage, sample drifter tracks, drogue coverage, and speed distribution when available.

**Inputs:** `full_tracks_clean.pkl`, `regional.pkl`, `source_metadata.json`, and `processing_complete.json` via `load_processed()` in `kuroshio_common.py`.

**Outputs (initial `OUT` folder):**
- `region_summary.json` — region, counts, date range, and key coverage statistics.
- `annual_coverage.json` — per-year observations and distinct drifters.
- `grid_coverage.json` — spatial observations and distinct drifters by grid.
- `grid_coverage_drogued.json` — drogued-only spatial coverage, **if available**.
- `01_annual_coverage.png`, `02_spatial_coverage.png`, `03_sample_tracks.png` — plots.
- `04_speed_distribution.png` — **if speed data are available**.

**Downstream:** EDA and feasibility reporting; does not estimate a transition matrix.

### `03_seven_day_pairs.py`
**Path:** `Kuroshio_Python_Files/03_seven_day_pairs.py`

**Purpose:** Build an **initial, simple** set of origin–destination pairs: the first in-region observation per drifter per UTC day, matched to an observation exactly **7 days later**. Classifies `inside`, `outside`, or `missing_future`. This is an endpoint-only preliminary check; checking drogue at two endpoints is **not** equivalent to whole-window quality screening.

**Inputs:** Processed full-track and regional caches via `load_processed()`.

**Outputs (initial `OUT` folder):**
- `seven_day_pairs.pkl` — paired starts, exact target times/positions, validity flags and destination labels.
- `seven_day_summary.json` — valid-pair, missing-future and endpoint-outside counts/rates.
- `seven_day_grid_support.json` — valid pairs and distinct drifters per start grid.
- `05_seven_day_support.png` — map of drifter support for valid pairs.

**Downstream:** Early feasibility and diagnostics. Not the same as the stricter stage `05` files below.

### `04_appendix_c_inspect.py`
**Path:** `Kuroshio_Python_Files/04_appendix_c_inspect.py`

**Purpose:** Inspect existing processing outputs, schemas and counts, and produce a readable audit/handoff report. Has metadata-only and optional full-track modes; can inspect already generated seven-day pairs.

**Inputs:** `--data-dir` containing `regional.pkl` and metadata (normally also source/quality/processing JSON); optional `seven_day_pairs.pkl`; `full_tracks_clean.pkl` in `--full` mode. Supports `--metadata-only`, `--full`, `--drifter-id`.

**Outputs (new timestamped `appendix_c_check_*` directory inside the selected data directory):**
- `inspection_summary.json`, `inspection_report.txt`, `inspection_report.html`.
- `annual_counts.csv`, `regional_preview_100.csv`, `regional_columns.csv` — when the regional table is examined.
- `drogue_value_counts.csv`, `observation_grid_1deg.csv`, `observation_grid_2deg.csv` — applicable inspection tables.
- `existing_pairs_preview_100.csv` — **if** the earlier pairs file is present and inspected.
- `full_track_time_intervals.csv`, `example_drifter_full_track.csv` — **in full-track inspection mode**, when relevant.

**Downstream:** Quality-control report; no transition estimation.

### `05_first_exit_diagnostics.py`
**Path:** `Kuroshio_Python_Files/05_first_exit_diagnostics.py`

**Purpose:** Construct **first-exit** seven-day segments. Checks hourly continuity, drogue requirements, first observed departure from the study area, censoring, and sample/grid support. A first departure remains an exit outcome even if the drifter later re-enters.

**Inputs:** `full_tracks_clean.pkl`, `source_metadata.json` (and processing metadata if present), selected using `--data-dir`; optional date window flags.

**Outputs (new timestamped `first_exit_check_*` directory):**
- `first_exit_segments.pkl` — screened first-exit segment dataset.
- `first_exit_segments_preview_100.csv` — readable segment sample.
- `first_exit_summary.json`, `first_exit_report.html` — screening audit and report.
- `<window>_baseline_support_1deg.csv`, `<window>_baseline_support_2deg.csv` — per-window support tables.
- `<window>_annual_segment_counts.csv` — segment counts by year.
- `<window>_baseline_support.png` — support plot, unless `--no-plots`.

Here `<window>` denotes the analysis-window label determined by the script (for example, pooled or an additional selected date window).

**Downstream:** The root-level `06_training_coast_check.py` and optional comparison in endpoint stage 09. **Different outcome definition** from `05_seven_day_endpoint_diagnostics.py`.

### `05_seven_day_endpoint_diagnostics.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/05_seven_day_endpoint_diagnostics.py`

**Purpose:** Build stricter **exact day-seven endpoint** segments with complete tracking/drogue checks. A drifter that leaves and returns before hour 168 is classified by its **hour-168 position**, while intermediate exits and returns are kept as diagnostic information.

**Inputs:** `full_tracks_clean.pkl`, `source_metadata.json`, and optional processing metadata; `--data-dir`, `--output-dir`, optional UTC date windows.

**Outputs (specified folder or new `endpoint_check_*` folder):**
- `endpoint_segments.pkl` — formally screened exact-endpoint segments.
- `endpoint_segments_preview_100.csv` — sample rows.
- `endpoint_summary.json`, `endpoint_report.html` — endpoint screening and outcome summaries.
- `<window>_endpoint_support_1deg.csv`, `<window>_endpoint_support_2deg.csv` — grid support tables.
- `<window>_annual_endpoint_counts.csv` — annual endpoint counts.
- `<window>_endpoint_support.png` — optional support figure.

**Downstream:** `endpoint_model/06_endpoint_training_coast_check.py`, stage 09, and subsequent endpoint modelling. **Not interchangeable** with the root-level first-exit stage 05.

### `06_training_coast_check.py`
**Path:** `Kuroshio_Python_Files/06_training_coast_check.py`

**Purpose:** Prepare **first-exit** segments for training/validation/test by whole drifter ID, construct coastal water states for 1° and 2° grids, assess training-only support, distinguish land/coastal geometry, and export model-ready data. Does **not** fit a transition operator.

**Inputs:** Root-level first-exit stage 05 `first_exit_segments.pkl` and `first_exit_summary.json`; coastline GeoJSON (default `assets/kuroshio_land_10m.geojson`); optional existing `drifter_split.csv`; CLI grid/threshold/split settings.

**Outputs (timestamped `training_coast_check_*` folder beside input segments):**
- `drifter_split.csv` — whole-drifter train/validation/test assignments (or reused split copied to output).
- `model_segments_1deg.pkl`, `model_segments_2deg.pkl` — first-exit modelling segments.
- `model_segments_1deg.csv.gz`, `model_segments_2deg.csv.gz` — compressed CSV copies.
- `coast_cells_<grid>.csv`, `nominal_support_train_<grid>.csv`, `water_state_support_train_<grid>.csv`, `release_candidates_<grid>.csv`, `water_states_<grid>.geojson`, `geometry_issues_train_<grid>.csv` — 1deg/2deg geometry and training-support outputs.
- `screening_annual_train.csv`, `training_coast_summary.json`, `training_coast_report.html`.
- `coast_and_training_support_<grid>.png`, `drogue_coverage_train_<grid>.png`, `drogue_annual_train.png` — unless plots are disabled; figures are conditional on available data.

**Downstream:** First-exit model development and diagnostics, not the exact-endpoint stage 07 input.

### `06_endpoint_training_coast_check.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/06_endpoint_training_coast_check.py`

**Purpose:** Endpoint equivalent of the coastal/training audit: use exact-endpoint segments, split by drifter, construct coastal water states, apply training-only support thresholds, and prepare inputs to the endpoint transition model. **No transition probabilities are estimated here.**

**Inputs:** Endpoint stage 05 `endpoint_segments.pkl` and `endpoint_summary.json`; land file `kuroshio_land_10m.geojson` (or `--land`); optional fixed split via `--split-file`; CLI grid and threshold settings.

**Outputs (specified folder or timestamped `endpoint_training_coast_check_*` folder):**
- `drifter_split.csv`, `endpoint_screening_annual_train.csv`.
- `endpoint_model_segments_1deg.pkl`, `endpoint_model_segments_2deg.pkl`.
- `endpoint_model_segments_1deg.csv.gz`, `endpoint_model_segments_2deg.csv.gz`.
- `coast_cells_<grid>.csv`, `endpoint_nominal_support_train_<grid>.csv`, `endpoint_water_state_support_train_<grid>.csv`, `endpoint_release_candidates_<grid>.csv`, `water_states_<grid>.geojson`, `endpoint_geometry_issues_train_<grid>.csv`.
- `endpoint_training_coast_summary.json`, `endpoint_training_coast_report.html`.
- `endpoint_coast_and_training_support_<grid>.png`, `endpoint_annual_train.png` — unless plots are disabled.

Here `<grid>` means `1deg` or `2deg` under default settings.

**Downstream:** **Direct input to `07_endpoint_fit_and_validate.py`.**

### `07_endpoint_fit_and_validate.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/07_endpoint_fit_and_validate.py`

**Purpose:** Fit **exact seven-day endpoint transition counts and conditional probabilities** from training-only segments, for both 1° and 2° grids, then evaluate on held-out **validation** drifters. Uses multiclass Brier scores, stay-in-origin/pooled-marginal baselines, common-grid comparison and whole-drifter bootstrap intervals. This is the main existing **seven-day probability-matrix fitting step**.

**Inputs:** Required CLI `--model-dir` pointing to stage 06 endpoint outputs, `--split-file` pointing to the fixed `drifter_split.csv`, and a new empty `--output-dir`. Reads `endpoint_training_coast_summary.json`, `endpoint_model_segments_<grid>.csv.gz`, `endpoint_water_state_support_train_<grid>.csv`, `water_states_<grid>.geojson`. Optional `--bootstrap`, `--seed`, `--release`.

**Outputs (provided `--output-dir`):**
- `endpoint_transition_counts_train_1deg.csv`, `endpoint_transition_counts_train_2deg.csv` — origin-to-destination **counts**.
- `endpoint_transition_matrix_train_1deg.csv`, `endpoint_transition_matrix_train_2deg.csv` — origin-to-destination **probability matrices**; unsupported origin rows remain missing.
- `endpoint_validation_losses_1deg.csv`, `endpoint_validation_losses_2deg.csv` — per-segment validation metrics.
- `endpoint_validation_common_grid_losses.csv` — aligned 1°/2° comparison on common 2° outcome states.
- `endpoint_model_summary.json` — model configuration, validation aggregates, uncertainty and selected release examples.

**Important interpretation:** Destination columns include in-region water states, `OUT_AT_DAY7`, and `UNRESOLVED`. `OUT_AT_DAY7` is **an endpoint outcome column, not an absorbing origin row**. These exported endpoint matrices are not directly a complete, square, multi-step Markov operator. The script does **not** score the test split.

### `08_endpoint_make_poster_figures.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/08_endpoint_make_poster_figures.py`

**Purpose:** Create poster-ready **geographical** figures for the 2° endpoint model: study region and illustrative release cells, training support, and selected release-cell destination probability maps. This does **not** produce a full origin-by-destination matrix heatmap or a generic interactive map for every origin.

**Inputs:** `--model-dir` stage 06 endpoint folder, `--results-dir` stage 07 results, `--land` coastline file, and `--output-dir`. Reads `endpoint_water_state_support_train_2deg.csv`, `endpoint_transition_matrix_train_2deg.csv`, `endpoint_model_summary.json` and state geometry/land information.

**Outputs (provided `--output-dir`):**
- `figure_endpoint_0_region_and_boxes.pdf` / `.png`.
- `figure_endpoint_1_training_support.pdf` / `.png`.
- `figure_endpoint_2<name>_destinations.pdf` / `.png` — **for each configured release example** (e.g. `A`, `B`).

The code saves PDFs and attempts PNG rendering; PNG generation depends on the supported rendering path/libraries.

### `09_compare_first_exit_endpoint.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/09_compare_first_exit_endpoint.py`

**Purpose:** Compare the **first-exit** and **exact day-seven endpoint** definitions, including cases where the drifter exits and subsequently re-enters before day seven. Helps explain why the two OUT definitions are not equivalent.

**Inputs:** Required `--endpoint-segments` (stage 05 endpoint `endpoint_segments.pkl` or its directory); optional `--first-exit-segments` (root stage 05 `first_exit_segments.pkl` or directory); required `--output-dir`; bootstrap/seed/plot options.

**Outputs (provided `--output-dir`):**
- `first_exit_vs_endpoint_by_origin_2deg.csv` — per-origin comparison.
- `first_exit_vs_endpoint_summary.json` — overall rates and contrasts.
- `first_exit_vs_endpoint_confusion.csv` — **if** the separate first-exit segment input is given.
- `first_exit_vs_endpoint_overall.png` — unless `--no-plot`.

**Downstream:** Definition-choice documentation, poster commentary and modelling assumptions; no new transition matrix.

### `10_multihorizon_endpoint_support.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/10_multihorizon_endpoint_support.py`

**Purpose:** Diagnose data availability and endpoint outcomes at **7, 14, and 28 days by default**. Assesses usable pairs, per-origin support, and exit/re-entry patterns for candidate horizons. **It does not fit `P14` or `P28` probability matrices**.

**Inputs:** Required `--data-dir` with `full_tracks_clean.pkl` (and context metadata as needed); required `--output-dir`; optional `--days` (default `7 14 28`) and `--no-plot`.

**Outputs (provided `--output-dir`):**
- `multihorizon_7d_by_origin_2deg.csv`, `multihorizon_14d_by_origin_2deg.csv`, `multihorizon_28d_by_origin_2deg.csv` — per-origin horizon support (names follow `--days`).
- `multihorizon_summary.csv`, `multihorizon_summary.json` — overall horizon-level diagnostics.
- `multihorizon_support.png`, `multihorizon_exit_return.png` — unless plots are disabled.

**Downstream:** Useful feasibility evidence for extending stage 07 to additional prediction horizons.

### `11_build_poster_update_notes.py`
**Path:** `Kuroshio_Python_Files/endpoint_model/11_build_poster_update_notes.py`

**Purpose:** Compile previously calculated endpoint/model/coastal metrics and example figure locations into a **Markdown handoff for poster updates**. It does not fit a model or recompute pairs.

**Inputs:** Required `--endpoint-summary` (`endpoint_summary.json`), `--coast-summary` (`endpoint_training_coast_summary.json`), `--model-summary` (`endpoint_model_summary.json`); optional `--comparison-summary` (`first_exit_vs_endpoint_summary.json`) and `--figures-dir`; required `--output` file path.

**Output:** **The Markdown filename is chosen using `--output`**; there is **no hard-coded default output basename**. The Markdown content includes sampling, validation, OUT definitions, release examples, poster wording and figure paths.

### `11_prepare_sst_source.py`
**Path:** `Kuroshio_Python_Files/eda_extension/11_prepare_sst_source.py`

**Purpose:** Reconstruct an SST-enriched version of the cleaned full tracks, matching GDP sea-surface-temperature fields to rows by **exact drifter ID and UTC timestamp**, checking coordinates and quality flags. The code explicitly describes this as a **reconstructed preparation script**, not a recovered original historical command.

**Inputs:** `--tracks` cleaned `full_tracks_clean.pkl`; `--metadata` `source_metadata.json`; `--config` EDA configuration (`eda_config.local.json`); CloudDrift GDP data including `sst`, `flg_sst`, `err_sst`; optional `--compare-existing`. Default input paths refer to a specific named cache folder and may need overriding.

**Outputs (default `Kuroshio_Python_Files/eda_extension/outputs/sst_source_rebuilt/` or `--out`):**
- `full_tracks_with_sst.pkl` — cleaned tracks plus SST, QC flag, and error fields.
- `eda_config.sst.local.json` — updated SST column/unit/QC settings.
- `sst_preparation_audit.json` — source matching, QC and provenance audit.

**Downstream:** Input to EDA/SST scripts (not stage 07 fitting directly).

### `12_endpoint_selection_eda.py`
**Path:** `Kuroshio_Python_Files/eda_extension/12_endpoint_selection_eda.py`

**Purpose:** Audit the selection of candidate daily starts versus retained **formally endpoint-valid** starts. Compares retention by month, season, year, starting grid, starting drogue status and train/validation/test split. This script **does not invent new endpoint eligibility rules**; retained membership comes from the formal endpoint-segment input.

**Inputs:** Required CLI `--tracks` (existing cleaned full tracks), `--segments` (formal endpoint-valid stage 05 segments, in a schema described by the config), `--split-file` (fixed whole-drifter split), `--config` (verified field mapping), `--out`. Optional `--candidates` (authoritative stage 05 candidate starts), `--scope`, and `--affirm-valid-segments` as needed for config. Without `--candidates`, candidate starts are reconstructed and flagged for checking against stage 05.

**Outputs (specified `--out` folder):**
- `candidate_selection.csv` — candidate starts with retained flags, calendar, grid and split fields.
- `selection_by_month.csv`, `selection_by_season.csv`, `selection_by_year.csv`, `selection_by_grid.csv`, `selection_by_start_drogue.csv`, `selection_by_split.csv` — selection/retention breakdowns.
- `selection_summary.json` — total candidates, retained starts, fractions and caveats.
- `run_manifest.json` — file/config/code provenance.
- `selection_overview.png` — overview figure.

**Downstream:** EDA selection-bias and sample-retention reporting, not a transition-matrix estimation step.

### Recommended data handoff for further modelling

1. **Initial source**: `01` → `full_tracks_clean.pkl` (complete trajectories, including positions outside R).
2. **Exact-endpoint dataset**: `endpoint_model/05_seven_day_endpoint_diagnostics.py` → `endpoint_segments.pkl`.
3. **Model-ready split and geometry**: `endpoint_model/06_endpoint_training_coast_check.py` → `endpoint_model_segments_<grid>.csv.gz`, `water_states_<grid>.geojson`, `drifter_split.csv`.
4. **Existing fitted 7-day model**: `endpoint_model/07_endpoint_fit_and_validate.py` → `endpoint_transition_matrix_train_<grid>.csv`, plus counts and validation outputs.
5. **Longer-horizon feasibility (not a fitted model)**: `endpoint_model/10_multihorizon_endpoint_support.py` → `multihorizon_*` diagnostics.
6. **Visualisation/poster handoff**: `endpoint_model/08_endpoint_make_poster_figures.py` and `11_build_poster_update_notes.py`.

**Caution:** Direct horizon-specific matrices (`P7`, `P14`, `P28`) are distinct from multiplying the seven-day matrix (`P7²`, `P7³`, `P7⁴`). The stage-07 exact-endpoint matrix is not currently a complete square, absorbing/return-aware Markov operator. Preserve the distinction between first-exit OUT, day-seven OUT and UNRESOLVED, as well as the fixed drifter-level split.

---

## 中文版

### 仓库结构与重要约定

- `Kuroshio_Python_Files/`：初始数据清洗、EDA、首次离开诊断和建模前检查（01–06）。
- `Kuroshio_Python_Files/endpoint_model/`：严格七天终点模型系列（05–11）。
- `Kuroshio_Python_Files/eda_extension/`：SST 和样本筛选方面的 EDA 扩展（此文档包含 11、12）。
- 主要研究区域为 **124°E–148°E、27°N–36°N**。
- `kuroshio_common.py` 提供初始流程共享的区域、路径和网格工具，本身不是编号脚本。
- 01–03 的 `OUT` 为 `Kuroshio_Python_Files/outputs/kuroshio_124_148_27_36/`；后续程序可能使用另建的时间戳文件夹或命令行指定的输出位置。
- **不能混淆两个 OUT 定义**：first-exit OUT 是规定时段内**首次离开过**区域；`OUT_AT_DAY7` 是第 **168 小时的终点**位于区域外。`UNRESOLVED` 表示无法可靠分配的结果，而非已确认离开。
- 下文列出的是代码**成功运行后预计生成**的文件，不代表 ZIP 里已经附有全部运行结果。部分文件由运行参数和数据条件决定。

### `01_data_processing.py`
**路径：** `Kuroshio_Python_Files/01_data_processing.py`

**功能：** 通过 CloudDrift 读取 GDP 小时数据，筛选经过黑潮研究区的浮标，并保留它们**完整的轨迹（包含研究区以外的位置）**。检查无效坐标、时间戳、重复记录、同一浮标同一时刻冲突、观测间隔，完成清洗和缓存。

**输入：** 无缓存时从 `gdp1h()` 读取云端数据；已有缓存时读取 `full_tracks_raw.pkl` 和 `source_metadata.json`；研究区域参数来自 `kuroshio_common.py`。

**输出（初始 `OUT` 目录）：**
- `full_tracks_raw.pkl`：原始完整轨迹缓存。
- `source_metadata.json`：数据版本、读取时间、变量和数据集元信息。
- `full_tracks_clean.pkl`：清洗后的完整轨迹，**保留研究区外的位置**。
- `regional.pkl`：清洗后**仅位于研究区内**的观测。
- `quality_audit.json`：数据质量审计。
- `processing_complete.json`：处理完成的标记及区域统计。
- `conflicting_records.pkl`：仅在发现 ID–时间冲突时生成，程序随后停止，等待处理。

**衔接：** 为 02、03 和后续诊断/建模流程提供基础数据。

### `02_eda.py`
**路径：** `Kuroshio_Python_Files/02_eda.py`

**功能：** 初步 EDA，分析区域内观测量、不同年份的覆盖、空间分布、浮标轨迹、drogue 状态以及可用时的速度分布。

**输入：** 通过 `load_processed()` 读取 01 的 `full_tracks_clean.pkl`、`regional.pkl`、`source_metadata.json` 和 `processing_complete.json`。

**输出（初始 `OUT` 目录）：**
- `region_summary.json`：区域、数量、时间覆盖等汇总。
- `annual_coverage.json`：每年的观测数和浮标数。
- `grid_coverage.json`：各网格的观测数和独立浮标数。
- `grid_coverage_drogued.json`：如有 drogue 数据则生成相应网格覆盖统计。
- `01_annual_coverage.png`、`02_spatial_coverage.png`、`03_sample_tracks.png`：覆盖及轨迹图。
- `04_speed_distribution.png`：有速度数据时生成的分布图。

**衔接：** 用于 EDA/可行性分析；不建立转移矩阵。

### `03_seven_day_pairs.py`
**路径：** `Kuroshio_Python_Files/03_seven_day_pairs.py`

**功能：** 初步生成七天起点—终点配对。对每个浮标每天取第一条研究区内观测，匹配**恰好七天后**的位置，标为 `inside`、`outside` 或 `missing_future`。这是简化的终点检查，并没有完成后续 05 中的严格全时段 drogue 和连续性筛选。

**输入：** 01 清洗后的完整轨迹和区域数据，由 `load_processed()` 读取。

**输出（初始 `OUT` 目录）：**
- `seven_day_pairs.pkl`：起点、七天目标时间、终点和有效性标签。
- `seven_day_summary.json`：有效配对数、缺失终点比例、终点在外比例等。
- `seven_day_grid_support.json`：各起点网格的配对数与浮标支持度。
- `05_seven_day_support.png`：有效配对浮标支持度地图。

**衔接：** 初步可行性检查，不等于严格的两个 05 脚本。

### `04_appendix_c_inspect.py`
**路径：** `Kuroshio_Python_Files/04_appendix_c_inspect.py`

**功能：** 检查已有输出文件的数据结构、计数、年度及网格覆盖，生成适合共享的检查报告。支持只看元信息和额外检查完整轨迹两种模式，也可以检查 03 的配对结果。

**输入：** `--data-dir` 指向包含 `regional.pkl` 等文件的文件夹；可选 `seven_day_pairs.pkl`；使用 `--full` 时读取 `full_tracks_clean.pkl`；另有 `--metadata-only`、`--drifter-id` 等参数。

**输出（新建 `appendix_c_check_*` 时间戳目录）：**
- `inspection_summary.json`、`inspection_report.txt`、`inspection_report.html`：检查汇总与报告。
- `annual_counts.csv`、`regional_preview_100.csv`、`regional_columns.csv`：区域表检查时生成。
- `drogue_value_counts.csv`、`observation_grid_1deg.csv`、`observation_grid_2deg.csv`：适用时的检查表。
- `existing_pairs_preview_100.csv`：找到且检查 03 配对文件时生成。
- `full_track_time_intervals.csv`、`example_drifter_full_track.csv`：完整轨迹模式下按情况生成。

**衔接：** 数据质量审查；不进行模型拟合。

### `05_first_exit_diagnostics.py`
**路径：** `Kuroshio_Python_Files/05_first_exit_diagnostics.py`

**功能：** 严格筛选**首次离开（First Exit）**的七天轨迹段，检查逐小时连续性、drogue 条件、首次观察到离开研究区的时间、缺失导致的截尾和样本支持度。即使后来重新进入研究区，只要此前首次离开，就按首次离开结果处理。

**输入：** `full_tracks_clean.pkl`、`source_metadata.json`（及可用的处理信息），通过 `--data-dir` 指定；可选日期窗口。

**输出（新建 `first_exit_check_*` 目录）：**
- `first_exit_segments.pkl`：严格筛选后的首次离开轨迹段。
- `first_exit_segments_preview_100.csv`：前 100 行预览。
- `first_exit_summary.json`、`first_exit_report.html`：统计与报告。
- `<window>_baseline_support_1deg.csv`、`<window>_baseline_support_2deg.csv`：各时间窗口的网格支持度。
- `<window>_annual_segment_counts.csv`：年度轨迹段统计。
- `<window>_baseline_support.png`：未禁用画图时生成的支持度图。

`<window>` 表示程序决定的分析时间窗口名称，例如汇总窗口或自选窗口。

**衔接：** 给根目录的 `06_training_coast_check.py` 使用，也可用于 endpoint 09 比较。与 endpoint 文件夹中的 05 **不是相同的 OUT 定义**。

### `05_seven_day_endpoint_diagnostics.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/05_seven_day_endpoint_diagnostics.py`

**功能：** 对**第七天准确终点**进行严格筛选，检查连续观测、drogue 等条件。中途离开后回来，仍按**第 168 小时的实际位置**分类；同时保留中途离开/返回的诊断信息。

**输入：** `full_tracks_clean.pkl`、`source_metadata.json` 及可选处理信息；支持 `--data-dir`、`--output-dir` 和日期窗口参数。

**输出（指定目录或新建 `endpoint_check_*` 目录）：**
- `endpoint_segments.pkl`：符合正式条件的七天终点轨迹段。
- `endpoint_segments_preview_100.csv`：前 100 行预览。
- `endpoint_summary.json`、`endpoint_report.html`：筛选报告。
- `<window>_endpoint_support_1deg.csv`、`<window>_endpoint_support_2deg.csv`：网格支持度。
- `<window>_annual_endpoint_counts.csv`：年度数量。
- `<window>_endpoint_support.png`：可选支持度图片。

**衔接：** 给 endpoint 06、09 及后续终点模型使用；不能和根目录 first-exit 05 的结果混用。

### `06_training_coast_check.py`
**路径：** `Kuroshio_Python_Files/06_training_coast_check.py`

**功能：** 针对**首次离开**数据，按完整浮标 ID 划分训练、验证、测试集；创建 1°/2° 海岸水域状态，检查训练集支持度，处理陆地与海岸几何，导出可建模数据。**本脚本不计算转移概率矩阵。**

**输入：** 根目录 05 的 `first_exit_segments.pkl` 和 `first_exit_summary.json`；海岸线 GeoJSON（默认 `assets/kuroshio_land_10m.geojson`）；可选已有 `drifter_split.csv` 和网格/阈值参数。

**输出（紧邻输入文件的新建 `training_coast_check_*` 目录）：**
- `drifter_split.csv`：按浮标划分数据集的名单。
- `model_segments_1deg.pkl`、`model_segments_2deg.pkl` 及对应 `.csv.gz`：首次离开建模输入。
- `coast_cells_<grid>.csv`、`nominal_support_train_<grid>.csv`、`water_state_support_train_<grid>.csv`、`release_candidates_<grid>.csv`、`water_states_<grid>.geojson`、`geometry_issues_train_<grid>.csv`：网格、水域和支持度文件。
- `screening_annual_train.csv`、`training_coast_summary.json`、`training_coast_report.html`。
- `coast_and_training_support_<grid>.png`、`drogue_coverage_train_<grid>.png`、`drogue_annual_train.png`：未关闭画图且有相应数据时生成。

**衔接：** 首次离开系列的建模准备，**不是 endpoint 07 所需的输入**。

### `06_endpoint_training_coast_check.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/06_endpoint_training_coast_check.py`

**功能：** 终点系列的建模前准备。用严格的七天终点轨迹段，按浮标划分训练/验证/测试集，建立沿岸网格和水域状态，并用训练集计算支持度。**此时仍未估计概率。**

**输入：** endpoint 05 的 `endpoint_segments.pkl`、`endpoint_summary.json`；`kuroshio_land_10m.geojson` 或 `--land` 指定路径；可选 `--split-file` 等参数。

**输出（指定目录或新建 `endpoint_training_coast_check_*` 目录）：**
- `drifter_split.csv`、`endpoint_screening_annual_train.csv`。
- `endpoint_model_segments_1deg.pkl`、`endpoint_model_segments_2deg.pkl` 及对应 `.csv.gz`。
- `coast_cells_<grid>.csv`、`endpoint_nominal_support_train_<grid>.csv`、`endpoint_water_state_support_train_<grid>.csv`、`endpoint_release_candidates_<grid>.csv`、`water_states_<grid>.geojson`、`endpoint_geometry_issues_train_<grid>.csv`。
- `endpoint_training_coast_summary.json`、`endpoint_training_coast_report.html`。
- `endpoint_coast_and_training_support_<grid>.png`、`endpoint_annual_train.png`：可选图片。

默认 `<grid>` 为 `1deg` 或 `2deg`。

**衔接：** **直接为 `07_endpoint_fit_and_validate.py` 提供数据。**

### `07_endpoint_fit_and_validate.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/07_endpoint_fit_and_validate.py`

**功能：** 对 1° 和 2° 网格，利用**训练集**的准确七天终点轨迹段计算转移次数并标准化为概率矩阵；再在**验证集**计算多类别 Brier Score，与停留原地、整体边际概率两个基线比较；进行共同网格比较和按整个浮标 Bootstrap 的区间估计。这是现有代码中**真正拟合七天概率矩阵**的步骤。

**输入：** `--model-dir` 指向 endpoint 06 输出目录，`--split-file` 指向固定的 `drifter_split.csv`，`--output-dir` 指向新空目录；读取 `endpoint_training_coast_summary.json`、`endpoint_model_segments_<grid>.csv.gz`、`endpoint_water_state_support_train_<grid>.csv`、`water_states_<grid>.geojson`。支持 `--bootstrap`、`--seed`、`--release`。

**输出（`--output-dir`）：**
- `endpoint_transition_counts_train_1deg.csv`、`endpoint_transition_counts_train_2deg.csv`：起点到各终点的**次数表**。
- `endpoint_transition_matrix_train_1deg.csv`、`endpoint_transition_matrix_train_2deg.csv`：起点到终点的**概率矩阵**；缺少支持的起点行保持缺失。
- `endpoint_validation_losses_1deg.csv`、`endpoint_validation_losses_2deg.csv`：验证集损失数据。
- `endpoint_validation_common_grid_losses.csv`：统一到 2° 结果空间的 1°/2° 比较。
- `endpoint_model_summary.json`：配置、模型验证统计、不确定性与示例起点。

**重要区别：** 目的地包括区域内水域状态、`OUT_AT_DAY7` 和 `UNRESOLVED`。`OUT_AT_DAY7` 在这里**只是终点列，不是可迭代矩阵的吸收起点行**。因此 07 的原始输出不能直接当作已经完善的多步 Markov 方阵，也**没有使用测试集打分**。

### `08_endpoint_make_poster_figures.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/08_endpoint_make_poster_figures.py`

**功能：** 给 2° 终点模型生成适合 Poster 的**地理地图**：研究区域和示例起点、训练支持度、特定起点的七天目的地概率。**没有生成完整 Matrix Heatmap，也没有完成任意网格的交互式绘图工具。**

**输入：** `--model-dir`（endpoint 06）、`--results-dir`（07）、`--land`（海岸 GeoJSON）、`--output-dir`；读取 `endpoint_water_state_support_train_2deg.csv`、`endpoint_transition_matrix_train_2deg.csv`、`endpoint_model_summary.json` 和地理状态文件。

**输出（`--output-dir`）：**
- `figure_endpoint_0_region_and_boxes.pdf` / `.png`。
- `figure_endpoint_1_training_support.pdf` / `.png`。
- `figure_endpoint_2<name>_destinations.pdf` / `.png`：每个指定起点一张（例如 A、B）。

代码先保存 PDF，再尝试输出 PNG；PNG 取决于转换所需的环境是否可用。

### `09_compare_first_exit_endpoint.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/09_compare_first_exit_endpoint.py`

**功能：** 比较两种定义：**七天内首次离开研究区**，与**第七天终点是否在研究区外**。尤其检查中途出去又回来的案例，说明两类 OUT 不等价。

**输入：** 必需 `--endpoint-segments`（endpoint 05 的 `endpoint_segments.pkl` 或目录）；可选 `--first-exit-segments`（根目录 05 的 `first_exit_segments.pkl` 或目录）；必需 `--output-dir`；可选 Bootstrap、随机种子及画图参数。

**输出（`--output-dir`）：**
- `first_exit_vs_endpoint_by_origin_2deg.csv`：按起始网格比较。
- `first_exit_vs_endpoint_summary.json`：总体结果。
- `first_exit_vs_endpoint_confusion.csv`：只有提供首次离开系列数据时才生成。
- `first_exit_vs_endpoint_overall.png`：不使用 `--no-plot` 时生成。

**衔接：** 用于解释模型定义差异，不生成新转移矩阵。

### `10_multihorizon_endpoint_support.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/10_multihorizon_endpoint_support.py`

**功能：** 检查不同预测时间间隔的样本可用性，默认 **7、14、28 天**。统计各起点的有效配对和支持度，检查离开、返回现象。**仅是可行性诊断，并没有建立 `P14`、`P28` 概率矩阵。**

**输入：** 必需 `--data-dir`，其中有 `full_tracks_clean.pkl`；必需 `--output-dir`；可选 `--days`（默认 `7 14 28`）和 `--no-plot`。

**输出（`--output-dir`）：**
- `multihorizon_7d_by_origin_2deg.csv`、`multihorizon_14d_by_origin_2deg.csv`、`multihorizon_28d_by_origin_2deg.csv`：默认时间间隔的网格支持度；其他时间间隔按 `--days` 命名。
- `multihorizon_summary.csv`、`multihorizon_summary.json`：时间间隔诊断汇总。
- `multihorizon_support.png`、`multihorizon_exit_return.png`：可选图像。

**衔接：** 后续扩展 07 为多时间间隔建模时，可用作样本量/可行性参考。

### `11_build_poster_update_notes.py`
**路径：** `Kuroshio_Python_Files/endpoint_model/11_build_poster_update_notes.py`

**功能：** 把此前计算的终点样本、网格支持度、模型验证结果和图片路径整理成 **Markdown Poster 交接说明**。本脚本不重新估计模型或构建配对。

**输入：** 必需 `--endpoint-summary` (`endpoint_summary.json`)、`--coast-summary` (`endpoint_training_coast_summary.json`)、`--model-summary` (`endpoint_model_summary.json`)；可选 `--comparison-summary` (`first_exit_vs_endpoint_summary.json`) 和 `--figures-dir`；需指定 `--output`。

**输出：** Markdown 文件的**具体文件名由 `--output` 决定**，代码没有写死一个固定输出文件名。内容包含样本数、Brier Score、OUT 定义、示例起点、Poster 文案和图片引用。

### `11_prepare_sst_source.py`
**路径：** `Kuroshio_Python_Files/eda_extension/11_prepare_sst_source.py`

**功能：** 重建带有 SST（海表温度）信息的完整浮标轨迹。按**浮标 ID + 准确 UTC 时间**匹配 GDP 数据中的温度、质量标记及误差，并做坐标一致性核查。源代码明确指出这是**重建的 SST 准备脚本**，并非恢复出的最初历史运行命令。

**输入：** `--tracks` 指向 `full_tracks_clean.pkl`，`--metadata` 指向 `source_metadata.json`，`--config` 指向 `eda_config.local.json`；另外读取 CloudDrift 的 `sst`、`flg_sst`、`err_sst`；可选 `--compare-existing`。默认路径指向一处特定缓存目录，换机器后可能需要显式指定路径。

**输出（默认 `Kuroshio_Python_Files/eda_extension/outputs/sst_source_rebuilt/`，也可用 `--out`）：**
- `full_tracks_with_sst.pkl`：增加 SST、质量标记和误差列的完整轨迹。
- `eda_config.sst.local.json`：更新后的 SST 字段和质量筛选配置。
- `sst_preparation_audit.json`：SST 匹配与数据溯源报告。

**衔接：** 为 SST/EDA 扩展提供数据，不是 07 直接用来拟合转移矩阵的输入。

### `12_endpoint_selection_eda.py`
**路径：** `Kuroshio_Python_Files/eda_extension/12_endpoint_selection_eda.py`

**功能：** 分析候选每日起点经过严格七天终点筛选后还剩多少。按月份、季节、年份、起始网格、初始 drogue 状态以及训练/验证/测试集分别分析保留率。该脚本**不重新定义正式的终点有效性条件**：哪些起点被保留，来自输入的正式 endpoint segments。

**输入：** 必需 `--tracks`（清洗后的完整轨迹）、`--segments`（符合正式条件的 endpoint 05 数据）、`--split-file`（固定浮标数据集划分）、`--config`（确认好的字段映射）、`--out`；可选 `--candidates`（来自 05 的正式候选起点）、`--scope`、`--affirm-valid-segments`。未提供 `--candidates` 时会自行重建候选起点，并明确提示应与 05 核对。

**输出（指定 `--out`）：**
- `candidate_selection.csv`：起点候选、是否保留、日期、网格和数据集划分。
- `selection_by_month.csv`、`selection_by_season.csv`、`selection_by_year.csv`、`selection_by_grid.csv`、`selection_by_start_drogue.csv`、`selection_by_split.csv`：分组统计。
- `selection_summary.json`：候选与保留数量、保留率和注意事项。
- `run_manifest.json`：数据、参数和代码来源记录。
- `selection_overview.png`：选择/保留率概览图。

**衔接：** 用于样本筛选偏差和 EDA 报告，不负责估计转移矩阵。

### 面向下一阶段建模的文件交接建议

1. **原始建模数据来源：** 01 → `full_tracks_clean.pkl`，含研究区内外完整轨迹。
2. **正式七天终点配对：** endpoint 05 → `endpoint_segments.pkl`。
3. **模型输入及固定训练划分：** endpoint 06 → `endpoint_model_segments_<grid>.csv.gz`、`water_states_<grid>.geojson`、`drifter_split.csv`。
4. **已建立的七天概率矩阵：** endpoint 07 → `endpoint_transition_matrix_train_<grid>.csv`，另附次数及验证结果。
5. **14、28 天数据支持度（不是模型）：** endpoint 10 → `multihorizon_*`。
6. **地图和 Poster：** endpoint 08 与 `11_build_poster_update_notes.py`。

**注意：** 直接按 7、14、28 天的真实配对分别估计矩阵（`P7`、`P14`、`P28`），和对七天矩阵进行多步相乘（`P7²`、`P7³`、`P7⁴`）不是一回事。现有 07 的终点矩阵尚不是一个自带 OUT 吸收/返回处理的完整方阵。后续必须保持 first-exit OUT、day-seven OUT、UNRESOLVED 与固定浮标训练划分的定义一致。
