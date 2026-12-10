# -*- coding: utf-8 -*-
"""Infer instrument brand / catalog serial when *IDN? is missing."""
from __future__ import annotations

import re
from typing import Optional, Tuple

# 官方 usb.ids：0x0A69 = Chroma ate, Inc.；0x2EC7 = ITECH Electronic Co., Ltd.
# （历史上误把 0A69 标成爱科，会导致致茂 USB 直流源被当成爱科连不上。）
USB_VID_BRAND = {
    "0A69": "CHROMA",
    "2EC7": "ITECH",
    "0957": "Keysight",
    "2A8D": "Keysight",
}

KIND_ROLE = {
    "ac": "AC",
    "dc": "DC",
    "wt": "WT",
    "scope": "SCOPE",
    "dew": "DEW",
}

BRAND_DISPLAY = {
    "chroma": "CHROMA",
    "yokogawa": "YOKOGAWA",
    "itech": "ITECH",
    "keysight": "Keysight",
    "agilent": "Keysight",
    "dewetron": "DEWETRON",
    "dewesoft": "DEWETRON",
    "bluesight": "Bluesight",
}


def parse_scpi_idn(idn: str) -> Tuple[str, str, str]:
    text = (idn or "").strip()
    if not text or text.startswith("未响应"):
        return "", "", ""
    parts = [p.strip() for p in text.split(",")]
    brand = parts[0] if parts else ""
    model = parts[1] if len(parts) > 1 else ""
    serial = parts[2] if len(parts) > 2 else ""
    return brand[:64], model[:128], serial[:64]


def read_scpi_idn(handle) -> str:
    """连接成功后读一次 *IDN?。读不到就返回空，不让连接失败。"""
    if handle is None or not hasattr(handle, "query"):
        return ""
    try:
        text = str(handle.query("*IDN?") or "").strip()
    except Exception:
        return ""
    if not text or text.startswith("未响应"):
        return ""
    return text[:255]


def status_identity_from_idn(idn: str) -> dict:
    """*IDN? 里的产品型号，写进 status.json 给设备库。角色名不算型号。"""
    text = (idn or "").strip()
    _brand, model, _serial = parse_scpi_idn(text)
    out = {}
    if text and not text.startswith("未响应"):
        out["idn"] = text[:255]
    if model and not model.upper().startswith("SIM"):
        out["model"] = model[:128]
    return out


def with_controller_identity(extra, controller) -> dict:
    """把控制器上已经读到的 *IDN? 并进连接状态。不覆盖调用方写好的型号。"""
    merged = dict(extra) if isinstance(extra, dict) else {}
    if controller is None:
        return merged
    idn = str(getattr(controller, "_idn", "") or getattr(controller, "idn", "") or "").strip()
    ident = status_identity_from_idn(idn)
    if ident.get("idn") and not str(merged.get("idn") or "").strip():
        merged["idn"] = ident["idn"]
    if ident.get("model") and not str(merged.get("model") or "").strip():
        merged["model"] = ident["model"]
    return merged


def parse_usb_visa(resource: str) -> Tuple[str, str, str]:
    """USB0::0x0A69::0x084B::S50000002314::INSTR → (vid, pid, serial)."""
    m = re.search(
        r"USB\d*::0x([0-9A-Fa-f]+)::0x([0-9A-Fa-f]+)::([^:]+)",
        resource or "",
        re.I,
    )
    if not m:
        return "", "", ""
    return m.group(1).upper(), m.group(2).upper(), m.group(3).strip()


