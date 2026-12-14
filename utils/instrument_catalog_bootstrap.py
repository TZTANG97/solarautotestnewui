# -*- coding: utf-8 -*-
"""
按已连接的那一台，向 IOT 拉命令库和配置档。

开软件时不拉全部型号。连上交流、直流、功率计或 DEW 之后，只更新这一台。
拉成功的写进 config_files/pulled_device_config.json。下次没网先读这份。
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)


def _load_agent_cfg(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[1]
    cfg_path = root / "config" / "solar_agent.json"
    if not cfg_path.is_file():
        return {}
    try:
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("读取 solar_agent.json 失败", exc_info=True)
        return {}


def build_client_from_cfg(cfg: Optional[Dict[str, Any]] = None, *, repo_root: Optional[Path] = None):
    data = dict(cfg or _load_agent_cfg(repo_root))
    base = str(data.get("iot_base") or data.get("iotBase") or "").strip().rstrip("/")
    token = str(data.get("agent_token") or data.get("agentToken") or "").strip()
    if not base or not token:
        return None
    pythonid = str(data.get("pythonid") or data.get("pythonId") or "").strip() or None
    try:
        from agent.client import IotSolarClient

        return IotSolarClient(base, token, pythonid=pythonid)
    except Exception:
        logger.debug("构建 IotSolarClient 失败", exc_info=True)
        return None


def apply_all_instrument_catalogs(client: Any) -> Dict[str, Any]:
    """用已有 client 拉四类目录；返回摘要。"""
    summary: Dict[str, Any] = {}
    try:
        from utils.wt_measure_catalog_sync import apply_wt_measure_catalog_from_client

        summary["wt"] = apply_wt_measure_catalog_from_client(client)
    except Exception:
        logger.debug("WT 命令库同步失败", exc_info=True)
        summary["wt"] = {}
    try:
        from utils.ac_source_catalog_sync import apply_ac_source_catalog_from_client

        ac_n = 0
        for fam in ("61800", "AC_GENERIC"):
            ac_n += apply_ac_source_catalog_from_client(client, family=fam)
        summary["ac"] = ac_n
    except Exception:
        logger.debug("AC 命令库同步失败", exc_info=True)
        summary["ac"] = 0
    try:
        from utils.dc_source_catalog_sync import (
            DC_CATALOG_BRANDS,
            apply_dc_source_catalog_from_client,
        )

        dc_loaded = {}
        for firm in DC_CATALOG_BRANDS:
            n = apply_dc_source_catalog_from_client(client, firm)
            if n:
                dc_loaded[firm] = n
        summary["dc"] = dc_loaded
    except Exception:
        logger.debug("DC 命令库同步失败", exc_info=True)
        summary["dc"] = {}
    try:
        from utils.dew_catalog_sync import apply_dew_catalog_from_client

        summary["dew"] = apply_dew_catalog_from_client(client)
    except Exception:
        logger.debug("DEW 命令库同步失败", exc_info=True)
        summary["dew"] = 0
    return summary


def refresh_command_list_dc() -> Dict[str, list]:
    """现读 get_dc_mode_preamble，供 SCPITestWave 全局刷新。"""
    from utils.dc_source_catalog_sync import get_dc_mode_preamble

    return {
        "Chroma": get_dc_mode_preamble("Chroma"),
        "Keysight": get_dc_mode_preamble("Keysight"),
        "Itech": get_dc_mode_preamble("Itech"),
        "Bluesight": get_dc_mode_preamble("Bluesight"),
    }


def bootstrap_instrument_catalogs(
    client: Any = None, *, repo_root: Optional[Path] = None
) -> Dict[str, Any]:
    """
    拉库写入覆盖表；若能拿到 SCPITestWave.command_list_DC 则同步刷新。
    client 为空时从 solar_agent.json 建。
    """
    c = client or build_client_from_cfg(repo_root=repo_root)
    if c is None:
        logger.info("无 Agent 配置，跳过设备命令库拉库")
        return {}
    summary = apply_all_instrument_catalogs(c)
    try:
        refreshed = refresh_command_list_dc()
        import SCPITestWave as sw

        if hasattr(sw, "command_list_DC"):
            sw.command_list_DC = refreshed
            summary["command_list_DC"] = "refreshed"
    except Exception:
        logger.debug("刷新 SCPITestWave.command_list_DC 跳过", exc_info=True)
    logger.info("设备命令库 bootstrap %s", summary)
    return summary


_WT_MODEL_TOKENS = ("1806", "1800", "5000", "3000")
_DC_CATALOG_BRAND = {
    "chroma": "Chroma",
    "chroma_ip": "Chroma",
    "itech": "Itech",
    "bluesight": "Bluesight",
    "keysight": "Keysight",
}
_PROFILE_FIRM = {
    "wt": "YOKOGAWA",
    "scope": "YOKOGAWA",
    "dew": "DEWETRON",
    "ac": "CHROMA",
    "dc": "CHROMA",
}
_link_online: Dict[str, bool] = {}


def _profile_slot(device_name: str, kind: str) -> str:
    """直流按路号分开存。不能把每一路都写成 dc，否则后连上的会盖掉 DC1。"""
    if kind == "dc":
        digits = "".join(ch for ch in str(device_name or "") if ch.isdigit())
        number = int(digits) if digits else 1
        if number < 1:
            number = 1
        return "dc%d" % number
    return kind or ""


def device_kind(device_name: str) -> str:
    name = str(device_name or "").strip()
    if name in ("交流电源", "交流源"):
        return "ac"
    if name.startswith("直流"):
        return "dc"
    if name in ("WT3000", "功率分析仪") or name.upper().startswith("WT"):
        return "wt"
    if name == "DEWETRON":
        return "dew"
    if name == "DL850":
        return "scope"
    return ""


def note_device_link(device_name: str, connected: bool) -> bool:
    """只在这台从断开变成连上时返回真，避免刷新状态时反复拉线上。"""
    name = str(device_name or "").strip()
    if not name:
        return False
    was = bool(_link_online.get(name))
    now = bool(connected)
    _link_online[name] = now
    return now and not was


def reset_device_link_memory() -> None:
    _link_online.clear()


def _wt_model_token(model: str, idn: str) -> str:
    blob = f"{model or ''} {idn or ''}"
    for token in _WT_MODEL_TOKENS:
        if token in blob:
            return token
    return ""


def _ac_family(model: str, idn: str) -> str:
    blob = f"{model or ''} {idn or ''}".upper()
    if "61800" in blob:
        return "61800"
    return "AC_GENERIC"


def _dc_catalog_brand(brand: str, model: str, idn: str) -> str:
    from utils.status_json_devices import canonical_reported_brand

    raw = canonical_reported_brand(brand)
    if not raw:
        blob = f"{model or ''} {idn or ''}".lower()
        if "keysight" in blob or "agilent" in blob:
            raw = "keysight"
        elif "itech" in blob:
            raw = "itech"
        elif "bluesight" in blob:
            raw = "bluesight"
        elif "chroma" in blob:
            raw = "chroma"
    return _DC_CATALOG_BRAND.get(raw, "")


def _profile_firm(kind: str, brand: str) -> str:
    from utils.blockly_command_profile import canonical_firm_name

    named = canonical_firm_name(brand)
    if named:
        return named
    return _PROFILE_FIRM.get(kind, "")


def publish_dc_command_list() -> None:
    """直流命令库更新后，让正在跑的桌面进程用新的模式命令。"""
    import sys

    refreshed = refresh_command_list_dc()
    for name in ("__main__", "SCPITestWave"):
        mod = sys.modules.get(name)
        if mod is not None and hasattr(mod, "command_list_DC"):
            setattr(mod, "command_list_DC", refreshed)
    try:
        from app.context import get_app_context

        ctx = get_app_context()
        if hasattr(ctx, "command_list_DC"):
            ctx.command_list_DC = refreshed
    except Exception:
        logger.debug("刷新界面直流命令表跳过", exc_info=True)


def _runtime_identity() -> Tuple[str, str]:
    try:
        from agent.instruments_snapshot import _identity_ctx

        return (
            str(_identity_ctx.get("python_id") or ""),
            str(_identity_ctx.get("machine_id") or ""),
        )
    except Exception:
        return "", ""


def sync_linked_device(
    *,
    device_name: str,
    brand: str = "",
    model: str = "",
    idn: str = "",
    resource: str = "",
    python_id: str = "",
    machine_id: str = "",
    client: Any = None,
    store: Any = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """连上某一台后，只拉这一台的命令库和配置档。没网时用本机上次那份。"""
    kind = device_kind(device_name)
    if not kind:
        return {}
    try:
        from utils.local_pulled_config import restore_pulled_config

        restore_pulled_config()
    except Exception:
        logger.debug("读本机配置档失败", exc_info=True)
    owned = client or build_client_from_cfg(repo_root=repo_root)
    if owned is None:
        logger.info("未配置台架令牌，%s 继续使用本机命令表", device_name)
        return {}
    summary: Dict[str, Any] = {"kind": kind}
    try:
        if kind == "wt":
            token = _wt_model_token(model, idn)
            if not token:
                logger.info("功率计型号未识别，%s 继续使用本机命令表", device_name)
            else:
                from utils.wt_measure_catalog_sync import apply_wt_measure_catalog_from_client

                summary["wt"] = apply_wt_measure_catalog_from_client(owned, models=(token,))
        elif kind == "ac":
            from utils.ac_source_catalog_sync import apply_ac_source_catalog_from_client

            family = _ac_family(model, idn)
            summary["ac"] = {
                family: apply_ac_source_catalog_from_client(owned, family=family)
            }
        elif kind == "dc":
            catalog_brand = _dc_catalog_brand(brand, model, idn)
            if not catalog_brand:
                logger.info("直流品牌未识别，%s 继续使用本机命令表", device_name)
            else:
                from utils.dc_source_catalog_sync import apply_dc_source_catalog_from_client

                summary["dc"] = {
                    catalog_brand: apply_dc_source_catalog_from_client(owned, catalog_brand)
                }
                publish_dc_command_list()
        elif kind == "dew":
            from utils.dew_catalog_sync import apply_dew_catalog_from_client

            summary["dew"] = apply_dew_catalog_from_client(owned)
    except Exception:
        logger.debug("按连接设备拉命令库失败 device=%s", device_name, exc_info=True)

    firm = _profile_firm(kind, brand)
    model_text = str(model or "").strip()
    if firm or model_text:
        try:
            profile = owned.get_command_profile(
                equ_firm_name=firm,
                equ_num=model_text,
                device_type=kind,
            )
            from utils.blockly_command_profile import STORE, business_equ_ids

            if isinstance(profile, dict) and profile:
                stamped = dict(profile)
                slot = _profile_slot(device_name, kind)
                stamped["deviceType"] = slot
                stamped["slot"] = slot
                pid, mid = _runtime_identity()
                ids = business_equ_ids(
                    kind=slot,
                    python_id=python_id or pid,
                    resource=resource,
                    machine_id=machine_id or mid,
                )
                target = store if store is not None else STORE
                summary["profile"] = 1 if target.replace(stamped, ids) else 0
            else:
                summary["profile"] = 0
        except Exception:
            logger.debug("按连接设备拉配置档失败 device=%s", device_name, exc_info=True)
            summary["profile"] = 0
    try:
        from utils.local_pulled_config import persist_catalog_from_summary

        persist_catalog_from_summary(summary)
    except Exception:
        logger.debug("命令库写入本机失败 device=%s", device_name, exc_info=True)
    logger.info("已按连接设备更新线上配置 device=%s %s", device_name, summary)
    return summary


def schedule_sync_linked_device(
    *,
    device_name: str,
    brand: str = "",
    model: str = "",
    idn: str = "",
    resource: str = "",
) -> None:
    import threading

    threading.Thread(
        target=sync_linked_device,
        kwargs={
            "device_name": device_name,
            "brand": brand,
            "model": model,
            "idn": idn,
            "resource": resource,
        },
        daemon=True,
        name="catalog-sync",
    ).start()
