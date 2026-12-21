# -*- coding: utf-8 -*-
"""直流分量积木队列。上电和关机沿用通用规划，功率点测量调用 append_dc_injection_measure。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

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


def _append_measure(
    rows: List[Any],
    *,
    wait: int,
    collect: int,
    wt_continuous: bool,
    wt_on: bool,
    include_wait: bool,
    first: bool,
    last: bool,
) -> None:
    from utils.dc_injection_commands import append_dc_injection_measure

    buf: List[Any] = []
    append_dc_injection_measure(
        buf,
        [],
        wait_01s=wait,
        collect_01s=collect,
        wt_continuous=wt_continuous,
        wt_on=wt_on,
        include_wait=include_wait and wait > 0,
        first_point=first,
        last_point=last,
    )
    replaced = False
    for row in buf:
        if (
            include_wait
            and wait > 0
            and not replaced
            and row[0] == "AC"
            and row[1] == "query"
            and str(row[2]) == "*IDN?"
            and row[9] == wait
            and not row[6]
        ):
            rows.append(_blockly_wait(wait))
            replaced = True
            continue
        rows.append(row)


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    from utils.reconnect_blockly import _record_flags, plan_reconnect_rows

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
    steps = [step for step in (3, 4, 5, 6) if _on(ctx, "checkBox_S%d" % step)]
    if not steps:
        return head + extra + tail, skipped, errors
    wt_on, continuous = _record_flags(ctx)
    collect = _clock_tenths(measures, 0, ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "分钟")
    pause = _clock_tenths(boots, 1, ctx, "textEdit_S3_TIME_3", "comboBox_S3_TIME_3", "分钟")
    startup_pf = str(ctx.get("textEdit_S1_DC1_PF") or "").strip()
    dc_on = _on(ctx, "checkBox_S1_DC1", True)
    for index, step in enumerate(steps):
        pf = str(ctx.get("textEdit_S%d_DC_PF" % step) or "").strip()
        # 对话框只在步骤 3、且功率%和启机相同时跳过曲线和点间等待。
        same_as_boot = step == 3 and pf == startup_pf
        step_dc = "checkBox_S%d_DC1" % step
        if dc_on and not same_as_boot and (step_dc not in ctx or _on(ctx, step_dc)):
            if not pf:
                errors.append("直流分量功率点 %s 是空的" % step)
                return rows, skipped, errors
            if not _append_curve(extra, errors, store, ctx, pf):
                return rows, skipped, errors
        _append_measure(
            extra,
            wait=pause,
            collect=collect,
            wt_continuous=continuous,
            wt_on=wt_on,
            include_wait=not same_as_boot,
            first=index == 0,
            last=index == len(steps) - 1,
        )
    return head + extra + tail, skipped, errors
