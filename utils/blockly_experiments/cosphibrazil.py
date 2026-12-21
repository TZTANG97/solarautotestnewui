# -*- coding: utf-8 -*-
"""Cos(φ)_Brazil：各档功率在句子的一条名单里。采集时长、第 9 步电压也认句子。

表单还是旧值时，队列跟句子里的功率和电压。驻留是台架等待。
功率计连续录时在首尾加连续录标记，和 rewrite_power_point_dwells 一样。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.ac_scpi_commands import append_volt_set
from utils.blockly_experiments.staticqu import (
    _chroma,
    _code,
    _context_map,
    _hits,
    _pick,
    _pick_unit,
    _record_flags,
    _startup_phase,
    _truthy,
    _unit,
    bench_wait,
    clean_actions,
    dc_channels,
    insert_before_ac_off,
    iv_rows,
    ordered_writes,
    plan_reconnect_rows,
    sentence_writes,
    step_dc_on,
    wait_to_tenths,
    without_step_words,
)
from utils.matrix_recording_commands import row_wt_async_marker


def _checked(ctx: Dict[str, Any], name: str) -> bool:
    if name not in ctx:
        return False
    return _truthy(ctx.get(name), False)


def _parse_points(text: str) -> List[Tuple[int, str]]:
    points: List[Tuple[int, str]] = []
    for part in str(text or "").replace("，", ",").split(","):
        piece = part.strip()
        if not piece or ":" not in piece:
            continue
        step_text, power = piece.split(":", 1)
        try:
            step = int(step_text.strip())
        except ValueError:
            continue
        if step < 3 or step > 9:
            continue
        points.append((step, power.strip() or "100"))
    return points


def _widget_points(ctx: Dict[str, Any], writes: Dict[str, Tuple[str, str]]) -> List[Tuple[int, str]]:
    points: List[Tuple[int, str]] = []
    for step in range(3, 10):
        if not _checked(ctx, "checkBox_S%d" % step):
            continue
        points.append((step, _pick(writes, ctx, "textEdit_S%d_DC_PF" % step, "100")))
    return points


def _step_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any,
    ctx: Dict[str, Any],
    writes: Dict[str, Tuple[str, str]],
    pairs: Sequence[Tuple[str, str, str]],
) -> Tuple[List[List[Any]], List[str]]:
    if "textEdit_CosPointList" in writes:
        points = _parse_points(writes["textEdit_CosPointList"][0])
    else:
        points = _widget_points(ctx, writes)
    if not points:
        return [], []
    found = list(pairs or [])
    meases = _hits(found, "MeasTime")
    if meases:
        tenths = wait_to_tenths(meases[-1][1], _unit(meases[-1][2], "s"))
    else:
        tenths = wait_to_tenths(
            _pick(writes, ctx, "textEdit_S3_TIME_2", "0"),
            _pick_unit(writes, ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "s"),
        )
    phase, _va, _vb, _vc, _freq = _startup_phase(actions, ctx)
    chroma = _chroma(ctx)
    volts = _hits(found, "VOLT")
    if len(volts) >= 2:
        ac_on = True
        ac_volt = volts[-1][1]
    elif "textEdit_CosPointList" in writes:
        ac_on = False
        ac_volt = ""
    else:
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
    for step, pf in points:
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
            append_volt_set(rows, phase, ac_volt, chroma_61800=chroma)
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
    code = _code(context)
    writes = sentence_writes(code)
    pairs = ordered_writes(code)
    rows, skipped, errors = plan_reconnect_rows(
        without_step_words(clean_actions(actions)), store, context
    )
    if errors:
        return rows, skipped, errors
    extra, step_errors = _step_rows(actions, store, ctx, writes, pairs)
    if step_errors:
        return rows, skipped, list(errors) + step_errors
    return insert_before_ac_off(rows, extra), skipped, errors
