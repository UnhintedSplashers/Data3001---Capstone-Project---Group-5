# 海报修改说明、讲解提纲与数据需求

> **2026-10-14 Endpoint 模型更新**  
> 本文原主体记录的是此前 **first-exit（首次出界）** 海报版本及其数值。新的主研究口径已经改为：**从区域内起点出发，168 小时后实际位于哪个水域状态；只有第七天终点位于 R 外时才记为 `OUT_AT_DAY7`。** 旧 first-exit 结果不删除，保留为补充诊断，用于回答“七天内是否曾经离开过 R”。  
> 本轮已经完成新的 endpoint 代码链并通过合成数据端到端测试；**真实项目数值仍必须在你本地的 `full_tracks_clean.pkl` 上重新运行后才能替换海报中的旧数字。** 下面原文中的 first-exit 数值，在真实 endpoint 输出生成前只能作为历史对照，不能继续当作 endpoint 主模型结果。


本版按 A1 竖版（594 × 841 mm）制作。老师的样例用于参考文字与图片的密度；海报内容依照本项目 proposal、你上传的分段数据和本次实际计算结果重新组织。海报为英文，本文供你们中文讨论和准备答疑。

## 这次已经完成什么

| 工作 | 本次状态 | 应当怎样表述 |
|---|---|---|
| 区域原始记录、日常起点和首次出界标签 | 使用已提供的 proposal、05 汇总和片段文件；片段校验值与旧记录一致 | 沿用已有清洗和首次出界诊断；本次没有从原始小时轨迹重跑 01–05 |
| 海岸处理、训练支持度、固定分组 | 用原始 `kuroshio_land_10m.geojson` 和你上传的数据重新运行 06 | 已完成训练数据支持度及海岸分区核查 |
| 1°、2° 转移矩阵 | 新增 07 脚本并实际拟合 | 已得到初始、未平滑的经验概率矩阵 |
| 验证集评分与基线比较 | 新增 07 脚本并实际运行 | 有初步验证结果；只在有训练支持且真实结果可辨识的验证片段上评分 |
| 两个起点的目的地概率图、区间 | 实际计算并绘图 | 属于训练样本的条件概率估计，附整条 drifter 重采样的区间 |
| 最终测试集、长期预测、业务应用 | 尚未完成 | 保持为后续工作，不写成已实现的成果 |

此前“如果已经生成”的意思只是“若本地已有这些文件便可直接使用”，并不代表已经确认存在。现在转移矩阵、训练网格支持度和初步验证结果都确实已生成，并随工作包交付。

## 四个问题怎样对应到版面

| 读者的问题 | 海报位置 | 讲解重点 |
|---|---|---|
| 为什么要做？ | 左上 Why does it matter? | 黑潮输送会影响污染物和沿岸—外海联系。平均流向不能直接回答某个起点的目的地概率。 |
| 你们在做什么？ | 左侧 What are we doing?、方法、首次出界示意图和样本筛选 | 用漂流浮标的历史位移，估计从一个起点出发七天内留在区域并到达各地、或首次离开区域的概率。 |
| 有哪些初步结果？ | 右侧三幅地图；左下验证图 | 训练支持度、起点 A/B 的不同目的地分布、验证成绩与覆盖范围。每幅图都有读图方法和结论。 |
| 预期结果／最终产出？ | 左下 Expected outcomes | 可复用的矩阵、地图、支持度及不确定性；下一步确定设置并进行最终测试。此部分保持较短。 |

正文约 800 个英文词，另有地图图例、坐标和数字。正文主要为 20.5–21.5 pt，图注主要为 18.5–19.5 pt，主标题为 54 pt。相对旧版，增加解释性文字，减少只有标题或数字、需要口头补充全部含义的区块。PDF 应按 **A1、100% 实际尺寸** 打印。

## 本次结果及其含义

### 1. 数据量与筛选

- 62,437 个每日起点中，8,126 个因为跟踪间断或缺少必要后续位置而被删失，剩下 54,311 个跟踪完整的候选片段。
- drogue 筛选再排除 35,562 个，等于跟踪有效候选的 65.5%。最终保留 18,749 个片段，来自 478 条不同 drifter。
- 保留片段有 3,053 个首次出界结果和 15,696 个区域内结果。16.3% 是这个保留样本的总体出界比例，不是任意起点都适用的概率。
- 436 个 first-exit 片段先出界、但已有记录显示第七天回到区域；104 个早期出界片段没有第七天的位置。这说明 first-exit 与 day-seven endpoint 是两个不同统计量。不能直接把这 436/104 条改标签；新的 endpoint 主模型必须重新检查完整 168 小时的跟踪、位置与 drogue 质量。

