# -*- coding: utf-8 -*-
"""从当前桌面进程收集电源实测。试验中调用方不得走到这里。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from utils.supply_live_read import last_commanded_output, read_one_supply


def _status_devices() -> Dict[str, Dict[str, Any]]:
    path = Path(__file__).resolve().parent.parent / "status.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    rows = data.get("devices") if isinstance(data, dict) else None
    out = {}
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict) and row.get("name"):
                out[str(row["name"])] = row
    return out


def collect_supply_rows(mod: Any) -> List[Dict[str, Any]]:
    status = _status_devices()
    specs = [
        ("交流电源", "ac", str(getattr(mod, "_ac_current_brand", "") or ""), getattr(mod, "ac_controller", None)),
    ]
    for index in range(1, 5):
        specs.append(
            (
                "直流电源%d" % index,
                "dc",
                str(getattr(mod, "_dc%d_device_type" % index, "") or ""),
                getattr(mod, "dc%d_controller" % index, None),
            )
        )
    extra = getattr(mod, "_extra_dc_controllers", None)
    if isinstance(extra, dict):
        for slot, controller in extra.items():
            specs.append(
                (
                    "直流电源%s" % slot,
                    "dc",
                    str(getattr(mod, "_dc%s_device_type" % slot, "") or ""),
                    controller,
                )
            )
    rows = []
    for name, kind, brand, controller in specs:
        connected = bool(controller is not None and getattr(controller, "connected", False))
        saved = status.get(name) or {}
        measures = saved.get("measures") if isinstance(saved.get("measures"), dict) else {}
        rows.append(
            read_one_supply(
                name=name,
                kind=kind,
                brand=brand or str(saved.get("brand") or ""),
                connected=connected,
                handle=getattr(controller, "handle", None) if controller is not None else None,
                client=getattr(controller, "client", None) if controller is not None else None,
                last_output=last_commanded_output(measures),
            )
        )
    return rows


def experiment_running(mod: Any) -> bool:
    return str(getattr(mod, "strTestStatusFlag", "") or "") in ("运行", "暂停")
