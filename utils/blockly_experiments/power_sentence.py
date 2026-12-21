# -*- coding: utf-8 -*-
"""句子里的电压、频率、采集、等待和阶梯。表单只在句子没写时兜底。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

_UNITS = {"s": "秒", "sec": "秒", "min": "分钟", "ms": "毫秒", "h": "小时"}


def _zh_unit(raw: Any, default: str) -> str:
    text = str(raw or "").strip()
    mapped = _UNITS.get(text.lower())
    if mapped:
        return mapped
    if text in ("秒", "分钟", "毫秒", "小时"):
        return text
    return default


def _arg0(item: Dict[str, Any]) -> str:
    args = item.get("args") or []
    if not args:
        return ""
    return str(args[0] if args[0] is not None else "").strip()


def _is_dc(equ_id: Any) -> bool:
    text = str(equ_id or "").upper()
    return text.startswith("DC") and text[2:].isdigit()


def _started_outp(item: Dict[str, Any], started: bool) -> bool:
    if started:
        return True
    if str(item.get("op") or "") != "write":
        return False
    if str(item.get("key") or "").upper() != "OUTP":
        return False
    return not _is_dc(item.get("equId"))


def read_sentence(actions: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """上电那一组电压频率，以及上电之后的工况电压、频率、采集、等待。"""
    from utils.reconnect_blockly import phase_mode_text

    info: Dict[str, Any] = {
        "startup_volt": "",
        "startup_freq": "",
        "volt_b": "",
        "volt_c": "",
        "phase": "",
        "point_volts": [],
        "point_freqs": [],
        "boots": [],
        "measures": [],
        "fields": {},
    }
    started = False
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        key = str(item.get("key") or "")
        if op == "reconnect_phase" and not info["phase"]:
            info["phase"] = phase_mode_text(item.get("value"))
        elif op == "ac_phase_volt":
            value = str(item.get("value") or "").strip()
            if item.get("phase") == "c":
                info["volt_c"] = value or info["volt_c"]
            else:
                info["volt_b"] = value or info["volt_b"]
        elif op == "boot_time":
            amount = str(item.get("amount") or "").strip()
            if amount:
                info["boots"].append((amount, _zh_unit(item.get("unit"), "分钟")))
        elif op == "reconnect_dwell":
            amount = str(item.get("amount") or "").strip()
            if amount:
                info["measures"].append((amount, _zh_unit(item.get("unit"), "秒")))
        elif op == "unmapped" and key:
            info["fields"][key] = list(item.get("args") or [])
        elif op == "write" and key.upper() == "VOLT":
            value = _arg0(item)
            if not value:
                pass
            elif started:
                info["point_volts"].append(value)
            else:
                info["startup_volt"] = value
        elif op == "write" and key.upper() == "FREQ":
            value = _arg0(item)
            if not value:
                pass
            elif started:
                info["point_freqs"].append(value)
            else:
                info["startup_freq"] = value
        started = _started_outp(item, started)
    return info


def chain_for_plan(
    actions: Sequence[Dict[str, Any]],
    *,
    fold_volt: bool,
    fold_freq: bool,
) -> List[Dict[str, Any]]:
    """上电、直流和关机留给通用规划。

    上电之后的电压、频率若是工况点，就写回上电那一次，不再另发一条。
    采集、台架等待和列表不进这条链。
    """
    items: List[Dict[str, Any]] = []
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        copied = dict(item)
        if isinstance(copied.get("args"), list):
            copied["args"] = list(copied["args"])
        items.append(copied)
    info = read_sentence(items)
    if fold_volt and info["point_volts"]:
        _rewrite_startup(items, "VOLT", info["point_volts"][-1])
    if fold_freq and info["point_freqs"]:
        _rewrite_startup(items, "FREQ", info["point_freqs"][-1])
    return _drop_test_points(items)


def apply_numbers(
    data: Dict[str, Any],
    actions: Sequence[Dict[str, Any]],
    *,
    meas_amount_key: str,
    meas_unit_key: str,
    fold_volt: bool,
    fold_freq: bool,
    ladder_volt_key: str = "",
) -> Dict[str, Any]:
    """句子里的数字盖过表单。没写的项保留表单原值。"""
    info = read_sentence(actions)
    if info["phase"]:
        data["comboBox_S1_AC_2"] = info["phase"]
    volt = info["startup_volt"]
    freq = info["startup_freq"]
    if fold_volt and info["point_volts"]:
        volt = info["point_volts"][-1]
    if fold_freq and info["point_freqs"]:
        freq = info["point_freqs"][-1]
    if volt:
        data["textEdit_S1_AC_VOLT"] = volt
    if freq:
        data["textEdit_S1_AC_FR"] = freq
    if info["volt_b"]:
        data["textEdit_S1_AC_VOLT_2"] = info["volt_b"]
    if info["volt_c"]:
        data["textEdit_S1_AC_VOLT_3"] = info["volt_c"]
    if not fold_volt and ladder_volt_key and info["point_volts"]:
        data[ladder_volt_key] = info["point_volts"][-1]
    if info["boots"]:
        amount, unit = info["boots"][-1]
        data["textEdit_S1_TIME"] = amount
        data["comboBox_S1_TIME"] = unit
    if info["measures"] and meas_amount_key:
        amount, unit = info["measures"][-1]
        data[meas_amount_key] = amount
        if meas_unit_key:
            data[meas_unit_key] = unit
    if "textEdit_FrequencyLadder" in info["fields"]:
        data.pop("FREQ_LADDER_LIST_JSON", None)
    return data


def _rewrite_startup(items: Sequence[Dict[str, Any]], key: str, value: str) -> None:
    started = False
    for item in items:
        if _started_outp(item, started):
            if not started:
                started = True
            continue
        if str(item.get("op") or "") == "write" and str(item.get("key") or "").upper() == key:
            args = list(item.get("args") or [])
            if args:
                args[0] = value
            else:
                args = [value]
            item["args"] = args
            return
        started = _started_outp(item, started)


def _drop_test_points(items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    started = False
    kept: List[Dict[str, Any]] = []
    for item in items:
        op = str(item.get("op") or "")
        key = str(item.get("key") or "").upper()
        if op in ("boot_time", "reconnect_dwell", "unmapped"):
            started = _started_outp(item, started)
            continue
        if started and op == "write" and key in ("VOLT", "FREQ"):
            continue
        kept.append(item)
        started = _started_outp(item, started)
    return kept
