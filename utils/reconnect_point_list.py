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