### 2. 为什么暂以 2° 为主

| 指标 | 1° | 2° |
|---|---:|---:|
| 海岸拆分后的水域状态 | 250 | 82 |
| 达到至少 20 条训练 drifter 的起点状态 | 48 | 37 |
| 有支持起点占保留训练片段比例 | 41.0% | 79.9% |
| 可评分验证片段 / 全部保留验证片段 | 1,156 / 2,868 | 2,116 / 2,868 |
| 验证覆盖率 | 40.3% | 73.8% |

2° 的实际优势是覆盖更多有数据支持的起点和片段。不能把 79.9% 说成准确率，也不能把“37 个支持状态”直接与旧 proposal 的“48/60 个 pooled 名义格子”相比：旧数字使用所有分组的数据且未按海岸分割；新数字仅用训练数据，并以水域状态为单位。

在两个模型都能评分的同一批 1,156 个验证片段、60 条 drifter 上，将目的地统一成名义 2° 格子之后，1° 的 Brier 为 0.755，2° 为 0.777。差值（1° − 2°）的 95% 重采样区间为 −0.034 至 −0.010。细网格在该子样本略好，但覆盖较少；这体现分辨率与覆盖范围的权衡。不能直接比较两个模型使用不同状态空间、不同样本时的原生 Brier 分数。

### 3. 起点地图具体说明了什么

| 指标 | A：东海起点，126–128°E、27–29°N | B：日本以东，142–144°E、33–35°N |
|---|---:|---:|
| 训练片段 / 不同训练 drifter | 489 / 100 | 537 / 40 |
| 七天内没有观测到出界 | 90.6% | 92.6% |
| 首次出界 OUT | 9.4% | 7.4% |
| OUT 的 95% 区间 | 3.6–15.2% | 3.8–13.0% |
| 未离开研究区域、且第七天回到／仍在起点状态 | 11.7% | 45.3% |

A 的主要目的地在东北方向，最高目的地状态占 31.5%；B 的目的地更集中于起点附近。地图展现的是起点条件下的最终状态分布，不能把色块连起来当成实际运动路线。

两图使用相同的 0–50% 色标。每个色块的分母都是从该起点出发的全部保留训练片段，没有先删掉 OUT 再重新归一化。区域内各状态概率之和加 OUT 等于 1；这两个例子的未解析质量均为 0。白色海水表示训练中没有观察到该目的地，因此经验估计为零，不能证明真实概率为零。

两个 OUT 区间重叠，没有足够理由仅根据这两张图宣称 A 比 B 更容易出界；若要比较，需另做直接的概率差值分析。当前可清楚解释的是两者目的地分布不同。

### 4. 初步验证意味着什么

2° 模型在 2,116 个可评分验证片段、72 条 drifter 上的结果：

| 方法 | 平均 Brier 分数（越低越好） | 方法说明 |
|---|---:|---|
| 初始 2° 转移模型 | 0.810 | 根据起点状态使用对应的训练概率分布 |
| Pooled baseline | 0.948 | 忽略起点，始终预测全部保留训练目的地的总体分布 |
| Stay in origin | 1.523 | 把全部概率放在起点状态 |

这里用未缩放的多类别 Brier，即对所有结果类别的概率平方误差求和，范围 0–2。0.810 不是 81.0% 正确率。模型优于两个简单基线，说明“起点相关的历史转移分布”提供了有用信息；但这还不是最终测试成绩，也不意味着对未支持起点有效。

模型分数的 95% 区间为 0.764–0.849。模型减 pooled baseline 的配对差值区间为 −0.173 至 −0.106。本次用 1,000 次整条验证 drifter 重采样，模型本身固定；因此区间体现验证样本波动，没有把重新训练、阈值选择或海岸误差全部包含进去。起点 A/B 的概率区间则重采样完整训练 drifter。

## 可以直接使用的约两分钟讲解顺序

“我们研究的是黑潮区域中，类似漂流浮标的物体从某个位置出发，七天后可能到哪里，以及途中有多大概率第一次离开研究区域。这个问题可以帮助理解海水输送和污染物传播，但我们目前研究的是跟随近表层海流的浮标，不能直接拿来预测任意漂浮物。

我们用 NOAA 的小时漂流浮标资料。为了尽量反映海流，我们要求浮标的水下海锚仍然连接，同时检查七天窗口内的小时跟踪是否完整。中断的数据叫删失，不能当成出界。即使浮标出界后回来，我们仍将它记为 OUT，所以这与只看第七天的位置不同。

