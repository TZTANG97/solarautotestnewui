# -*- coding: utf-8 -*-
"""转换效率结束后按样表写出能效计算。

样表是 能效加权结果 /  静态效率 / 转换效率 / 原始计算 / 原始。
报告直接复制这张样表，表名、样式和公式都不改。
只填样表里本来就是手填的格子：电压、各点转换效率和静态效率，以及原始录波。
加权系数沿用 CGC 的 5/10/20/30/50/75/100%。25% 会测，但样表没有这一列。
"""
from __future__ import annotations

import csv
import math
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from utils.conversion_efficiency import CONV_VOLTAGE_BANDS, SOP_POWER_ORDER
from utils.wt_pair_efficiency import (
    _VIEWER_DASH,
    _VIEWER_WT1,
    _VIEWER_WT2,
    _viewer_slot,
)

REPORT_NAME = "能效计算.xlsx"
TEMPLATE_NAME = "能效计算.xlsx"
_SHEET_STATIC = " 静态效率"
_SHEET_CONV = "转换效率"
_SHEET_RAW = "原始"
_RAW_START_ROW = 2
_RAW_MPPT_ROW = 1801
_RAW_END_ROW = 1900
_BAND_ROWS = {"Vmax": 4, "V70": 5, "V50": 6, "V30": 7, "Vmin": 8}
_PCT_COLS = {5.0: 4, 10.0: 5, 20.0: 6, 30.0: 7, 50.0: 8, 75.0: 9, 100.0: 10}
BANDS = tuple(CONV_VOLTAGE_BANDS)
GRID_PCTS = (5.0, 10.0, 20.0, 30.0, 50.0, 75.0, 100.0)
EXTRA_PCTS = (25.0,)
WEIGHTS = (0.02, 0.03, 0.06, 0.12, 0.25, 0.37, 0.15)
BAND_LABELS = {
    "Vmax": "Umax",
    "V70": "Umin+0.7△U",
    "V50": "Umin+0.5△U",
    "V30": "Umin+0.3△U",
    "Vmin": "Umin",
    "Vnom": "Vnom",
}
_POINT_RE = re.compile(
    r"(Vmax|V70|V50|V30|Vmin|Vnom)_P(\d+(?:\.\d+)?)",
    re.I,
)
_STAMP_RE = re.compile(r"_(\d{6})(?:\.csv)?$", re.I)
_RAW_HEADER = tuple(
    ["StoreNo", "Date", "Time", "Millisecond"]
    + list(_VIEWER_WT1)
    + [_VIEWER_DASH] * 28
    + list(_VIEWER_WT2)
    + [_VIEWER_DASH] * 18
    + [
        "WT1:MeasureMode",
        "WT1:DisplayMode",
        "WT1:IntegrateMode",
        "WT1:UpdateRate",
        "WT2:MeasureMode",
        "WT2:DisplayMode",
        "WT2:IntegrateMode",
        "WT2:UpdateRate",
        "Time [s]",
    ]
)
_TIME_COL = _RAW_HEADER.index("Time [s]") + 1
_AC_WP_COLS = {
    "1": _RAW_HEADER.index("WT1:WP-1") + 1,
    "2": _RAW_HEADER.index("WT1:WP-2") + 1,
    "3": _RAW_HEADER.index("WT1:WP-3") + 1,
    "SIGMA": _RAW_HEADER.index("WT1:WP-SIGMA") + 1,
}
_DC_P_COLS = {str(n): _RAW_HEADER.index("WT2:P-%d" % n) + 1 for n in range(1, 7)}
_DC_WP_COLS = {str(n): _RAW_HEADER.index("WT2:WP-%d" % n) + 1 for n in range(1, 7)}
_DC_U_COLS = {str(n): _RAW_HEADER.index("WT2:Urms-%d" % n) + 1 for n in range(1, 7)}
_HEADER_FONT = Font(bold=True)
_TITLE_FONT = Font(bold=True, size=12)
_FILL = PatternFill("solid", fgColor="D9EAF7")
_INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")


def _finite(value: Any) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text in (_VIEWER_DASH, "-", "—"):
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _plain(widget) -> str:
    if widget is None:
        return ""
    for name in ("toPlainText", "text"):
        reader = getattr(widget, name, None)
        if reader is None:
            continue
        try:
            return str(reader() or "").strip()
        except Exception:
            continue
    return ""


def _sheet_name(band: str, pct: float) -> str:
    pct_text = ("%g" % float(pct)).replace(".", "p")
    return "原始_%s_P%s" % (band, pct_text)


def _point_key(band: str, pct: float) -> str:
    return "%s|%g" % (band, float(pct))


def parse_point_name(name: str) -> Optional[Tuple[str, float]]:
    match = _POINT_RE.search(str(name or ""))
    if not match:
        return None
    band = match.group(1)
    canon = {item.lower(): item for item in list(BANDS) + ["Vnom"]}
    band = canon.get(band.lower(), band)
    try:
        pct = float(match.group(2))
    except (TypeError, ValueError):
        return None
    return band, pct


def _read_csv(path: Path) -> Tuple[List[str], List[List[str]]]:
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            with path.open("r", newline="", encoding=encoding) as handle:
                reader = csv.reader(handle)
                header = next(reader, None)
                if not header:
                    return [], []
                rows = [list(row) for row in reader]
            return [str(item) for item in header], rows
        except (OSError, UnicodeError, csv.Error) as exc:
            last_error = exc
    raise OSError("读不了 %s: %s" % (path, last_error))


def _header_index(header: Sequence[str]) -> Dict[str, int]:
    found: Dict[str, int] = {}
    for index, name in enumerate(header):
        key = str(name or "").strip()
        if key and key not in found:
            found[key] = index
    return found


def _cell(row: Sequence[Any], index: Optional[int]) -> Any:
    if index is None or index < 0 or index >= len(row):
        return ""
    return row[index]


def _split_abs_clock(text: str) -> Tuple[str, str, str]:
    raw = str(text or "").strip()
    if " " not in raw:
        return "", "", ""
    date, clock = raw.split(" ", 1)
    if "." in clock:
        hms, ms = clock.split(".", 1)
        ms = (ms + "000")[:3]
    else:
        hms, ms = clock, "000"
    return date, hms, ms


def _map_source_columns(header: Sequence[str]) -> Dict[str, int]:
    """把 WTViewer 表头或功率计合成表头对到固定原始列。"""
    slots: Dict[str, int] = {}
    names = _header_index(header)
    for name, index in names.items():
        slot = _viewer_slot(name)
        if slot and slot not in slots:
            slots[slot] = index
        if name in _RAW_HEADER and name not in slots:
            slots[name] = index
    for label in ("StoreNo", "Date", "Time", "Millisecond", "Time [s]", "Abs Time"):
        if label in names and label not in slots:
            slots[label] = names[label]
    return slots


