# -*- coding: utf-8 -*-
"""台架结案 → SolarTestDataAnalysisApp 无头处理 → 报告路径回填。"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.iot_data_analysis_map import (
    PHASE1_AUTO_PACKS,
    PHASE1_AUTO_TESTS,
    normalize_test_type_for_analysis,
    resolve_analysis_target,
)

logger = logging.getLogger(__name__)

_DEFAULT_ANALYSIS_ROOTS = (
    Path(r"E:\MyProject\SolarTestDataAnalysisApp"),
    Path(r"E:\SolarTestDataAnalysisApp"),
    Path(r"D:\SolarTestDataAnalysisApp"),
    Path(r"C:\SolarTestDataAnalysisApp"),
)


def _looks_like_analysis_root(cand: Path) -> bool:
    try:
        return cand.is_dir() and (
            (cand / "CEI" / "run_headless.py").is_file()
            or (cand / "CEI" / "run_headless.exe").is_file()
            or (cand / "CEI" / "src" / "mypkg").is_dir()
            or (cand / "run_headless.py").is_file()
            or (cand / "run_headless.exe").is_file()
            or (cand / "src" / "mypkg").is_dir()
        )
    except OSError:
        return False


def _analysis_root() -> Optional[Path]:
    env = str(os.environ.get("SOLAR_DATA_ANALYSIS_ROOT") or "").strip()
    if env:
        p = Path(env)
        if _looks_like_analysis_root(p):
            return p
    # 安装包内置 bundled_analysis（与桌面结案钩子一体，不必另装分析软件）
    here = Path(__file__).resolve()
    local_app = Path(os.environ.get("LOCALAPPDATA") or "").expanduser()
    sibling_guesses = [
        here.parents[1] / "bundled_analysis",
        here.parents[1] / "SolarTestDataAnalysisApp",
        here.parents[2] / "SolarTestDataAnalysisApp",
        Path(sys.executable).resolve().parent / "bundled_analysis",
        Path(sys.executable).resolve().parent.parent / "bundled_analysis",
        Path(sys.executable).resolve().parent.parent / "SolarTestDataAnalysisApp",
        local_app / "SolarAutoTest" / "bundled_analysis",
        local_app / "SolarAutoTest" / "SolarTestDataAnalysisApp",
        local_app / "SolarTestDataAnalysisApp",
    ]
    for cand in list(sibling_guesses) + list(_DEFAULT_ANALYSIS_ROOTS):
        if _looks_like_analysis_root(cand):
            # bundled_analysis 可能直接是 CEI 内容，也可能是含 CEI/ 的分析根
            if (
                (cand / "CEI" / "run_headless.py").is_file()
                or (cand / "CEI" / "run_headless.exe").is_file()
                or (cand / "CEI" / "src" / "mypkg").is_dir()
            ):
                return cand
            if (
                (cand / "run_headless.py").is_file()
                or (cand / "run_headless.exe").is_file()
                or (cand / "src" / "mypkg").is_dir()
            ):
                return cand
    return None


def _processor_py(root: Path, pack: str, code: str) -> Optional[Path]:
    """标准包里要有对应 processor_*.py，才允许结案跑数据处理。"""
    stem = "processor_" + str(code or "").replace(".", "_") + ".py"
    for rel in (
        Path("CEI") / "src" / "mypkg" / "test_standards" / pack / "processors" / stem,
        Path("src") / "mypkg" / "test_standards" / pack / "processors" / stem,
    ):
        path = root / rel
        if path.is_file():
            return path
    return None


def _analysis_python(root: Path) -> Path:
    """选一个能 import pandas/openpyxl 的解释器。

    安装目录 bundled_analysis 旁边的 SolarAutoTest\\.venv 通常没有这两项，
    不能因为它存在就拿来跑结案。
    """
    candidates: List[Path] = []
    for rel in (
        ".venv/Scripts/python.exe",
        "CEI/.venv/Scripts/python.exe",
    ):
        candidates.append((root / rel).resolve())
    for extra in _DEFAULT_ANALYSIS_ROOTS:
        candidates.append((extra / ".venv" / "Scripts" / "python.exe").resolve())
    candidates.append(Path(sys.executable))
    candidates.append((root / "../.venv/Scripts/python.exe").resolve())
    seen = set()
    existing: List[Path] = []
    for path in candidates:
        key = str(path).lower()
        if key in seen or not path.is_file():
            continue
        seen.add(key)
        existing.append(path)
        if _analysis_deps_ok(path):
            return path
    if existing:
        return existing[0]
    return Path(sys.executable)


def _analysis_deps_ok(py: Path) -> bool:
    """结案最小依赖：openpyxl + pandas（写报告必须）。"""
    try:
        proc = subprocess.run(
            [str(py), "-c", "import openpyxl, pandas"],
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode == 0
    except Exception:
        return False


def _analysis_ocr_ok(py: Path) -> bool:
    """MEA 闪变截图识别依赖 RapidOCR / onnxruntime。"""
    try:
        proc = subprocess.run(
            [str(py), "-c", "import rapidocr_onnxruntime, onnxruntime"],
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode == 0
    except Exception:
        return False


def _ensure_analysis_deps(py: Path, *, need_ocr: bool = False) -> Optional[str]:
    """结案前只检查依赖，不在任务线程里 pip/uv 安装（工控机会卡数分钟）。"""
    if not _analysis_deps_ok(py):
        return (
            f"分析环境缺少 openpyxl/pandas（解释器 {py}）。"
            "请更新到含这些依赖的安装包后重开软件，让启动更新完成 uv sync"
        )
    if need_ocr and not _analysis_ocr_ok(py):
        return (
            f"分析环境缺少 rapidocr_onnxruntime（解释器 {py}）。"
            "MEA 闪变要从 Yokogawa 截图读数，请在该解释器安装 rapidocr_onnxruntime"
        )
    return None


def _job_params(job: Dict[str, Any]) -> Dict[str, Any]:
    return job.get("params") if isinstance(job.get("params"), dict) else {}


def _job_widgets(job: Dict[str, Any]) -> Dict[str, Any]:
    """IOT 任务 widgets 常在 params.widgets，不只是顶层 widgets。"""
    top = job.get("widgets") if isinstance(job.get("widgets"), dict) else {}
    nested = _job_params(job).get("widgets")
    nested = nested if isinstance(nested, dict) else {}
    if top and nested:
        merged = dict(nested)
        merged.update(top)
        return merged
    return top or nested


def _job_test_type(job: Dict[str, Any], result: Optional[Dict[str, Any]] = None) -> str:
    params = _job_params(job)
    summary = {}
    if isinstance(result, dict):
        summary = result.get("result_summary") if isinstance(result.get("result_summary"), dict) else {}
    for src in (job, params, summary):
        if not isinstance(src, dict):
            continue
        for k in ("testType", "test_type"):
            v = src.get(k)
            if v:
                return str(v).strip().lower()
    return ""


def _job_solar_standard(job: Dict[str, Any], result: Dict[str, Any]) -> str:
    params = _job_params(job)
    for src in (
        _job_widgets(job),
        params,
        (result.get("result_summary") or {}) if isinstance(result.get("result_summary"), dict) else {},
    ):
        if not isinstance(src, dict):
            continue
        for k in ("solarStandard", "solar_standard", "standard"):
            v = src.get(k)
            if v:
                return str(v)
    return "thai"


def _collect_analysis_params(job: Dict[str, Any]) -> Dict[str, Any]:
    """从 job.params / widgets（含 params.widgets）抽额定参数 + 南德 Word 元数据。"""
    out: Dict[str, Any] = {}
    params = _job_params(job)
    widgets = _job_widgets(job)
    nested = params.get("analysisParams") or params.get("analysis_params") or {}
    if isinstance(nested, dict):
        out.update(nested)
    for key in (
        "Pn",
        "Un",
        "In",
        "SeMax",
        "PeMax",
        "Srated",
        "Qmax",
        "Qmin",
        "reconnect_time",
        "rated_power",
        # 南德总体报告页眉页脚
        "project_no",
        "ProjectNo",
        "model_no",
        "ModelNo",
        "model",
        "sample_no",
        "SampleNo",
        "tested_by",
        "Tester",
        "test_date",
        "TestDate",
    ):
        if key in params and params[key] not in (None, ""):
            out[key] = params[key]
        elif key in widgets and widgets[key] not in (None, ""):
            out[key] = widgets[key]
    # 常见 Dialog 字段兜底
    alias = {
        "textEdit_Pn": "Pn",
        "textEdit_Un": "Un",
        "textEdit_In": "In",
        "textEdit_SeMax": "SeMax",
        "textEdit_Qmax": "Qmax",
        "textEdit_Qmin": "Qmin",
        "textEdit_S1_AC_VOLT": "Un",
        # IOT 开测页「数据分析额定参数」
        "analysis_Pn": "Pn",
        "analysis_Un": "Un",
        "analysis_In": "In",
        "analysis_SeMax": "SeMax",
        "analysis_Srated": "Srated",
        "analysis_Pmax": "Srated",
        "analysis_Qmax": "Qmax",
        "analysis_Qmin": "Qmin",
        "analysis_Sk_fic": "Sk_fic",
        "analysis_reconnect_time": "reconnect_time",
        "analysisPn": "Pn",
        "analysisSeMax": "SeMax",
        "analysisSrated": "Srated",
        "analysisQmax": "Qmax",
        "analysisQmin": "Qmin",
        "analysis_Model": "model_no",
        "analysis_ProjectNo": "project_no",
        "analysis_SampleNo": "sample_no",
        "analysis_Tester": "tested_by",
        "analysis_TestDate": "test_date",
        "textEdit_PowerLadder": "power_levels",
        "textEdit_S3_PowerLadder": "power_levels",
    }
    for src_k, dst_k in alias.items():
        if dst_k not in out and widgets.get(src_k) not in (None, ""):
            out[dst_k] = widgets.get(src_k)
    # 环境默认（工控机可设 SOLAR_ANALYSIS_PN 等）
    env_map = {
        "Pn": "SOLAR_ANALYSIS_PN",
        "Un": "SOLAR_ANALYSIS_UN",
        "In": "SOLAR_ANALYSIS_IN",
        "SeMax": "SOLAR_ANALYSIS_SEMAX",
        "Srated": "SOLAR_ANALYSIS_SRATED",
        "Qmax": "SOLAR_ANALYSIS_QMAX",
        "Qmin": "SOLAR_ANALYSIS_QMIN",
    }
    for k, env_k in env_map.items():
        if k not in out or out[k] in (None, ""):
            ev = str(os.environ.get(env_k) or "").strip()
            if ev:
                out[k] = ev
    # 标题里偶有型号线索时作兜底（不覆盖已填）
    title = str(job.get("title") or "").strip()
    if title and not out.get("project_no") and not out.get("ProjectNo"):
        out["project_no"] = title[:80]
    # 数值化（跳过元数据字符串）
    skip_num = {
        "project_no",
        "ProjectNo",
        "model_no",
        "ModelNo",
        "model",
        "sample_no",
        "SampleNo",
        "tested_by",
        "Tester",
        "test_date",
        "TestDate",
        "phase_mode",
        "comboBox_S2_WT",
    }
    for k, v in list(out.items()):
        if k in skip_num:
            continue
        try:
            if isinstance(v, str) and v.strip():
                out[k] = float(v) if ("." in v or "e" in v.lower()) else int(v)
        except ValueError:
            pass
    mode = ""
    for src in (widgets, params, nested if isinstance(nested, dict) else {}):
        if not isinstance(src, dict):
            continue
        raw = src.get("phase_mode") or src.get("comboBox_S2_WT")
        if raw not in (None, ""):
            mode = str(raw).strip()
            break
    if mode:
        out["phase_mode"] = mode
        out["comboBox_S2_WT"] = mode
    return out


def _dir_has_csv(path: Path) -> bool:
    try:
        return path.is_dir() and any(
            p for p in path.glob("*.csv") if _is_measurement_csv(p.name)
        )
    except OSError:
        return False


def _is_measurement_csv(name: str) -> bool:
    """录波/量测 CSV 才可做数据处理输入；命令队列导出不算。"""
    low = str(name or "").strip().lower()
    if not low.endswith(".csv"):
        return False
    if "commands" in low:
        return False
    if low in {"status.csv"}:
        return False
    return True


# Soft Panel/SCPI 极短打断常写出 header+1 行；这种文件跑 headless 必失败却曾被当 success。
_MIN_MEASUREMENT_DATA_ROWS = 3


def _csv_data_row_count(path: Path) -> int:
    """量测 CSV 的数据行数（不含表头）。读失败返回 -1。"""
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            lines = 0
            for i, line in enumerate(f):
                if i == 0:
                    continue
                if str(line).strip():
                    lines += 1
            return lines
    except OSError:
        return -1


def _min_rows_for_csv(name: str, test_type: str = "") -> int:
    """闪变功率档往往只有列尾一个 Pst，不能按 3 行门槛丢掉。"""
    low = str(test_type or "").strip().lower()
    if low in ("flicker", "voltage_flicker", "电压闪变", "闪变"):
        try:
            from utils.iot_analysis_input_adapt import is_percent_csv_name

            if is_percent_csv_name(name):
                return 1
        except Exception:
            pass
    return _MIN_MEASUREMENT_DATA_ROWS


def _usable_measurement_csvs(input_dir: Path, test_type: str = "") -> List[tuple]:
    """目录内数据行数达标的量测 CSV。"""
    out: List[tuple] = []
    try:
        for p in sorted(input_dir.glob("*.csv")):
            if not _is_measurement_csv(p.name):
                continue
            n = _csv_data_row_count(p)
            if n >= _min_rows_for_csv(p.name, test_type):
                out.append((p, n))
    except OSError:
        return []
    return out


def _name_matches_prefer(name: str, prefer_keys: Sequence[str], test_type: str = "") -> bool:
    """文件名是否属于本试验。闪变另外认 0%.csv … 100%.csv。"""
    low_name = str(name or "").lower()
    keys = [str(k).lower() for k in (prefer_keys or ()) if str(k).strip()]
    if keys and any(k in low_name for k in keys):
        return True
    low_tt = str(test_type or "").strip().lower()
    if low_tt in ("flicker", "voltage_flicker", "电压闪变", "闪变"):
        try:
            from utils.iot_analysis_input_adapt import is_percent_csv_name

            return is_percent_csv_name(name)
        except Exception:
            return False
    return False


def _prefer_keys_for_test(tt: str) -> tuple:
    low = str(tt or "").strip().lower()
    if low in ("harmonic", "harmonics", "谐波", "谐波电流"):
        return ("33%", "66%", "100%", "harmonic", "voltage")
    if low in ("dccomponent", "zhiliufenliang", "直流分量"):
        return ("33%", "66%", "100%", "dcinj")
    if low in ("flicker", "voltage_flicker", "电压闪变", "闪变"):
        return ("flicker",)
    if low in ("overload", "overloads", "过载"):
        return ("overload", "过载", "542", "5.4.2")
    if low in ("staticqu", "静态qu"):
        return ("qu_curve", "qu_s", "staticqu", "q(u)")
    if low in ("dynamicqu", "动态qu"):
        return ("qu_dyn_curve", "dynamicqu")
    if low in ("ovuf", "guoqianya_pin", "过欠压", "过欠压_过欠频", "volt_freq"):
        return ("ovuf", "guoqianya", "over_under", "volt_freq")
    if low in ("reactiveqcap", "无功能力范围", "qcap", "reactive-qcap", "reactive_qcap"):
        # 桌面德威创连续录常落成 reactive-qcap_*.csv；WT 侧多为 QCap_BR
        return ("qcap_br", "qcap", "reactiveqcap", "reactive-qcap", "reactive_qcap")
    if low in ("conversioneff", "conversion_eff", "转换效率", "转换效率测试"):
        # 只用前缀，避免 eta/efficiency 子串误收 meta/delta 等旁路 CSV
        return ("conveff", "conv_eff", "conversioneff")
    if low in ("staticmppt", "静态mppt", "静态mppt测试"):
        return ("staticmppt",)
    return (low,) if low else ()


def _stage_clean_analysis_input(
    input_dir: Path,
    *,
    prefer_keys: Sequence[str],
    staging_dir: Path,
    test_type: str = "",
) -> Path:
    """把本试验相关 CSV 拷到干净目录，避免 D:\\xiebodianliu_test 里旧谐波文件搅局。"""
    import shutil

    usable = _usable_measurement_csvs(Path(input_dir), test_type)
    if not usable:
        return Path(input_dir)
    keys = [str(k).lower() for k in (prefer_keys or ()) if str(k).strip()]
    preferred = [
        p
        for p, _n in usable
        if keys and _name_matches_prefer(p.name, prefer_keys, test_type)
    ]
    # 有 prefer_keys 时绝不回退到无关 CSV（否则谐波会冒充 QCap）
    if keys and not preferred:
        return Path(input_dir)
    chosen = preferred or [p for p, _n in usable]
    from utils.wt_csv_sigma_fill import recording_rank

    # 文件名时刻优先于 mtime（旧 QCap 被回填后 mtime 会比本轮文件更新）
    chosen = sorted(chosen, key=recording_rank, reverse=True)
    # 连续录通常只要最新一份 QCap_BR
    if keys and any("qcap" in k for k in keys):
        br = [p for p in chosen if "qcap_br" in p.name.lower()]
        if br:
            chosen = [br[0]]
    staging_dir.mkdir(parents=True, exist_ok=True)
    for old in staging_dir.glob("*.csv"):
        try:
            old.unlink()
        except OSError:
            pass
    copied = 0
    copy_limit = 24 if any("flicker" in k for k in keys) else 12
    for p in chosen[:copy_limit]:
        try:
            shutil.copy2(p, staging_dir / p.name)
            copied += 1
        except OSError:
            continue
    if copied <= 0:
        return Path(input_dir)
    return staging_dir


def _unix_ts(value: Any) -> float:
    try:
        ts = float(value)
    except (TypeError, ValueError):
        return 0.0
    if ts > 1_000_000_000:
        return ts
    return 0.0


def _flicker_job_time_window(result: Dict[str, Any]) -> Tuple[float, float]:
    """本单闪变截图时间窗。优先开始时刻，其次耗时，否则最近 2 小时。"""
    until = time.time() + 60.0
    summary = result.get("result_summary") if isinstance(result.get("result_summary"), dict) else {}
    if not isinstance(summary, dict):
        summary = {}
    started = _unix_ts(summary.get("started_at") or summary.get("startedAt"))
    elapsed = summary.get("elapsed_sec")
    try:
        elapsed_f = float(elapsed)
    except (TypeError, ValueError):
        elapsed_f = 0.0
    if started > 0:
        since = started - 120.0
    elif elapsed_f > 0:
        since = time.time() - elapsed_f - 120.0
    else:
        since = time.time() - 2 * 3600.0
    return since, until


def _flicker_image_roots_for_job(
    repo_root: Path,
    result: Dict[str, Any],
    input_dir: Optional[Path] = None,
) -> List[Path]:
    roots: List[Path] = []
    if input_dir is not None:
        roots.append(Path(input_dir))
    roots.extend(
        [
            Path(repo_root) / "wt_save",
            Path(repo_root) / "screenshots",
        ]
    )
    try:
        from utils.wt_save_path import default_wt_save_path, resolve_config_wt_save_path

        roots.append(Path(default_wt_save_path()))
        roots.append(Path(resolve_config_wt_save_path()))
    except Exception:
        pass
    summary = result.get("result_summary") if isinstance(result.get("result_summary"), dict) else {}
    raw = summary.get("analysis_input_dir") or summary.get("analysisInputDir")
    if raw:
        roots.append(Path(str(raw)))
    listed = summary.get("report_files") or summary.get("reportFiles") or []
    for item in listed:
        if isinstance(item, dict):
            text = str(item.get("path") or item.get("file") or "")
        else:
            text = str(item or "")
        if not text:
            continue
        path = Path(text)
        if path.is_file():
            roots.append(path.parent)
    since_ts, until_ts = _flicker_job_time_window(result)
    try:
        from utils.iot_analysis_input_adapt import collect_flicker_images

        if collect_flicker_images(roots, since_ts=since_ts, until_ts=until_ts):
            return roots
    except Exception:
        pass
    return []


def _pick_flicker_image_dir(repo_root: Path, result: Dict[str, Any]) -> Optional[Path]:
    since_ts, until_ts = _flicker_job_time_window(result)
    for folder in _flicker_image_roots_for_job(repo_root, result):
        try:
            from utils.iot_analysis_input_adapt import collect_flicker_images

            if collect_flicker_images(
                [folder], since_ts=since_ts, until_ts=until_ts
            ):
                return folder
        except Exception:
            continue
    return None


def _pick_input_dir(repo_root: Path, result: Dict[str, Any]) -> Optional[Path]:
    summary = result.get("result_summary") if isinstance(result.get("result_summary"), dict) else {}
    # 0) 德威创刚导出的路径（内存 / sidecar / summary 显式字段）
    try:
        from utils.last_dew_export import last_dew_csv, last_dew_dir, read_sidecar

        for raw in (
            summary.get("last_dew_csv"),
            summary.get("lastDewCsv"),
            last_dew_csv(),
            read_sidecar()[0],
        ):
            text = str(raw or "").strip()
            if not text:
                continue
            p = Path(text)
            if not p.is_absolute():
                p = repo_root / p
            if p.is_file():
                return p.parent
            if p.is_dir() and _dir_has_csv(p):
                return p
        for raw in (summary.get("analysis_input_dir"), last_dew_dir(), read_sidecar()[1]):
            text = str(raw or "").strip()
            if not text:
                continue
            p = Path(text)
            if not p.is_absolute():
                p = repo_root / p
            # 只认含量测 CSV 的目录，空目录继续走硬扫兜底
            if p.is_dir() and _dir_has_csv(p):
                return p
    except Exception:
        pass
    # 显式目录
    for key in ("analysis_input_dir", "analysisInputDir", "data_dir", "dataDir"):
        raw = summary.get(key)
        if raw:
            p = Path(str(raw))
            if not p.is_absolute():
                p = repo_root / p
            if p.is_file() and _is_measurement_csv(p.name):
                return p.parent
            if p.is_dir() and _dir_has_csv(p):
                return p
            if p.exists() and not p.is_dir():
                parent = p.parent
                if parent.is_dir() and _dir_has_csv(parent):
                    return parent
    # report_files 里找 CSV 父目录（按试验关键词优先，勿永远偏向 overload）
    prefer_keys = summary.get("analysis_csv_prefer_keys") or ()
    if not prefer_keys:
        tt = str(summary.get("testType") or summary.get("test_type") or "").lower()
        prefer_keys = _prefer_keys_for_test(tt)
    files = summary.get("report_files") or summary.get("reportFiles") or []
    csv_parents: List[Path] = []
    preferred: List[Path] = []
    for item in files:
        if isinstance(item, dict):
            raw = item.get("path") or item.get("file") or ""
        else:
            raw = item
        p = Path(str(raw or ""))
        if not p.is_absolute():
            p = repo_root / p
        name_l = p.name.lower()
        if p.is_file() and _is_measurement_csv(p.name):
            csv_parents.append(p.parent)
            tt_pick = str(summary.get("testType") or summary.get("test_type") or "").lower()
            if prefer_keys and _name_matches_prefer(p.name, prefer_keys, tt_pick):
                preferred.append(p.parent)
        elif p.is_dir() and _dir_has_csv(p):
            return p
    if preferred:
        preferred.sort(key=lambda d: d.stat().st_mtime if d.exists() else 0, reverse=True)
        return preferred[0]
    if csv_parents:
        csv_parents.sort(key=lambda d: d.stat().st_mtime if d.exists() else 0, reverse=True)
        return csv_parents[0]
    # 兜底：wt_save / 本机 dewetron_save（硬扫 LOCALAPPDATA，不依赖 data_root）/
    # 仓库内 dewetron。勿扫 command_data——那里只有 *commands*.csv。
    fallback_bases = [
        repo_root / "wt_save",
        repo_root / "command_save_files" / "dewetron_data",
    ]
    try:
        from utils.last_dew_export import hard_dewetron_save_dirs

        fallback_bases.extend(hard_dewetron_save_dirs())
    except Exception:
        pass
    try:
        from utils.wt_save_path import default_dewetron_save_dir, default_wt_save_path

        fallback_bases.extend(
            [
                Path(default_dewetron_save_dir()),
                Path(default_wt_save_path()),
            ]
        )
    except Exception:
        pass
    # prefer_keys 命中优先；否则任意含量测 CSV 的目录
    prefer_hit: List[Path] = []
    any_hit: List[Path] = []
    seen_bases = set()

    def _note_dir(d: Path) -> None:
        if not d.is_dir():
            return
        keys = [str(k).lower() for k in (prefer_keys or ()) if str(k).strip()]
        try:
            csvs = [p for p in d.glob("*.csv") if _is_measurement_csv(p.name)]
        except OSError:
            return
        if not csvs:
            return
        pick_tt = str(
            (result.get("result_summary") or {}).get("testType")
            if isinstance(result.get("result_summary"), dict)
            else ""
        ).lower()
        if keys and any(_name_matches_prefer(p.name, prefer_keys, pick_tt) for p in csvs):
            prefer_hit.append(d)
        else:
            any_hit.append(d)

    for base in fallback_bases:
        try:
            key = str(base.resolve()) if base.exists() else str(base)
        except OSError:
            key = str(base)
        if key in seen_bases:
            continue
        seen_bases.add(key)
        if not base.is_dir():
            continue
        _note_dir(base)
        try:
            dirs = [p for p in base.iterdir() if p.is_dir()]
        except OSError:
            continue
        dirs.sort(key=lambda d: d.stat().st_mtime, reverse=True)
        for d in dirs[:12]:
            _note_dir(d)
            if _dir_has_csv(d):
                continue
            try:
                nested = sorted(
                    (
                        p.parent
                        for p in d.rglob("*.csv")
                        if _is_measurement_csv(p.name)
                    ),
                    key=lambda x: x.stat().st_mtime if x.exists() else 0,
                    reverse=True,
                )
            except OSError:
                nested = []
            for n in nested[:3]:
                _note_dir(n)
    pool = prefer_hit or any_hit
    if pool:
        pool.sort(key=lambda d: d.stat().st_mtime if d.exists() else 0, reverse=True)
        return pool[0]
    return None


def remember_analysis_input_dir(result: Dict[str, Any], repo_root: Path) -> Optional[Path]:
    """结案收集原始文件后，把最可能的 CSV 目录记入 summary，供处理直接使用。"""
    picked = _pick_input_dir(Path(repo_root), result)
    if not picked:
        return None
    summary = result.get("result_summary")
    if not isinstance(summary, dict):
        summary = {}
        result["result_summary"] = summary
    summary["analysis_input_dir"] = str(picked)
    return picked


def _append_report_files(result: Dict[str, Any], paths: List[Path]) -> None:
    summary = result.get("result_summary")
    if not isinstance(summary, dict):
        summary = {}
        result["result_summary"] = summary
    listed = list(summary.get("report_files") or [])
    existing = set()
    for item in listed:
        if isinstance(item, dict):
            existing.add(str(item.get("path") or ""))
        else:
            existing.add(str(item))
    for p in paths:
        s = str(p)
        if s and s not in existing:
            listed.append({"path": s, "name": p.name, "kind": "analysis_report"})
            existing.add(s)
    summary["report_files"] = listed


def _loads_json_object(text: str) -> Dict[str, Any]:
    """解析单个 JSON 对象；若文件被并发写成「多段 JSON」则取第一段。"""
    raw = (text or "").strip()
    if not raw:
        return {}
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        pass
    # Extra data / 尾部脏数据：raw_decode 只吃第一个完整值
    try:
        obj, _end = json.JSONDecoder().raw_decode(raw)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    return _parse_trailing_json(raw)


def _parse_trailing_json(text: str) -> Dict[str, Any]:
    """从混有日志的 stdout 中提取最后一段完整 JSON 对象。"""
    raw = (text or "").strip()
    if not raw:
        return {}
    # 优先：最后一个以 { 开头的多行块（避免 rfind 命中内部 {}）
    starts = [i for i, ch in enumerate(raw) if ch == "{"]
    for start in reversed(starts):
        chunk = raw[start:]
        try:
            obj, _end = json.JSONDecoder().raw_decode(chunk)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    return {}


def run_analysis_after_job(
    *,
    repo_root: Path,
    job: Dict[str, Any],
    result: Dict[str, Any],
    timeout_sec: float = 600.0,
) -> Dict[str, Any]:
    """
    结案成功时尝试跑数据处理。

    本函数只写 ``result_summary.data_analysis``；是否把任务从 success 降为 failed
    由 ``iot_ui_handoff._finish_job`` 根据返回值决定（避免单帧 CSV 仍报 success）。
    """
    info: Dict[str, Any] = {"ran": False, "skipped": True, "reason": ""}
    status = str(result.get("status") or "").lower()
    if status not in ("success", "ok", "aborted"):
        info["reason"] = f"status={status} 不自动处理"
        _store_analysis_meta(result, info)
        return info
    # 已中止：仅当已有录波/报告文件时才尝试处理，避免空跑
    if status == "aborted":
        summary = result.get("result_summary") if isinstance(result.get("result_summary"), dict) else {}
        files = summary.get("report_files") or summary.get("reportFiles") or []
        if not files:
            info["reason"] = "status=aborted 且无报告文件，跳过处理"
            _store_analysis_meta(result, info)
            return info

    tt_raw = _job_test_type(job, result)
    tt = normalize_test_type_for_analysis(tt_raw)
    if tt not in PHASE1_AUTO_TESTS:
        info["reason"] = f"testType={tt_raw or '(空)'} 不在结案自动处理列表"
        _store_analysis_meta(result, info)
        return info

    sid = _job_solar_standard(job, result)
    target = resolve_analysis_target(test_type=tt, solar_standard=sid)
    if not target:
        info["reason"] = f"无法映射 testType={tt} standard={sid}"
        _store_analysis_meta(result, info)
        return info

    if target["standard_pack"] not in PHASE1_AUTO_PACKS:
        info["reason"] = (
            f"pack={target['standard_pack']} 不在自动处理包 "
            f"({', '.join(sorted(PHASE1_AUTO_PACKS))})"
        )
        _store_analysis_meta(result, info)
        return info

    root = _analysis_root()
    if root is None:
        info["reason"] = (
            "未找到结案分析引擎（bundled_analysis / SolarTestDataAnalysisApp）："
            "请升级到含 bundled_analysis 的安装包，或设置 SOLAR_DATA_ANALYSIS_ROOT"
        )
        _store_analysis_meta(result, info)
        return info

    compiled_headless = (root / "run_headless.exe").is_file() or (root / "CEI" / "run_headless.exe").is_file()
    if (not compiled_headless) and _processor_py(root, target["standard_pack"], target["test_code"]) is None:
        info["reason"] = (
            f"分析包没有处理器 {target['standard_pack']}/{target['test_code']}，不跑数据处理"
        )
        _store_analysis_meta(result, info)
        return info

    input_dir = _pick_input_dir(Path(repo_root), result)
    if input_dir is None and tt == "flicker":
        input_dir = _pick_flicker_image_dir(Path(repo_root), result)
    if input_dir is None:
        info["reason"] = "未找到 CSV 输入目录"
        _store_analysis_meta(result, info)
        return info

    prefer_keys = _prefer_keys_for_test(tt)
    summary_early = (
        result.get("result_summary")
        if isinstance(result.get("result_summary"), dict)
        else {}
    )
    if summary_early.get("analysis_csv_prefer_keys"):
        prefer_keys = tuple(summary_early.get("analysis_csv_prefer_keys") or prefer_keys)

    all_usable = _usable_measurement_csvs(Path(input_dir), tt)
    usable = list(all_usable)
    flicker_images_ok = False
    if tt == "flicker" and target.get("standard_pack") in (
        "CEI_Nbis_NanDe",
        "CEI_Nbis_NanDe_MEA",
    ):
        flicker_images_ok = bool(_flicker_image_roots_for_job(Path(repo_root), result, Path(input_dir)))
    if prefer_keys:
        preferred_usable = [
            (p, n)
            for p, n in all_usable
            if _name_matches_prefer(p.name, prefer_keys, tt)
        ]
        if preferred_usable:
            usable = preferred_usable
        elif flicker_images_ok:
            usable = []
        else:
            # 禁止回退到同目录谐波/其它试验 CSV（共享 SavePath 常见）
            short_notes = []
            try:
                for p in sorted(Path(input_dir).glob("*.csv")):
                    if not _is_measurement_csv(p.name):
                        continue
                    if not _name_matches_prefer(p.name, prefer_keys, tt):
                        continue
                    n = _csv_data_row_count(p)
                    short_notes.append(f"{p.name}:{n}行")
            except OSError:
                pass
            if short_notes:
                info["reason"] = (
                    f"本试验录波 CSV 数据行不足（需>={_MIN_MEASUREMENT_DATA_ROWS}）: "
                    + "；".join(short_notes[:6])
                )
                info["quality"] = "too_few_rows"
            else:
                info["reason"] = (
                    f"未找到本试验录波 CSV（prefer={','.join(prefer_keys)}），"
                    f"拒绝使用目录内其它文件: {input_dir}"
                )
                info["quality"] = "wrong_csv"
            info["input_dir"] = str(input_dir)
            logger.warning("结案分析跳过: %s", info["reason"])
            _store_analysis_meta(result, info)
            return info
    if not usable and not flicker_images_ok:
        # 典型：QCap_BR_*.csv 仅 header+1 行（Soft Panel/SCPI 极短停表）
        short_notes = []
        try:
            for p in sorted(Path(input_dir).glob("*.csv")):
                if not _is_measurement_csv(p.name):
                    continue
                n = _csv_data_row_count(p)
                short_notes.append(f"{p.name}:{n}行")
        except OSError:
            pass
        detail = ("；".join(short_notes[:6]) if short_notes else str(input_dir))
        info["reason"] = (
            f"录波 CSV 数据行不足（需>={_MIN_MEASUREMENT_DATA_ROWS}）: {detail}"
        )
        info["input_dir"] = str(input_dir)
        info["quality"] = "too_few_rows"
        logger.warning("结案分析跳过: %s", info["reason"])
        _store_analysis_meta(result, info)
        return info
    info["input_dir"] = str(input_dir)
    info["csv_files"] = [str(p) for p, _n in usable]

    params = _collect_analysis_params(job)
    summary0 = (
        result.get("result_summary")
        if isinstance(result.get("result_summary"), dict)
        else {}
    )
    is_sim = bool(summary0.get("sim_bench") or summary0.get("dry_run"))
    defaults_applied: List[str] = []

    def _ensure_param(name: str, default: Any, *, reason: str) -> bool:
        if params.get(name) not in (None, ""):
            return True
        if is_sim:
            params[name] = default
            defaults_applied.append(f"{name}={default}")
            return True
        info["reason"] = reason
        logger.warning("结案分析跳过: %s", info["reason"])
        _store_analysis_meta(result, info)
        return False

    # 巴西 Ordinance：多数条款要 Pn；直流/谐波/闪变/重连/电压适应另要 Un
    if target["standard_pack"] == "BRAZIL_140":
        br_need_pn = target["test_code"] in {
            "5.4.2",
            "5.9",
            "5.10",
            "5.4.11",
            "5.4.12",
            "5.4.13",
            "5.4.14",
            "5.4.15",
            "5.4.16",
            "5.4.18",
            "5.4.19",
            "5.4.20",
            "5.4.21",
            "5.4.22",
            "5.4.23",
            "5.4.25",
            "5.4.26",
            "5.24",
        }
        br_need_un = target["test_code"] in {
            "5.9",
            "5.10",
            "5.4.14",
            "5.4.16",
            "5.4.21",
            "5.4.22",
        }
        if br_need_pn and not _ensure_param(
            "Pn", 10000, reason=f"巴西 {target['test_code']} 缺少 Pn（analysis_Pn）"
        ):
            return info
        if br_need_un and not _ensure_param(
            "Un", 230, reason=f"巴西 {target['test_code']} 缺少 Un（analysis_Un）"
        ):
            return info
        if target["test_code"] == "5.4.2" and not params.get("SeMax"):
            params["SeMax"] = params["Pn"]
    # 南德多数条款需要 Pn；谐波/直流注入另需 Un
    if target["standard_pack"] == "CEI_Nbis_NanDe":
        need_pn = target["test_code"] in {
            "harmonic",
            "dc.injection",
            "fixed.displacement.factor",
            "reactive.power",
            "active.power.control",
        }
        need_un = target["test_code"] in {"harmonic", "dc.injection"}
        if need_pn and not _ensure_param(
            "Pn", 10000, reason=f"南德 {target['test_code']} 缺少 Pn（analysis_Pn）"
        ):
            return info
        if need_un and not _ensure_param(
            "Un", 230, reason=f"南德 {target['test_code']} 缺少 Un（analysis_Un / 交流电压）"
        ):
            return info
        if (
            target["test_code"] == "response.to.utility.recover"
            and params.get("reconnect_time") in (None, "")
        ):
            info["reason"] = "南德重连缺少 reconnect_time（analysis_reconnect_time）"
            logger.warning("结案分析跳过: %s", info["reason"])
            _store_analysis_meta(result, info)
            return info
        # 南德处理器普遍按 kW 读 Pn：网页填 10000(W) 时自动换算
        if need_pn and params.get("Pn") is not None:
            try:
                pn_v = float(params["Pn"])
                if pn_v >= 200:
                    params["Pn"] = pn_v / 1000.0
            except (TypeError, ValueError):
                pass
    # 北德 / CEI 0-16（图喆麦田报告）
    if target["standard_pack"] == "CEI_Nbis_BeiDe":
        code = target["test_code"]
        need_in = code in {"3.1", "A.4.9"}
        need_pn = code in {
            "3.2",
            "3.3",
            "4",
            "5",
            "6.1",
            "6.4",
            "6.5",
            "6.7",
            "6.8",
            "7.1",
            "8.1",
            "A.4.3.4",
        }
        need_un = code in {"3.2", "4", "5", "6.5", "6.7", "6.8", "7.1", "8.1"}
        if need_in and not _ensure_param(
            "In", 100, reason=f"北德 CEI0-16 {code} 缺少 In（analysis_In）"
        ):
            return info
        if need_pn and not _ensure_param(
            "Pn", 100000, reason=f"北德 CEI0-16 {code} 缺少 Pn（analysis_Pn）"
        ):
            return info
        if need_un and not _ensure_param(
            "Un", 230, reason=f"北德 CEI0-16 {code} 缺少 Un（analysis_Un）"
        ):
            return info
        if code == "3.3" and params.get("Sk_fic") in (None, ""):
            info["reason"] = "北德 3.3 缺少 Sk_fic（analysis_Sk_fic，试验平台短路容量）"
            logger.warning("结案分析跳过: %s", info["reason"])
            _store_analysis_meta(result, info)
            return info
        # 北德部分条款 Pn 按 W；若网页填 kW 小数则保持，填 100000(W) 不换算
        # （与南德 kW 习惯不同，避免误除 1000）
    # EN 50549（CEI_Nbis_BeiDe_50549）：处理器内部对 Pn>500 按 W、否则按 kW，桥接侧不换算
    if target["standard_pack"] == "CEI_Nbis_BeiDe_50549":
        code = target["test_code"]
        need_pn = code in {
            "5.3.1",
            "5.3.3",
            "5.4.3",
            "5.4.3.2",
            "5.4.3.3",
            "5.5.2.4.2",
            "5.5.2.4.3",
            "5.5.2.5.2",
            "5.5.2.5.3",
            "5.6.3",
            "5.6.4",
            "5.7.2.4",
            "5.8.3.4.1",
            "5.8.3.4.2",
            "5.9",
            "5.10.3.2",
            "5.10.3.3",
            "reactive.qcap",
        }
        need_un = code in {
            "5.3.3",
            "5.5.2.4.2",
            "5.5.2.4.3",
            "5.5.2.5.3",
            "5.6.3",
            "5.6.4",
            "5.7.2.4",
            "5.8.3.3",
            "5.8.3.4.1",
            "5.8.3.4.2",
            "5.9",
        }
        need_srated = code in {"5.10.3.2", "5.10.3.3"}
        need_semax = code in {
            "5.5.1.3",
            "5.5.2.3.2",
            "5.5.2.4.2",
            "5.5.2.4.3",
            "5.5.2.5.2",
            "5.5.2.5.3",
            "5.6.3",
            "5.6.4",
        }
        need_q = code in {"5.5.1.3", "5.5.2.3.2", "5.5.2.4.2", "5.5.2.4.3"}
        if need_pn and not _ensure_param(
            "Pn", 10000, reason=f"EN50549 {code} 缺少 Pn（analysis_Pn）"
        ):
            return info
        if need_un and not _ensure_param(
            "Un", 230, reason=f"EN50549 {code} 缺少 Un（analysis_Un）"
        ):
            return info
        if need_srated and not _ensure_param(
            "Srated",
            params.get("Pn") or 10000,
            reason=f"EN50549 {code} 缺少 Srated/Pmax（analysis_Srated）",
        ):
            return info
        if need_semax and not _ensure_param(
            "SeMax",
            params.get("Srated") or params.get("Pn") or 10000,
            reason=f"EN50549 {code} 缺少 SeMax（analysis_SeMax）",
        ):
            return info
        if need_q and not _ensure_param(
            "Qmax", 5000, reason=f"EN50549 {code} 缺少 Qmax（analysis_Qmax）"
        ):
            return info
        if need_q and not _ensure_param(
            "Qmin", -5000, reason=f"EN50549 {code} 缺少 Qmin（analysis_Qmin）"
        ):
            return info
    if defaults_applied:
        info["defaults_applied"] = defaults_applied
        logger.info("分析使用默认额定参数: %s", ",".join(defaults_applied))
    # 把 testType 写入 summary，便于选 CSV 时不要误偏 overload
    summary = result.get("result_summary")
    if not isinstance(summary, dict):
        summary = {}
        result["result_summary"] = summary
    summary.setdefault("testType", tt)

    # 用 time_ns，避免同秒两次结案撞同一目录、写坏 headless_result.json
    out_dir = (
        Path(repo_root).resolve()
        / "command_save_files"
        / "analysis_reports"
        / f"job_{job.get('id') or job.get('jobId') or 'x'}_{time.time_ns()}"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    # subprocess cwd 在分析项目 CEI/ 下，必须用绝对路径，否则报告落到错误目录
    input_dir = Path(input_dir).resolve()
    source_input_dir = input_dir
    out_dir = out_dir.resolve()
    staging_dir = out_dir / "_input_staging"
    # Soft Panel SavePath 常共用：只拷本试验最新 CSV，再在副本上回填 SIGMA，不改源目录旧文件
    staged = _stage_clean_analysis_input(
        input_dir,
        prefer_keys=prefer_keys,
        staging_dir=staging_dir,
        test_type=tt,
    )
    input_dir = Path(staged).resolve()
    # 闪变可能只有截图；谐波/直流要在副本上改名改列，不能动源目录
    if input_dir != staging_dir.resolve() and tt in (
        "harmonic",
        "dccomponent",
        "flicker",
    ):
        staging_dir.mkdir(parents=True, exist_ok=True)
        input_dir = staging_dir.resolve()
    if input_dir == staging_dir.resolve():
        try:
            from utils.wt_csv_sigma_fill import fill_empty_sigma_freq_columns

            for p in input_dir.glob("*.csv"):
                try:
                    fill_empty_sigma_freq_columns(p)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            from utils.iot_analysis_input_adapt import adapt_staged_analysis_input

            image_roots = _flicker_image_roots_for_job(
                Path(repo_root), result, source_input_dir
            )
            since_ts, until_ts = _flicker_job_time_window(result)
            from utils.iot_analysis_input_adapt import flicker_image_keep_limit

            adapted = adapt_staged_analysis_input(
                input_dir,
                test_type=tt,
                pack=str(target.get("standard_pack") or ""),
                image_roots=image_roots,
                since_ts=since_ts,
                until_ts=until_ts,
                image_limit=flicker_image_keep_limit(str(params.get("phase_mode") or "")),
            )
            info["input_adapt"] = adapted
        except Exception as adapt_exc:
            logger.warning("结案输入适配失败: %s", adapt_exc)
    info["input_dir"] = str(input_dir)
    info["csv_files"] = [
        str(p) for p in sorted(input_dir.glob("*.csv")) if _is_measurement_csv(p.name)
    ]

    compiled = root / "CEI" / "run_headless.exe"
    if not compiled.is_file():
        compiled = root / "run_headless.exe"
    py = _analysis_python(root)
    script = root / "CEI" / "run_headless.py"
    if not script.is_file():
        # 安装包可能把 CEI 内容直接放进 bundled_analysis/
        script = root / "run_headless.py"
    if not compiled.is_file() and not script.is_file():
        info["reason"] = f"缺少无头脚本: {root / 'CEI' / 'run_headless.py'}"
        _store_analysis_meta(result, info)
        return info
    if not compiled.is_file():
        dep_err = _ensure_analysis_deps(
            py,
            need_ocr=(
                tt == "flicker"
                and str(target.get("standard_pack") or "") == "CEI_Nbis_NanDe_MEA"
            ),
        )
        if dep_err:
            info["reason"] = dep_err
            info["python"] = str(py)
            logger.warning("结案分析跳过: %s", dep_err)
            _store_analysis_meta(result, info)
            return info
    # cwd 必须是 CEI 目录（含 src/mypkg 或编译后的分析程序）
    cei_cwd = compiled.parent if compiled.is_file() else script.parent

    result_json = out_dir / "headless_result.json"
    launcher = [str(compiled)] if compiled.is_file() else [str(py), str(script)]
    cmd = [
        *launcher,
        "--standard",
        target["standard_pack"],
        "--test",
        target["test_code"],
        "--input",
        str(input_dir),
        "--output",
        str(out_dir),
        "--params-json",
        json.dumps(params, ensure_ascii=True),
        "--result-json",
        str(result_json),
    ]
    info.update(
        {
            "skipped": False,
            "ran": True,
            "target": target,
            "input_dir": str(input_dir),
            "output_dir": str(out_dir),
            "params": params,
            "cmd": cmd,
        }
    )
    env = dict(os.environ)
    src_path = cei_cwd / "src"
    env["PYTHONPATH"] = str(src_path) + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            cwd=str(cei_cwd),
            encoding="utf-8",
            errors="replace",
            env=env,
        )
    except Exception as exc:
        info["success"] = False
        info["reason"] = f"subprocess 异常: {exc}"
        logger.warning("数据处理调用失败: %s", exc)
        _store_analysis_meta(result, info)
        return info

    payload: Dict[str, Any] = {}
    if result_json.is_file():
        try:
            raw_txt = result_json.read_text(encoding="utf-8")
            payload = _loads_json_object(raw_txt)
            if not payload:
                payload = {
                    "success": False,
                    "message": "result-json 为空或非对象",
                    "raw": raw_txt[:800],
                }
        except OSError as exc:
            payload = {"success": False, "message": f"result-json 读取失败: {exc}"}
    if not payload:
        stdout = (proc.stdout or "").strip()
        if stdout:
            # 日志后可能跟一段 JSON；勿用 rfind('{')（会命中 calculated_values: {}）
            payload = _loads_json_object(stdout) or _parse_trailing_json(stdout)
            if not payload:
                payload = {
                    "success": False,
                    "message": "无法解析无头输出",
                    "raw": stdout[-2000:],
                }
    info["returncode"] = proc.returncode
    info["payload"] = payload
    info["stderr"] = (proc.stderr or "")[-2000:]
    ok = bool(payload.get("success")) and proc.returncode == 0
    info["success"] = ok
    if not ok:
        msg = str(payload.get("message") or "").strip()
        err_tail = (proc.stderr or "").strip().splitlines()
        err_hint = err_tail[-1] if err_tail else ""
        if msg:
            info["reason"] = msg
        elif err_hint:
            info["reason"] = f"exit={proc.returncode}: {err_hint[:240]}"
        else:
            info["reason"] = f"exit={proc.returncode}"
        logger.warning("数据处理未成功: %s", info["reason"])
    else:
        files = [Path(p) for p in (payload.get("output_files") or []) if p]
        if not files:
            files = [
                p
                for p in out_dir.rglob("*")
                if p.is_file() and p.name != "headless_result.json"
            ]
        _append_report_files(result, files)
        info["output_files"] = [str(p) for p in files]
        logger.info(
            "数据处理完成 pack=%s test=%s files=%s",
            target["standard_pack"],
            target["test_code"],
            len(files),
        )
    _store_analysis_meta(result, info)
    return info


def _store_analysis_meta(result: Dict[str, Any], info: Dict[str, Any]) -> None:
    summary = result.get("result_summary")
    if not isinstance(summary, dict):
        summary = {}
        result["result_summary"] = summary
    # 去掉过大的 cmd/raw
    slim = {
        k: v
        for k, v in info.items()
        if k not in ("cmd", "stderr") or (k == "stderr" and v)
    }
    if "cmd" in info:
        slim["cmd"] = [str(x) for x in info["cmd"][:12]]
    summary["data_analysis"] = slim
