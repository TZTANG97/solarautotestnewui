# -*- coding: utf-8 -*-
"""采集台架仪器快照，随 Agent 心跳上报 IOT（不占 python_id）。

只上报 status.json 里「真正连通过」的仪（有 resource，且当前 connected
或曾有 last_connected）。软件输入框里随手填的 IP 不得冒充在线。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_cache: List[Dict[str, Any]] = []
_cache_at: float = 0.0
_identity_ctx: Dict[str, str] = {"host_name": "", "machine_id": "", "python_id": ""}


def set_identity(*, host_name: str = "", machine_id: str = "", python_id: str = "") -> None:
    if host_name:
        _identity_ctx["host_name"] = str(host_name).strip()
    if machine_id:
        _identity_ctx["machine_id"] = str(machine_id).strip()
    if python_id:
        _identity_ctx["python_id"] = str(python_id).strip()

# 首页 status.json 设备名 → (kind, slot)
_STATUS_NAME_MAP: Dict[str, Tuple[str, str]] = {
    "交流电源": ("ac", "ac"),
    "直流电源1": ("dc", "dc1"),
    "直流电源2": ("dc", "dc2"),
    "直流电源3": ("dc", "dc3"),
    "直流电源4": ("dc", "dc4"),
    "WT3000": ("wt", "wt"),
    "DL850": ("scope", "scope"),
    "DEWETRON": ("dew", "dew"),
}


def parse_scpi_idn(idn: str) -> Tuple[str, str, str]:
    """*IDN? → (brand, model, serial)。"""
    text = (idn or "").strip()
    if not text or text.startswith("未响应"):
        return "", "", ""
    parts = [p.strip() for p in text.split(",")]
    brand = parts[0] if parts else ""
    model = parts[1] if len(parts) > 1 else ""
    serial = parts[2] if len(parts) > 2 else ""
    return brand[:64], model[:128], serial[:64]


def _parse_host_port(resource: str) -> Tuple[str, Optional[int]]:
    text = (resource or "").strip()
    if not text:
        return "", None
    try:
        from utils.device_discovery import parse_host_port

        host, port = parse_host_port(text)
        return (host or ""), port
    except Exception:
        if ":" in text:
            host, _, port_s = text.rpartition(":")
            host = host.strip()
            try:
                return host, int(port_s.strip())
            except ValueError:
                return host, None
        return text, None


def _load_status_devices(status_json_path: Optional[str]) -> List[Dict[str, Any]]:
    path = (status_json_path or "").strip()
    if not path:
        return []
    p = Path(path)
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []
    rows = data.get("devices") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    return [r for r in rows if isinstance(r, dict)]


def _status_row_to_item(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """仅：有地址，且当前已连接或曾经连成功过。"""
    from utils.instrument_identity import infer_brand, infer_serial

    name = str(row.get("name") or "").strip()
    resource = str(row.get("resource") or "").strip()
    if not resource or resource in ("未配置", "-"):
        return None
    # 残缺 IP（192.1 / 192.10）不上报
    host, _port = _parse_host_port(resource)
    if host and host.replace(".", "").isdigit():
        if len(host.split(".")) != 4:
            return None
    connected_now = bool(row.get("connected"))
    ever_connected = bool(str(row.get("last_connected") or "").strip()) or connected_now
    if not ever_connected:
        # 只有地址残留、从未成功连接 → 不上报（避免输入框 IP 冒充在线）
        return None

    kind, slot = _STATUS_NAME_MAP.get(name, ("unknown", ""))
    host, port = _parse_host_port(resource)
    brand = str(row.get("brand") or "").strip()
    model = str(row.get("model") or "").strip()
    idn = str(row.get("idn") or "").strip()
    if idn and (not brand or not model or model in ("交流源", "直流源", "功率分析仪", "示波器")):
        b, m, _s = parse_scpi_idn(idn)
        brand = brand or b
        if m:
            model = m
    brand = infer_brand(kind=kind, resource=resource, brand=brand, idn=idn, model=model)
    serial = infer_serial(
        kind=kind,
        resource=resource,
        serial=str(row.get("serial") or ""),
        idn=idn,
        slot=slot,
        host_name=str(_identity_ctx.get("host_name") or ""),
        machine_id=str(_identity_ctx.get("machine_id") or ""),
        python_id=str(_identity_ctx.get("python_id") or ""),
    )

    item: Dict[str, Any] = {
        "kind": kind,
        "slot": slot,
        "resource": resource,
        "host": host,
        "port": port,
        "brand": brand,
        "model": model,
        "serial": serial,
        "idn": idn,
        # 以软件真实连接态为准：未连成功绝不为 online
        "online": connected_now,
        "connected": connected_now,
        "source": "agent_status",
        "name": name,
    }
    widgets = row.get("widgets")
    if isinstance(widgets, dict) and widgets:
        item["widgets"] = dict(widgets)
    # 实时/设定量测（交流 V/Hz、直流 Vmp 等），由 GUI 写入 status.json
    measures = row.get("measures") if isinstance(row.get("measures"), dict) else {}
    voltage = row.get("voltage") if row.get("voltage") not in (None, "") else measures.get("voltage") or measures.get("vmp")
    frequency = row.get("frequency") if row.get("frequency") not in (None, "") else measures.get("frequency")
    current = row.get("current") if row.get("current") not in (None, "") else measures.get("current") or measures.get("imp")
    if voltage not in (None, ""):
        item["voltage"] = str(voltage).strip()[:32]
    if frequency not in (None, ""):
        item["frequency"] = str(frequency).strip()[:32]
    if current not in (None, ""):
        item["current"] = str(current).strip()[:32]
    keep_meas = {}
    for mk, mv in (measures or {}).items():
        if mv in (None, ""):
            continue
        keep_meas[str(mk)[:32]] = str(mv).strip()[:64]
    if voltage not in (None, "") and "voltage" not in keep_meas:
        keep_meas["voltage"] = str(voltage).strip()[:64]
    if frequency not in (None, "") and "frequency" not in keep_meas:
        keep_meas["frequency"] = str(frequency).strip()[:64]
    if current not in (None, "") and "current" not in keep_meas:
        keep_meas["current"] = str(current).strip()[:64]
    if keep_meas:
        item["measures"] = keep_meas
    return item


def _sim_bench_instruments() -> List[Dict[str, Any]]:
    """无真机模拟工况机：上报已连接 AC+DC，满足 IOT 开测门禁。"""
    return [
        {
            "kind": "ac",
            "slot": "ac",
            "resource": "TCPIP0::127.0.0.1::5025::SOCKET",
            "host": "127.0.0.1",
            "port": 5025,
            "brand": "CHROMA",
            "model": "SIM-AC",
            "serial": "SIM-AC-01",
            "name": "交流电源",
            "online": True,
            "connected": True,
            "source": "sim_bench",
        },
        {
            "kind": "dc",
            "slot": "dc1",
            "resource": "TCPIP0::127.0.0.1::5026::SOCKET",
            "host": "127.0.0.1",
            "port": 5026,
            "brand": "CHROMA",
            "model": "SIM-DC",
            "serial": "SIM-DC-01",
            "name": "直流电源1",
            "online": True,
            "connected": True,
            "source": "sim_bench",
        },
    ]


def _sim_instruments_enabled() -> bool:
    import os

    mode = (os.environ.get("SOLAR_AGENT_EXECUTION_MODE") or "").strip().lower()
    if mode in ("sim", "sim_bench", "simulate"):
        return True
    flag = (os.environ.get("SOLAR_AGENT_SIM_INSTRUMENTS") or "").strip().lower()
    return flag in ("1", "true", "yes", "on")


def collect_instruments_snapshot(
    *,
    status_json_path: Optional[str] = None,
    min_interval_sec: float = 0.0,
    force: bool = False,
) -> List[Dict[str, Any]]:
    """
    只读 status.json 已连/曾连设备。每次心跳都重读，台架卡片跟当前输出走。
    禁止再用「输入框字段记忆 / 仅 TCP 通」冒充在线。
    """
    global _cache, _cache_at
    if _sim_instruments_enabled():
        return _sim_bench_instruments()

    now = time.time()
    if not force and _cache and (now - _cache_at) < float(min_interval_sec):
        return list(_cache)

    out: List[Dict[str, Any]] = []
    try:
        for row in _load_status_devices(status_json_path):
            item = _status_row_to_item(row)
            if item:
                out.append(item)
    except Exception as exc:
        logger.debug("collect instruments failed: %s", exc)
        return list(_cache)

    prev_sig = getattr(collect_instruments_snapshot, "_prefs_sig", "")
    _cache = out
    _cache_at = now
    # 槽位连接信息变化时写入工控机参数记忆（本地 + 异步上报）
    try:
        if out:
            slim = []
            for item in out:
                if not isinstance(item, dict):
                    continue
                slim.append(
                    {
                        "kind": item.get("kind"),
                        "slot": item.get("slot"),
                        "brand": item.get("brand") or "",
                        "resource": item.get("resource") or "",
                        "host": item.get("host") or "",
                        "port": item.get("port"),
                        "model": item.get("model") or "",
                        "widgets": item.get("widgets")
                        if isinstance(item.get("widgets"), dict)
                        else {},
                    }
                )
            import json as _json

            sig = _json.dumps(slim, ensure_ascii=False, sort_keys=True)
            if slim and sig != prev_sig:
                from utils.iot_bench_prefs import update_and_push

                update_and_push({"instruments": slim, "source": "desktop"})
                collect_instruments_snapshot._prefs_sig = sig  # type: ignore[attr-defined]
    except Exception as exc:
        logger.debug("persist instruments prefs skipped: %s", exc)
    return list(out)
