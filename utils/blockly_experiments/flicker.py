# -*- coding: utf-8 -*-
"""电压闪变积木队列。上电、直流曲线和关机沿用通用规划，补上启机、闪变时长和 WT3000 闪变指令。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

_TIME_UNIT = {
    "textEdit_S1_TIME": "comboBox_S1_TIME",
    "textEdit_S2_TIME": "comboBox_S2_TIME",
    "textEdit_S3_TIME": "comboBox_S3_TIME",
    "textEdit_S3_TIME_2": "comboBox_S3_TIME_2",
}


def _merged(actions: Sequence[Dict[str, Any]], context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from utils.reconnect_blockly import _context_map

    ctx = _context_map(context)
    for item in actions or []:
        if not isinstance(item, dict) or item.get("op") != "unmapped":
            continue
        key = str(item.get("key") or "")
        args = list(item.get("args") or [])
        if not key or not args:
            continue
        ctx[key] = args[0]
        unit_key = _TIME_UNIT.get(key)
        if unit_key and len(args) > 1:
            ctx[unit_key] = args[1]
    return ctx


def _on(ctx: Dict[str, Any], key: str, default: bool = False) -> bool:
    from utils.reconnect_blockly import _truthy

    if key not in ctx:
        return default
    return _truthy(ctx.get(key), default)


def _tenths(ctx: Dict[str, Any], amount_key: str, unit_key: str, default_unit: str) -> int:
    from utils.blockly_dispatch import wait_to_tenths

    amount = ctx.get(amount_key)
    if amount is None or str(amount).strip() == "":
        return 0
    return wait_to_tenths(amount, ctx.get(unit_key, default_unit))


def _blockly_wait(tenths: int) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[3] = "BLOCKLY", "wait", str(int(tenths))
    return row


def _dc_out(state: str) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[2] = "DC1", "write", "OUTP %s" % state
    return row


def _out_state(value: Any) -> str:
    text = str(value or "").strip()
    if text in ("开启", "ON", "on", "1"):
        return "ON"
    if text in ("关闭", "OFF", "off", "0"):
        return "OFF"
    return ""


def _wt_row(command: str, col8: Any = None, col9: Any = None) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[2] = "WT3000", "write", command
    if col8 is not None:
        row[8] = col8
    if col9 is not None:
        row[9] = col9
    return row


def _wt_mode(ctx: Dict[str, Any]) -> bool:
    if _on(ctx, "radio_dewetron", False):
        return False
    return str(ctx.get("_mode") or "").strip().lower() != "dewetron"


def _flicker_count_text(ctx: Dict[str, Any]) -> str:
    if _on(ctx, "checkBox_S3"):
        raw = str(ctx.get("textEdit_S3_CYCLE_TIME") or "").strip()
        if raw:
            return raw
    return "12"


def _group_repeat(ctx: Dict[str, Any]) -> int:
    """步骤 3 且每组次数为 3 时，整组份数等于循环次数；第一组之外再追加 次数-1 份。"""
    if not _on(ctx, "checkBox_S3"):
        return 1
    per = str(ctx.get("comboBox_S2_PER_FLICK_COUNT") or "3").strip()
    if per != "3":
        return 1
    raw = str(ctx.get("textEdit_S3_CYCLE_TIME") or "").strip()
    try:
        times = int(float(raw))
    except ValueError:
        return 1
    return times if times > 0 else 1


def _element_rows(ctx: Dict[str, Any]) -> List[List[Any]]:
    phase = str(ctx.get("comboBox_S2_WT") or "").strip()
    if phase == "单相":
        setting = str(ctx.get("comboBox_S2_WT3000_Setting") or "").strip()
        if setting == "ELEMENT1":
            on_el, off_els = 1, (2, 3)
        elif setting == "ELEMENT2":
            on_el, off_els = 2, (1, 3)
        else:
            on_el, off_els = 3, (1, 2)
        rows = [
            _wt_row("FLICKER:DISPLAY:ELEMENT %d" % on_el, col8=1),
            _wt_row("FLICKER:ELEMENT%d ON" % on_el),
        ]
        for off_el in off_els:
            rows.append(_wt_row("FLICKER:ELEMENT%d OFF" % off_el))
        return rows
    if phase != "三相":
        return []
    return [
        _wt_row("FLICKER:DISPLAY:ELEMENT 1", col9=1),
        _wt_row("FLICKER:ELEMENT1 ON"),
        _wt_row("FLICKER:ELEMENT2 ON"),
        _wt_row("FLICKER:ELEMENT3 ON"),
    ]


def _wt_group(ctx: Dict[str, Any]) -> List[List[Any]]:
    count = _flicker_count_text(ctx)
    volt = str(ctx.get("textEdit_S1_AC_VOLT") or "").strip()
    freq = str(ctx.get("textEdit_S1_AC_FR") or "").strip()
    rows = [
        _wt_row(":COMMunicate:REMote ON", col9=5),
        _wt_row("DISPLAY:MODE FLICker"),
    ]
    rows.extend(_element_rows(ctx))
    rows.extend(
        [
            _wt_row("FLICKER:RESET"),
            _wt_row("FLICKER:INTerval 10:00"),
            _wt_row("FLICKER:COUNT " + count),
            _wt_row("FLICKER:UN:VALue " + volt, col9=2),
            _wt_row("FLICKER:FREQuency " + freq, col9=2),
            _wt_row("FLICKER:INITIALIZE", col9=300),
            _wt_row("FLICKER:COUNT " + count, col9=5),
            _wt_row(":COMMunicate:REMote ON", col9=5),
            _wt_row("FLICKER:START", col9=20),
        ]
    )
    return rows


def _before_ac_off(rows: Sequence[Sequence[Any]]) -> Tuple[List[Any], List[Any]]:
    for index, row in enumerate(rows):
        if row and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP OFF":
            return list(rows[:index]), list(rows[index:])
    return list(rows), []


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """通用上电和关机之外，补启机。闪变指令只写一次，循环次数重复的是后面那组直流和等待。"""
    from utils.reconnect_blockly import plan_reconnect_rows

    rows, skipped, errors = plan_reconnect_rows(actions, store, context)
    if errors:
        return rows, skipped, errors
    ctx = _merged(actions, context)
    head, tail = _before_ac_off(rows)
    extra: List[Any] = []
    if _on(ctx, "checkBox_S1", True):
        boot = _tenths(ctx, "textEdit_S1_TIME", "comboBox_S1_TIME", "分钟")
        if boot:
            extra.append(_blockly_wait(boot))
    if _on(ctx, "checkBox_S2", True) and _wt_mode(ctx):
        extra.extend(_wt_group(ctx))
    if _on(ctx, "checkBox_S3", True):
        step: List[Any] = []
        first_gap = _tenths(ctx, "textEdit_S2_TIME", "comboBox_S2_TIME", "分钟")
        dwell = _tenths(ctx, "textEdit_S3_TIME", "comboBox_S3_TIME", "秒")
        between = _tenths(ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "分钟")
        if first_gap:
            step.append(_blockly_wait(first_gap))
        if _on(ctx, "checkBox_S1_DC1", True):
            state = _out_state(ctx.get("comboBox_S3_DC1"))
            if state:
                step.append(_dc_out(state))
        if dwell:
            step.append(_blockly_wait(dwell))
        if _on(ctx, "checkBox_S1_DC1", True):
            state = _out_state(ctx.get("comboBox_S3_DC1_2"))
            if state:
                step.append(_dc_out(state))
        if between:
            step.append(_blockly_wait(between))
        for _ in range(_group_repeat(ctx)):
            extra.extend(list(row) for row in step)
    return head + extra + tail, skipped, errors
