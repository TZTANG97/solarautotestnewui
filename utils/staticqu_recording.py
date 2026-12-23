# -*- coding: utf-8 -*-
"""静态 Q(U)：分开录文件名，以及电压表各行等待时间。"""

from __future__ import annotations

import re
from typing import Any, List, Optional, Sequence

from utils.wt_recording_mode import MODE_CONTINUOUS, resolve_continuous_filename

_SPLIT_RE = re.compile(r"[,，\s]+")


def _tokens(raw: Any) -> List[str]:
    return [part.strip() for part in _SPLIT_RE.split(str(raw or "")) if part.strip()]


def format_voltage_tag(pct: Any) -> str:
    try:
        value = float(str(pct).strip().replace("%", ""))
    except (TypeError, ValueError):
        text = str(pct or "").strip().replace("%", "") or "x"
        return text.replace(".", "p").replace("-", "m")
    text = ("%g" % value).replace(".", "p").replace("-", "m")
    return text


def split_filenames_from_percents(percents: Sequence[Any]) -> List[str]:
    """电压会重复（升压再降压），文件名带序号，避免互相覆盖。"""
    names: List[str] = []
    for index, pct in enumerate(percents or [], 1):
        names.append("QU_S%02d_U%s" % (index, format_voltage_tag(pct)))
    return names or [resolve_continuous_filename_fallback()]


def resolve_continuous_filename_fallback() -> str:
    return "QU_curve"


def split_filenames(ui) -> List[str]:
    widget = getattr(ui, "textEdit_VoltageLadder", None)
    raw = ""
    if widget is not None and hasattr(widget, "toPlainText"):
        raw = widget.toPlainText()
    from utils.dynamic_qu_commands import parse_voltage_ladder

    return split_filenames_from_percents(parse_voltage_ladder(raw))


def recommended_filenames(ui, mode: str) -> List[str]:
    if mode == MODE_CONTINUOUS:
        return [resolve_continuous_filename(ui) or resolve_continuous_filename_fallback()]
    return split_filenames(ui)


def pair_row_waits(raw: Any, count: int, default_raw: Any) -> List[str]:
    """第 i 行等待。名单空或该行留空时，用默认等待。"""
    n = max(0, int(count))
    fallback = str(default_raw or "").strip() or "1"
    parts = _tokens(raw)
    if n <= 0:
        return []
    if not parts:
        return [fallback] * n
    if len(parts) == 1 and n > 1:
        parts = [parts[0]] * n
    out: List[str] = []
    for index in range(n):
        if index < len(parts) and str(parts[index]).strip():
            out.append(str(parts[index]).strip())
        else:
            out.append(fallback)
    return out


def wait_tenths(raw: Any, unit: Any, fallback_raw: Any) -> int:
    from utils.time_helpers import SetTimeFunction

    text = str(raw or "").strip() or str(fallback_raw or "").strip() or "1"
    try:
        value = float(text.replace("%", ""))
    except (TypeError, ValueError):
        try:
            value = float(str(fallback_raw or "1").strip() or "1")
        except (TypeError, ValueError):
            value = 1.0
    try:
        tenths = int(SetTimeFunction(value, unit or "秒"))
    except Exception:
        tenths = int(round(value * 10.0))
    return tenths if tenths > 0 else 1


def row_wait_tenths(ui, count: int) -> List[int]:
    time_w = getattr(ui, "textEdit_VoltageLadder_TIME", None)
    unit_w = getattr(ui, "comboBox_VoltageLadder_TIME", None)
    dwell_w = getattr(ui, "textEdit_DwellLadder", None)
    default_raw = (time_w.toPlainText().strip() if time_w is not None else "") or "1"
    unit = unit_w.currentText() if unit_w is not None else "秒"
    raw = dwell_w.toPlainText() if dwell_w is not None and hasattr(dwell_w, "toPlainText") else ""
    waits = pair_row_waits(raw, count, default_raw)
    return [wait_tenths(item, unit, default_raw) for item in waits]
