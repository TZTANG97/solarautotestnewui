# -*- coding: utf-8 -*-
"""欠频升载 / 过频降载：逗号列表共用驻留，freq@秒@功率才按点拆。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from utils.overfreq_ladder_commands import (
    append_freq_ladder_commands,
    collect_freq_points_with_per_step_dwell,
)
from utils.reconnect_blockly import _context_map, plan_reconnect_rows
from utils.time_helpers import SetTimeFunction

_UNITS = {"s": "秒", "sec": "秒", "min": "分钟", "ms": "毫秒", "h": "小时"}
_TIME_COMBO = {
    "textEdit_FrequencyLadder_TIME": "comboBox_FrequencyLadder_TIME",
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


class _UI:
    def __init__(self, data: Dict[str, Any]):
        self._data = data

    def __getattr__(self, name: str):
        if name not in self._data:
            raise AttributeError(name)
        return _Box(self._data[name])


def plan_rows(actions, store, context):
    rows, skipped, errors = plan_reconnect_rows(actions, store, context)
    if errors:
        return rows, skipped, errors
    data = _merged(actions, context)
    extra, step_errors = _ladder(data)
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


def _ladder(data: Dict[str, Any]):
    if not _checked(data, "checkBox_S3", True):
        return [], []
    points, _source = collect_freq_points_with_per_step_dwell(_UI(data))
    if not points:
        return [], ["频率台阶是空的，未开始"]
    rows: List[List[Any]] = []
    # 起始功率回调不往这条队列里加直流命令，和 apply_ladder_dc_power 现在的结果一样。
    append_freq_ladder_commands(
        rows,
        [],
        str(data.get("comboBox_S1_AC_2") or "单相"),
        points,
        initial_freq=str(data.get("textEdit_S1_AC_FR") or ""),
        initial_volt=str(data.get("textEdit_S1_AC_VOLT") or ""),
        on_power=None,
    )
    if _continuous_record(data):
        _wrap_continuous(rows)
    return rows, []


def _continuous_record(data: Dict[str, Any]) -> bool:
    """功率计勾上且录波方式不是分开录时，台阶要包成一条连续曲线。"""
    if not _checked(data, "checkBox_S2", True):
        return False
    mode = str(data.get("comboBox_S3_record_mode") or "").strip()
    return "分开" not in mode


def _wrap_continuous(rows: List[List[Any]]) -> None:
    insert_at = 0
    for index, row in enumerate(rows):
        if row[1] == "write" and str(row[2] or "").upper().startswith("FREQ "):
            insert_at = index
            break
    rows.insert(insert_at, _record_mark("ASYNC_START"))
    rows.append(_record_mark("WAIT_END"))


def _record_mark(flag: str) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[2], row[6] = "AC", "query", "*IDN?", flag
    return row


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
