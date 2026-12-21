# -*- coding: utf-8 -*-
"""过载：通用上电和直流曲线之后，补上对话框那一段采集。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from utils.blockly_experiments.power_sentence import apply_numbers, chain_for_plan
from utils.overload_commands import build_overload_measure_rows
from utils.reconnect_blockly import _context_map, plan_reconnect_rows
from utils.time_helpers import SetTimeFunction

_UNITS = {"s": "秒", "sec": "秒", "min": "分钟", "ms": "毫秒", "h": "小时"}
_TIME_COMBO = {
    "textEdit_S3_TIME_2": "comboBox_S3_TIME_2",
    "textEdit_S1_TIME": "comboBox_S1_TIME",
}


def plan_rows(actions, store, context):
    # 工况电压、频率写回上电，不另发一条。采集和等待跟句子，不跟旧表单。
    rows, skipped, errors = plan_reconnect_rows(
        chain_for_plan(actions, fold_volt=True, fold_freq=True),
        store,
        context,
    )
    if errors:
        return rows, skipped, errors
    data = _merged(actions, context)
    apply_numbers(
        data,
        actions,
        meas_amount_key="textEdit_S3_TIME_2",
        meas_unit_key="comboBox_S3_TIME_2",
        fold_volt=True,
        fold_freq=True,
    )
    # 过载对话框算出了上电等待，但没有挂到 OUTP 上。跟这条已跑绿的队列走。
    for row in rows:
        if row and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP ON":
            row[9] = ""
            break
    head, tail = _split_ac_off(rows)
    out = list(head)
    boot = _boot(data)
    if boot is not None:
        out.append(boot)
    out.extend(_measure(data))
    out.extend(tail)
    return out, skipped, errors


def _measure(data: Dict[str, Any]) -> List[List[Any]]:
    if not _checked(data, "checkBox_S3", True):
        return []
    dwell = SetTimeFunction(
        float(data.get("textEdit_S3_TIME_2") or 0),
        data.get("comboBox_S3_TIME_2") or "秒",
    )
    text = str(data.get("comboBox_S3_record_mode") or "")
    continuous = "分开" not in text
    wt_on = _checked(data, "checkBox_S2", True) and not _checked(data, "radio_dewetron", False)
    return build_overload_measure_rows(dwell, wt_continuous=continuous, wt_on=wt_on)


def _boot(data: Dict[str, Any]) -> Optional[List[Any]]:
    if not _checked(data, "checkBox_S1", True):
        return None
    raw = str(data.get("textEdit_S1_TIME") or "").strip()
    if not raw:
        return None
    try:
        tenths = int(SetTimeFunction(float(raw), data.get("comboBox_S1_TIME") or "分钟"))
    except (TypeError, ValueError):
        return None
    if tenths <= 0:
        return None
    row = ["" for _ in range(10)]
    row[0], row[1], row[3] = "BLOCKLY", "wait", str(tenths)
    return row


def _split_ac_off(rows: Sequence[Sequence[Any]]):
    index = None
    for i, row in enumerate(rows):
        if row and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP OFF":
            index = i
    if index is None:
        return list(rows), []
    return list(rows[:index]), list(rows[index:])


def _merged(actions: Sequence[Dict[str, Any]], context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    data = _context_map(context)
    for item in actions or []:
        if not isinstance(item, dict) or item.get("op") != "unmapped":
            continue
        key = str(item.get("key") or "")
        args = list(item.get("args") or [])
        if not key or not args:
            continue
        data[key] = args[0]
        if len(args) > 1 and key in _TIME_COMBO:
            data[_TIME_COMBO[key]] = _UNITS.get(str(args[1]).strip().lower(), args[1])
    return data


def _checked(data: Dict[str, Any], name: str, default: bool) -> bool:
    if name not in data:
        return default
    value = data[name]
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in ("", "0", "false", "no", "off", "关闭", "否", "关")