我们把海域划分为格子，海岸隔开的水域再分开，只在至少有 20 条训练浮标支持的起点拟合概率。右上图显示哪些地方有足够数据。2° 的覆盖比 1° 广，因此先用 2° 展示结果。

中间两图是从 A 和 B 出发的目的地概率。A 的主要目的地向东北扩展，B 更集中在起点附近；这说明不同起点需要不同概率分布。区域内与出界的概率共同组成完整分布。

左下的验证图比较我们的模型和两个简单基线。模型的 Brier 更低，但可评分范围只覆盖保留验证片段的 73.8%。我们已经有初始矩阵和地图；下一步检查海岸和支持设置，最后只用一次测试集评价固定模型，并交付可复用的代码与结果。”

## 可能被问到的问题

**为什么一定要区分 drifter 数和片段数？** 同一条 drifter 可以贡献很多互相重叠的七天片段，它们不独立。支持度用不同 drifter 数；分组和重采样也按完整 drifter，避免把同一条轨迹拆到训练与验证两边。

**旧 first-exit 口径中的 Inside 是不是原地不动？** 不是。旧口径的 Inside 表示七天内没有观测到离开研究边界，期间可以移动到研究区内的其他格子。新的 endpoint 主模型不再这样定义 Inside：它只看第七天终点是否位于 R 内。

**旧 first-exit 口径中的 OUT 表示什么？** 首次观测到越过矩形研究边界。新的 endpoint 主模型使用 `OUT_AT_DAY7`，仅表示第七天终点位于 R 外。两者都不代表死亡、搁浅或永远离开。

**没有信号是否就是离开？** 不是。结果前缺少必要跟踪会导致删失。无信号、搁浅和真正越过边界不能混为一类。

**有支持就一定可靠么？** 不是。20 条是暂定计数规则，不是精度保证。投放位置、历史年份、沿岸遮挡和重叠片段仍会影响估计，必须结合覆盖范围和区间解读。

**海岸文件中的 10m 是 10 米吗？** 不是。它指 Natural Earth 的 1:10 million（1:1,000 万）比例尺。当前训练资料仍有 1 个起点无法归属、1 个区域内终点无法归属；脚本分别保留 UNASSIGNED 和 UNRESOLVED，没有自动吸附到海面或改成 OUT。

**为什么矩阵有空行？** 不满足训练支持度的水域起点不拟合转移概率，其行保留缺失值。空行不是全部概率为 0。矩阵另有 OUT 和 UNRESOLVED 记账状态，所以 2° 导出矩阵为 84 × 84，并非只有 82 个水域状态。

**能否把七天矩阵乘两次，得到十四天结果？** 代码尚未作此预测。这样做需要额外的 Markov 和时间稳定性假设，还要处理到达不支持状态后的未解析概率质量，不能直接把七天结果当成长期预测的验证。

## 一次性说明后续材料需求

**完成当前这版海报，不需要再上传数据。** 你现在提供的片段表、对应 05 汇总、固定 drifter split、原海岸文件，以及已有 proposal 和老师样例，足以完成本轮内容、地图与初步验证。

只有在下面这些目标发生时才需要新材料：

| 后续目标 | 一次提供的材料 |
|---|---|
| 更改首次出界、缺测或 drogue 筛选规则，并从原始跟踪重新计算 | 与当前版本对应的完整清洗轨迹 `full_tracks_clean.pkl`、`source_metadata.json`，以及生成它们的配置／依赖说明；若要重做最早的数据获取，还需原始输入或可访问的数据来源 |
| 学校确定最终版式或检查评分要求 | 最终模板、正式 rubric／poster 要求；如需更改作者信息，一并给出正式姓名和规定标识 |
| 做某一天的真实漂浮物／搜寻预测 | 这属于新的研究任务，需事件时间、位置、对象类型和风浪流资料，不属于本轮海报的必要补件 |

不必再次散装上传所有旧图片或自动输出。若以后要提交整个项目，保留目录结构压成一个 ZIP；放入脚本、必要输入、说明文件即可，去掉虚拟环境、缓存和重复图片。超过平台单文件限制时，按完整用途分成 `code.zip`、`inputs.zip`、`results.zip`，每个都应能独立解压，避免分卷格式。实际大小限制以你界面提示为准。

## 文件说明

- `DATA3001_Poster_Draft_A1.pdf`：A1 打印版。名称沿用此前文件，内容已更新为本次完整工作稿。
- `DATA3001_Poster_Editable.pptx`：一页 A1 可编辑海报。文字、流程示意和验证柱图可编辑；科学地图是高分辨率插图，独立矢量 PDF 也在工作包中。
- `DATA3001_Poster_Copy_English.md`：英文内容，供最终模板确定后迁移和修改。
- `DATA3001_Poster_Working_Package.zip`：包含海报、英文稿、本文、输入数据、原海岸文件、矩阵、支持度表、验证结果、图件和重跑脚本。

