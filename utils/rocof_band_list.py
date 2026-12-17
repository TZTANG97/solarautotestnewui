# -*- coding: utf-8 -*-
"""ROCOF 扫频段列表：界面 JSON，下发仍写回 S3–S8 卡片控件。"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence

ROCOF_BAND_LIST_KEY = "ROCOF_BAND_LIST_JSON"
ROCOF_SLOT_STEPS = tuple(range(3, 9))
_UNITS = ("秒", "分钟", "小时")

DEFAULT_ROCOF_BAND_ROWS: List[Dict[str, Any]] = [
    {"enabled": True, "start": "50", "end": "52", "rate": "2", "dwell": "2", "unit": "秒"},
    {"enabled": True, "start": "50", "end": "48", "rate": "2", "dwell": "2", "unit": "秒"},
    {"enabled": True, "start": "50", "end": "52", "rate": "1", "dwell": "2", "unit": "秒"},
    {"enabled": True, "start": "50", "end": "48", "rate": "1", "dwell": "2", "unit": "秒"},
]


def _truthy(value: Any, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() not in ("", "0", "false", "no", "off")
    return bool(value)


def _norm_unit(raw: Any) -> str:
    text = str(raw or "").strip() or "秒"
    low = text.lower()
    if text in _UNITS:
        return text
    if low in ("s", "sec", "second", "seconds"):
        return "秒"
    if low in ("min", "m", "minute", "minutes"):
        return "分钟"
    if low in ("h", "hr", "hour", "hours"):
        return "小时"
    return "秒"


def has_rocof_band_list(widgets: Optional[Dict[str, Any]]) -> bool:
    """widgets 里是否显式带了列表键（含空数组）。缺键才回落旧卡片。"""
    src = widgets if isinstance(widgets, dict) else {}
    return ROCOF_BAND_LIST_KEY in src


def parse_rocof_band_list(raw: Any) -> List[Dict[str, Any]]:
    if isinstance(raw, list):
        data = raw
    else:
        text = str(raw or "").strip()
        if not text or text == "[]":
            return []
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return []
    if not isinstance(data, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        start = str(item.get("start", "") or "").strip()
        end = str(item.get("end", "") or "").strip()
        rate = str(item.get("rate", "") or "").strip()
        dwell = str(item.get("dwell", "") or "").strip()
        if not start and not end and not rate:
            continue
        out.append(
            {
                "enabled": _truthy(item.get("enabled", True), True),
                "start": start or "50",
                "end": end or start or "50",
                "rate": rate or "1",
                "dwell": dwell or "2",
                "unit": _norm_unit(item.get("unit")),
            }
        )
        if len(out) >= 6:
            break
    return out


def dump_rocof_band_list(rows: Optional[Sequence[Dict[str, Any]]]) -> str:
    return json.dumps(parse_rocof_band_list(list(rows or [])), ensure_ascii=False)


def enabled_rocof_band_rows(raw: Any) -> List[Dict[str, Any]]:
    return [row for row in parse_rocof_band_list(raw) if row.get("enabled", True)]


def rows_from_legacy_slots(widgets: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从 S3–S8 卡片拼列表。勾选且有起点的才进表。"""
    src = widgets if isinstance(widgets, dict) else {}
    rows: List[Dict[str, Any]] = []
    for step in ROCOF_SLOT_STEPS:
        checked = _truthy(src.get("checkBox_S%d" % step), step <= 6)
        start = str(src.get("textEdit_S%d_freq_start_rocof" % step) or "").strip()
        end = str(src.get("textEdit_S%d_freq_end_rocof" % step) or "").strip()
        rate = str(src.get("textEdit_S%d_rocof_hz_s_rocof" % step) or "").strip()
        if not checked and not start and not end and not rate:
            continue
        if not start and not end and not rate:
            continue
        rows.append(
            {
                "enabled": checked,
                "start": start or "50",
                "end": end or start or "50",
                "rate": rate or "1",
                "dwell": str(src.get("textEdit_S%d_test_duration_rocof" % step) or "").strip() or "2",
                "unit": _norm_unit(src.get("comboBox_S%d_test_time_unit_rocof" % step)),
            }
        )
    return rows


