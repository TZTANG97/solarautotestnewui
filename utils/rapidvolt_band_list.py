# -*- coding: utf-8 -*-
"""快速电压变化阶跃列表：界面 JSON，下发仍写回 S3–S8 卡片控件。"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence

RAPIDVOLT_BAND_LIST_KEY = "RAPIDVOLT_BAND_LIST_JSON"
RAPIDVOLT_SLOT_STEPS = tuple(range(3, 9))
_UNITS = ("秒", "分钟", "小时")

DEFAULT_RAPIDVOLT_BAND_ROWS: List[Dict[str, Any]] = [
    {
        "enabled": True,
        "start": "230",
        "end": "207",
        "pre": "1",
        "pre_unit": "秒",
        "post": "3",
        "post_unit": "秒",
        "return_start": True,
    },
    {
        "enabled": True,
        "start": "230",
        "end": "253",
        "pre": "1",
        "pre_unit": "秒",
        "post": "3",
        "post_unit": "秒",
        "return_start": True,
    },
    {
        "enabled": True,
        "start": "230",
        "end": "184",
        "pre": "1",
        "pre_unit": "秒",
        "post": "3",
        "post_unit": "秒",
        "return_start": True,
    },
    {
        "enabled": True,
        "start": "230",
        "end": "276",
        "pre": "1",
        "pre_unit": "秒",
        "post": "3",
        "post_unit": "秒",
        "return_start": True,
    },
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


def has_rapidvolt_band_list(widgets: Optional[Dict[str, Any]]) -> bool:
    src = widgets if isinstance(widgets, dict) else {}
    return RAPIDVOLT_BAND_LIST_KEY in src


def parse_rapidvolt_band_list(raw: Any) -> List[Dict[str, Any]]:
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
        if not start and not end:
            continue
        out.append(
            {
                "enabled": _truthy(item.get("enabled", True), True),
                "start": start or "230",
                "end": end or start or "230",
                "pre": str(item.get("pre", "") or "").strip() or "1",
                "pre_unit": _norm_unit(item.get("pre_unit")),
                "post": str(item.get("post", "") or "").strip() or "3",
                "post_unit": _norm_unit(item.get("post_unit")),
                "return_start": _truthy(item.get("return_start", True), True),
            }
        )
        if len(out) >= 6:
            break
    return out


def dump_rapidvolt_band_list(rows: Optional[Sequence[Dict[str, Any]]]) -> str:
    return json.dumps(parse_rapidvolt_band_list(list(rows or [])), ensure_ascii=False)


def rows_from_legacy_slots(widgets: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    src = widgets if isinstance(widgets, dict) else {}
    rows: List[Dict[str, Any]] = []
    for step in RAPIDVOLT_SLOT_STEPS:
        checked = _truthy(src.get("checkBox_S%d" % step), step <= 6)
        start = str(src.get("textEdit_S%d_volt_start_rvc" % step) or "").strip()
        end = str(src.get("textEdit_S%d_volt_end_rvc" % step) or "").strip()
        if not checked and not start and not end:
            continue
        if not start and not end:
            continue
        rows.append(
            {
                "enabled": checked,
                "start": start or "230",
                "end": end or start or "230",
                "pre": str(src.get("textEdit_S%d_pre_hold_rvc" % step) or "").strip() or "1",
                "pre_unit": _norm_unit(src.get("comboBox_S%d_pre_hold_unit_rvc" % step)),
                "post": str(src.get("textEdit_S%d_post_hold_rvc" % step) or "").strip() or "3",
                "post_unit": _norm_unit(src.get("comboBox_S%d_post_hold_unit_rvc" % step)),
                "return_start": _truthy(src.get("checkBox_S%d_return_rvc" % step), True),
            }
        )
    return rows


def slot_widgets_from_ui(ui: Any) -> Dict[str, Any]:
    """从对话框控件读出 S3–S8 隐藏卡片，供 CSV Open / 无列表键交接反推。"""
    out: Dict[str, Any] = {}
    for step in RAPIDVOLT_SLOT_STEPS:
        cb = getattr(ui, "checkBox_S%d" % step, None)
        if cb is not None and hasattr(cb, "isChecked"):
            out["checkBox_S%d" % step] = bool(cb.isChecked())
        ret = getattr(ui, "checkBox_S%d_return_rvc" % step, None)
        if ret is not None and hasattr(ret, "isChecked"):
            out["checkBox_S%d_return_rvc" % step] = bool(ret.isChecked())
        for key in (
            "textEdit_S%d_volt_start_rvc",
            "textEdit_S%d_volt_end_rvc",
            "textEdit_S%d_pre_hold_rvc",
            "textEdit_S%d_post_hold_rvc",
        ):
            widget = getattr(ui, key % step, None)
            if widget is not None and hasattr(widget, "toPlainText"):
                out[key % step] = widget.toPlainText()
        for key in (
            "comboBox_S%d_pre_hold_unit_rvc",
            "comboBox_S%d_post_hold_unit_rvc",
        ):
            combo = getattr(ui, key % step, None)
            if combo is not None and hasattr(combo, "currentText"):
                out[key % step] = combo.currentText()
    return out


def rows_from_ui(ui: Any) -> List[Dict[str, Any]]:
    return rows_from_legacy_slots(slot_widgets_from_ui(ui))


def refresh_rapidvolt_band_list_from_slots(ui: Any) -> List[Dict[str, Any]]:
    """CSV/槽位写完后，用当前卡片重建可见列表与隐藏 JSON。"""
    rows = rows_from_ui(ui)
    band = getattr(ui, "rapidvoltBandList", None)
    if band is not None and hasattr(band, "set_rows"):
        # set_rows → rows_changed → install 里的 _sync_slots 写回隐藏 JSON/卡片
        band.set_rows(rows)
    else:
        sync_rapidvolt_rows_to_ui(ui, rows)
    return rows


def sync_rapidvolt_rows_to_widgets(
    widgets: Optional[Dict[str, Any]],
    rows: Optional[Sequence[Dict[str, Any]]],
) -> Dict[str, Any]:
    out = dict(widgets or {})
    parsed = parse_rapidvolt_band_list(list(rows or []))
    out[RAPIDVOLT_BAND_LIST_KEY] = dump_rapidvolt_band_list(parsed)
    for index, step in enumerate(RAPIDVOLT_SLOT_STEPS):
        row = parsed[index] if index < len(parsed) else None
        has_vals = bool(
            row and (str(row.get("start") or "").strip() or str(row.get("end") or "").strip())
        )
        # 禁用行仍保留电压/保持，避免 CSV 只存槽位时「关启用」后 Open 把行吞掉。
        out["checkBox_S%d" % step] = bool(has_vals and row.get("enabled", True))
        if has_vals and row is not None:
            out["textEdit_S%d_volt_start_rvc" % step] = row["start"]
            out["textEdit_S%d_volt_end_rvc" % step] = row["end"]
            out["textEdit_S%d_pre_hold_rvc" % step] = row["pre"]
            out["comboBox_S%d_pre_hold_unit_rvc" % step] = row["pre_unit"]
            out["textEdit_S%d_post_hold_rvc" % step] = row["post"]
            out["comboBox_S%d_post_hold_unit_rvc" % step] = row["post_unit"]
            out["checkBox_S%d_return_rvc" % step] = bool(row.get("return_start", True))
        else:
            out["textEdit_S%d_volt_start_rvc" % step] = ""
            out["textEdit_S%d_volt_end_rvc" % step] = ""
            out["textEdit_S%d_pre_hold_rvc" % step] = "1"
            out["comboBox_S%d_pre_hold_unit_rvc" % step] = "秒"
            out["textEdit_S%d_post_hold_rvc" % step] = "3"
            out["comboBox_S%d_post_hold_unit_rvc" % step] = "秒"
            out["checkBox_S%d_return_rvc" % step] = True
    return out


def expand_rapidvolt_list_into_widgets(widgets: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    src = dict(widgets or {})
    if has_rapidvolt_band_list(src):
        return sync_rapidvolt_rows_to_widgets(src, parse_rapidvolt_band_list(src.get(RAPIDVOLT_BAND_LIST_KEY)))
    legacy = rows_from_legacy_slots(src)
    if legacy:
        src[RAPIDVOLT_BAND_LIST_KEY] = dump_rapidvolt_band_list(legacy)
    return src


def sync_rapidvolt_rows_to_ui(ui: Any, rows: Optional[Sequence[Dict[str, Any]]]) -> None:
    mapped = sync_rapidvolt_rows_to_widgets({}, rows)
    for step in RAPIDVOLT_SLOT_STEPS:
        cb = getattr(ui, "checkBox_S%d" % step, None)
        if cb is not None and hasattr(cb, "setChecked"):
            cb.setChecked(bool(mapped.get("checkBox_S%d" % step)))
        ret = getattr(ui, "checkBox_S%d_return_rvc" % step, None)
        if ret is not None and hasattr(ret, "setChecked"):
            ret.setChecked(bool(mapped.get("checkBox_S%d_return_rvc" % step)))
        for key in (
            "textEdit_S%d_volt_start_rvc",
            "textEdit_S%d_volt_end_rvc",
            "textEdit_S%d_pre_hold_rvc",
            "textEdit_S%d_post_hold_rvc",
        ):
            widget = getattr(ui, key % step, None)
            if widget is not None and hasattr(widget, "setPlainText"):
                widget.setPlainText(str(mapped.get(key % step) or ""))
        for key in (
            "comboBox_S%d_pre_hold_unit_rvc",
            "comboBox_S%d_post_hold_unit_rvc",
        ):
            combo = getattr(ui, key % step, None)
            if combo is not None and hasattr(combo, "setCurrentText"):
                combo.setCurrentText(str(mapped.get(key % step) or "秒"))
    hidden = getattr(ui, RAPIDVOLT_BAND_LIST_KEY, None)
    if hidden is not None and hasattr(hidden, "setPlainText"):
        hidden.setPlainText(str(mapped.get(RAPIDVOLT_BAND_LIST_KEY) or "[]"))
