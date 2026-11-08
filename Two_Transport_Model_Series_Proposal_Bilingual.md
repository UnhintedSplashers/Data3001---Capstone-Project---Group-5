# Two Transport Model Series: Direct Endpoints and Markov Iteration

**Project:** DATA3001 — Kuroshio Surface Transport  
**Status:** Proposed extension; not a claim that the features below are already implemented.  
**Study region:** 124°E–148°E, 27°N–36°N.  
**Starting point:** Kyle's processed GDP drifter tracks, fixed drifter-level train/validation/test split, and existing seven-day endpoint-model scripts.

## English

### Objective

Build one reusable Python modelling pipeline with **two model series**. A user selects (1) the model series, (2) a supported starting grid cell, and (3) an available prediction horizon. The pipeline returns **a probability report** and **a probability-coloured map** for the chosen release cell. The two series answer related but distinct questions; their OUT definitions must remain explicit.

### Series A — Direct endpoint estimation

Estimate each horizon separately from observed trajectories:

- **P7:** pair each eligible origin with its observed position exactly **7 days** later (Kyle's current endpoint baseline).
- **P14 / P28:** extract **14-day / 28-day** pairs from the same cleaned full tracks, then re-run the relevant quality filters, training-only transition counts, row normalisation, and validation.

For this series, **OUT_AT_ENDPOINT** means *outside the original study region at the specified endpoint time*. A drifter that leaves and returns before that time is classified according to **its actual endpoint location**, not its intermediate path. A missing or invalid endpoint is not automatically OUT; it is censored or **UNRESOLVED** as defined by the quality protocol. Longer windows may have fewer valid pairs and fewer supported origin cells.

The lag must be parameterised throughout pair extraction and filtering (e.g., 168, 336, or 672 hours), rather than changing only a plot label. Grid definitions and drifter splits should be kept consistent across horizons for useful comparison.

### Series B — Seven-day absorbing Markov iteration

Start from a **seven-day first-exit transition operator**, using its supported water-grid rows, **OUT** and **UNRESOLVED**. Unlike Series A, OUT here means the **first observed departure within a seven-day step**, even if the drifter subsequently returns. Thus this operator must be built or verified against the first-exit data, **not** assumed to be Kyle's endpoint matrix exported by script 07.

Iterate the operator to obtain **P7² (14 days)** and **P7³ (21 days)**; **P7⁴** would correspond to **28 days**. Water-cell probability continues through supported outgoing rows. Both OUT and UNRESOLVED are terminal for computation, but **must remain separately labelled**:

- **OUT (absorbing):** confirmed first exit; do not estimate re-entry.
- **UNRESOLVED (terminal accounting state):** unknown outcome or probability that reaches a water cell with no reliable outgoing row. Preserve this mass instead of redistributing or renormalising it.

This preserves total probability mass. More iterations may shift mass away from precisely located water cells into OUT and UNRESOLVED; this is **not** the same as proving physical forecast uncertainty always increases. Multi-step interpretation requires Markov and time-homogeneity assumptions.

### User inputs and outputs

**Inputs:** `model_series` (`direct` / `markov`), `start_grid` (a supported water cell), and `horizon_days` (only horizons available for that series). Grid resolution and study-region bounds should be configuration settings.

**Output 1 — Probability report** (e.g., `.csv` plus a readable `.md` or `.txt`): origin cell, model definition, horizon, grid size, destination-cell probabilities, OUT and UNRESOLVED percentages, training segment and distinct-drifter support counts, and available validation/uncertainty summaries. Probabilities must not be renormalised after excluding terminal or unresolved outcomes.

**Output 2 — Destination probability map** (`.png`): original Kuroshio region divided into destination grids; darker cells indicate higher probability, and **each displayed grid shows its numeric percentage**. Highlight the chosen origin; show OUT and UNRESOLVED in a separate legend/panel. Unsupported cells should be visually distinct from genuine zero probability. Generate the map **on demand** for the selected origin rather than pre-rendering every origin.

### Implementation and hand-off

Reuse Kyle's stage 01 cleaning, endpoint-model stages 05–07 and stage 10 horizon-support diagnostics where appropriate. Series A generalises pair extraction and endpoint estimation. Series B requires a **separately validated, square first-exit operator** with well-defined terminal-state handling, because the existing endpoint output treats `OUT_AT_DAY7` as a destination category, not an absorbing origin state. Expose a single run interface and save model artefacts and reports under clearly named series/horizon folders. The quantitative-analysis teammates can then compare predictive skill, sample support, coverage, and model assumptions. **Direct endpoint and first-exit iteration scores should not be compared as though they measure identical outcome labels.**

---

## 中文版

### 项目目标

建立一套可复用的 Python 建模流程，提供**直接终点估计**和**七天矩阵迭代**两种系列。使用者选择模型、支持的起始网格、预测天数，程序自动生成**概率报告**和**概率地图**。两种模型的 OUT 定义不同，必须分别标注。

### 系列 A：直接终点估计（Direct Endpoint Estimation）

从清洗后的完整漂流浮标轨迹中，分别提取相隔 **7、14、28 天**的起终点配对，经过对应时长的质量筛选，再用训练集统计各网格转移次数并标准化，得到 **P7、P14、P28**。七天版本可复用 Kyle 已有的 endpoint 模型作为基础。

本系列只看**指定日期的终点**：即使中途离开研究区域又返回，只要目标日期在某个网格，就计入该网格；只有目标日期在区域外才计为 **OUT_AT_ENDPOINT**。没有可靠终点的样本不能直接当成 OUT。14/28 天轨迹可能更少，必须检查样本支持度。代码中的配对时长和筛选窗口需要一起参数化，不能只修改图表名称。

### 系列 B：七天吸收状态 Markov 迭代

建立或确认一套基于**七天内首次离开（first exit）**的转移算子，并反复应用：**P7² 预测 14 天、P7³ 预测 21 天；P7⁴ 才对应 28 天**。这不是直接查询真实 14/21/28 天终点，而是采用 Markov 和时间齐次性假设进行多步推算。

内部保留两个不同的终止状态：

- **OUT：** 已确认在某一步首次离开研究区域；在本模型中不再考虑返回（吸收状态）。
- **UNRESOLVED：** 终点无法可靠判定，或概率流入没有足够数据支持下一步转移的网格；不能凭空分配这部分概率。

两者都**停止后续计算**，但**不合并为一个名称**。输出时分别显示其累计概率，不能删除后将剩余网格概率重新归一化。随着迭代，能够定位到具体网格的概率质量可能下降。Kyle 的 07 是 endpoint 模型，导出的 `OUT_AT_DAY7` 只是终点类别，不能直接当成完整的 first-exit 吸收 Markov 矩阵。

### 输入与预期输出

**输入：** 模型系列（direct / markov）、起始网格 ID、预测天数；网格大小和区域边界作为配置参数。只能选择数据支持且对应模型可用的组合。

**输出一：Probability Report。** 保存 CSV 和可阅读的 Markdown/TXT，列出模型类型、起始网格、预测天数、每个目的地网格的概率、OUT、UNRESOLVED、训练配对数量、独立浮标数量，以及可用的验证与不确定性结果。

**输出二：Probability Map。** 按需生成 PNG：展示黑潮研究区域，**颜色越深概率越高，每个显示的网格标注百分比**；突出起点，在地图旁单独列出 OUT 和 UNRESOLVED。没有数据支持的网格必须与真实零概率区分。

### 与 Kyle 的代码衔接

优先复用 Kyle 的 01 清洗、endpoint-model 文件夹中的 05–07，以及 10 的多时间间隔样本检查。你负责扩展不同时间长度的配对及估计，建立规范的可迭代 first-exit 算子，统一运行接口和报告/绘图输出，再将成果交给 Quant 组员比较。**两种系列定义的目标不同，比较时必须明确标签及假设，不宜直接把指标当作同一问题的误差排名。**
