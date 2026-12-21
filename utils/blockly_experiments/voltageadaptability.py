# -*- coding: utf-8 -*-
"""电压适应性积木队列。压带优先走电压 list，调用 append_enabled_bands。"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.ovuf import (
    _muted,
    _set_plain,
    apply_boot,
    apply_voltage_lists,
    bench_boot_row,
    chroma_flag,
    page_on,
    prepare_bench_ui,
    split_power_program,
    _finish,
)

_RANGE_RE = re.compile(
    r"^\s*(?P<start>\d+(?:\.\d+)?)\s*(?P<sep>[-~～])\s*(?P<end>\d+(?:\.\d+)?)\s*$"
)
_POINT_RE = re.compile(r"^\s*(?P<num>\d+(?:\.\d+)?)\s*$")
_UNIT_SECONDS = {
    "s": 1.0,
    "sec": 1.0,
    "秒": 1.0,
    "min": 60.0,
    "m": 60.0,
    "分钟": 60.0,
    "ms": 0.001,
    "毫秒": 0.001,
    "h": 3600.0,
    "小时": 3600.0,
}


def _args(item: Dict[str, Any]) -> List[str]:
    return [str(part) for part in (item.get("args") or []) if str(part) != ""]


def _amount_unit(item: Dict[str, Any]) -> Tuple[str, str]:
    args = _args(item)
    if len(args) > 1 and args[-1].strip().lower() in _UNIT_SECONDS:
        return args[0], args[-1]
    return (args[0] if args else ""), "s"


def _dwell_seconds(amount: str, unit: str) -> str:
    """驻留写进压带时用秒。单位已经是秒就保留原文，避免 1 变成 1.0。"""
    text = str(amount or "").strip()
    factor = _UNIT_SECONDS.get(str(unit or "s").strip().lower())
    if not text:
        return "30"
    if factor is None or factor == 1.0:
        return text
    try:
        value = float(text) * factor
    except ValueError:
        return text
    if value == int(value):
        return str(int(value))
    return ("%.6f" % value).rstrip("0").rstrip(".")


def _span_token(text: str) -> str:
    """区间原样拼回。只写一个数时展开成起止相同的区间，parse_voltage_ladder_text 才认。"""
    raw = str(text or "").strip()
    ranged = _RANGE_RE.match(raw)
    if ranged:
        return "%s%s%s" % (ranged.group("start"), ranged.group("sep"), ranged.group("end"))
    point = _POINT_RE.match(raw)
    if point:
        number = point.group("num")
        return "%s-%s" % (number, number)
    return raw


def _band_count(text: str) -> int:
    count = 0
    for chunk in re.split(r"[\r\n,，;；]+", str(text or "")):
        chunk = chunk.strip()
        if chunk and not chunk.startswith("#"):
            count += 1
    return count


def _join_bands(pairs: Sequence[Tuple[str, str]]) -> str:
    parts = []
    for span, dwell in pairs:
        token = _span_token(span)
        if token:
            parts.append("%s@%s" % (token, dwell or "30"))
    return ",".join(parts)


def _pairs_before_test(actions: Sequence[Dict[str, Any]]) -> List[Tuple[str, str]]:
    """电压后面的每点驻留合成一段。没有电压块时不动，旧的整段 UList 继续走原路。"""
    pairs: List[Tuple[str, str]] = []
    pending: Optional[str] = None
    saw = False
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        if item.get("op") == "bench_test":
            break
        if str(item.get("op") or "") != "unmapped":
            continue
        key = str(item.get("key") or "").lower()
        if key == "voltspan":
            saw = True
            if pending is not None:
                pairs.append((pending, "30"))
            pending = _amount_unit(item)[0].strip()
            continue
        if key == "dwell" and pending is not None:
            amount, unit = _amount_unit(item)
            pairs.append((pending, _dwell_seconds(amount, unit)))
            pending = None
    if pending is not None:
        pairs.append((pending, "30"))
    return pairs if saw else []


def _enabled_sides(ui: Any) -> List[str]:
    sides: List[str] = []
    if page_on(ui, "checkBox_guoya_page", True):
        sides.append("guoya")
    if page_on(ui, "checkBox_qianya_page", False):
        sides.append("qianya")
    return sides


def _texts_for_sides(pairs: Sequence[Tuple[str, str]], ui: Any, sides: Sequence[str]) -> List[str]:
    if not sides:
        return []
    if len(sides) == 1:
        return [_join_bands(pairs)]
    counts = []
    for side in sides:
        widget = getattr(ui, "textEdit_VoltageLadder_%s" % side, None)
        raw = ""
        if widget is not None and hasattr(widget, "toPlainText"):
            raw = widget.toPlainText()
        counts.append(_band_count(raw))
    if sum(counts) == len(pairs):
        found = []
        index = 0
        for count in counts:
            found.append(_join_bands(pairs[index : index + count]))
            index += count
        return found
    found = []
    index = 0
    last = len(sides) - 1
    for pos, count in enumerate(counts):
        take = len(pairs) - index if pos == last else min(count, len(pairs) - index)
        found.append(_join_bands(pairs[index : index + take]))
        index += take
    return found


def _program_with_ladders(
    actions: Sequence[Dict[str, Any]],
    program: Sequence[Dict[str, Any]],
    ui: Any,
) -> List[Dict[str, Any]]:
    """有电压块就拼回 `230-253@30` 再交给 apply_voltage_lists。只有旧 UList 时原样交。"""
    pairs = _pairs_before_test(actions)
    if not pairs:
        return list(program)
    texts = _texts_for_sides(pairs, ui, _enabled_sides(ui))
    kept = [
        item
        for item in program
        if str(item.get("key") or "").lower() != "ulist"
    ]
    sides = _enabled_sides(ui)
    for text in texts:
        # 空串会被 program_texts 丢掉，占位空格保住过压/欠压的顺序，真正的空页再清掉。
        kept.append({"op": "unmapped", "key": "UList", "args": [text if str(text).strip() else " "]})
    for side, text in zip(sides, texts):
        if not str(text).strip():
            _set_plain(ui, "textEdit_VoltageLadder_%s" % side, "")
    return kept


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """电压和驻留拼回 list 后交给 parse_voltage_ladder_text。264.5 与 312 不改数。"""
    from dialogs.Dialog_thaivoltageadaptability import Ui_Dialog_thaivoltageadaptability
    from utils.reconnect_blockly import plan_reconnect_rows
    from utils.voltage_adaptability_commands import (
        _row_wt_async_marker,
        append_enabled_bands,
        read_update_rate,
        want_split_ov_uv_recording,
    )

    power, program = split_power_program(actions)
    base = plan_reconnect_rows(power, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaivoltageadaptability, power, context)
    with _muted(ui):
        apply_boot(ui, program, 0, "textEdit_S1_TIME", "comboBox_S1_TIME")
        apply_voltage_lists(ui, _program_with_ladders(actions, program, ui))
    phase = ui.comboBox_S1_AC_2.currentText()
    chroma = chroma_flag(context)
    ok, err, rate_interval_s, per_second = read_update_rate(ui)
    if not ok:
        return _finish(base, [], err or "电压适应性更新率无效")
    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    band: List[Any] = []
    wt_on = ui.checkBox_S2.isChecked()
    wt_armed = wt_on
    kw = {
        "rate_interval_s": rate_interval_s,
        "per_second_range": per_second,
        "global_rate_on": rate_interval_s is not None,
        "chroma_61800": chroma,
    }
    if want_split_ov_uv_recording(ui):
        ok_bands, band_err, metas_of, wt_armed = append_enabled_bands(
            ui, band, phase, list(range(3, 12)), "guoya", "checkBox_guoya_page",
            wt_armed=wt_armed, **kw,
        )
        if ok_bands and metas_of and wt_on:
            band.append(_row_wt_async_marker("WAIT_END"))
            wt_armed = True
        if ok_bands:
            ok_bands, band_err, metas_uf, wt_armed = append_enabled_bands(
                ui, band, phase, list(range(12, 21)), "qianya", "checkBox_qianya_page",
                wt_armed=wt_armed, **kw,
            )
            if ok_bands and metas_uf and wt_on:
                band.append(_row_wt_async_marker("WAIT_END"))
    else:
        ok_bands, band_err, _metas, wt_armed = append_enabled_bands(
            ui, band, phase, list(range(3, 12)), "guoya", "checkBox_guoya_page",
            wt_armed=wt_armed, **kw,
        )
        if ok_bands:
            ok_bands, band_err, _metas, wt_armed = append_enabled_bands(
                ui, band, phase, list(range(12, 21)), "qianya", "checkBox_qianya_page",
                wt_armed=wt_armed, **kw,
            )
        if ok_bands and wt_on and any(
            len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in band
        ):
            band.append(_row_wt_async_marker("WAIT_END"))
    if not ok_bands:
        return _finish(base, [], band_err or "电压适应性压带无效")
    extra.extend(band)
    return _finish(base, extra)
