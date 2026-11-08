# -*- coding: utf-8 -*-
"""Inspect the existing GDP pickle/JSON outputs without changing them.

Place this file beside 01_data_processing.py and run it in the same Python
environment. A small HTML report, JSON summary and CSV tables are written to
a NEW folder. This script does not estimate or validate first-exit transitions.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import html
from importlib import metadata
import json
import math
from pathlib import Path
import platform
import sys

R = {"west": 124.0, "east": 148.0, "south": 27.0, "north": 36.0}
BASE = Path(__file__).resolve().parent
pd = None
np = None


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "item"):
        try:
            return json_safe(value.item())
        except (ValueError, AttributeError):
            pass
    return str(value)


def write_json(path, value):
    path.write_text(json.dumps(json_safe(value), ensure_ascii=False, indent=2,
                               allow_nan=False), encoding="utf-8")


def environment():
    packages = {}
    for name in ["pandas", "numpy", "clouddrift", "matplotlib", "xarray"]:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = "not installed in this interpreter"
    return {"python_executable": sys.executable, "python_version": platform.python_version(),
            "platform": platform.platform(), "packages": packages}


def resolve_data_dir(requested):
    if requested:
        path = Path(requested).expanduser().resolve()
        if not path.is_dir():
            raise ValueError(f"数据文件夹不存在：{path}")
        return path
    # Prefer the exact output directory used by the supplied original scripts.
    for path in [BASE, BASE / "outputs" / "kuroshio_124_148_27_36"]:
        if (path / "regional.pkl").is_file():
            return path.resolve()
    candidates = sorted({p.parent.resolve() for p in (BASE / "outputs").glob("*/regional.pkl")})
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        choices = "\n".join(str(p) for p in candidates)
        raise ValueError("发现多个数据文件夹。用 --data-dir 指定截图中的那个文件夹：\n" + choices)
    raise ValueError("未找到 regional.pkl。把本脚本放在 01_data_processing.py 旁边，"
                     "或使用 --data-dir \"包含 regional.pkl 的文件夹路径\"。")


def new_output_dir(data_dir):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    for index in range(1000):
        suffix = "" if index == 0 else f"_{index}"
        path = data_dir / f"appendix_c_check_{stamp}{suffix}"
        try:
            path.mkdir()
            return path
        except FileExistsError:
            continue
    raise ValueError("无法创建新的检查结果文件夹。")


def read_existing_json(data_dir, summary):
    existing = {}
    for path in sorted(data_dir.glob("*.json")):
        try:
            existing[path.name] = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            summary["warnings"].append(f"无法读取 {path.name}: {exc}")
    summary["existing_json"] = existing
    for name in ["source_metadata.json", "processing_complete.json"]:
        item = existing.get(name)
        region = item.get("region") if isinstance(item, dict) else None
        if region is not None and region != R:
            summary["warnings"].append(f"{name} 的 region 与最终区域 {R} 不一致。暂勿替换 proposal 数字。")
    source = existing.get("source_metadata.json", {})
    if not isinstance(source, dict):
        source = {}
    attrs = source.get("variable_attributes", {})
    if not isinstance(attrs, dict):
        attrs = {}
    summary["source_checks"] = {
        "recorded_accessed_at_utc": source.get("accessed_at_utc"),
        "recorded_clouddrift_version": source.get("clouddrift_version"),
        "dataset_attributes": source.get("dataset_attributes", {}),
        "drogue_variable_attributes": {k: v for k, v in attrs.items() if "drogue" in k.lower()},
        "velocity_variable_attributes": {k: attrs.get(k) for k in ["ve", "vn"]},
        "note": "保留实际缓存的源信息。CloudDrift 软件版本、文件修改日期和 GDP 数据产品版本是不同信息。"
    }
    script_info = {}
    roots = [BASE, data_dir.parent, data_dir.parent.parent]
    for name in ["01_data_processing.py", "02_eda.py", "03_seven_day_pairs.py", "kuroshio_common.py"]:
        for root in roots:
            path = root / name
            if path.is_file():
                raw = path.read_bytes()
                text = raw.decode("utf-8-sig", errors="replace")
                interesting = [line.strip() for line in text.splitlines() if any(
                    key in line for key in ["GRID_DEG =", "default_rng(", "rng.choice(",
                                            "continuous =", "required =", "optional ="])]
                script_info[name] = {"path": str(path.resolve()), "sha256": hashlib.sha256(raw).hexdigest(),
                                     "selected_settings_lines": interesting}
                break
    summary["local_scripts"] = script_info


def save_csv(frame, path):
    # UTF-8 BOM helps Excel on Windows recognise text correctly.
    frame.to_csv(path, index=False, encoding="utf-8-sig")


def load_frame(path):
    print(f"读取：{path.name}", flush=True)
    frame = pd.read_pickle(path)
    if not isinstance(frame, pd.DataFrame):
        raise ValueError(f"{path.name} 内容不是 pandas DataFrame，而是 {type(frame).__name__}。")
    return frame


def inside_region(lon, lat):
    return ((lon >= R["west"]) & (lon < R["east"]) &
            (lat >= R["south"]) & (lat < R["north"]))


def utc_times(series):
    # Numeric epochs require a documented unit; never guess ns/seconds/days.
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError("time 字段是数值型，须先核对源时间单位；不能猜测纳秒、秒或天。")
    options = {"errors": "coerce", "utc": True}
    if int(pd.__version__.split(".")[0]) >= 2 and not pd.api.types.is_datetime64_any_dtype(series):
        options["format"] = "mixed"
    return pd.to_datetime(series, **options)


def prepare_view(frame, filename, summary):
    required = ["id", "time", "lon", "lat"]
    missing = [name for name in required if name not in frame.columns]
    if missing:
        raise ValueError(f"{filename} 缺少字段 {missing}；请把报错和实际字段发回，不要自行猜测映射。")
    time = utc_times(frame["time"])
    lon = pd.to_numeric(frame["lon"], errors="coerce")
    lat = pd.to_numeric(frame["lat"], errors="coerce")
    valid = (frame["id"].notna() & time.notna() & np.isfinite(lon) & np.isfinite(lat) &
             lon.between(-180, 180) & lat.between(-90, 90))
    audit = {"stored_rows": len(frame), "stored_distinct_ids": int(frame["id"].nunique()),
             "invalid_id_time_or_position_rows": int((~valid).sum()),
             "duplicate_id_time_rows_including_all_copies": int(pd.DataFrame(
                 {"id": frame["id"], "time": time}).duplicated(["id", "time"], keep=False).sum()),
             "columns": {str(k): str(v) for k, v in frame.dtypes.items()},
             "missing_by_column": {str(k): int(v) for k, v in frame.isna().sum().items()},
             "memory_mb_in_python": round(float(frame.memory_usage(deep=True).sum()) / 1024**2, 2)}
    if getattr(frame["time"].dtype, "tz", None) is None:
        audit["time_interpretation"] = "原时间未带时区或不是带时区的 datetime；此检查按原脚本约定解释为 UTC，需核对源属性。"
    view = frame.loc[valid, ["id", "time", "lon", "lat"]].copy()
    view["time"] = time.loc[valid]
    view["lon"] = lon.loc[valid]
    view["lat"] = lat.loc[valid]
    view["in_region_check"] = inside_region(view["lon"], view["lat"])
    audit["valid_rows_inside_final_R"] = int(view["in_region_check"].sum())
    audit["valid_rows_outside_final_R"] = int((~view["in_region_check"]).sum())
    summary[filename + "_audit"] = audit
    if audit["invalid_id_time_or_position_rows"] or audit["duplicate_id_time_rows_including_all_copies"]:
        summary["warnings"].append(f"{filename} 有无效或重复 ID/time 记录；本工具没有修改或去重缓存。先核查再使用统计。")
    return view


def counts(frame):
    return {"observations": len(frame), "distinct_drifters": int(frame["id"].nunique()),
            "time_start_utc": str(frame["time"].min()) if len(frame) else None,
            "time_end_utc": str(frame["time"].max()) if len(frame) else None}


def annual_table(frame):
    b = frame.assign(year=frame["time"].dt.year, day=frame["time"].dt.floor("D"))
    table = b.groupby("year").agg(observations=("id", "size"), distinct_drifters=("id", "nunique"),
                                   calendar_days_with_regional_obs=("day", "nunique"),
                                   first_obs_utc=("time", "min"), last_obs_utc=("time", "max"))
    table = table.reindex(range(int(b["year"].min()), int(b["year"].max()) + 1))
    for col in ["observations", "distinct_drifters", "calendar_days_with_regional_obs"]:
        table[col] = table[col].fillna(0).astype(int)
    return table.rename_axis("year").reset_index()


def grid_table(frame, degree):
    lon_edges = np.r_[np.arange(R["west"], R["east"], degree), R["east"]]
    lat_edges = np.r_[np.arange(R["south"], R["north"], degree), R["north"]]
    nx, ny = len(lon_edges) - 1, len(lat_edges) - 1
    b = frame[["id", "lon", "lat"]].copy()
    b["ix"] = np.searchsorted(lon_edges, b["lon"], side="right") - 1
    b["iy"] = np.searchsorted(lat_edges, b["lat"], side="right") - 1
    index = pd.MultiIndex.from_product([range(ny), range(nx)], names=["iy", "ix"])
    table = b.groupby(["iy", "ix"]).agg(records=("id", "size"), distinct_drifters=("id", "nunique"))
    table = table.reindex(index, fill_value=0).reset_index()
    table["west"] = lon_edges[table["ix"]]
    table["east"] = lon_edges[table["ix"] + 1]
    table["south"] = lat_edges[table["iy"]]
    table["north"] = lat_edges[table["iy"] + 1]
    return table, {"longitude_edges": lon_edges.tolist(), "latitude_edges": lat_edges.tolist(),
                   "total_possible_cells": len(table),
                   "occupied_cells": int(table["records"].gt(0).sum()),
                   "cells_with_at_least_20_distinct_ids": int(table["distinct_drifters"].ge(20).sum()),
                   "note": "20 仅是诊断阈值。此表没有训练/验证划分，也没有验证 first-exit 或完整 drogue 规则。"}


def inspect_regional(data_dir, out, summary, sections):
    frame = load_frame(data_dir / "regional.pkl")
    view = prepare_view(frame, "regional.pkl", summary)
    if not view["in_region_check"].all():
        summary["warnings"].append("regional.pkl 含区域外记录；下面年度/网格统计仅使用最终 R 内的有效记录。")
    view = view.loc[view["in_region_check"]]
    if view.empty:
        raise ValueError("最终 R 内没有可供检查的有效区域观测。")
    summary["regional_checked"] = counts(view)
    summary["regional_checked"]["drogue_filter_applied_by_inspector"] = False
    table = annual_table(view)
    save_csv(table, out / "annual_counts.csv")
    summary["annual_counts"] = table.to_dict(orient="records")
    sections.append(("C1：区域内年度覆盖", table.to_html(index=False, border=0)))
    last_year = int(view["time"].dt.year.max())
    start_year = last_year - 3
    selected = view.loc[view["time"].ge(pd.Timestamp(f"{start_year}-01-01", tz="UTC")) &
                        view["time"].lt(pd.Timestamp(f"{last_year+1}-01-01", tz="UTC"))]
    summary["candidate_four_calendar_year_window"] = {"start_year": start_year, "end_year": last_year,
        **counts(selected), "note": "按最后区域观测年回溯四个日历年，仅供小组选择；不代表最后一年完整，也不是已确定研究期。"}
    comparisons = {}
    for name in ["processing_complete.json", "region_summary.json"]:
        old = summary["existing_json"].get(name, {})
        if isinstance(old, dict):
            comparisons[name] = {"saved_regional_obs": old.get("regional_obs"),
                "saved_regional_drifters": old.get("regional_drifters"),
                "matches_stored_rows": old.get("regional_obs") == len(frame),
                "matches_stored_ids": old.get("regional_drifters") == frame["id"].nunique()}
    summary["saved_counts_comparison"] = comparisons
    sample = frame.head(100).copy()
    save_csv(sample, out / "regional_preview_100.csv")
    schema = pd.DataFrame({"column": frame.columns.astype(str), "dtype": frame.dtypes.astype(str).to_numpy(),
                           "missing": frame.isna().sum().to_numpy()})
    save_csv(schema, out / "regional_columns.csv")
    sections.append(("数据字段与缺失值", schema.to_html(index=False, border=0)))
    sections.append(("区域数据前 100 行（样例，不是全部数据）", sample.to_html(index=False, border=0)))
    if "drogue_status" in frame:
        status = frame["drogue_status"].value_counts(dropna=False).rename_axis("stored_drogue_value").reset_index(name="observations")
        save_csv(status, out / "drogue_value_counts.csv")
        summary["drogue_check"] = {"status_column_exists": True, "stored_value_counts": status.to_dict(orient="records"),
            "note": "只列出原始值，尚未解释其含义；不能把终点状态检查等同于整段 drogue 检查。"}
        sections.append(("C5：drogue 原始值（含义待核对）", status.to_html(index=False, border=0)))
    else:
        summary["drogue_check"] = {"status_column_exists": False,
            "other_drogue_columns": [str(c) for c in frame.columns if "drogue" in str(c).lower()],
            "note": "清理表没有 drogue_status。原处理脚本只保留部分可选变量；这不证明 GDP 原始数据没有 drogue-loss 元数据。"}
        summary["warnings"].append("没有 drogue_status，当前表不能直接实施 drogued 全片段筛选。需要先查 GDP 源字段，再修改提取步骤。")
    summary["observation_grid_checks"] = {}
    for degree in [1, 2]:
        grid, info = grid_table(view, degree)
        save_csv(grid, out / f"observation_grid_{degree}deg.csv")
        summary["observation_grid_checks"][str(degree)] = info
    return view["id"].iloc[0]


def inspect_old_pairs(data_dir, out, summary, sections):
    path = data_dir / "seven_day_pairs.pkl"
    if not path.exists():
        summary["existing_pairs"] = {"exists": False}
        return
    frame = load_frame(path)
    info = {"exists": True, "rows": len(frame), "columns": list(frame.columns),
            "first_exit_validated_by_this_tool": False,
            "note": "读取既有文件供核对，未检查七天中间轨迹、缺测和 drogue；不得作为最终首次退出模型结果。"}
    if "destination" in frame:
        info["stored_destination_counts"] = frame["destination"].value_counts(dropna=False).to_dict()
    if "valid_future" in frame and "id" in frame:
        valid = frame["valid_future"].eq(True)
        info["endpoint_matched_records"] = int(valid.sum())
        info["distinct_ids_with_endpoint_match"] = int(frame.loc[valid, "id"].nunique())
    summary["existing_pairs"] = info
    save_csv(frame.head(100), out / "existing_pairs_preview_100.csv")
    sections.append(("C3：既有配对文件（尚未验证首次退出）", frame.head(30).to_html(index=False, border=0)))


def inspect_full(data_dir, out, summary, sections, example_id, requested_id):
    frame = load_frame(data_dir / "full_tracks_clean.pkl")
    view = prepare_view(frame, "full_tracks_clean.pkl", summary)
    summary["full_tracks_checked"] = counts(view)
    if len(view):
        # Sorting is necessary; a regional-only difference would wrongly count
        # time spent outside R as a missing-data gap.
        ordered = view.sort_values(["id", "time"])
        dt = ordered.groupby("id", sort=False)["time"].diff().dt.total_seconds() / 3600
        summary["full_tracks_checked"]["consecutive_gaps_over_1_hour"] = int(dt.gt(1).sum())
        intervals = dt.value_counts(dropna=False).rename_axis("interval_hours").reset_index(name="interval_count")
        save_csv(intervals, out / "full_track_time_intervals.csv")
    chosen = example_id
    if requested_id is not None:
        if pd.api.types.is_integer_dtype(frame["id"]):
            chosen = int(requested_id)
        elif pd.api.types.is_numeric_dtype(frame["id"]):
            chosen = float(requested_id)
        else:
            chosen = requested_id
    selected = frame.loc[frame["id"].eq(chosen)].copy()
    if selected.empty:
        summary["warnings"].append(f"完整轨迹表中没有找到 ID {chosen}。")
    else:
        selected["time"] = utc_times(selected["time"])
        selected = selected.sort_values("time")
        selected["in_region_check"] = inside_region(pd.to_numeric(selected["lon"], errors="coerce"),
                                                     pd.to_numeric(selected["lat"], errors="coerce"))
        save_csv(selected, out / "example_drifter_full_track.csv")
        summary["example_full_track"] = {"id": json_safe(chosen), "rows": len(selected),
            "outside_R_rows": int((~selected["in_region_check"]).sum())}
        sections.append(("一条浮标的完整轨迹前 100 行（完整 CSV 另存）", selected.head(100).to_html(index=False, border=0)))


def write_report(out, summary, sections):
    notes = [
        "C1：最后一年存在观测，不代表该年或源数据集完整；还要检查有效七天片段的年度支持。",
        "C2：年度或格子的 distinct drifters 不可相加作为总浮标数；本报告总数直接按 ID 去重统计。",
        "C3/C4：既有配对数、观测覆盖图与首次退出模型有效片段数不同。此工具未计算最终转移概率。",
        "C5：检查元数据后再决定 drogue 规则，不能先假设 1 一定表示全段附着。",
        "C6：沿用原 source_metadata.json 的读取日期和源属性，不用本次检查日期冒充数据获取日期。",
        "C7：local_scripts 的设置摘录可帮助核对随机种子、轨迹样本数和网格；PNG 本身无法证明生成条件。",
        "C8：原 rubric、课程截止日期、研究期与小组分工仍需人工核对；脚本不能替代这些决定。"
    ]
    summary["interpretation_notes"] = notes
    write_json(out / "inspection_summary.json", summary)
    readable = json.dumps(json_safe(summary), ensure_ascii=False, indent=2, allow_nan=False)
    (out / "inspection_report.txt").write_text(readable, encoding="utf-8-sig")
    headline = {"区域数据统计": summary.get("regional_checked"),
                "候选四年窗口": summary.get("candidate_four_calendar_year_window"),
                "drogue 核对": summary.get("drogue_check"), "已有配对文件": summary.get("existing_pairs"),
                "1°/2° 观测网格": summary.get("observation_grid_checks"),
                "Python 环境": summary["environment"]}
    blocks = [f"<h2>先看这里</h2><pre>{html.escape(json.dumps(json_safe(headline), ensure_ascii=False, indent=2))}</pre>"]
    if summary.get("error"):
        blocks.insert(0, "<h2>检查未完成</h2><pre>" + html.escape(summary["error"]) +
                      "</pre><p>请发回 inspection_summary.json 或完整终端报错。</p>")
    if summary["warnings"]:
        blocks.append("<h2>需要核对的情况</h2><ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in summary["warnings"]) + "</ul>")
    blocks.append("<h2>这些数字如何使用</h2><ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in notes) + "</ul>")
    for title, table in sections:
        blocks.append(f"<h2>{html.escape(title)}</h2><div class='scroll'>{table}</div>")
    blocks.append(f"<h2>C6：原缓存的源元数据</h2><pre>{html.escape(json.dumps(json_safe(summary['source_checks']), ensure_ascii=False, indent=2))}</pre>")
    blocks.append(f"<h2>本地脚本设置摘录</h2><pre>{html.escape(json.dumps(summary['local_scripts'], ensure_ascii=False, indent=2))}</pre>")
    document = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>DATA3001 Appendix C 检查</title>
<style>body{font:16px/1.65 'Segoe UI','Microsoft YaHei',sans-serif;margin:24px auto;padding:0 20px;max-width:1200px;color:#203040}
h1,h2{color:#184c76}h2{margin-top:34px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f8;padding:16px;border-radius:8px}
.scroll{overflow:auto;max-height:560px;border:1px solid #d2dce5}table{border-collapse:collapse;font-size:14px;width:100%}
td,th{padding:7px 10px;border:1px solid #dce3ea;text-align:left;white-space:nowrap}th{background:#e8eff5;position:sticky;top:0}
tr:nth-child(even){background:#f6f8fa}li{margin:6px 0}</style>
<h1>DATA3001：清理后数据与 Appendix C 检查</h1>
<p>这是本地数据的检查结果。原缓存与旧脚本保持原样；所有新结果在独立文件夹中。</p>""" + "\n".join(blocks) + "</html>"
    (out / "inspection_report.html").write_text(document, encoding="utf-8")


