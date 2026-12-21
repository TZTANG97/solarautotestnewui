# -*- coding: utf-8 -*-
"""谐波电流积木队列。上电和关机沿用通用规划，各功率点用同一套直流曲线函数。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

# 与 collect_harmonic_power_percents 的卡片顺序一致。
_CARDS = (
    ("checkBox_S3", "textEdit_S1_DC1_PF_2", "checkBox_S1_DC1_2"),
    ("checkBox_S3_2", "textEdit_S1_DC1_PF_3", "checkBox_S1_DC1_3"),
    ("checkBox_S3_3", "textEdit_S1_DC1_PF_4", "checkBox_S1_DC1_4"),
    ("checkBox_S3_4", "textEdit_S1_DC1_PF_5", "checkBox_S1_DC1_5"),
    ("checkBox_S3_5", "textEdit_S1_DC1_PF_6", "checkBox_S1_DC1_6"),
    ("checkBox_S3_10", "textEdit_S1_DC1_PF_10", "checkBox_S1_DC1_10"),
    ("checkBox_S3_6", "textEdit_S1_DC1_PF_9", "checkBox_S1_DC1_11"),
    ("checkBox_S3_7", "textEdit_S1_DC1_PF_7", "checkBox_S1_DC1_7"),
    ("checkBox_S3_9", "textEdit_S1_DC1_PF_11", "checkBox_S1_DC1_9"),
    ("checkBox_S3_8", "textEdit_S1_DC1_PF_8", "checkBox_S1_DC1_8"),
    ("checkBox_S3_11", "textEdit_S1_DC1_PF_12", "checkBox_S1_DC1_12"),
)
_TIME_UNIT = {
    "textEdit_S1_TIME": "comboBox_S1_TIME",
    "textEdit_S3_TIME_2": "comboBox_S3_TIME_2",
    "textEdit_S3_TIME_3": "comboBox_S3_TIME_3",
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


def _before_ac_off(rows: Sequence[Sequence[Any]]) -> Tuple[List[Any], List[Any]]:
    for index, row in enumerate(rows):
        if row and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP OFF":
            return list(rows[:index]), list(rows[index:])
    return list(rows), []


def _append_curve(rows: List[Any], errors: List[str], store: Any, ctx: Dict[str, Any], pf: Any) -> bool:
    from utils.blockly_bench_rows import iv_commands_for

    commands, err, column = iv_commands_for(
        store,
        "DC1",
        {
            "vmp": ctx.get("textEdit_S1_DC1_VOLT"),
            "imp": ctx.get("textEdit_S1_DC1_CURR"),
            "voc": ctx.get("textEdit_S1_DC1_Voc"),
            "isc": ctx.get("textEdit_S1_DC1_Isc"),
            "pf": pf,
        },
    )
    if err or not commands:
        errors.append(err or "直流曲线无法生成")
        return False
    for command in commands:
        row = ["" for _ in range(10)]
        row[0], row[1], row[2] = column or "DC1", "write", command
        rows.append(row)
    return True


def _cards(ctx: Dict[str, Any]) -> List[str]:
    found = []
    if not _on(ctx, "checkBox_S1_DC1", True):
        return found
    for card, pf_key, dc_key in _CARDS:
        if not _on(ctx, card):
            continue
        if dc_key in ctx and not _on(ctx, dc_key):
            continue
        text = str(ctx.get(pf_key) or "").strip()
        if text:
            found.append(text)
    return found


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """每个已勾选功率点：直流曲线、台架等待、采集（第 7 列）和 1 秒间隔。"""
    from utils.matrix_recording_commands import row_ac_wait_idn
    from utils.reconnect_blockly import plan_reconnect_rows

    from utils.blockly_experiments.flicker import _clock_tenths, _split_clocks

    kept, _volts, _freqs, boots, measures = _split_clocks(actions)
    rows, skipped, errors = plan_reconnect_rows(kept, store, context)
    if errors:
        return rows, skipped, errors
    ctx = _merged(actions, context)
    head, tail = _before_ac_off(rows)
    extra: List[Any] = []
    if _on(ctx, "checkBox_S1", True):
        boot = _clock_tenths(boots, 0, ctx, "textEdit_S1_TIME", "comboBox_S1_TIME", "分钟")
        if boot:
            extra.append(_blockly_wait(boot))
    collect = _clock_tenths(measures, 0, ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "分钟")
    pause = _clock_tenths(boots, 1, ctx, "textEdit_S3_TIME_3", "comboBox_S3_TIME_3", "秒")
    for pf in _cards(ctx):
        if not _append_curve(extra, errors, store, ctx, pf):
            return rows, skipped, errors
        if pause:
            extra.append(_blockly_wait(pause))
        extra.append(row_ac_wait_idn(collect, slot=7))
        extra.append(row_ac_wait_idn(10, slot=8))
    return head + extra + tail, skipped, errors
