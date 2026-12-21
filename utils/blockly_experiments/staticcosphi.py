# -*- coding: utf-8 -*-
"""静态 Cos(φ)：功率阶梯每一档重下直流曲线，驻留是台架等待。

句子里的功率名单含逗号，通用规划会拆成缺命令。这里按原句恢复名单。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.staticqu import (
    _code,
    _context_map,
    _fnum,
    _hits,
    _pick,
    _pick_unit,
    _record_flags,
    _truthy,
    _unit,
    bench_wait,
    clean_actions,
    dc_channels,
    insert_before_ac_off,
    iv_rows,
    ordered_writes,
    plan_reconnect_rows,
    s1_dc_on,
    sentence_writes,
    step_dc_on,
    wait_to_tenths,
    without_step_words,
)
from utils.dynamic_cosphi_commands import parse_power_ladder
from utils.matrix_recording_commands import row_wt_async_marker


def _step_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any,
    ctx: Dict[str, Any],
    writes: Dict[str, Tuple[str, str]],
    *,
    scale: bool,
    pairs: Optional[Sequence[Tuple[str, str, str]]] = None,
) -> Tuple[List[List[Any]], List[str]]:
    levels = parse_power_ladder(_pick(writes, ctx, "textEdit_PowerLadder", ""))
    if not levels:
        return [], []
    base = _fnum(_pick(writes, ctx, "textEdit_S3_DC_PF", "100"), 100.0)
    boots = _hits(list(pairs or []), "BootTime")
    if boots:
        tenths = wait_to_tenths(boots[-1][1], _unit(boots[-1][2], "s"))
    else:
        tenths = wait_to_tenths(
            _pick(writes, ctx, "textEdit_S3_TIME_2", "0"),
            _pick_unit(writes, ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "s"),
        )
    wt_on, continuous = _record_flags(ctx)
    if "checkBox_S2" in ctx:
        wt_on = _truthy(ctx.get("checkBox_S2"), True) and wt_on
    use_async = bool(wt_on and continuous)
    step_no = 3 if scale else None
    channels = [
        item
        for item in dc_channels(actions)
        if (step_dc_on(ctx, item[1], step_no) if scale else s1_dc_on(ctx, item[1]))
    ]
    rows: List[List[Any]] = []
    errors: List[str] = []
    full_done = False
    for index, pct in enumerate(levels):
        point_pf = pct * base / 100.0 if scale else pct
        # 静态每次整段曲线；动态从第二档起去掉 MODE/SELECT，和对话框一致。
        full_chain = True if not scale else (not full_done)
        emitted = False
        for equ, _number, fields in channels:
            added, err = iv_rows(store, equ, fields, point_pf, full_chain=full_chain)
            if err:
                errors.append(err)
                return rows, errors
            rows.extend(added)
            emitted = True
        if emitted:
            full_done = True
        if use_async and index == 0:
            rows.append(row_wt_async_marker("ASYNC_START"))
        rows.append(bench_wait(tenths))
    if use_async and levels:
        rows.append(row_wt_async_marker("WAIT_END"))
    return rows, errors


def plan_cosphi_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
    *,
    scale: bool,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    ctx = _context_map(context)
    code = _code(context)
    writes = sentence_writes(code)
    pairs = ordered_writes(code)
    rows, skipped, errors = plan_reconnect_rows(
        without_step_words(clean_actions(actions)), store, context
    )
    if errors:
        return rows, skipped, errors
    extra, step_errors = _step_rows(actions, store, ctx, writes, scale=scale, pairs=pairs)
    if step_errors:
        return rows, skipped, list(errors) + step_errors
    return insert_before_ac_off(rows, extra), skipped, errors


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    return plan_cosphi_rows(actions, store, context, scale=False)
