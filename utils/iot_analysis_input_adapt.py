# -*- coding: utf-8 -*-
"""把台架录波整理成各标准处理器认的文件名和列名。

只改结案暂存目录里的副本，不改 SavePath 上的原始录波。
"""
from __future__ import annotations

import csv
import re
import shutil
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

_TIME_SUFFIX = re.compile(r"_\d{6}$")
_PERCENT_STEM = re.compile(r"^(\d{1,3})\s*%$")
# 分档录波会在百分号后加时分秒或序号，如 10%_092200.csv。
_PERCENT_PREFIX = re.compile(r"^(\d{1,3})\s*%(?:_|$)")
_SPLIT_PERCENT = re.compile(r"(?:^|_)P(\d{1,3})(?:_|$)", re.IGNORECASE)
_IK = re.compile(r"^I\(k\)-(\d+)-(DC|\d+)$", re.IGNORECASE)
_UK = re.compile(r"^U\(k\)-(\d+)-(\d+)$", re.IGNORECASE)
_IH = re.compile(
    r"^I(\d+)_hRMS(?:@[^\[\]]*)?\s*\[(\d+)\]",
    re.IGNORECASE,
)
_UH = re.compile(
    r"^U(\d+)_hRMS(?:@[^\[\]]*)?\s*\[(\d+)\]",
    re.IGNORECASE,
)
_UNIT_TAIL = re.compile(r"\s*\[[^\]]+\]\s*$")
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
_POWER_LEVELS = (33, 66, 100)


def percent_from_recording_name(name: str) -> Optional[int]:
    """从 33%.csv、Harmonic_P33、DCInj_S3_P66_085812 取出功率百分数。"""
    stem = Path(str(name or "")).stem.strip()
    if not stem:
        return None
    stem = _TIME_SUFFIX.sub("", stem)
    matched = _PERCENT_STEM.match(stem)
    if matched:
        return int(matched.group(1))
    matched = _PERCENT_PREFIX.match(stem)
    if matched:
        level = int(matched.group(1))
        if 0 <= level <= 100:
            return level
    matched = _SPLIT_PERCENT.search(stem)
    if matched:
        return int(matched.group(1))
    return None


def is_percent_csv_name(name: str) -> bool:
    stem = _TIME_SUFFIX.sub("", Path(str(name or "")).stem.strip())
    if _PERCENT_STEM.match(stem):
        return True
    matched = _PERCENT_PREFIX.match(stem)
    if not matched:
        return False
    level = int(matched.group(1))
    return 0 <= level <= 100


def _recording_rank(path: Path) -> tuple:
    try:
        from utils.wt_csv_sigma_fill import recording_rank

        return recording_rank(path)
    except Exception:
        try:
            return (0, path.stat().st_mtime)
        except OSError:
            return (0, 0.0)


def _read_csv(path: Path) -> Tuple[List[str], List[List[str]]]:
    last_error: Optional[Exception] = None
    for encoding in ("utf-8-sig", "gbk", "utf-8"):
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                rows = list(csv.reader(handle))
            if not rows:
                return [], []
            header = [str(col).strip() for col in rows[0]]
            body = [list(row) for row in rows[1:] if any(str(cell).strip() for cell in row)]
            return header, body
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ValueError(f"无法读取 {path.name}: {last_error}")