本版可以用于讨论、讲解和打印检查；所有科学结果都标为初步结果。若以后确定最终模板，可搬运当前文案与图件，无需重新要求你整理整批数据。

---

# Endpoint 主模型代码更新（2026-10-14）

## 1. 新的主研究定义

主模型现在估计固定七天时距的目的地分布：

\[
P_{ij}^{(7d)} = P(X_{t+168h}=j \mid X_t=i).
\]

其中 `j` 可以是 R 内的某个水域状态，也可以是 `OUT_AT_DAY7`。轨迹在七天中间是否短暂离开 R **不会改变主 endpoint 标签**；这件事单独由 `observed_outside_within_7d` / `returned_by_day7` 记录，作为 first-exit / re-entry 的补充诊断。

这意味着同一条轨迹可以同时满足：

- endpoint outcome = 某个 R 内水域状态；
- ever-exit diagnostic = Yes；
- returned_by_day7 = Yes。

这样不会再把“七天内曾经离开”与“七天后仍在外”混成同一个 OUT 概率。

## 2. 本轮新增和修改的脚本

| 文件 | 作用 | 是否进入主结果 |
|---|---|---|
| `05_seven_day_endpoint_diagnostics.py` | 从 `full_tracks_clean.pkl` 重新建立严格的 168 小时 endpoint 样本；要求准确 day-7 endpoint、完整逐小时位置和全窗口 drogue；同时保留首次离开/返回诊断 | **是，新的样本定义** |
| `06_endpoint_training_coast_check.py` | 沿用固定 drifter split 与海岸水域拆分，重新计算 endpoint 样本下的训练支持度与 1°/2° model segments | **是** |
| `07_endpoint_fit_and_validate.py` | 拟合七天 endpoint transition probabilities；重新做 validation Brier、pooled/stay baseline、whole-drifter bootstrap 与 1°/2°共同样本比较 | **是** |
| `08_endpoint_make_poster_figures.py` | 生成 endpoint 版本的支持图、A/B 起点目的地图与用于 poster 的图件 | **是** |
| `09_compare_first_exit_endpoint.py` | 在公平的 endpoint-valid 样本上比较“曾经出界”“第七天在外”“出界后回流”；可额外审查旧 first-exit 标签 | **补充研究，强烈建议保留** |
| `10_multihorizon_endpoint_support.py` | 直接用观测检查 7/14/28 天 endpoint 支持度，不通过把 7 天矩阵简单相乘来制造长期结果 | **后续扩展** |
| `11_build_poster_update_notes.py` | 从真实运行的 JSON/CSV 结果自动生成 `poster_endpoint_update.md`，把需要替换的海报数字和文案集中到一个文件 | **poster 修改辅助** |
| `run_endpoint_analysis.py` | 顺序运行 05→06→07→08，并可选运行 09/10/11 | **推荐入口** |

旧 `05_first_exit_diagnostics.py` 和旧 first-exit 模型不要删除。它们现在的角色是 secondary diagnostic / historical baseline，而不是 day-seven endpoint 主矩阵。

## 3. 真实数据运行后，海报哪些数字必须替换

运行真实 `full_tracks_clean.pkl` 后，优先读取自动生成的 `poster_endpoint_update.md`。如果要人工核对，数据来源如下：

| 海报内容 | 新来源 | 旧数值能否直接沿用 |
|---|---|---|
| daily starts | `endpoint_summary.json` → `windows.all_available` | 起点数可能相同，但仍以新输出为准 |
| tracking-valid / censored | `endpoint_summary.json` | **不能沿用** |
| retained drogued segments / contributing drifters | `endpoint_summary.json` | **不能沿用** |
| day-7 Inside / `OUT_AT_DAY7` | `endpoint_summary.json` | **不能沿用旧 15,696 / 3,053** |
| ever exited / returned by day 7 | `endpoint_summary.json` 和 `first_exit_vs_endpoint_summary.json` | 旧 436 只作审计线索，不是最终 endpoint 合格回流数 |
| 1° / 2° supported water states 与 coverage | `endpoint_training_coast_summary.json`、`endpoint_model_summary.json` | **必须重新算** |
| A/B 起点片段数、目的地概率、day-7 OUT、回流比例 | `endpoint_model_summary.json` → `release_examples` | **必须重新算** |
| Brier / pooled / stay / bootstrap CI | `endpoint_model_summary.json` → `grids.*.validation` | **必须重新算** |
| 1° vs 2° common-outcome 比较 | `endpoint_model_summary.json` | **必须重新算** |

