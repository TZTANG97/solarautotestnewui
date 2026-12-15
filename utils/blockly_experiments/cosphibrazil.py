# -*- coding: utf-8 -*-
"""Cos(φ)_Brazil：各档功率勾选不在经典句子里，跟同一份 widgets 走对话框的 S3–S9。

句子里有的是每点驻留、第 9 步交流改压勾选和电压。驻留是台架等待。
功率计连续录时在首尾加连续录标记，和 rewrite_power_point_dwells 一样。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.ac_scpi_commands import append_volt_set
from utils.blockly_experiments.staticqu import (
    _chroma,
    _code,
    _context_map,
    _pick,
    _pick_unit,
    _record_flags,
    _startup_phase,
    _truthy,
    bench_wait,
    clean_actions,
    dc_channels,
    insert_before_ac_off,
    iv_rows,
    plan_reconnect_rows,
    sentence_writes,
    step_dc_on,
    wait_to_tenths,
)
from utils.matrix_recording_commands import row_wt_async_marker


def _checked(ctx: Dict[str, Any], name: str) -> bool:
    if name not in ctx:
        return False
    return _truthy(ctx.get(name), False)


def _step_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any,
    ctx: Dict[str, Any],
    writes: Dict[str, Tuple[str, str]],
) -> Tuple[List[List[Any]], List[str]]:
    points = [step for step in range(3, 10) if _checked(ctx, "checkBox_S%d" % step)]
    if not points:
        return [], []
    tenths = wait_to_tenths(
        _pick(writes, ctx, "textEdit_S3_TIME_2", "0"),
        _pick_unit(writes, ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "s"),
    )
    phase, _va, _vb, _vc, _freq = _startup_phase(actions, ctx)
    chroma = _chroma(ctx)
    ac_on = str(_pick(writes, ctx, "checkBox_S9_AC_Check", "")).strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
        "开启",
    )
    ac_volt = _pick(writes, ctx, "textEdit_S9_AC_Volt", "")
    wt_on, continuous = _record_flags(ctx)
    if "checkBox_S2" in ctx:
        wt_on = _truthy(ctx.get("checkBox_S2"), True) and wt_on
    use_async = bool(wt_on and continuous)
    rows: List[List[Any]] = []
    errors: List[str] = []
    started = False
    for step in points:
        pf = _pick(writes, ctx, "textEdit_S%d_DC_PF" % step, "100")
        channels = [item for item in dc_channels(actions) if step_dc_on(ctx, item[1], step)]
        # 对话框第 3 步功率写成 100 时不再重下曲线，只驻留。
        skip_iv = step == 3 and str(pf).strip() == "100"
        if not skip_iv:
            for equ, _number, fields in channels:
                added, err = iv_rows(store, equ, fields, pf, full_chain=True)
                if err:
                    errors.append(err)
                    return rows, errors
                rows.extend(added)
        if step == 9 and ac_on and ac_volt:
            before = len(rows)
            append_volt_set(rows, phase, ac_volt, chroma_61800=chroma)
            if before == len(rows):
                pass
        if use_async and not started:
            rows.append(row_wt_async_marker("ASYNC_START"))
            started = True
        rows.append(bench_wait(tenths))
    if use_async and started:
        rows.append(row_wt_async_marker("WAIT_END"))
    return rows, errors


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    ctx = _context_map(context)
    writes = sentence_writes(_code(context))
    rows, skipped, errors = plan_reconnect_rows(clean_actions(actions), store, context)
    if errors:
        return rows, skipped, errors
    extra, step_errors = _step_rows(actions, store, ctx, writes)
    if step_errors:
        return rows, skipped, list(errors) + step_errors
    return insert_before_ac_off(rows, extra), skipped, errors