def _set_plain_dict(out: Dict[str, Any], name: str, value: Any) -> None:
    out[name] = "" if value is None else str(value)


def _set_check_dict(out: Dict[str, Any], name: str, on: bool) -> None:
    out[name] = bool(on)


def sync_rocof_rows_to_widgets(
    widgets: Optional[Dict[str, Any]],
    rows: Optional[Sequence[Dict[str, Any]]],
) -> Dict[str, Any]:
    """列表行写回 S3–S8。超过 6 行截断；空槽取消勾选并清空频率/变化率。"""
    out = dict(widgets or {})
    parsed = parse_rocof_band_list(list(rows or []))
    out[ROCOF_BAND_LIST_KEY] = dump_rocof_band_list(parsed)
    for index, step in enumerate(ROCOF_SLOT_STEPS):
        row = parsed[index] if index < len(parsed) else None
        active = bool(row and row.get("enabled", True) and str(row.get("start") or "").strip())
        _set_check_dict(out, "checkBox_S%d" % step, active)
        if active and row is not None:
            _set_plain_dict(out, "textEdit_S%d_freq_start_rocof" % step, row["start"])
            _set_plain_dict(out, "textEdit_S%d_freq_end_rocof" % step, row["end"])
            _set_plain_dict(out, "textEdit_S%d_rocof_hz_s_rocof" % step, row["rate"])
            _set_plain_dict(out, "textEdit_S%d_test_duration_rocof" % step, row["dwell"])
            out["comboBox_S%d_test_time_unit_rocof" % step] = _norm_unit(row.get("unit"))
        else:
            _set_plain_dict(out, "textEdit_S%d_freq_start_rocof" % step, "")
            _set_plain_dict(out, "textEdit_S%d_freq_end_rocof" % step, "")
            _set_plain_dict(out, "textEdit_S%d_rocof_hz_s_rocof" % step, "")
            _set_plain_dict(out, "textEdit_S%d_test_duration_rocof" % step, "2")
            out["comboBox_S%d_test_time_unit_rocof" % step] = "秒"
    return out


def expand_rocof_list_into_widgets(widgets: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """显式列表（含 []）写回卡片；缺键才从卡片补一份 JSON。"""
    src = dict(widgets or {})
    if has_rocof_band_list(src):
        return sync_rocof_rows_to_widgets(src, parse_rocof_band_list(src.get(ROCOF_BAND_LIST_KEY)))
    legacy = rows_from_legacy_slots(src)
    if legacy:
        src[ROCOF_BAND_LIST_KEY] = dump_rocof_band_list(legacy)
    return src


def sync_rocof_rows_to_ui(ui: Any, rows: Optional[Sequence[Dict[str, Any]]]) -> None:
    """对话框上把列表写回隐藏卡片。"""
    mapped = sync_rocof_rows_to_widgets({}, rows)
    for step in ROCOF_SLOT_STEPS:
        cb = getattr(ui, "checkBox_S%d" % step, None)
        if cb is not None and hasattr(cb, "setChecked"):
            cb.setChecked(bool(mapped.get("checkBox_S%d" % step)))
        for key, attr in (
            ("textEdit_S%d_freq_start_rocof", "textEdit_S%d_freq_start_rocof"),
            ("textEdit_S%d_freq_end_rocof", "textEdit_S%d_freq_end_rocof"),
            ("textEdit_S%d_rocof_hz_s_rocof", "textEdit_S%d_rocof_hz_s_rocof"),
            ("textEdit_S%d_test_duration_rocof", "textEdit_S%d_test_duration_rocof"),
        ):
            widget = getattr(ui, key % step, None)
            if widget is not None and hasattr(widget, "setPlainText"):
                widget.setPlainText(str(mapped.get(attr % step) or ""))
        combo = getattr(ui, "comboBox_S%d_test_time_unit_rocof" % step, None)
        if combo is not None and hasattr(combo, "setCurrentText"):
            combo.setCurrentText(str(mapped.get("comboBox_S%d_test_time_unit_rocof" % step) or "秒"))
    hidden = getattr(ui, ROCOF_BAND_LIST_KEY, None)
    if hidden is not None and hasattr(hidden, "setPlainText"):
        hidden.setPlainText(str(mapped.get(ROCOF_BAND_LIST_KEY) or "[]"))