def _wiring_from_mapping(raw: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    data = dict(raw or {})
    def _nums(key: str) -> List[int]:
        out = []
        for item in data.get(key) or []:
            try:
                number = int(item)
            except (TypeError, ValueError):
                continue
            if number > 0:
                out.append(number)
        return out

    one_meter = bool(data.get("one_meter"))
    m1_dc = _nums("m1_dc")
    m1_ac = _nums("m1_ac")
    if not m1_ac:
        # 一台功率计上，没标交流的元件不能再按 1、2、3 全算进交流。
        if one_meter and m1_dc:
            m1_ac = [number for number in (1, 2, 3) if number not in m1_dc]
        else:
            m1_ac = [1, 2, 3]
    return {
        "one_meter": one_meter,
        "m1_ac": m1_ac,
        "m1_dc": m1_dc,
        "m2_dc": _nums("m2_dc") or ([] if one_meter else [1, 2, 3, 4, 5, 6]),
    }


def wiring_from_widgets(widgets: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    widgets = widgets or {}
    one = widgets.get("radioButton_ConvOneMeter")
    one_meter = str(one).strip().lower() in ("1", "true", "yes")
    def _checked(name: str) -> bool:
        value = widgets.get(name)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "yes")

    m1_ac, m1_dc, m2_dc = [], [], []
    for number in range(1, 8):
        if _checked("checkBox_ConvM1_Ac%d" % number):
            m1_ac.append(number)
        elif _checked("checkBox_ConvM1_Dc%d" % number):
            m1_dc.append(number)
        if _checked("checkBox_ConvM2_Dc%d" % number):
            m2_dc.append(number)
    if not m2_dc and not one_meter:
        m2_dc = [1, 2, 3, 4, 5, 6]
    if not m1_ac:
        if (one_meter or m1_dc) and m1_dc:
            m1_ac = [number for number in (1, 2, 3) if number not in m1_dc]
        else:
            m1_ac = [1, 2, 3]
    return {
        "one_meter": one_meter or bool(m1_dc),
        "m1_ac": m1_ac,
        "m1_dc": m1_dc,
        "m2_dc": m2_dc,
    }


def wiring_from_ui(ui) -> Dict[str, Any]:
    if ui is None:
        return _wiring_from_mapping({})
    try:
        from utils.wt_pair_efficiency import pair_spec_from_ui, uses_one_meter
    except Exception:
        return _wiring_from_mapping({})
    spec = pair_spec_from_ui(ui)
    meters = list(spec.get("meters") or [])
    first = meters[0] if meters else {}
    second = meters[1] if len(meters) > 1 else {}
    one_meter = bool(uses_one_meter(ui))
    m1_dc = list(first.get("dc_elements") or [])
    m1_ac = list(first.get("ac_elements") or [])
    if not m1_ac:
        if one_meter and m1_dc:
            m1_ac = [number for number in (1, 2, 3) if number not in m1_dc]
        else:
            m1_ac = [1, 2, 3]
    if one_meter:
        m2_dc = []
    else:
        m2_dc = list(second.get("dc_elements") or [1, 2, 3, 4, 5, 6])
    return {
        "one_meter": one_meter,
        "m1_ac": m1_ac,
        "m1_dc": m1_dc,
        "m2_dc": m2_dc,
    }


def voltages_from_widgets(widgets: Optional[Mapping[str, Any]]) -> Tuple[Optional[float], Optional[float]]:
    widgets = widgets or {}
    umax = _finite(
        widgets.get("textEdit_Static_vmax")
        or widgets.get("textEdit_MpptUmax")
    )
    umin = _finite(
        widgets.get("textEdit_Static_vmin")
        or widgets.get("textEdit_MpptUmin")
    )
    return umax, umin


def voltages_from_ui(ui) -> Tuple[Optional[float], Optional[float]]:
    if ui is None:
        return None, None
    panel = getattr(ui, "staticMpptPanel", None)
    umax = _finite(
        _plain(getattr(panel, "textEdit_Static_vmax", None) if panel is not None else None)
        or _plain(getattr(ui, "textEdit_Static_vmax", None))
        or _plain(getattr(panel, "textEdit_MpptUmax", None) if panel is not None else None)
    )
    umin = _finite(
        _plain(getattr(panel, "textEdit_Static_vmin", None) if panel is not None else None)
        or _plain(getattr(ui, "textEdit_Static_vmin", None))
        or _plain(getattr(panel, "textEdit_MpptUmin", None) if panel is not None else None)
    )
    return umax, umin


def band_voltages(umax: Optional[float], umin: Optional[float]) -> Dict[str, Optional[float]]:
    out = {band: None for band in list(BANDS) + ["Vnom"]}
    if umax is None or umin is None:
        return out
    delta = float(umax) - float(umin)
    out["Vmax"] = float(umax)
    out["Vmin"] = float(umin)
    out["V70"] = float(umin) + 0.7 * delta
    out["V50"] = float(umin) + 0.5 * delta
    out["V30"] = float(umin) + 0.3 * delta
    return out


def normalize_recording(
    header: Sequence[str],
    rows: Sequence[Sequence[Any]],
    wiring: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """收成固定列。inf 和空位不进表。功率计没给出的 SIGMA、功率由积分反推。"""
    wire = _wiring_from_mapping(wiring)
    slots = _map_source_columns(header)
    names = _header_index(header)
    viewer_rows: List[List[Any]] = []
    reconstructed_p = False
    for number, row in enumerate(rows, start=1):
        cells: List[Any] = [""] * len(_RAW_HEADER)
        cells[0] = number
        if "Date" in slots:
            cells[1] = _cell(row, slots.get("Date"))
            cells[2] = _cell(row, slots.get("Time"))
            cells[3] = _cell(row, slots.get("Millisecond"))
        elif "Abs Time" in slots:
            date, clock, ms = _split_abs_clock(str(_cell(row, slots.get("Abs Time"))))
            cells[1], cells[2], cells[3] = date, clock, ms
        for label, src in slots.items():
            if label not in _RAW_HEADER:
                continue
            dest = _RAW_HEADER.index(label)
            value = _cell(row, src)
            number_value = _finite(value)
            if number_value is not None:
                cells[dest] = number_value
            elif str(value).strip() in ("", _VIEWER_DASH):
                cells[dest] = "" if label != _VIEWER_DASH else _VIEWER_DASH
            else:
                text = str(value).strip()
                cells[dest] = "" if text.lower() in ("inf", "+inf", "-inf", "nan") else text
        if "Time [s]" in names:
            stamp = _finite(_cell(row, names["Time [s]"]))
            if stamp is not None:
                cells[_TIME_COL - 1] = stamp
        for index, label in enumerate(_RAW_HEADER):
            if label == _VIEWER_DASH:
                cells[index] = _VIEWER_DASH
        viewer_rows.append(cells)

    if wire["one_meter"] and wire["m1_dc"]:
        # 样表的功率计 1 只留元件 1、2、3。WT3000 的直流可以接在元件 4，要写到直流列。
        for row_index, cells in enumerate(viewer_rows):
            src_row = rows[row_index]
            for element in wire["m1_dc"]:
                if element > 6:
                    continue
                for stem, dest_map in (
                    ("Urms", _DC_U_COLS),
                    ("P", _DC_P_COLS),
                    ("WP", _DC_WP_COLS),
                ):
                    dest = dest_map[str(element)] - 1
                    if cells[dest] not in ("", None):
                        continue
                    src_name = "WT1:%s-%d" % (stem, element)
                    value = None
                    if src_name in _RAW_HEADER:
                        value = cells[_RAW_HEADER.index(src_name)]
                    if value in ("", None):
                        value = _finite(_cell(src_row, slots.get(src_name)))
                    if value not in ("", None):
                        cells[dest] = value

    ac_for_sigma = list(wire.get("m1_ac") or []) if wire.get("one_meter") else None
    # 样表的原始计算读 WT1:WP-SIGMA。一台功率计时合计里含直流，改成只加交流元件。
    _fill_sigma(viewer_rows, ac_for_sigma, overwrite=bool(ac_for_sigma))
    if _needs_power_rebuild(viewer_rows):
        _rebuild_power_from_wp(viewer_rows)
        reconstructed_p = True

    present = _dc_channels_with_wp(viewer_rows)
    first_row, last_row = _valid_span(viewer_rows, present)
    dc_channels = _active_dc_channels(viewer_rows, first_row, last_row, wire)
    if dc_channels:
        first_row, last_row = _valid_span(viewer_rows, dc_channels)
    ac_channels = _active_ac_channels(viewer_rows, first_row, last_row, wire)
    last_row = _align_last_row(viewer_rows, first_row, last_row, dc_channels)
    return {
        "header": list(_RAW_HEADER),
        "rows": viewer_rows,
        "first_row": first_row,
        "last_row": last_row,
        "dc_channels": dc_channels,
        "ac_channels": ac_channels,
        "one_meter": bool(wire.get("one_meter")),
        "reconstructed_p": reconstructed_p,
        "hours": _hours_of(viewer_rows, first_row, last_row),
        "aligned_last": last_row,
    }


def _fill_sigma(
    rows: List[List[Any]],
    ac_elements: Optional[Sequence[int]] = None,
    overwrite: bool = False,
) -> None:
    sigma = _AC_WP_COLS["SIGMA"] - 1
    numbers = [int(n) for n in (ac_elements or (1, 2, 3)) if str(n) in _AC_WP_COLS]
    if not numbers:
        numbers = [1, 2, 3]
    parts = [_AC_WP_COLS[str(n)] - 1 for n in numbers]
    p_sigma = _RAW_HEADER.index("WT1:P-SIGMA")
    p_parts = [_RAW_HEADER.index("WT1:P-%d" % n) for n in numbers]
    for cells in rows:
        if overwrite or _finite(cells[sigma]) is None:
            values = [_finite(cells[index]) for index in parts]
            if any(value is not None for value in values):
                cells[sigma] = sum(value or 0.0 for value in values)
        if overwrite or _finite(cells[p_sigma]) is None:
            values = [_finite(cells[index]) for index in p_parts]
            if any(value is not None for value in values):
                cells[p_sigma] = sum(value or 0.0 for value in values)


def _needs_power_rebuild(rows: Sequence[Sequence[Any]]) -> bool:
    if not rows:
        return False
    columns = list(_DC_P_COLS.values())
    finite_p = 0
    total = 0
    wp_finite = 0
    for cells in rows:
        for col in columns:
            total += 1
            if _finite(cells[col - 1]) is not None:
                finite_p += 1
        if any(_finite(cells[_DC_WP_COLS[str(n)] - 1]) is not None for n in range(1, 7)):
            wp_finite += 1
    if wp_finite == 0:
        return False
    return finite_p < max(3, int(0.2 * total))


def _rebuild_power_from_wp(rows: List[List[Any]]) -> None:
    """功率列缺失时，用大约 1 秒的积分增量反推功率，避免单拍时间抖动把百分位抬高。"""
    pairs = [("WT1:WP-%d" % n, "WT1:P-%d" % n) for n in (1, 2, 3)]
    pairs.append(("WT1:WP-SIGMA", "WT1:P-SIGMA"))
    pairs.extend(("WT2:WP-%d" % n, "WT2:P-%d" % n) for n in range(1, 7))
    indexes = [(_RAW_HEADER.index(wp), _RAW_HEADER.index(power)) for wp, power in pairs]
    time_i = _TIME_COL - 1
    stamps = [_finite(cells[time_i]) for cells in rows]
    for index, cells in enumerate(rows):
        t1 = stamps[index]
        if t1 is None:
            continue
        start = index
        while start > 0 and stamps[start] is not None and (t1 - stamps[start]) < 1.0:
            start -= 1
        t0 = stamps[start]
        if t0 is None or t1 <= t0:
            continue
        dt_h = (t1 - t0) / 3600.0
        for wp_i, p_i in indexes:
            w0 = _finite(rows[start][wp_i])
            w1 = _finite(cells[wp_i])
            if w0 is not None and w1 is not None:
                cells[p_i] = (w1 - w0) / dt_h


def _dc_channels_with_wp(rows: Sequence[Sequence[Any]]) -> List[int]:
    peaks = {}
    for number in range(1, 7):
        values = [
            abs(value)
            for cells in rows
            for value in [_finite(cells[_DC_WP_COLS[str(number)] - 1])]
            if value is not None
        ]
        if len(values) >= 2:
            peaks[number] = max(values)
    if not peaks:
        return []
    top = max(peaks.values())
    floor = max(0.05, 0.02 * top)
    return [number for number, peak in peaks.items() if peak >= floor]


def _row_ready(cells: Sequence[Any], dc_channels: Sequence[int], need_time: bool = False) -> bool:
    ac = _finite(cells[_AC_WP_COLS["SIGMA"] - 1])
    if ac is None:
        parts = [_finite(cells[_AC_WP_COLS[str(n)] - 1]) for n in (1, 2, 3)]
        ac = None if all(value is None for value in parts) else sum(value or 0.0 for value in parts)
    if ac is None:
        return False
    if need_time and _finite(cells[_TIME_COL - 1]) is None:
        return False
    if not dc_channels:
        return True
    return all(_finite(cells[_DC_WP_COLS[str(n)] - 1]) is not None for n in dc_channels)


def _valid_span(rows: Sequence[Sequence[Any]], dc_channels: Optional[Sequence[int]] = None) -> Tuple[int, int]:
    channels = list(dc_channels) if dc_channels is not None else _dc_channels_with_wp(rows)
    need_time = any(_finite(cells[_TIME_COL - 1]) is not None for cells in rows)
    first = None
    last = None
    for offset, cells in enumerate(rows):
        if not _row_ready(cells, channels, need_time):
            continue
        excel_row = offset + 2
        if first is None:
            first = excel_row
        last = excel_row
    if first is None:
        return 2, max(2, len(rows) + 1)
    return first, last or first


def _side_wp_progress(rows: Sequence[Sequence[Any]], first: int, last: int, columns: Sequence[int]) -> List[Tuple[int, int]]:
    points = []
    for excel_row in range(first, last + 1):
        cells = rows[excel_row - 2]
        parts = [_finite(cells[col - 1]) for col in columns]
        if any(value is None for value in parts):
            continue
        points.append((excel_row, sum(parts)))
    if len(points) < 2:
        return [(row, 0) for row, _total in points]
    deltas = [points[index][1] - points[index - 1][1] for index in range(1, len(points))]
    positive = sorted(delta for delta in deltas if delta > 1e-9)
    if not positive:
        return [(row, 0) for row, _total in points]
    step = positive[len(positive) // 2]
    progress = [(points[0][0], 0)]
    count = 0
    for index in range(1, len(points)):
        delta = points[index][1] - points[index - 1][1]
        if delta > 0.25 * step:
            count += max(1, int(round(delta / step)))
        progress.append((points[index][0], count))
    return progress


def _align_last_row(
    rows: Sequence[Sequence[Any]],
    first: int,
    last: int,
    dc_channels: Sequence[int],
) -> int:
    """末尾若有一侧积分多走几拍，公式收到两边更新次数相同的那一行。"""
    if not dc_channels or last <= first:
        return last
    ac_cols = [_AC_WP_COLS["SIGMA"]]
    dc_cols = [_DC_WP_COLS[str(n)] for n in dc_channels]
    ac_progress = _side_wp_progress(rows, first, last, ac_cols)
    dc_progress = _side_wp_progress(rows, first, last, dc_cols)
    if not ac_progress or not dc_progress:
        return last
    ac_total = ac_progress[-1][1]
    dc_total = dc_progress[-1][1]
    if ac_total <= 0 or dc_total <= 0 or ac_total == dc_total:
        return last
    if min(ac_total, dc_total) < 0.8 * max(ac_total, dc_total):
        return last
    target = min(ac_total, dc_total)
    ends = []
    for progress in (ac_progress, dc_progress):
        chosen = None
        for excel_row, count in progress:
            if count <= target:
                chosen = excel_row
            else:
                break
        if chosen is not None:
            ends.append(chosen)
    return min(ends) if ends else last


def _series(rows: Sequence[Sequence[Any]], col: int, first: int, last: int) -> List[float]:
    values = []
    for excel_row in range(first, last + 1):
        cells = rows[excel_row - 2]
        number = _finite(cells[col - 1])
        if number is not None:
            values.append(number)
    return values


def _active_dc_channels(
    rows: Sequence[Sequence[Any]],
    first: int,
    last: int,
    wire: Mapping[str, Any],
) -> List[int]:
    deltas = {}
    for number in range(1, 7):
        series = _series(rows, _DC_WP_COLS[str(number)], first, last)
        if len(series) < 2:
            continue
        deltas[number] = abs(series[-1] - series[0])
    if not deltas:
        return []
    peak = max(deltas.values()) if deltas else 0.0
    floor = max(0.01, 0.02 * peak)
    active = [number for number, delta in deltas.items() if delta >= floor]
    return active or sorted(deltas)


def _active_ac_channels(
    rows: Sequence[Sequence[Any]],
    first: int,
    last: int,
    wire: Mapping[str, Any],
) -> List[int]:
    preferred = [int(n) for n in (wire.get("m1_ac") or [1, 2, 3]) if 1 <= int(n) <= 3]
    active = []
    for number in preferred or [1, 2, 3]:
        series = _series(rows, _AC_WP_COLS[str(number)], first, last)
        if len(series) >= 2 and abs(series[-1] - series[0]) > 0:
            active.append(number)
    return active or preferred or [1, 2, 3]


def _hours_of(rows: Sequence[Sequence[Any]], first: int, last: int) -> Optional[float]:
    if first < 2 or last < first or last - 2 >= len(rows):
        return None
    t0 = _finite(rows[first - 2][_TIME_COL - 1])
    t1 = _finite(rows[last - 2][_TIME_COL - 1])
    if t0 is None or t1 is None or t1 <= t0:
        return None
    return (t1 - t0) / 3600.0


def _percentile_inc(values: Sequence[float], pct: float) -> Optional[float]:
    data = sorted(float(v) for v in values)
    if not data:
        return None
    if len(data) == 1:
        return data[0]
    rank = (len(data) - 1) * float(pct)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return data[low]
    weight = rank - low
    return data[low] * (1.0 - weight) + data[high] * weight


def _ac_energy(recording: Mapping[str, Any], rows, first: int, last: int) -> Optional[float]:
    """两台时功率计 1 的合计就是交流。一台时合计里还有直流，只加标成交流的元件。"""
    if recording.get("one_meter"):
        total = 0.0
        seen = False
        for number in recording.get("ac_channels") or []:
            column = _AC_WP_COLS.get(str(number))
            if column is None:
                continue
            series = _series(rows, column, first, last)
            if len(series) >= 2:
                total += series[-1] - series[0]
                seen = True
        return total if seen else None
    ac_series = _series(rows, _AC_WP_COLS["SIGMA"], first, last)
    if len(ac_series) >= 2:
        return ac_series[-1] - ac_series[0]
    return None


def point_metrics(recording: Mapping[str, Any]) -> Dict[str, Any]:
    rows = recording["rows"]
    first = int(recording["first_row"])
    last = int(recording["last_row"])
    ac_energy = _ac_energy(recording, rows, first, last)
    dc_energy = 0.0
    dc_seen = 0
    hours = recording.get("hours") or (3.0 / 60.0)
    mppt = []
    for number in recording.get("dc_channels") or []:
        wp = _series(rows, _DC_WP_COLS[str(number)], first, last)
        power = _series(rows, _DC_P_COLS[str(number)], first, last)
        if len(wp) >= 2:
            dc_energy += wp[-1] - wp[0]
            dc_seen += 1
        p95 = _percentile_inc(power, 0.95)
        if p95 and hours and len(wp) >= 2 and p95 != 0:
            mppt.append((wp[-1] - wp[0]) / (p95 * hours) * 100.0)
    conv = None
    if ac_energy is not None and dc_seen and dc_energy:
        conv = ac_energy / dc_energy * 100.0
    static = min(mppt) if mppt else None
    return {
        "conversion": conv,
        "static": static,
        "ac_energy": ac_energy,
        "dc_energy": dc_energy if dc_seen else None,
        "hours": hours,
        "mppt": mppt,
    }


def discover_point_csvs(folder: Path, extra_dirs: Optional[Sequence[Path]] = None) -> List[Dict[str, Any]]:
    roots = [Path(folder)]
    for item in extra_dirs or []:
        path = Path(item)
        if path not in roots:
            roots.append(path)
    found: Dict[Tuple[str, float], Dict[str, Any]] = {}
    candidates: List[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        try:
            candidates.extend(root.glob("*.csv"))
        except OSError:
            continue
    newest = None
    parsed = []
    for path in candidates:
        point = parse_point_name(path.name)
        if point is None:
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        stamp_match = _STAMP_RE.search(path.stem)
        stamp = stamp_match.group(1) if stamp_match else ""
        parsed.append((path, point, mtime, stamp))
        if newest is None or mtime > newest[0]:
            newest = (mtime, stamp)
    if not parsed or newest is None:
        return []
    newest_mtime, newest_stamp = newest
    chosen = []
    for path, point, mtime, stamp in parsed:
        if newest_stamp:
            if stamp != newest_stamp:
                continue
        elif newest_mtime - mtime > 8 * 3600:
            continue
        chosen.append((path, point, mtime, stamp))
    if not chosen:
        chosen = parsed
    for path, point, mtime, stamp in chosen:
        prev = found.get(point)
        if prev is None or mtime >= prev["mtime"]:
            found[point] = {
                "path": path,
                "band": point[0],
                "pct": point[1],
                "mtime": mtime,
                "stamp": stamp,
            }
    order_band = {name: index for index, name in enumerate(list(BANDS) + ["Vnom"])}
    order_pct = {pct: index for index, pct in enumerate(SOP_POWER_ORDER)}
    items = list(found.values())
    items.sort(key=lambda item: (order_band.get(item["band"], 9), order_pct.get(item["pct"], 99), item["pct"]))
    return items


def _quote(sheet: str) -> str:
    return "'%s'" % sheet.replace("'", "''")


def _col(col: int) -> str:
    return get_column_letter(col)


def _style_header(ws: Worksheet, row: int, start: int, end: int) -> None:
    for col in range(start, end + 1):
        cell = ws.cell(row, col)
        cell.font = _HEADER_FONT
        cell.fill = _FILL
        cell.alignment = Alignment(horizontal="center", wrap_text=True)


def _write_raw_sheet(wb: Workbook, title: str, recording: Mapping[str, Any]) -> None:
    ws = wb.create_sheet(title)
    ws.append(list(recording["header"]))
    for cell in ws[1]:
        cell.font = _HEADER_FONT
    for row in recording["rows"]:
        ws.append(list(row))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:%s1" % _col(len(recording["header"]))


def _pct_header(pct: float) -> float:
    return float(pct) / 100.0


def _write_calc_sheet(wb: Workbook, points: Sequence[Mapping[str, Any]]) -> Dict[str, int]:
    ws = wb.create_sheet("原始计算", 3)
    headers = [
        "键",
        "电压档",
        "功率%",
        "原始表",
        "首行",
        "末行",
        "测量小时",
        "交流开始",
        "交流结束",
        "交流电量",
        "直流电量",
        "转换效率",
        "静态效率",
        "平均MPPT",
        "功率来源",
    ]
    for number in range(1, 7):
        headers.append("直流%d电量" % number)
    for number in range(1, 7):
        headers.append("直流%d_P95" % number)
    for number in range(1, 7):
        headers.append("直流%d_MPPT" % number)
    ws.append(headers)
    _style_header(ws, 1, 1, len(headers))
    key_rows: Dict[str, int] = {}
    time_letter = _col(_TIME_COL)
    ac_letter = _col(_AC_WP_COLS["SIGMA"])
    for index, point in enumerate(points, start=2):
        sheet = point["sheet"]
        first = int(point["first_row"])
        last = int(point["last_row"])
        ref = _quote(sheet)
        dc_channels = set(int(n) for n in point.get("dc_channels") or [])
        key = _point_key(point["band"], point["pct"])
        key_rows[key] = index
        ws.cell(index, 1, key)
        ws.cell(index, 2, point["band"])
        ws.cell(index, 3, float(point["pct"]))
        ws.cell(index, 4, sheet)
        ws.cell(index, 5, first)
        ws.cell(index, 6, last)
        ws.cell(
            index,
            7,
            '=IF(OR(%s!%s%d="",%s!%s%d=""),3/60,(%s!%s%d-%s!%s%d)/3600)'
            % (ref, time_letter, first, ref, time_letter, last, ref, time_letter, last, ref, time_letter, first),
        )
        ws.cell(index, 8, "=%s!%s%d" % (ref, ac_letter, first))
        ws.cell(index, 9, "=%s!%s%d" % (ref, ac_letter, last))
        ws.cell(index, 10, "=I%d-H%d" % (index, index))
        dc_energy_cells = []
        mppt_cells = []
        for number in range(1, 7):
            energy_col = 15 + number
            p95_col = 21 + number
            mppt_col = 27 + number
            wp_letter = _col(_DC_WP_COLS[str(number)])
            p_letter = _col(_DC_P_COLS[str(number)])
            if number in dc_channels:
                ws.cell(
                    index,
                    energy_col,
                    "=%s!%s%d-%s!%s%d" % (ref, wp_letter, last, ref, wp_letter, first),
                )
                ws.cell(
                    index,
                    p95_col,
                    "=PERCENTILE(%s!%s%d:%s%d,0.95)" % (ref, p_letter, first, p_letter, last),
                )
                ws.cell(
                    index,
                    mppt_col,
                    '=IF(OR(%s%d="",%s%d="",%s%d=0),"",%s%d/(%s%d*G%d)*100)'
                    % (
                        _col(p95_col),
                        index,
                        _col(energy_col),
                        index,
                        _col(p95_col),
                        index,
                        _col(energy_col),
                        index,
                        _col(p95_col),
                        index,
                        index,
                    ),
                )
                dc_energy_cells.append("%s%d" % (_col(energy_col), index))
                mppt_cells.append("%s%d" % (_col(mppt_col), index))
            else:
                ws.cell(index, energy_col, "")
                ws.cell(index, p95_col, "")
                ws.cell(index, mppt_col, "")
        if dc_energy_cells:
            ws.cell(index, 11, "=" + "+".join(dc_energy_cells))
            ws.cell(index, 12, '=IF(K%d=0,"",J%d/K%d*100)' % (index, index, index))
        else:
            ws.cell(index, 11, "")
            ws.cell(index, 12, "")
        if mppt_cells:
            ws.cell(index, 13, "=MIN(%s)" % ",".join(mppt_cells))
            ws.cell(index, 14, "=AVERAGE(%s)" % ",".join(mppt_cells))
        else:
            ws.cell(index, 13, "")
            ws.cell(index, 14, "")
        ws.cell(index, 15, "积分反推" if point.get("reconstructed_p") else "功率计")
        for col in (7, 8, 9, 10, 11, 12, 13, 14):
            ws.cell(index, col).number_format = "0.000"
    ws.freeze_panes = "A2"
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["D"].width = 18
    return key_rows


def _lookup_formula(key: str, value_col: str, last_calc_row: int) -> str:
    return '=IFERROR(INDEX(原始计算!$%s$2:$%s$%d,MATCH("%s",原始计算!$A$2:$A$%d,0)),"")' % (
        value_col,
        value_col,
        last_calc_row,
        key,
        last_calc_row,
    )


def _write_grid_sheet(
    wb: Workbook,
    title: str,
    value_col: str,
    last_calc_row: int,
    points: Sequence[Mapping[str, Any]],
    umax: Optional[float],
    umin: Optional[float],
    insert_at: int,
) -> None:
    ws = wb.create_sheet(title, insert_at)
    present = {(item["band"], float(item["pct"])) for item in points}
    pcts = list(GRID_PCTS)
    if any(float(item["pct"]) == 25.0 for item in points):
        pcts.append(25.0)
    ws["B3"] = "引用"
    for offset, pct in enumerate(pcts):
        cell = ws.cell(3, 4 + offset, _pct_header(pct))
        cell.font = _HEADER_FONT
        cell.fill = _FILL
    def _fill_band_row(row: int, band: str) -> None:
        ws.cell(row, 1, BAND_LABELS.get(band, band))
        if band == "Vmax":
            ws.cell(row, 2, umax if umax is not None else "")
            ws.cell(row, 2).fill = _INPUT_FILL
        elif band == "Vmin":
            ws.cell(row, 2, umin if umin is not None else "")
            ws.cell(row, 2).fill = _INPUT_FILL
        elif band == "V70":
            ws.cell(row, 2, "=$B$8+0.7*$B$9")
        elif band == "V50":
            ws.cell(row, 2, "=$B$8+0.5*$B$9")
        elif band == "V30":
            ws.cell(row, 2, "=$B$8+0.3*$B$9")
        elif band == "Vnom":
            ws.cell(row, 2, "")
        ws.cell(row, 3, '="Umpp="&B%d&"V"' % row)
        for offset, pct in enumerate(pcts):
            key = _point_key(band, pct)
            if (band, float(pct)) in present and last_calc_row >= 2:
                ws.cell(row, 4 + offset, _lookup_formula(key, value_col, last_calc_row))
            else:
                ws.cell(row, 4 + offset, "")
            ws.cell(row, 4 + offset).number_format = "0.000"

    for row_offset, band in enumerate(BANDS):
        _fill_band_row(4 + row_offset, band)
        if title == "转换效率":
            ws.cell(4 + row_offset, 2, "=静态效率!B%d" % (4 + row_offset))
    ws.cell(9, 2, "=静态效率!B9" if title == "转换效率" else '=IF(OR(B4="",B8=""),"",B4-B8)')
    ws.cell(9, 3, "ΔU")
    if any(item["band"] == "Vnom" for item in points):
        _fill_band_row(10, "Vnom")
        if title == "转换效率":
            ws.cell(10, 2, "=静态效率!B10")
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 16


def _write_weighted_sheet(wb: Workbook) -> None:
    ws = wb.create_sheet("能效加权结果", 0)
    ws["J3"] = "和"
    ws["B4"] = "权重系数"
    for offset, weight in enumerate(WEIGHTS):
        ws.cell(4, 3 + offset, weight)
    ws["J4"] = "=SUM(C4:I4)"
    for offset, pct in enumerate(GRID_PCTS):
        ws.cell(5, 3 + offset, _pct_header(pct))
        ws.cell(5, 12 + offset, _pct_header(pct))
    ws["C6"] = "转换效率"
    ws["J6"] = "加权转换效率"
    ws["K6"] = "总效率"
    ws["L6"] = "MPPT效率"
    ws["S6"] = "加权MPPT效率"
    ws["B7"] = "引用"
    # 转换效率 / 静态效率 的功率列与样表一致：D=5% … J=100%。25% 在 K 列，不进加权。
    conv_cols = ["D", "E", "F", "G", "H", "I", "J"]
    for row_offset, band in enumerate(BANDS):
        row = 8 + row_offset
        src = 4 + row_offset
        ws.cell(row, 1, BAND_LABELS[band])
        ws.cell(row, 2, "=静态效率!B%d" % src)
        for offset, col in enumerate(conv_cols):
            ws.cell(row, 3 + offset, "=转换效率!%s%d" % (col, src))
            ws.cell(row, 12 + offset, "=静态效率!%s%d" % (col, src))
        ws.cell(
            row,
            10,
            '=IF(COUNT(C%d:I%d)<7,"",0.02*C%d+0.03*D%d+0.06*E%d+0.12*F%d+0.25*G%d+0.37*H%d+0.15*I%d)'
            % (row, row, row, row, row, row, row, row, row),
        )
        ws.cell(
            row,
            11,
            '=IF(COUNT(C%d:I%d)<7,"",(0.02*C%d*L%d+0.03*D%d*M%d+0.06*E%d*N%d+0.12*F%d*O%d+0.25*G%d*P%d+0.37*H%d*Q%d+0.15*I%d*R%d)/100)'
            % (row, row, row, row, row, row, row, row, row, row, row, row, row, row, row, row),
        )
        ws.cell(
            row,
            19,
            '=IF(COUNT(L%d:R%d)<7,"",0.02*L%d+0.03*M%d+0.06*N%d+0.12*O%d+0.25*P%d+0.37*Q%d+0.15*R%d)'
            % (row, row, row, row, row, row, row, row, row),
        )
        for col in range(2, 20):
            ws.cell(row, col).number_format = "0.000"
    ws["B13"] = "=静态效率!B9"
    ws["J13"] = "=AVERAGE(J8:J12)"
    ws["K13"] = "=AVERAGE(K8:K12)"
    ws["S13"] = "=AVERAGE(S8:S12)"
    ws["E16"] = "=MAX(C8:I12)"
    ws["F16"] = "=K13"
    ws["E17"] = "最大转换效率"
    ws["F17"] = "加权总效率"
    ws["A1"] = "能效加权结果"
    ws["A1"].font = _TITLE_FONT
    for col in range(1, 20):
        ws.cell(4, col).font = _HEADER_FONT
    ws.column_dimensions["A"].width = 16


def _write_index_sheet(wb: Workbook, points: Sequence[Mapping[str, Any]], folder: Path) -> None:
    ws = wb.create_sheet("原始", 4)
    ws["A1"] = "本页是点位索引。每个功率点的原始录波在各自的原始表里，原始计算按该表的首行和末行取积分。"
    ws["A2"] = "保存目录"
    ws["B2"] = str(folder)
    headers = ["电压档", "功率%", "文件", "原始表", "首行", "末行", "直流通道", "功率来源", "转换效率", "静态效率"]
    for col, name in enumerate(headers, start=1):
        ws.cell(4, col, name)
    _style_header(ws, 4, 1, len(headers))
    for offset, point in enumerate(points):
        row = 5 + offset
        ws.cell(row, 1, point["band"])
        ws.cell(row, 2, float(point["pct"]))
        ws.cell(row, 3, Path(point["path"]).name)
        ws.cell(row, 4, point["sheet"])
        ws.cell(row, 5, point["first_row"])
        ws.cell(row, 6, point["last_row"])
        ws.cell(row, 7, ",".join(str(n) for n in point.get("dc_channels") or []))
        ws.cell(row, 8, "积分反推" if point.get("reconstructed_p") else "功率计")
        key = _point_key(point["band"], point["pct"])
        last_calc = 1 + len(points)
        ws.cell(row, 9, _lookup_formula(key, "L", last_calc))
        ws.cell(row, 10, _lookup_formula(key, "M", last_calc))
        ws.cell(row, 9).number_format = "0.000"
        ws.cell(row, 10).number_format = "0.000"
    ws.column_dimensions["C"].width = 36
    ws.column_dimensions["D"].width = 18


def conversion_template_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [here.parents[1] / "config_files" / TEMPLATE_NAME]
    try:
        from utils.app_paths import _repo_or_install_root

        candidates.insert(0, Path(_repo_or_install_root()) / "config_files" / TEMPLATE_NAME)
    except Exception:
        pass
    seen = set()
    for path in candidates:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        if path.is_file():
            return path
    raise FileNotFoundError("找不到能效计算模板: config_files/%s" % TEMPLATE_NAME)


def _round_eff(value: Any) -> Optional[float]:
    number = _finite(value)
    if number is None:
        return None
    return round(number, 3)


def _fill_grid_values(
    ws: Worksheet,
    points: Sequence[Mapping[str, Any]],
    metric_key: str,
) -> None:
    by_point = {(item["band"], float(item["pct"])): item for item in points}
    for band, row in _BAND_ROWS.items():
        for pct, col in _PCT_COLS.items():
            cell = ws.cell(row, col)
            item = by_point.get((band, pct))
            metrics = (item or {}).get("metrics") or {}
            cell.value = _round_eff(metrics.get(metric_key))


def _recording_value(recording: Mapping[str, Any], excel_row: int, header: str) -> Any:
    names = list(recording.get("header") or [])
    if header not in names:
        return None
    rows = recording.get("rows") or []
    index = excel_row - 2
    if index < 0 or index >= len(rows):
        return None
    value = rows[index][names.index(header)]
    if value in ("", None):
        return None
    return value


def _write_raw_row(ws: Worksheet, excel_row: int, headers: Sequence[Any], recording: Mapping[str, Any], source_row: int) -> None:
    for col, header in enumerate(headers, start=1):
        name = str(header or "")
        if name == _VIEWER_DASH:
            ws.cell(excel_row, col).value = _VIEWER_DASH
            continue
        value = _recording_value(recording, source_row, name)
        number = _finite(value)
        ws.cell(excel_row, col).value = number if number is not None else value


def _copy_raw_row(ws: Worksheet, source_row: int, dest_row: int, width: int) -> None:
    if source_row == dest_row:
        return
    for col in range(1, width + 1):
        ws.cell(dest_row, col).value = ws.cell(source_row, col).value


def _fill_raw_sheet(ws: Worksheet, point: Mapping[str, Any]) -> None:
    recording = point["recording"]
    headers = [ws.cell(1, col).value for col in range(1, ws.max_column + 1)]
    width = len(headers)
    clear_to = max(int(ws.max_row or _RAW_END_ROW), _RAW_END_ROW)
    for row in range(_RAW_START_ROW, clear_to + 1):
        for col in range(1, width + 1):
            ws.cell(row, col).value = None
    rows = list(recording.get("rows") or [])
    for offset, _cells in enumerate(rows):
        _write_raw_row(ws, _RAW_START_ROW + offset, headers, recording, _RAW_START_ROW + offset)
    first = int(point.get("first_row") or recording.get("first_row") or _RAW_START_ROW)
    last = int(point.get("last_row") or recording.get("last_row") or (len(rows) + 1))
    last_written = _RAW_START_ROW + len(rows) - 1 if rows else _RAW_START_ROW
    if first < _RAW_START_ROW:
        first = _RAW_START_ROW
    if first > last_written:
        first = last_written
    if last < first:
        last = first
    if last > last_written:
        last = last_written
    # 样表公式固定读第 2、1801、1900 行。录波不够长时，只把起止样点放到这些行，公式原文不动。
    if first != _RAW_START_ROW:
        _copy_raw_row(ws, first, _RAW_START_ROW, width)
    if last_written < _RAW_MPPT_ROW:
        _copy_raw_row(ws, last, _RAW_MPPT_ROW, width)
    _copy_raw_row(ws, last, _RAW_END_ROW, width)


def build_workbook(
    points: Sequence[Mapping[str, Any]],
    *,
    folder: Path,
    umax: Optional[float] = None,
    umin: Optional[float] = None,
) -> Workbook:
    template = conversion_template_path()
    wb = load_workbook(template)
    static = wb[_SHEET_STATIC]
    conv = wb[_SHEET_CONV]
    if umax is not None:
        static["B4"].value = float(umax)
    if umin is not None:
        static["B8"].value = float(umin)
    _fill_grid_values(static, points, "static")
    _fill_grid_values(conv, points, "conversion")
    if points:
        _fill_raw_sheet(wb[_SHEET_RAW], points[-1])
    return wb


def load_points(
    files: Sequence[Mapping[str, Any]],
    wiring: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    loaded = []
    for item in files:
        path = Path(item["path"])
        header, rows = _read_csv(path)
        recording = normalize_recording(header, rows, wiring)
        loaded.append(
            {
                "path": path,
                "band": item["band"],
                "pct": float(item["pct"]),
                "sheet": _sheet_name(item["band"], float(item["pct"])),
                "recording": recording,
                "first_row": recording["first_row"],
                "last_row": recording["last_row"],
                "dc_channels": recording["dc_channels"],
                "reconstructed_p": recording["reconstructed_p"],
                "metrics": point_metrics(recording),
            }
        )
    return loaded


def write_conversion_efficiency_report(
    folder: str | Path,
    *,
    output: str | Path | None = None,
    umax: Optional[float] = None,
    umin: Optional[float] = None,
    wiring: Optional[Mapping[str, Any]] = None,
    extra_dirs: Optional[Sequence[str | Path]] = None,
) -> Optional[Path]:
    root = Path(folder)
    files = discover_point_csvs(root, [Path(p) for p in (extra_dirs or [])])
    if not files:
        return None
    points = load_points(files, wiring)
    guessed_max, guessed_min = _guess_voltages(points)
    if umax is None:
        umax = guessed_max
    elif guessed_max and abs(guessed_max - float(umax)) > 0.15 * max(abs(float(umax)), 1.0):
        # 界面电压和这次录到的直流电压差得太多时，报告按实测电压写。带载时的小偏差仍保留设定值。
        umax = guessed_max
    if umin is None:
        umin = guessed_min
    elif guessed_min and abs(guessed_min - float(umin)) > 0.15 * max(abs(float(umin)), 1.0):
        umin = guessed_min
    target = Path(output) if output else root / REPORT_NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    wb = build_workbook(points, folder=root, umax=umax, umin=umin)
    try:
        wb.save(target)
    except OSError:
        stamp = datetime.now().strftime("%H%M%S")
        target = target.with_name("能效计算_%s.xlsx" % stamp)
        wb.save(target)
    return target


def _guess_voltages(points: Sequence[Mapping[str, Any]]) -> Tuple[Optional[float], Optional[float]]:
    def _mean_u(band: str) -> Optional[float]:
        values = []
        for point in points:
            if point.get("band") != band:
                continue
            recording = point["recording"]
            first = int(recording["first_row"])
            last = int(recording["last_row"])
            for number in point.get("dc_channels") or []:
                values.extend(_series(recording["rows"], _DC_U_COLS[str(number)], first, last))
        if not values:
            return None
        return sum(values) / len(values)

    return _mean_u("Vmax"), _mean_u("Vmin")


def _candidate_folders(
    widgets: Optional[Mapping[str, Any]] = None,
    extra: Optional[Iterable[Any]] = None,
) -> List[Path]:
    folders: List[Path] = []
    seen = set()

    def _add(raw: Any) -> None:
        text = str(raw or "").strip()
        if not text:
            return
        path = Path(text)
        if path.is_file():
            path = path.parent
        key = str(path).lower()
        if key in seen:
            return
        seen.add(key)
        folders.append(path)

    widgets = widgets or {}
    for key in (
        "textEdit_ConvSavePath",
        "textEdit_SavePath",
        "SavePath",
        "analysis_input_dir",
    ):
        _add(widgets.get(key))
    for item in extra or []:
        _add(item)
    try:
        from utils.wt_save_path import default_wt_save_path, resolve_config_wt_save_path

        _add(resolve_config_wt_save_path())
        _add(default_wt_save_path())
    except Exception:
        pass
    return folders


def _is_conversion_test(name: Any) -> bool:
    text = str(name or "").strip().lower().replace(" ", "").replace("_", "")
    return text in {
        "conversioneff",
        "conversionefficiency",
        "转换效率",
        "转换效率测试",
        "conversion_eff",
    } or "转换效率" in str(name or "") or "conversioneff" in text


def _scpi_mod():
    for name in ("__main__", "SCPITestWave"):
        mod = sys.modules.get(name)
        if mod is not None and (
            getattr(mod, "uiThaiConversionEff", None) is not None
            or hasattr(mod, "_run_progress_state")
        ):
            return mod
    return None


def try_write_conversion_report() -> Optional[Path]:
    """桌面试验结束时调用。当前局不是转换效率、也找不到点位 CSV 时不写文件。"""
    mod = _scpi_mod()
    current = ""
    queue_names = []
    if mod is not None:
        state = getattr(mod, "_run_progress_state", None) or {}
        current = str(state.get("current_test") or "")
        for item in state.get("queue") or []:
            if isinstance(item, dict):
                queue_names.append(str(item.get("name") or item.get("project") or ""))
        project = str(state.get("project") or "")
        queue_names.append(project)
    conversion = _is_conversion_test(current) or any(_is_conversion_test(name) for name in queue_names)
    ui = getattr(mod, "uiThaiConversionEff", None) if mod is not None else None
    if ui is not None and getattr(ui, "is_created", True) is False:
        ui = None
    widgets = {}
    folder = ""
    umax = umin = None
    wiring = None
    if ui is not None:
        try:
            from utils.wt_pair_efficiency import save_target_from_ui

            folder = str((save_target_from_ui(ui) or {}).get("textEdit_SavePath") or "")
        except Exception:
            folder = _plain(getattr(ui, "textEdit_ConvSavePath", None))
        umax, umin = voltages_from_ui(ui)
        wiring = wiring_from_ui(ui)
        widgets["textEdit_ConvSavePath"] = folder
    folders = _candidate_folders(widgets, [folder] if folder else [])
    chosen = None
    for path in folders:
        if discover_point_csvs(path):
            chosen = path
            break
    if chosen is None:
        return None
    if not conversion and not discover_point_csvs(chosen):
        return None
    if not conversion:
        # 队列名偶发对不上时，只要保存目录里刚写下点位文件，仍出报告。
        newest = max(item["mtime"] for item in discover_point_csvs(chosen))
        if datetime.now().timestamp() - newest > 12 * 3600:
            return None
    return write_conversion_efficiency_report(
        chosen,
        umax=umax,
        umin=umin,
        wiring=wiring,
    )


def write_report_for_finished_job(
    result: Optional[Mapping[str, Any]],
    awaiting: Optional[Mapping[str, Any]] = None,
) -> Optional[Path]:
    result = result or {}
    awaiting = awaiting or {}
    summary = result.get("result_summary") if isinstance(result.get("result_summary"), dict) else {}
    test_name = (
        awaiting.get("test_type")
        or awaiting.get("handler_key")
        or summary.get("testType")
        or summary.get("handler_key")
        or summary.get("current_test")
        or ""
    )
    widgets = {}
    for source in (awaiting.get("widgets"), summary.get("widgets"), result.get("widgets")):
        if isinstance(source, dict):
            widgets.update(source)
    extra = [
        summary.get("analysis_input_dir"),
        summary.get("analysisInputDir"),
    ]
    for item in summary.get("report_files") or []:
        if isinstance(item, dict):
            extra.append(item.get("path") or item.get("file"))
        else:
            extra.append(item)
    folders = _candidate_folders(widgets, extra)
    chosen = None
    for path in folders:
        if path.is_dir() and discover_point_csvs(path):
            chosen = path
            break
    if chosen is None:
        return None
    if test_name and not _is_conversion_test(test_name):
        # 别的试验目录里不应凭空生成转换效率报告。
        if not any(parse_point_name(Path(str(item)).name) for item in extra if item):
            return None
    umax, umin = voltages_from_widgets(widgets)
    wiring = wiring_from_widgets(widgets)
    written = write_conversion_efficiency_report(
        chosen,
        umax=umax,
        umin=umin,
        wiring=wiring,
    )
    if written is None:
        return None
    if isinstance(result, dict):
        summary = result.get("result_summary")
        if not isinstance(summary, dict):
            summary = {}
            result["result_summary"] = summary
        listed = list(summary.get("report_files") or [])
        listed.append({"path": str(written), "name": written.name, "kind": "conversion_report"})
        summary["report_files"] = listed
        if not summary.get("analysis_input_dir"):
            summary["analysis_input_dir"] = str(chosen)
        result["result_summary"] = summary
    return written