因此，原海报中的 9.4%、7.4%、0.810、0.948、1.523、37/82、48/250、79.9%、41.0% 等都只能保留为旧 first-exit 版本的历史结果；**真实 endpoint pipeline 跑完之前不要把它们改名后继续使用。**

## 4. 海报文案的 endpoint 版本方向

### Research question

建议主句改成：

> **For a particle starting in a chosen area, where could it be after seven days, and how likely is its day-seven endpoint to lie outside the study region?**

### Method

核心逻辑改成：

1. 每个 drifter 每个 UTC day 取第一个有效的 R 内起点；
2. 精确跟踪至 `t + 168 h`，缺少准确终点、位置间断或全窗口 drogue 不合格都不作为有效 endpoint outcome；
3. 第七天在 R 内则分配给相应水域状态；第七天在 R 外才记为 `OUT_AT_DAY7`；
4. 中途离开再返回单独记录，不改变 endpoint destination；
5. 在固定 whole-drifter split 下用 training 拟合、validation 调整/评估，test 在设置冻结前继续保留。

### 示意图

原来的：

`Inside at start → First outside → Back inside → label OUT`

应该替换为：

`Inside at start → Outside during week → Back inside at day 7 → endpoint = inside state`

并在旁边小字写：

`First-exit diagnostic: Yes`

这样一张图即可解释为什么 endpoint 与 first-exit 都有意义，但回答的是不同问题。

## 5. 以后答辩时的新定义

**Endpoint Inside 是什么？** 只表示第七天终点在 R 内；不要求七天中间从未出界。

**`OUT_AT_DAY7` 是什么？** 只表示第七天准确终点位于 R 外。不能解释为永久流失，也不能直接当成长期吸收状态。

**那 first-exit 还做不做？** 做，作为 complementary diagnostic。它回答“七天内是否曾经离开 R”，而 endpoint 回答“七天后实际在哪里”。两者的差异正好可以量化短期离开后回流。

**为什么不把 `OUT_AT_DAY7` 做成 absorbing row？** 因为第七天在外不代表第十四天仍在外。主七天 endpoint 模型只估计一次固定时距的条件分布，不凭空声称区域外状态永久吸收。

**能否把七天矩阵平方得到十四天？** 目前不应这样做。若要讨论 14/28 天，优先用 `10_multihorizon_endpoint_support.py` 直接检查真实 14/28 天终点与数据支持；只有额外建立有外部状态、并验证 Markov/时间稳定性假设后，才考虑多步迭代。

## 6. 真实运行所需材料与顺序

只要本地原来保存的 `full_tracks_clean.pkl`、`source_metadata.json` 仍在，就**不需要重新下载整个 GDP**。当前代码会读取完整轨迹缓存；区域外轨迹必须保留，因为 endpoint 在第七天可能位于 R 外。

推荐从新代码文件夹运行：

```powershell
python run_endpoint_analysis.py ^
  --data-dir "outputs\kuroshio_124_148_27_36(degree 1)" ^
  --land "kuroshio_land_10m.geojson" ^
  --split-file "drifter_split.csv"
```

若要同时产生 first-exit vs endpoint 对照，可再传入旧 `first_exit_segments.pkl`；若要检查 7/14/28 天直接观测支持，可加 `--multihorizon`。具体参数见 `README_ENDPOINT_PIPELINE.md`。

运行完成后，后续修改 poster 时优先上传/查看以下小文件，而不必再次上传全部缓存：

- `poster_endpoint_update.md`
- `endpoint_summary.json`
- `endpoint_training_coast_summary.json`
- `endpoint_model_summary.json`
- `first_exit_vs_endpoint_summary.json`（若运行 09）
- `poster_figures/` 内的新图

## 7. 当前状态（在真实 endpoint 数据重跑前）

- 原 01 数据提取、02 EDA 与完整轨迹缓存逻辑可继续使用；
- 新 endpoint 05–11 已编写，并经过合成数据端到端运行检查；
- 固定 split、海岸 geometry、1°/2°框架继续复用；
- **尚未在本轮取得可用的真实 `full_tracks_clean.pkl` 文件，因此没有在本文伪造新的项目 endpoint 数值；**
- 下一次 poster 修改应以真实 endpoint 输出为准，同时可用 first-exit 结果作为补充比较，而不是继续把 first-exit OUT 当作 day-seven OUT。
