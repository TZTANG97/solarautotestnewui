# -*- coding: utf-8 -*-
"""防逆流：工况直流和驻留跟对话框计划。人工等待改成积木等待，不发给交流源。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from utils.antibackflow_commands import _apply_dc_pct, collect_scenario_points
from utils.blockly_experiments.power_sentence import apply_numbers, chain_for_plan
from utils.matrix_recording_commands import (
    append_matrix_dwell,
    get_record_mode,
    maybe_async_end,
    maybe_async_start,
)
from utils.reconnect_blockly import _context_map, plan_reconnect_rows
from utils.time_helpers import SetTimeFunction
from utils.wt_recording_mode import MODE_CONTINUOUS

_UNITS = {"s": "秒", "sec": "秒", "min": "分钟", "ms": "毫秒", "h": "小时"}
_TIME_COMBO = {
    "textEdit_S3_TIME_2": "comboBox_S3_TIME_2",
    "textEdit_OpWait": "comboBox_OpWait",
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
        return rows, skipped, ["防逆流参数不完整：%s" % exc]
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
    data.setdefault("checkBox_S3_DC1", True)
    dwell = SetTimeFunction(
        float(data.get("textEdit_S3_TIME_2") or 0),
        data.get("comboBox_S3_TIME_2") or "秒",
    )
    if str(data.get("textEdit_OpWait") or "").strip():
        op_wait = SetTimeFunction(
            float(data.get("textEdit_OpWait") or 0),
            data.get("comboBox_OpWait") or "秒",
        )
    else:
        op_wait = 300
    ui = _UI(data)
    points = collect_scenario_points(ui, dwell, op_wait)
    if not points:
        return [], ["请至少勾选一段防逆流工况，未开始"]
    continuous = get_record_mode(ui) == MODE_CONTINUOUS
    wt_on = "1" if _checked(data, "checkBox_S2", True) and not _checked(data, "radio_dewetron", False) else "0"
    rows: List[List[Any]] = []
    dc_errors: List[str] = []
    for index, point in enumerate(points):
        point_rows: List[Any] = []
        maybe_async_start(
            rows,
            point_rows,
            wt_continuous=continuous,
            wt_is_checked=wt_on,
            point_index=index,
        )
        _apply_dc_pct(
            ui,
            rows,
            point_rows,
            float(point["dc_pct"]),
            _itech_iv,
            index,
            dc_errors,
            point["tag"],
        )
        if int(point.get("op_wait_01s") or 0) > 0:
            rows.append(_wait(int(point["op_wait_01s"])))
        if int(point.get("dwell_01s") or 0) > 0:
            append_matrix_dwell(
                rows,
                point_rows,
                int(point["dwell_01s"]),
                wt_continuous=continuous,
            )
    if dc_errors:
        return [], dc_errors
    maybe_async_end(
        rows,
        wt_continuous=continuous,
        wt_is_checked=wt_on,
        total_points=len(points),
    )
    return rows, []


def _wait(tenths: int) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[3] = "BLOCKLY", "wait", str(int(tenths))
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
    return _wait(tenths)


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
