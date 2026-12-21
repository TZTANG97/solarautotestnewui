# -*- coding: utf-8 -*-
"""有功调度：各档直流曲线和驻留跟 build_active_p_plan，关机仍先交流后直流。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from utils.active_p_commands import build_active_p_plan
from utils.blockly_experiments.power_sentence import apply_numbers, chain_for_plan
from utils.reconnect_blockly import _context_map, plan_reconnect_rows
from utils.time_helpers import SetTimeFunction

_UNITS = {"s": "秒", "sec": "秒", "min": "分钟", "ms": "毫秒", "h": "小时"}
_TIME_COMBO = {
    "textEdit_S3_TIME_2": "comboBox_S3_TIME_2",
    "textEdit_S1_TIME": "comboBox_S1_TIME",
}


class _Box:
    def __init__(self, value: Any):
        self.value = value

    def toPlainText(self) -> str:
        return "" if self.value is None else str(self.value)

    def currentText(self) -> str:
        return self.toPlainText()

    def isChecked(self) -> bool:
        if isinstance(self.value, bool):
            return self.value
        return str(self.value).strip().lower() not in ("", "0", "false", "no", "off", "关闭", "否", "关")

    def currentIndex(self) -> int:
        return 1 if "分开" in self.toPlainText() else 0


class _UI:
    def __init__(self, data: Dict[str, Any]):
        self._data = data

    def __getattr__(self, name: str):
        if name not in self._data:
            raise AttributeError(name)
        return _Box(self._data[name])


def plan_rows(actions, store, context):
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
    try:
        extra, step_errors = _steps(data)
    except Exception as exc:
        return rows, skipped, ["有功调度参数不完整：%s" % exc]
    if step_errors:
        return rows, skipped, step_errors
    head, tail = _split_ac_off(rows)
    out = list(head)
    boot = _boot(data)
    if boot is not None:
        out.append(boot)
    out.extend(extra)
    out.extend(tail)
    return out, skipped, errors


def _itech_iv(vmp, imp, voc, isc, pf, dc_num):
    from utils.blockly_bench_rows import local_iv_commands

    _ = dc_num
    commands = local_iv_commands("Itech", vmp, imp, voc, isc, pf)
    if not commands:
        return "err1", None
    return "ok", list(commands)


def _steps(data: Dict[str, Any]):
    if not _checked(data, "checkBox_S3", True):
        return [], []
    data.setdefault("checkBox_S_END", data.get("checkBox_S_End", True))
    data.setdefault("checkBox_S3_DC1", True)
    data.setdefault("radioButton_S2_WT3000", True)
    data.setdefault("radioButton_S2_WT1800", False)
    data.setdefault("radioButton_S2_WT1806E", False)
    data.setdefault("radioButton_S2_WT5000", False)
    data.setdefault("textEdit_DcPowerPct", "100")
    plan = build_active_p_plan(
        _UI(data),
        wt_config_dict={},
        str_add_flag="0",
        dc_iv_resolver=_itech_iv,
    )
    if not plan.get("ok"):
        return [], [plan.get("error") or "有功调度未能生成"]
    if plan.get("dc_errors"):
        return [], list(plan["dc_errors"])
    return _after_boot(plan, skip_startup=_checked(data, "checkBox_S1", True)), []


def _after_boot(plan: Dict[str, Any], *, skip_startup: bool) -> List[Any]:
    """步骤 1 打开时，第一段是启机，从它后面开始。关掉时第一段就是功率档，整段保留。"""
    commands = list(plan.get("commands") or [])
    steps = list(plan.get("steps") or [])
    if not steps or not steps[0]:
        return []
    if skip_startup:
        start = _same_index(commands, steps[0][-1]) + 1
        if start <= 0:
            return []
    else:
        start = _same_index(commands, steps[0][0])
        if start < 0:
            return []
    end = len(commands)
    if len(steps) >= 2 and _is_shutdown(steps[-1]):
        found = _same_index(commands, steps[-1][0])
        if found >= start:
            end = found
    return commands[start:end]


def _same_index(rows: Sequence[Any], target: Any) -> int:
    for index, row in enumerate(rows):
        if row is target:
            return index
    return -1


def _is_shutdown(rows: Sequence[Sequence[Any]]) -> bool:
    for row in rows:
        if not row:
            continue
        if str(row[2]).strip() == "OUTP OFF" and (row[0] == "AC" or str(row[0]).startswith("DC")):
            return True
    return False


def _boot(data: Dict[str, Any]):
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