def is_resource_like_serial(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return True
    upper = text.upper()
    if upper.startswith(("USB", "TCPIP", "GPIB", "ASRL", "VXI", "PXI", "HISLIP")):
        return True
    if "::" in text:
        return True
    if re.match(r"^\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?$", text):
        return True
    return False


def _resource_has_port(resource: str, port: int) -> bool:
    res = resource or ""
    token = ":%s" % int(port)
    if res.endswith(token):
        return True
    return re.search(re.escape(token) + r"(?:\D|$)", res) is not None


def display_brand(brand: str) -> str:
    raw = (brand or "").strip()
    if not raw:
        return ""
    mapped = BRAND_DISPLAY.get(raw.lower())
    if mapped:
        return mapped
    if re.search(r"[A-Za-z]", raw):
        return raw[:64]
    return raw[:64]


def role_tag_for(kind: str, slot: str = "") -> str:
    kind_l = (kind or "").strip().lower()
    slot_l = (slot or "").strip().lower()
    if kind_l == "dc" and slot_l.startswith("dc"):
        return slot_l.upper()[:8]
    if slot_l in KIND_ROLE:
        return KIND_ROLE[slot_l]
    return KIND_ROLE.get(kind_l, "INST")


def sat_instrument_seq(
    *,
    kind: str,
    slot: str = "",
    host_name: str = "",
    machine_id: str = "",
    python_id: str = "",
) -> str:
    host = re.sub(r"[^A-Za-z0-9_-]+", "-", (host_name or "PC").strip()).strip("-_")[:24] or "PC"
    hx = re.sub(r"[^0-9a-fA-F]", "", (machine_id or "").lower())
    if len(hx) < 8:
        hx = re.sub(r"[^0-9a-fA-F]", "", python_id or "")[-16:]
    short8 = (hx[-8:] if len(hx) >= 8 else (hx + "00000000")[:8]).upper()
    return f"SAT-{role_tag_for(kind, slot)}-{host}-{short8}"[:64]


def infer_brand(*, kind: str, resource: str, brand: str = "", idn: str = "", model: str = "") -> str:
    idn_brand, _, _ = parse_scpi_idn(idn)
    shown = display_brand(brand or idn_brand)
    if shown:
        return shown
    blob = f"{model or ''} {idn or ''}".lower()
    if "chroma" in blob:
        return "CHROMA"
    if "itech" in blob:
        return "ITECH"
    kind_l = (kind or "").strip().lower()
    if kind_l == "dew":
        return "DEWETRON"
    vid, _pid, _sn = parse_usb_visa(resource)
    if vid and vid in USB_VID_BRAND:
        return USB_VID_BRAND[vid]
    res = (resource or "").strip()
    res_u = res.upper()
    if kind_l in ("ac", "dc"):
        # 502 同时是爱科交流 Modbus 和蓝点直流 Modbus。直流 502 不能猜成爱科。
        # 爱科直流默认 30000。已写入的 brand 在函数开头就返回，不会走到这里。
        if kind_l == "ac" and _resource_has_port(res, 502):
            return "ITECH"
        if kind_l == "dc" and _resource_has_port(res, 502):
            return "Bluesight"
        if kind_l == "dc" and _resource_has_port(res, 30000):
            return "ITECH"
        if "TCPIP" in res_u or "::INSTR" in res_u:
            return "CHROMA"
        if kind_l == "ac":
            return "CHROMA"
    if kind_l == "wt":
        return "YOKOGAWA"
    if kind_l == "scope":
        return "YOKOGAWA"
    return ""


def infer_serial(
    *,
    kind: str,
    resource: str,
    serial: str = "",
    idn: str = "",
    slot: str = "",
    host_name: str = "",
    machine_id: str = "",
    python_id: str = "",
) -> str:
    _b, _m, idn_serial = parse_scpi_idn(idn)
    cand = (serial or "").strip() or (idn_serial or "").strip()
    if not cand:
        _vid, _pid, usb_sn = parse_usb_visa(resource)
        cand = usb_sn
    if cand and not is_resource_like_serial(cand):
        return cand[:255]
    return sat_instrument_seq(
        kind=kind,
        slot=slot,
        host_name=host_name,
        machine_id=machine_id,
        python_id=python_id,
    )
