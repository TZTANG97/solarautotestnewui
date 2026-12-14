# -*- coding: utf-8 -*-
"""重联点列表：JSON 与五个旧槽位互转。"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


def parse_reconnect_list(raw: Any) -> List[Dict[str, Any]]:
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
        volt = str(item.get("volt", "") or "").strip()
        freq = str(item.get("freq", "") or "").strip()
        dwell = str(item.get("dwell", "") or "").strip()
        if not volt and not freq:
            continue
        out.append(
            {
                "enabled": bool(item.get("enabled", True)),
                "note": str(item.get("note", "") or ""),
                "volt": volt or "230",
                "freq": freq or "50",
                "dwell": dwell or "0",
                "unit": str(item.get("unit") or "秒"),
            }
        )
    return out


def dump_reconnect_list(rows: Optional[List[Dict[str, Any]]]) -> str:
    return json.dumps(parse_reconnect_list(rows or []), ensure_ascii=False)


def enabled_reconnect_rows(raw: Any) -> List[Dict[str, Any]]:
    return [row for row in parse_reconnect_list(raw) if row.get("enabled", True)]


def _slot_checked(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in ("", "0", "false", "no", "off")
    return bool(value)


def legacy_slot_rows(widgets: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """五个旧槽里勾选的点。页面不再显示这些槽，只在列表为空时用来填表。"""
    src = widgets if isinstance(widgets, dict) else {}
    rows: List[Dict[str, Any]] = []
    for step_no in range(3, 8):
        key = "checkBox_S%d" % step_no
        if key in src and not _slot_checked(src.get(key)):
            continue
        if key not in src:
            continue
        volt = str(src.get("textEdit_S%d_AC_VOLT" % step_no) or "").strip() or "230"
        freq = str(src.get("textEdit_S%d_AC_FR" % step_no) or "").strip() or "50"
        dwell = str(src.get("textEdit_S%d_TIME" % step_no) or "").strip() or "2.5"
        unit = str(src.get("comboBox_S%d_TIME" % step_no) or "").strip() or "秒"
        rows.append(
            {
                "enabled": True,
                "note": "",
                "volt": volt,
                "freq": freq,
                "dwell": dwell,
                "unit": unit,
            }
        )
    return rows


def ensure_reconnect_list(widgets: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """列表已有行就不动。空列表时用五个旧槽补上，避免选标准后页面是空的。"""
    out = dict(widgets or {})
    if parse_reconnect_list(out.get("RECONNECT_POINT_LIST_JSON")):
        return out
    rows = legacy_slot_rows(out)
    if rows:
        out["RECONNECT_POINT_LIST_JSON"] = dump_reconnect_list(rows)
    else:
        out.setdefault("RECONNECT_POINT_LIST_JSON", "[]")
    return out