def main():
    global pd, np
    parser = argparse.ArgumentParser(description="读取已处理的 GDP 数据，导出易查看的 Appendix C 检查报告。")
    parser.add_argument("--data-dir", help="包含 regional.pkl、source_metadata.json 等文件的文件夹")
    parser.add_argument("--metadata-only", action="store_true", help="只检查环境和 JSON，不读取 pickle，不需要 pandas")
    parser.add_argument("--full", action="store_true", help="额外检查约 530 MB 的完整轨迹缓存；第一步通常不需要")
    parser.add_argument("--drifter-id", help="与 --full 一起使用，导出指定浮标的完整轨迹；默认选一个示例 ID")
    args = parser.parse_args()
    if args.drifter_id and not args.full:
        parser.error("--drifter-id 需要与 --full 一起使用。")
    summary = {"inspected_at_utc": datetime.now(timezone.utc).isoformat(),
               "expected_region": R, "environment": environment(), "warnings": [],
               "inspection_mode": "metadata_only" if args.metadata_only else ("regional_and_full" if args.full else "regional"),
               "first_exit_validated_by_this_tool": False}
    out = None
    sections = []
    try:
        data_dir = resolve_data_dir(args.data_dir)
        summary["data_directory"] = str(data_dir)
        summary["input_files"] = [{"name": p.name, "bytes": p.stat().st_size} for p in sorted(data_dir.iterdir()) if p.is_file()]
        out = new_output_dir(data_dir)
        print("当前 Python：", sys.executable, flush=True)
        print("数据文件夹：", data_dir, flush=True)
        print("原文件不会被覆盖。新结果将写入：", out, flush=True)
        read_existing_json(data_dir, summary)
        if not args.metadata_only:
            try:
                import pandas as pandas_module
                import numpy as numpy_module
                pd, np = pandas_module, numpy_module
            except ImportError as exc:
                raise ValueError("当前 Python 缺少 pandas 或 numpy。优先选择原来的 venv；"
                                 "若确需安装，在同一终端运行 python -m pip install pandas numpy。"
                                 "也可先加 --metadata-only 读取 JSON。") from exc
            example_id = inspect_regional(data_dir, out, summary, sections)
            inspect_old_pairs(data_dir, out, summary, sections)
            if args.full:
                inspect_full(data_dir, out, summary, sections, example_id, args.drifter_id)
        summary["completed"] = True
        write_report(out, summary, sections)
        print("\n检查完成。双击打开：", out / "inspection_report.html", flush=True)
        print("下一步发回这个小文件即可：", out / "inspection_summary.json", flush=True)
        if "regional_checked" in summary:
            print("区域观测/浮标数：", summary["regional_checked"]["observations"], "/",
                  summary["regional_checked"]["distinct_drifters"], flush=True)
            print("区域数据时间范围：", summary["regional_checked"]["time_start_utc"], "至",
                  summary["regional_checked"]["time_end_utc"], flush=True)
        return 0
    except Exception as exc:
        summary["completed"] = False
        summary["error"] = f"{type(exc).__name__}: {exc}"
        if out is not None:
            # Keep an actionable report even if a pickle cannot be loaded.
            summary.setdefault("source_checks", {})
            summary.setdefault("local_scripts", {})
            write_report(out, summary, sections)
        print("\n未完成：", summary["error"], file=sys.stderr, flush=True)
        if out is not None:
            print("可发回诊断文件：", out / "inspection_summary.json", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
