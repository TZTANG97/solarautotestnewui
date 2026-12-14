# -*- coding: utf-8 -*-
"""过频降载 / 欠频升载：每行自己的电压、频率、驻留、起始功率。"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

LIST_COLUMN = "FREQ_LADDER_LIST_JSON"


def _token(token: str):
    parts = [part.strip() for part in str(token or "").replace("Hz", "").replace("hz", "").split("@")]
    freq = parts[0] if parts else ""
    dwell = parts[1] if len(parts) > 1 and parts[1] else None
    power = parts[2] if len(parts) > 2 and parts[2] else None
    return freq, dwell, power


def rows_from_legacy(volt: Any, text: Any, dwell: Any, unit: Any) -> List[Dict[str, Any]]:
    """共用电压 + 逗号/@ 串 + 共用驻留 → 每行一点。"""
    shared_volt = str(volt or "230").strip() or "230"
    shared_dwell = str(dwell or "60").strip() or "60"
    shared_unit = str(unit or "秒").strip() or "秒"
    rows: List[Dict[str, Any]] = []
    for tok in re.split(r"[,，\s]+", str(text or "").strip()):
        freq, dwell_s, power = _token(tok)
        if not freq:
            continue
        rows.append(
            {
                "enabled": True,
                "volt": shared_volt,
                "freq": freq,
                "dwell": str(dwell_s if dwell_s is not None else shared_dwell),
                "unit": "秒" if dwell_s is not None else shared_unit,
                "power": "" if power is None else str(power),
            }
        )
    return rows


def parse_freq_ladder_list(raw: Any) -> List[Dict[str, Any]]:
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
    rows: List[Dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        rows.append(
            {
                "enabled": item.get("enabled") is not False,
                "volt": str(item.get("volt") or "230").strip() or "230",
                "freq": str(item.get("freq") or "").strip(),
                "dwell": str(item.get("dwell") or "60").strip() or "60",
                "unit": str(item.get("unit") or "秒").strip() or "秒",
                "power": str(item.get("power") or "").strip(),
            }
        )
    return rows


def dump_freq_ladder_list(rows: Optional[List[Dict[str, Any]]]) -> str:
    return json.dumps(list(rows or []), ensure_ascii=False)


def legacy_ladder_text(rows: Optional[List[Dict[str, Any]]]) -> str:
    """写回旧的频率@驻留@功率串，给存盘列和未升级的读取用。"""
    parts: List[str] = []
    for row in rows or []:
        if row.get("enabled") is False:
            continue
        freq = str(row.get("freq") or "").strip()
        if not freq:
            continue
        dwell = str(row.get("dwell") or "").strip()
        power = str(row.get("power") or "").strip()
        if power:
            parts.append("%s@%s@%s" % (freq, dwell, power))
        elif dwell:
            parts.append("%s@%s" % (freq, dwell))
        else:
            parts.append(freq)
    return ",".join(parts)


def list_is_filled(raw: Any) -> bool:
    return any(str(row.get("freq") or "").strip() for row in parse_freq_ladder_list(raw))


def ensure_freq_ladder_list(widgets: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """已有行就保留。空的时候用共用电压和旧频率串展开，开测页只显示这一张表。"""
    out = dict(widgets or {})
    if list_is_filled(out.get(LIST_COLUMN)):
        if not isinstance(out.get(LIST_COLUMN), str):
            out[LIST_COLUMN] = dump_freq_ladder_list(parse_freq_ladder_list(out.get(LIST_COLUMN)))
        return out
    rows = rows_from_legacy(
        out.get("textEdit_FrequencyLadder_VOLT"),
        out.get("textEdit_FrequencyLadder"),
        out.get("textEdit_FrequencyLadder_TIME"),
        out.get("comboBox_FrequencyLadder_TIME"),
    )
    out[LIST_COLUMN] = dump_freq_ladder_list(rows)
    return out


def sync_hidden_ladder_fields(ui: Any) -> None:
    """表格改了之后，把旧的频率串、共用电压、共用驻留写成第一行能代表的值。"""
    widget = getattr(ui, LIST_COLUMN, None)
    if widget is None or not hasattr(widget, "toPlainText"):
        return
    rows = [row for row in parse_freq_ladder_list(widget.toPlainText()) if row.get("enabled") is not False]
    ladder = getattr(ui, "textEdit_FrequencyLadder", None)
    if ladder is not None and hasattr(ladder, "setPlainText"):
        ladder.setPlainText(legacy_ladder_text(rows))
    if not rows:
        return
    volt = getattr(ui, "textEdit_FrequencyLadder_VOLT", None)
    if volt is not None and hasattr(volt, "setPlainText"):
        volt.setPlainText(str(rows[0].get("volt") or "230"))
    dwell = getattr(ui, "textEdit_FrequencyLadder_TIME", None)
    if dwell is not None and hasattr(dwell, "setPlainText"):
        dwell.setPlainText(str(rows[0].get("dwell") or "60"))
    unit = getattr(ui, "comboBox_FrequencyLadder_TIME", None)
    if unit is not None and hasattr(unit, "setCurrentText"):
        unit.setCurrentText(str(rows[0].get("unit") or "秒"))


def restore_freq_ladder_list(ui: Any, config_dict: Any) -> None:
    """打开设定：有表就用表；旧文件没有这一列时，用刚读入的频率串展开。"""
    widget = getattr(ui, LIST_COLUMN, None)
    if widget is None or not hasattr(widget, "setPlainText"):
        return
    raw = config_dict.get(LIST_COLUMN) if isinstance(config_dict, dict) else None
    if raw not in (None, "") and list_is_filled(raw):
        widget.setPlainText(str(raw))
        return
    rows = rows_from_legacy(
        _plain(ui, "textEdit_FrequencyLadder_VOLT") or "230",
        _plain(ui, "textEdit_FrequencyLadder"),
        _plain(ui, "textEdit_FrequencyLadder_TIME") or "60",
        _combo(ui, "comboBox_FrequencyLadder_TIME"),
    )
    widget.setPlainText(dump_freq_ladder_list(rows))


def append_freq_ladder_column(headers: List[str], values: List[Any], ui: Any) -> None:
    """名单列加在表尾，不挪前面的下标。"""
    widget = getattr(ui, LIST_COLUMN, None)
    raw = widget.toPlainText() if widget is not None and hasattr(widget, "toPlainText") else ""
    if LIST_COLUMN in headers:
        index = headers.index(LIST_COLUMN)
        while len(values) <= index:
            values.append("")
        values[index] = raw
        return
    headers.append(LIST_COLUMN)
    values.append(raw)


def _plain(ui: Any, name: str) -> str:
    widget = getattr(ui, name, None)
    if widget is None or not hasattr(widget, "toPlainText"):
        return ""
    return str(widget.toPlainText() or "").strip()


def _combo(ui: Any, name: str) -> str:
    widget = getattr(ui, name, None)
    if widget is None or not hasattr(widget, "currentText"):
        return "秒"
    return str(widget.currentText() or "秒").strip() or "秒"
