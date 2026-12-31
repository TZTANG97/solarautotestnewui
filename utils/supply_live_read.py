# -*- coding: utf-8 -*-
"""电源实测读回。只使用已核对过的手册/命令表，不猜 Modbus 测量寄存器。

已确认：
- 致茂交流 61800：OUTP?、MEAS:VOLT:AC?、MEAS:CURR:AC?、MEAS:POW:AC?、MEAS:FREQ?
- 致茂直流 62000P/H：CONF:OUTP?、MEAS:VOLT?、MEAS:CURR?、MEAS:POW?
- 蓝点直流：保持寄存器 0x0BB8 为输出开关（0x00AA 开 / 0x0055 关）。测量寄存器未确认。
- 爱科交流 Modbus：命令表只有设定与控制寄存器。测量寄存器未确认。
- 爱科/是德直流：命令表未列出实测查询。测量命令不发送。

VOLT?/CURR? 是设定值，不当作实测。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

BLUESIGHT_OUTP = 0x0BB8
BLUESIGHT_OUTP_ON = 0x00AA
BLUESIGHT_OUTP_OFF = 0x0055

# (kind, brand) -> 实测查询。缺项表示该量没有已确认命令。
_MEAS_QUERIES = {
    ("ac", "chroma"): (
        ("volt", "MEAS:VOLT:AC?"),
        ("curr", "MEAS:CURR:AC?"),
        ("power", "MEAS:POW:AC?"),
        ("freq", "MEAS:FREQ?"),
    ),
    ("dc", "chroma"): (
        ("volt", "MEAS:VOLT?"),
        ("curr", "MEAS:CURR?"),
        ("power", "MEAS:POW?"),
    ),
}

_OUTP_QUERIES = {
    ("ac", "chroma"): ("OUTP?",),
    ("dc", "chroma"): ("CONF:OUTP?", "OUTP?"),
}


def canonical_brand(brand: Any) -> str:
    text = str(brand or "").strip().lower()
    if text in ("chroma", "chroma_ip", "致茂"):
        return "chroma"
    if text in ("itech", "爱科"):
        return "itech"
    if text in ("bluesight", "蓝点"):
        return "bluesight"
    if text in ("keysight", "是德"):
        return "keysight"
    return text


def parse_scpi_number(raw: Any) -> Optional[float]:
    text = str(raw or "").strip().strip('"')
    if not text:
        return None
    token = text.split(",")[0].strip().split()[0]
    try:
        value = float(token)
    except (TypeError, ValueError):
        return None
    if value != value:
        return None
    return value


def parse_output_on(raw: Any) -> Optional[bool]:
    text = str(raw or "").strip().upper()
    if not text:
        return None
    token = text.split(",")[0].strip()
    if token in ("1", "ON", "TRUE"):
        return True
    if token in ("0", "OFF", "FALSE"):
        return False
    return None


def last_commanded_output(measures: Any) -> Optional[bool]:
    if not isinstance(measures, dict):
        return None
    flag = str(measures.get("output") or "").strip().lower()
    if flag in ("on", "1", "true"):
        return True
    if flag in ("off", "0", "false"):
        return False
    return None


def visible_supplies(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """只留下已连接且输出开启的电源。"""
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if not row.get("connected"):
            continue
        if row.get("output_on") is not True:
            continue
        out.append(row)
    return out


def _query_handle(handle: Any, command: str) -> str:
    if handle is None or not hasattr(handle, "query"):
        return ""
    try:
        return str(handle.query(command) or "").strip()
    except Exception:
        return ""


def _read_bluesight_output(client: Any) -> Optional[bool]:
    if client is None:
        return None
    regs = None
    reader = getattr(client, "read_holding_registers", None)
    if callable(reader):
        try:
            reply = reader(BLUESIGHT_OUTP, count=1, device_id=1)
        except TypeError:
            try:
                reply = reader(BLUESIGHT_OUTP, count=1, slave=1)
            except Exception:
                reply = None
        except Exception:
            reply = None
        if reply is not None and not getattr(reply, "isError", lambda: False)():
            regs = list(getattr(reply, "registers", None) or [])
    if not regs:
        raw_reader = getattr(client, "read_holding_register", None)
        if callable(raw_reader):
            try:
                raw = raw_reader(BLUESIGHT_OUTP, quantity=1, unit=1)
            except Exception:
                raw = None
            regs = _modbus_visa_registers(raw)
    if not regs:
        return None
    value = int(regs[0]) & 0xFFFF
    if value == BLUESIGHT_OUTP_ON:
        return True
    if value == BLUESIGHT_OUTP_OFF:
        return False
    return None


def _modbus_visa_registers(raw: Any) -> Optional[List[int]]:
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)) and raw:
        try:
            return [int(raw[0])]
        except (TypeError, ValueError):
            return None
    data = raw
    if isinstance(raw, str):
        hex_text = "".join(ch for ch in raw if ch in "0123456789abcdefABCDEF")
        if len(hex_text) < 2 or len(hex_text) % 2:
            return None
        try:
            data = bytes.fromhex(hex_text)
        except ValueError:
            return None
    if not isinstance(data, (bytes, bytearray)) or len(data) < 11:
        return None
    # MBAP(7) + func(1) + byte count(1) + register(2)
    if data[7] & 0x80:
        return None
    return [int.from_bytes(data[9:11], "big")]


def read_one_supply(
    *,
    name: str,
    kind: str,
    brand: str,
    connected: bool,
    handle: Any = None,
    client: Any = None,
    last_output: Optional[bool] = None,
    query: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """读一台电源。未确认的测量命令不会发出。"""
    brand_key = canonical_brand(brand)
    kind_key = "ac" if str(kind or "").lower() == "ac" else "dc"
    row: Dict[str, Any] = {
        "name": name,
        "kind": kind_key,
        "brand": brand_key,
        "connected": bool(connected),
        "output_on": None,
        "volt": None,
        "curr": None,
        "power": None,
        "freq": None,
        "measure_ready": False,
        "note": "",
    }
    if not connected:
        row["note"] = "未连接"
        return row

    ask = query or (lambda command: _query_handle(handle, command))
    output_on = None
    outp_cmds = _OUTP_QUERIES.get((kind_key, brand_key))
    if outp_cmds and handle is not None:
        for command in outp_cmds:
            output_on = parse_output_on(ask(command))
            if output_on is not None:
                break
    elif brand_key == "bluesight":
        output_on = _read_bluesight_output(client)
    if output_on is None:
        output_on = last_output
    row["output_on"] = output_on

    meas_cmds = _MEAS_QUERIES.get((kind_key, brand_key))
    if meas_cmds and handle is not None and output_on is True:
        got = False
        for field, command in meas_cmds:
            value = parse_scpi_number(ask(command))
            row[field] = value
            if value is not None:
                got = True
        row["measure_ready"] = got
        if not got:
            row["note"] = "实测读回失败"
    elif output_on is True:
        row["note"] = "该品牌实测读回尚未确认"
    elif output_on is None:
        row["note"] = "输出状态未知"
    return row


def format_measure(value: Optional[float], unit: str) -> str:
    if value is None:
        return "—"
    text = ("%.3f" % float(value)).rstrip("0").rstrip(".")
    return "%s %s" % (text, unit)
