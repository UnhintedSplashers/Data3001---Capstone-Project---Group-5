# 黑潮区域 Python 文件使用说明

区域：124–148°E、27–36°N。由之前的 notebook 整理为普通 Python 文件，使用同一套数据口径。

## 在 VS Code 中运行

1. 解压压缩包，用 VS Code 打开 `Kuroshio_Python_Files` 文件夹。
2. 把四个 `.py` 文件保持在同一文件夹，尤其不要遗漏 `kuroshio_common.py`。
3. 在 VS Code 的 `Python: Select Interpreter` 中选择你已有的 `.venv`。不需要重建环境，不需要 Jupyter 或 ipykernel。
4. 在已经激活这个环境的终端依次运行：

```bash
python 01_data_processing.py
python 02_eda.py
python 03_seven_day_pairs.py
```

也可以依次打开三个主文件，点击 VS Code 的 `Run Python File in Terminal`。
第一轮先完成前两个文件；第三个文件用于 Project 2 的七天输运可行性检查。

如果出现 `ModuleNotFoundError`，先确认解释器选对了；确实缺少依赖时，在同一个环境中运行：

```bash
python -m pip install -r requirements.txt
```

已有依赖不必重复安装。不需要复制进你原来的脚本；第一步会自行调用 `gdp1h()`。

## 文件分工

| 文件 | 用途 |
|---|---|
| 01_data_processing.py | 下载/读取区域相关的完整轨迹，检查重复、缺失与时间间隔，生成清洗后的完整轨迹和区域内观测表 |
| 02_eda.py | 生成概况、年度采样、空间覆盖、样本轨迹和速度分布 |
| 03_seven_day_pairs.py | 每个浮标每天取一个区域内起点，匹配准确的七天后位置，统计 inside/outside/missing_future |
| kuroshio_common.py | 区域、路径、网格及共享函数；无需单独运行 |
| requirements.txt | 依赖包列表 |

## 文件保存到哪里

输出位置固定在这些 Python 文件所在文件夹下：

`outputs/kuroshio_124_148_27_36/`

因此，即使终端当前目录不同，点击运行也不会把输出写到用户名目录。图表保存为 PNG，不会依次弹窗阻塞程序；在 VS Code 文件栏点开即可。

第一步：`source_metadata.json`、`quality_audit.json`、`full_tracks_raw.pkl`、`full_tracks_clean.pkl`、`regional.pkl`、`processing_complete.json`。

第二步：`region_summary.json`、年度及网格统计 JSON、`01_annual_coverage.png`、`02_spatial_coverage.png`、`03_sample_tracks.png`，若有速度数据还会生成 `04_speed_distribution.png`。

第三步：`seven_day_summary.json`、`seven_day_pairs.pkl`、`seven_day_grid_support.json`、`05_seven_day_support.png`。

第一次需要扫描全球经纬度并读取经过区域的完整轨迹，耗时受网络影响。再次运行第一步会使用原始缓存；第二、三步读取第一步保存的数据，不需要重新连接 GDP。第三步不依赖第二步是否已执行。

如果之前已经运行过 notebook，可将它产生的 `full_tracks_raw.pkl` 与 `source_metadata.json` **一起**复制到上述新输出目录，第一步会复用它们。若更换源数据版本，应使用新的输出目录，不要混用旧缓存。

## 数据含义

- `full_tracks_clean.pkl` 包括经过 box 的浮标在 box 外的记录，供查找后续位置；`regional.pkl` 只包含框内记录。
- 经度边界使用 124≤lon<148，纬度边界使用 27≤lat<36。
- 每格按不同 ID 统计支持度，不能把小时观测数当成独立浮标数。
- 2° 网格最后一排为 35–36°N，只有 1° 高；合计 12×5＝60 格。没有海岸线掩膜，空白可能为陆地或未采样海域。
- 同一 ID、时间存在数值冲突时停止处理并写出冲突记录，不会静默删除一条。缺少速度但位置有效的记录保留。
- 不会自动删掉高流速值，也不会自动插补长时间中断。
- 所有 drogue 状态先保留，额外给出带 drogue 的覆盖统计。七天配对只额外检查两个端点的状态，不能据此声称中间每小时都带 drogue。
- 配对按同一 ID + t+7 days 精确时间匹配，不在删减后的表上使用 shift(-168)。
- `outside` 必须有真实的七天后位置；没有终点是 `missing_future`。
- 每天一个起点的配对仍可能重叠；后续模型应按完整浮标 ID 划分训练与验证。
- 此包只有代码，没有最终区域的实测数据或预填结果。已用小型人工轨迹验证独立脚本之间的数据传递、框外终点保留及缺失分类；未重新运行全球 GDP 扫描。

## GitHub

可以提交四个 `.py`、README、requirements 和所需的小型结果图/JSON。建议将大型 `.pkl` 缓存排除在 Git 提交之外。数据版本、访问日期和变量单位记录在 source_metadata.json 中。
