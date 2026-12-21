# -*- coding: utf-8 -*-
"""欠频升载 / 过频降载：逗号列表共用驻留，freq@秒@功率才按点拆。

「每点驻留」对频率阶梯里每一个点各生效一次，不是整段总时长。
连续录时 Soft Panel 停机时间按各点驻留合计 + 15 秒。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from utils.blockly_experiments.power_sentence import apply_numbers, chain_for_plan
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
    # 阶梯电压不写回上电。频率块写回上电。逗号列表仍共用驻留（每点各驻留一次）。
    rows, skipped, errors = plan_reconnect_rows(
        chain_for_plan(actions, fold_volt=False, fold_freq=True),
        store,
        context,
    )
    if errors:
        return rows, skipped, errors
    data = _merged(actions, context)
    apply_numbers(
        data,
        actions,
        meas_amount_key="textEdit_FrequencyLadder_TIME",
        meas_unit_key="comboBox_FrequencyLadder_TIME",
        fold_volt=False,
        fold_freq=True,
        ladder_volt_key="textEdit_FrequencyLadder_VOLT",
    )
    extra, step_errors, points = _ladder(data)
    if step_errors:
        return rows, skipped, step_errors
    head, tail = _split_ac_off(rows)
    out = list(head)
    boot = _boot(data)
    if boot is not None:
        out.append(boot)
    out.extend(extra)
    out.extend(tail)
    if points and _continuous_record(data):
        _ensure_continuous_stoptime(out, points, data)
    return out, skipped, errors


def _ladder(data: Dict[str, Any]):
    if not _checked(data, "checkBox_S3", True):
        return [], [], []
    points, _source = collect_freq_points_with_per_step_dwell(_UI(data))
    if not points:
        return [], ["频率台阶是空的，未开始"], []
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
    return rows, [], points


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


def _dwell_total_01s(points: Sequence[Sequence[Any]]) -> float:
    total = 0.0
    for item in points or []:
        if len(item) < 3:
            continue
        try:
            total += float(item[2] or 0)
        except (TypeError, ValueError):
            continue
    return total


def _seconds_to_stoptime(sec: int) -> str:
    sec = max(0, int(sec))
    hours, rem = divmod(sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return "%02d:%02d:%02d" % (hours, minutes, seconds)


def _test_key(data: Dict[str, Any]) -> str:
    raw = str(
        data.get("testType")
        or data.get("test_type")
        or data.get("solar_main_block")
        or ""
    ).strip()
    text = raw.lower()
    if "qianpin" in text or "欠频" in raw:
        return "qianpinshengzai"
    if "guopin" in text or "过频" in raw or "of_reduce" in text:
        return "guopinjiangzai"
    return "guopinjiangzai"


def _ensure_continuous_stoptime(
    rows: List[List[Any]],
    points: Sequence[Sequence[Any]],
    data: Dict[str, Any],
) -> None:
    """连续录 StopTime = 各点驻留合计 + 15 秒，跟对话框 _enable_freq_step_continuous_record 对齐。"""
    from utils.blockly_bench_rows import wt_config_row
    from utils.wt_recording_mode import patch_last_upper_wt_config

    total_01s = _dwell_total_01s(points)
    if total_01s <= 0:
        return
    stop_sec = int(round(total_01s / 10.0 + 15))
    if stop_sec < 20:
        stop_sec = 20
    stop_str = _seconds_to_stoptime(stop_sec)
    patched = patch_last_upper_wt_config(rows, stop_time=stop_str)
    if patched is not None:
        return
    bag = dict(data)
    bag["textEdit_StopTime"] = stop_str
    rows.insert(
        0,
        wt_config_row(
            test_key=_test_key(data),
            continuous=True,
            step_nos=[],
            ctx=bag,
        ),
    )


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