def _write_csv(path: Path, header: Sequence[str], body: Sequence[Sequence[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(list(header))
        for row in body:
            writer.writerow(list(row))


def _strip_unit(name: str) -> str:
    text = str(name or "").strip()
    # I1_hRMS@POWER/0[1] [A] → 去掉末尾单位，保留谐波阶次括号
    if text.count("[") >= 2:
        text = _UNIT_TAIL.sub("", text).strip()
    return text


def _parse_harmonic_column(name: str) -> Optional[Tuple[str, int, int]]:
    """返回 (I|U, 相号, 阶次)。直流 I(k)-n-DC / [0] 的阶次为 0。"""
    text = _strip_unit(name)
    matched = _IK.match(text)
    if matched:
        order = 0 if matched.group(2).upper() == "DC" else int(matched.group(2))
        return "I", int(matched.group(1)), order
    matched = _UK.match(text)
    if matched:
        return "U", int(matched.group(1)), int(matched.group(2))
    matched = _IH.match(text)
    if matched:
        return "I", int(matched.group(1)), int(matched.group(2))
    matched = _UH.match(text)
    if matched:
        return "U", int(matched.group(1)), int(matched.group(2))
    return None


def _aliases_for(kind: str, phase: int, order: int, pack: str) -> List[str]:
    names: List[str] = []
    if kind == "I":
        if order == 0:
            names.extend([f"I(k)-{phase}-DC", f"I(k)-{phase}-0"])
        else:
            names.append(f"I(k)-{phase}-{order}")
        names.append(f"I{phase}_hRMS@POWER/0[{order}]")
        names.append(f"I{phase}_hRMS@POWER/0[{order}] [A]")
        if pack == "CEI_Nbis_BeiDe_50549" or order >= 0:
            names.append(f"I{phase}_hRMS@AC_AVG[{order}]")
    else:
        names.append(f"U(k)-{phase}-{order}")
        names.append(f"U{phase}_hRMS@AC_AVG[{order}]")
        names.append(f"U{phase}_hRMS@POWER/0[{order}]")
    # 去重且保持顺序
    seen = set()
    out: List[str] = []
    for item in names:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def alias_power_and_time(header: Sequence[str], body: Sequence[Sequence[str]]) -> Tuple[List[str], List[List[str]]]:
    """补 Time [s]、P-1、P_t@AC_AVG，让南德/50549 直流都能读到功率列。"""
    new_header = [str(col) for col in header]
    lowered = {col.strip().lower(): idx for idx, col in enumerate(new_header)}
    additions: List[Tuple[str, int]] = []

    def _add(alias: str, src_names: Sequence[str]) -> None:
        if alias.lower() in lowered:
            return
        for name in src_names:
            idx = lowered.get(name.lower())
            if idx is None:
                continue
            additions.append((alias, idx))
            lowered[alias.lower()] = len(new_header) + len(additions) - 1
            return

    _add("Time [s]", ("time [s]", "abs time"))
    _add("P-1", ("p-1", "p-sigma", "p_t@ac_avg [w]", "p_t@power/0 [w]"))
    _add("P_t@AC_AVG [W]", ("p-1", "p-sigma", "p_t@power/0 [w]"))
    if not additions:
        return list(header), [list(row) for row in body]
    out_header = new_header + [alias for alias, _src in additions]
    out_body = []
    for row in body:
        cells = list(row)
        if len(cells) < len(header):
            cells.extend([""] * (len(header) - len(cells)))
        for _alias, src in additions:
            cells.append(cells[src] if src < len(cells) else "")
        out_body.append(cells)
    return out_header, out_body


def rewrite_harmonic_columns(
    header: Sequence[str],
    body: Sequence[Sequence[str]],
    pack: str,
) -> Tuple[List[str], List[List[str]]]:
    """在原列旁边补上当前标准包要读的谐波列名。"""
    new_header = [str(col) for col in header]
    existing = {col.strip().lower() for col in new_header}
    source_index: Dict[str, int] = {}
    additions: List[Tuple[str, int]] = []
    for idx, col in enumerate(header):
        parsed = _parse_harmonic_column(col)
        if not parsed:
            continue
        kind, phase, order = parsed
        source_index[f"{kind}:{phase}:{order}"] = idx
        for alias in _aliases_for(kind, phase, order, pack):
            if alias.strip().lower() in existing:
                continue
            existing.add(alias.strip().lower())
            additions.append((alias, idx))
            new_header.append(alias)
    if not additions:
        return list(header), [list(row) for row in body]
    new_body: List[List[str]] = []
    for row in body:
        cells = list(row)
        if len(cells) < len(header):
            cells.extend([""] * (len(header) - len(cells)))
        for _alias, src in additions:
            cells.append(cells[src] if src < len(cells) else "")
        new_body.append(cells)
    return new_header, new_body


def _column_index(header: Sequence[str], *candidates: str) -> Optional[int]:
    lowered = {str(col).strip().lower(): idx for idx, col in enumerate(header)}
    for name in candidates:
        idx = lowered.get(name.lower())
        if idx is not None:
            return idx
    for idx, col in enumerate(header):
        parsed = _parse_harmonic_column(col)
        if parsed and parsed[0] == "I" and parsed[2] == 1 and parsed[1] == 1:
            if "i(k)-1-1" in candidates or "fundamental" in candidates:
                return idx
    return None


def _as_float(raw: str) -> Optional[float]:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _signal_series(header: Sequence[str], body: Sequence[Sequence[str]]) -> List[Optional[float]]:
    idx = _column_index(header, "P-SIGMA", "P-1", "P_t@AC_AVG [W]", "P_t@POWER/0 [W]")
    if idx is None:
        idx = _column_index(header, "I(k)-1-1", "fundamental")
    if idx is None:
        for col_i, col in enumerate(header):
            parsed = _parse_harmonic_column(col)
            if parsed == ("I", 1, 1):
                idx = col_i
                break
    if idx is None:
        return []
    values: List[Optional[float]] = []
    for row in body:
        values.append(_as_float(row[idx]) if idx < len(row) else None)
    return values


def split_continuous_by_power(
    header: Sequence[str],
    body: Sequence[Sequence[str]],
    levels: Sequence[int] = _POWER_LEVELS,
) -> Dict[int, List[List[str]]]:
    """按功率平台把连续录波拆成 33/66/100 三段。拆不出三档时返回空。"""
    signal = _signal_series(header, body)
    finite = [abs(v) for v in signal if v is not None]
    if len(finite) < 9:
        return {}
    peak = max(finite)
    if peak <= 0:
        return {}
    buckets: Dict[int, List[List[str]]] = {int(level): [] for level in levels}
    for row, value in zip(body, signal):
        if value is None:
            continue
        ratio = abs(value) / peak * 100.0
        chosen = min(levels, key=lambda level: abs(ratio - float(level)))
        # 过渡段离最近档太远就丢掉，避免把爬坡算进稳态
        if abs(ratio - float(chosen)) > 12:
            continue
        buckets[int(chosen)].append(list(row))
    if any(len(buckets[int(level)]) < 3 for level in levels):
        return {}
    return buckets


def _latest_by_percent(paths: Iterable[Path]) -> Dict[int, Path]:
    chosen: Dict[int, Path] = {}
    for path in paths:
        percent = percent_from_recording_name(path.name)
        if percent is None:
            continue
        prev = chosen.get(percent)
        if prev is None or _recording_rank(path) >= _recording_rank(prev):
            chosen[percent] = path
    return chosen


def _adapt_percent_files(staging: Path, pack: str, *, need_voltage: bool) -> List[str]:
    notes: List[str] = []
    csvs = [p for p in staging.glob("*.csv") if p.is_file()]
    by_percent = _latest_by_percent(csvs)
    for level in _POWER_LEVELS:
        src = by_percent.get(level)
        if src is None:
            continue
        dest = staging / f"{level}%.csv"
        header, body = _read_csv(src)
        header, body = rewrite_harmonic_columns(header, body, pack)
        header, body = alias_power_and_time(header, body)
        _write_csv(dest, header, body)
        notes.append(f"{src.name}->{dest.name}")
    missing = [level for level in _POWER_LEVELS if not (staging / f"{level}%.csv").is_file()]
    if missing:
        continuous = [
            p
            for p in csvs
            if percent_from_recording_name(p.name) is None
            and re.search(r"harmonic|dcinj|zhiliu", p.name, re.IGNORECASE)
        ]
        continuous.sort(key=_recording_rank, reverse=True)
        if continuous:
            header, body = _read_csv(continuous[0])
            header, body = rewrite_harmonic_columns(header, body, pack)
            header, body = alias_power_and_time(header, body)
            parts = split_continuous_by_power(header, body)
            if parts:
                for level, rows in parts.items():
                    dest = staging / f"{level}%.csv"
                    _write_csv(dest, header, rows)
                    notes.append(f"{continuous[0].name}拆出{dest.name}")
            else:
                notes.append(f"{continuous[0].name}拆不出33/66/100三档")
    if need_voltage and not (staging / "voltage harmonic.csv").is_file():
        source = staging / "100%.csv"
        if not source.is_file():
            volts = [
                p
                for p in staging.glob("*.csv")
                if "voltage" in p.name.lower() and "harmonic" in p.name.lower()
            ]
            source = volts[0] if volts else source
        if source.is_file():
            header, body = _read_csv(source)
            header, body = rewrite_harmonic_columns(header, body, pack)
            keep = ["Time [s]"] if "Time [s]" in header else []
            indexes = []
            for idx, col in enumerate(header):
                parsed = _parse_harmonic_column(col)
                if parsed and parsed[0] == "U":
                    indexes.append(idx)
                    if col not in keep:
                        keep.append(col)
            if indexes:
                time_idx = header.index("Time [s]") if "Time [s]" in header else None
                rows = []
                for row in body:
                    line = []
                    if time_idx is not None:
                        line.append(row[time_idx] if time_idx < len(row) else "")
                    for idx in indexes:
                        line.append(row[idx] if idx < len(row) else "")
                    rows.append(line)
                # keep 与 indexes 对齐：Time 已单独处理
                out_header = (["Time [s]"] if time_idx is not None else []) + [
                    header[idx] for idx in indexes
                ]
                _write_csv(staging / "voltage harmonic.csv", out_header, rows)
                notes.append("写出 voltage harmonic.csv")
    return notes


def _rewrite_flicker_columns(header: Sequence[str], body: Sequence[Sequence[str]]) -> Tuple[List[str], List[List[str]]]:
    """50549 / CEI 闪变读 I*_fluc_Pst；台架德威创常见 U*_fluc_Pst。"""
    new_header = list(header)
    existing = {str(col).strip().lower() for col in new_header}
    additions: List[Tuple[str, int]] = []
    pattern = re.compile(r"^([UI])(\d+)_fluc_(Pst|Plt)_(\d+)", re.IGNORECASE)
    for idx, col in enumerate(header):
        matched = pattern.match(str(col).strip())
        if not matched:
            continue
        phase, kind, angle = matched.group(2), matched.group(3), matched.group(4)
        aliases = [
            f"I{phase}_fluc_{kind}_{angle}@AC",
            f"I{phase}_fluc_{kind}_{angle}@AC []",
            f"I{phase}_fluc_{kind}_{angle}@POWER/0 []",
            f"U{phase}_fluc_{kind}_{angle}",
        ]
        for alias in aliases:
            if alias.lower() in existing:
                continue
            existing.add(alias.lower())
            additions.append((alias, idx))
            new_header.append(alias)
    if not additions:
        return list(header), [list(row) for row in body]
    new_body = []
    for row in body:
        cells = list(row)
        if len(cells) < len(header):
            cells.extend([""] * (len(header) - len(cells)))
        for _alias, src in additions:
            cells.append(cells[src] if src < len(cells) else "")
        new_body.append(cells)
    return new_header, new_body


def _adapt_flicker_csvs(staging: Path) -> List[str]:
    notes: List[str] = []
    for path in list(staging.glob("*.csv")):
        percent = percent_from_recording_name(path.name)
        header, body = _read_csv(path)
        header, body = _rewrite_flicker_columns(header, body)
        if percent is not None:
            dest = staging / f"{percent}%.csv"
            _write_csv(dest, header, body)
            if dest.name != path.name:
                notes.append(f"{path.name}->{dest.name}")
        else:
            _write_csv(path, header, body)
    return notes


def collect_flicker_images(
    roots: Sequence[Path],
    *,
    since_ts: float = 0.0,
    until_ts: float = 0.0,
    limit: int = 0,
) -> List[Path]:
    found: List[Path] = []
    seen = set()
    for root in roots:
        if root is None:
            continue
        folder = Path(root)
        if not folder.is_dir():
            continue
        try:
            children = list(folder.iterdir())
        except OSError:
            continue
        for path in children:
            if not path.is_file() or path.suffix.lower() not in _IMAGE_SUFFIXES:
                continue
            if since_ts > 0 or until_ts > 0:
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                if since_ts > 0 and mtime < since_ts:
                    continue
                if until_ts > 0 and mtime > until_ts:
                    continue
            key = str(path.resolve()).lower()
            if key in seen:
                continue
            seen.add(key)
            found.append(path)
    found.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    if limit and limit > 0:
        found = found[:limit]
    return found


def flicker_image_keep_limit(phase_mode: str = "") -> int:
    """单相只收最新一张，三相只收最新三张；相别未知时仍按时间窗收。"""
    mode = str(phase_mode or "")
    if "三" in mode or mode.strip() in {"3", "3P", "3p"}:
        return 3
    if "单" in mode or mode.strip() in {"1", "1P", "1p"}:
        return 1
    return 12


def stage_flicker_images(
    staging: Path,
    roots: Sequence[Path],
    *,
    limit: int = 12,
    convert_png_to_tif: bool = True,
    since_ts: float = 0.0,
    until_ts: float = 0.0,
) -> List[str]:
    """把闪变截图拷进暂存目录。

    南德 PEA 处理器只认 .tif，PNG 会另存一份 TIF。
    MEA 4.3.2 直接读 png/tif/jpg；同一张图再转一份 TIF 会被当成重复 Element。
    """
    notes: List[str] = []
    staging.mkdir(parents=True, exist_ok=True)
    images = collect_flicker_images(
        roots, since_ts=since_ts, until_ts=until_ts, limit=limit
    )
    for src in images:
        dest = staging / src.name
        try:
            if src.resolve() != dest.resolve():
                shutil.copy2(src, dest)
        except OSError:
            continue
        if (not convert_png_to_tif) or dest.suffix.lower() in {".tif", ".tiff"}:
            notes.append(dest.name)
            continue
        tif_path = staging / (dest.stem + ".tif")
        try:
            from PIL import Image

            with Image.open(dest) as image:
                image.convert("RGB").save(tif_path, format="TIFF")
            notes.append(tif_path.name)
        except Exception:
            notes.append(dest.name)
    return notes


def adapt_staged_analysis_input(
    staging: Path,
    *,
    test_type: str,
    pack: str,
    image_roots: Optional[Sequence[Path]] = None,
    since_ts: float = 0.0,
    until_ts: float = 0.0,
    image_limit: int = 12,
) -> Dict[str, object]:
    """整理暂存目录。返回改写说明，供结案摘要记录。"""
    staging = Path(staging)
    tt = str(test_type or "").strip().lower()
    notes: List[str] = []
    if not staging.is_dir():
        return {"adapted": False, "notes": ["暂存目录不存在"]}
    if tt in ("harmonic", "harmonics", "谐波", "谐波电流"):
        notes.extend(_adapt_percent_files(staging, pack, need_voltage=pack == "CEI_Nbis_NanDe"))
    elif tt in ("dccomponent", "zhiliufenliang", "直流分量"):
        notes.extend(_adapt_percent_files(staging, pack, need_voltage=False))
    elif tt in ("flicker", "voltage_flicker", "电压闪变", "闪变"):
        notes.extend(_adapt_flicker_csvs(staging))
        if pack in ("CEI_Nbis_NanDe", "CEI_Nbis_NanDe_MEA"):
            notes.extend(
                stage_flicker_images(
                    staging,
                    list(image_roots or ()) + [staging],
                    limit=image_limit or 12,
                    convert_png_to_tif=(pack == "CEI_Nbis_NanDe"),
                    since_ts=since_ts,
                    until_ts=until_ts,
                )
            )
    return {"adapted": True, "notes": notes}
