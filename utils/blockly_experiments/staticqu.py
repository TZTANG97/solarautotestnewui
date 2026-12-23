# -*- coding: utf-8 -*-
"""静态 Q(U)：电压百分比和功率阶梯在句子里各是一条逗号名单。

基准电压、频率、每点驻留认句子里的通用块。表单还是旧值时，队列跟句子。
每点驻留是台架等待，不发给交流源。经典句没有的 5 分钟启机不补。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.ac_scpi_commands import (
    append_freq_set,
    append_legacy_three_phase_setpoints,
    append_volt_set,
)
from utils.ac_voltage_guard import make_volt_check_row
from utils.blockly_bench_rows import iv_commands_for
from utils.blockly_dispatch import wait_to_tenths
from utils.dynamic_qu_commands import parse_voltage_ladder
from utils.matrix_recording_commands import row_wt_async_marker
from utils.reconnect_blockly import (
    _context_map,
    _record_flags,
    _truthy,
    phase_mode_text,
    plan_reconnect_rows,
)

_WRITE_RE = re.compile(r"EQID\^([^,;]+),write\^([^^,;]+)\^([^;]*);", re.I)
_FRAGMENT_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)%?$")
_UNIT = {
    "秒": "s",
    "s": "s",
    "分钟": "min",
    "分": "min",
    "min": "min",
    "毫秒": "ms",
    "ms": "ms",
    "小时": "h",
    "时": "h",
}


def ordered_writes(code: str) -> List[Tuple[str, str, str]]:
    """按出现顺序取出写值。名单里的逗号留在数值里。"""
    from utils.blockly_command_profile import _drop_flow_markers

    text = _drop_flow_markers(re.sub(r"\s+", "", str(code or "")))
    found: List[Tuple[str, str, str]] = []
    for match in _WRITE_RE.finditer(text):
        bits = match.group(3).split("^")
        found.append(
            (
                match.group(2),
                bits[0] if bits else "",
                bits[1] if len(bits) > 1 else "",
            )
        )
    return found


def sentence_writes(code: str) -> Dict[str, Tuple[str, str]]:
    """从原句取出写值。同名键留最后一次，名单里的逗号不拆开。"""
    found: Dict[str, Tuple[str, str]] = {}
    for key, value, unit in ordered_writes(code):
        found[key] = (value, unit)
    return found


def _hits(pairs: Sequence[Tuple[str, str, str]], key: str) -> List[Tuple[str, str, str]]:
    want = key.lower()
    return [item for item in pairs or [] if str(item[0]).lower() == want and str(item[1]).strip()]


def without_step_words(actions: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """上电电压频率留下。后面的设电压、设频率、采集和台架等待交给本试验规划，避免多出一轮。"""
    seen_volt = False
    seen_freq = False
    kept: List[Dict[str, Any]] = []
    for item in actions or []:
        if not isinstance(item, dict):
            kept.append(item)
            continue
        op = str(item.get("op") or "")
        if op in ("boot_time", "reconnect_dwell"):
            continue
        key = str(item.get("key") or "").upper()
        if op == "write" and key == "VOLT":
            if seen_volt:
                continue
            seen_volt = True
        elif op == "write" and key == "FREQ":
            if seen_freq:
                continue
            seen_freq = True
        kept.append(item)
    return kept


def clean_actions(actions: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """丢掉被逗号拆出来的纯数字碎片，避免通用规划报缺命令。"""
    kept: List[Dict[str, Any]] = []
    for item in actions or []:
        if isinstance(item, dict) and item.get("op") == "unmapped":
            if _FRAGMENT_RE.match(str(item.get("key") or "").strip()):
                continue
        kept.append(item)
    return kept


def _code(context: Optional[Dict[str, Any]]) -> str:
    if not isinstance(context, dict):
        return ""
    return str(context.get("blocklyCode") or context.get("blockly_code") or "")


def _pick(writes: Dict[str, Tuple[str, str]], ctx: Dict[str, Any], key: str, default: str = "") -> str:
    if key in writes and str(writes[key][0]).strip():
        return str(writes[key][0]).strip()
    raw = ctx.get(key)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip()


def _unit(raw: Any, default: str = "s") -> str:
    text = str(raw or "").strip()
    if not text:
        return default
    return _UNIT.get(text, text)


def _pick_unit(
    writes: Dict[str, Tuple[str, str]],
    ctx: Dict[str, Any],
    key: str,
    combo: str,
    default: str = "s",
) -> str:
    if key in writes and str(writes[key][1]).strip():
        return _unit(writes[key][1], default)
    if combo in ctx and str(ctx.get(combo) or "").strip():
        return _unit(ctx.get(combo), default)
    return default


def _fnum(text: Any, fallback: float) -> float:
    try:
        return float(str(text).strip().replace("%", ""))
    except (TypeError, ValueError):
        return float(fallback)


def _empty() -> List[Any]:
    return ["" for _ in range(10)]


def bench_wait(tenths: int) -> List[Any]:
    row = _empty()
    row[0], row[1], row[3] = "BLOCKLY", "wait", str(int(tenths))
    return row


def insert_before_ac_off(rows: Sequence[Sequence[Any]], extra: Sequence[Sequence[Any]]) -> List[List[Any]]:
    body = [list(row) for row in rows]
    if not extra:
        return body
    index = None
    for at, row in enumerate(body):
        if row and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP OFF":
            index = at
    if index is None:
        body.extend(list(row) for row in extra)
        return body
    return body[:index] + [list(row) for row in extra] + body[index:]


def dc_channels(actions: Sequence[Dict[str, Any]]) -> List[Tuple[str, int, Dict[str, Any]]]:
    order: List[str] = []
    buckets: Dict[str, Dict[str, Any]] = {}
    for item in actions or []:
        if not isinstance(item, dict) or item.get("op") != "dc_iv_field":
            continue
        equ = str(item.get("equId") or "DC1")
        if equ not in buckets:
            order.append(equ)
            buckets[equ] = {}
        buckets[equ][str(item.get("field") or "")] = item.get("value")
    out: List[Tuple[str, int, Dict[str, Any]]] = []
    for equ in order:
        fields = buckets[equ]
        if not all(name in fields for name in ("vmp", "imp", "voc", "isc", "pf")):
            continue
        number = int(equ[2:]) if equ.upper().startswith("DC") and equ[2:].isdigit() else 1
        out.append((equ, number, fields))
    return out


def s1_dc_on(ctx: Dict[str, Any], number: int) -> bool:
    key = "checkBox_S1_DC%d" % number
    if key not in ctx:
        return True
    return _truthy(ctx.get(key), True)


def step_dc_on(ctx: Dict[str, Any], number: int, step: Optional[int]) -> bool:
    if not s1_dc_on(ctx, number):
        return False
    if step is None:
        return True
    key = "checkBox_S%d_DC%d" % (step, number)
    if key not in ctx:
        return True
    return _truthy(ctx.get(key), True)


def _pf_close(left: Any, right: Any) -> bool:
    try:
        a = float(str(left).strip().replace("%", ""))
        b = float(str(right).strip().replace("%", ""))
    except (TypeError, ValueError):
        return False
    if 0 < a <= 1:
        a *= 100.0
    if 0 < b <= 1:
        b *= 100.0
    return abs(a - b) <= 1e-6


def iv_rows(
    store: Any,
    equ_id: str,
    fields: Dict[str, Any],
    pf: Any,
    *,
    full_chain: bool,
) -> Tuple[List[List[Any]], str]:
    commands, err, column = iv_commands_for(
        store,
        equ_id,
        {
            "vmp": fields.get("vmp"),
            "imp": fields.get("imp"),
            "voc": fields.get("voc"),
            "isc": fields.get("isc"),
            "pf": pf,
        },
    )
    if err or not commands:
        return [], err or "直流曲线无法生成"
    rows: List[List[Any]] = []
    for cmd in commands:
        text = str(cmd)
        if (not full_chain) and ("MODE" in text or "SELect" in text or "SAS:MODE" in text):
            continue
        row = _empty()
        row[0], row[1], row[2] = column or "DC1", "write", text
        rows.append(row)
    return rows, ""


def _startup_phase(actions: Sequence[Dict[str, Any]], ctx: Dict[str, Any]) -> Tuple[str, str, str, str, str]:
    phase = ""
    va = vb = vc = freq = ""
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        if op == "reconnect_phase" and not phase:
            phase = phase_mode_text(item.get("value"))
        elif op == "ac_phase_volt":
            if item.get("phase") == "c":
                vc = str(item.get("value") or vc)
            else:
                vb = str(item.get("value") or vb)
        elif op == "write" and str(item.get("key") or "").upper() == "VOLT" and not va:
            args = item.get("args") or []
            va = str(args[0] if args else "")
        elif op == "write" and str(item.get("key") or "").upper() == "FREQ" and not freq:
            args = item.get("args") or []
            freq = str(args[0] if args else "")
    if not phase:
        phase = phase_mode_text(ctx.get("comboBox_S1_AC_2") or "三相")
    if not va:
        va = str(ctx.get("textEdit_S1_AC_VOLT") or "230")
    if not vb:
        vb = str(ctx.get("textEdit_S1_AC_VOLT_2") or va)
    if not vc:
        vc = str(ctx.get("textEdit_S1_AC_VOLT_3") or va)
    if not freq:
        freq = str(ctx.get("textEdit_S1_AC_FR") or "50")
    return phase, va, vb, vc, freq


def _chroma(ctx: Dict[str, Any]) -> Optional[bool]:
    if "chroma61800" not in ctx:
        return None
    return _truthy(ctx.get("chroma61800"), False)


def append_ac_point(rows: List[List[Any]], phase: str, v1: float, v2: float, v3: float, freq: str, chroma: Optional[bool]) -> None:
    if phase == "单相":
        append_volt_set(rows, "单相", v1, chroma_61800=chroma)
        append_freq_set(rows, "单相", freq, chroma_61800=chroma)
        return
    if abs(v1 - v2) < 1e-9 and abs(v1 - v3) < 1e-9:
        append_volt_set(rows, "三相", v1, edit_all=True, chroma_61800=chroma)
        append_freq_set(rows, "三相", freq, edit_all=True, chroma_61800=chroma)
        return
    append_legacy_three_phase_setpoints(rows, v1, v2, v3, freq)


def _pair_powers(levels: Sequence[float], count: int) -> List[Optional[float]]:
    if not levels:
        return [None] * count
    if len(levels) == 1:
        return [levels[0]] * count
    if len(levels) == count:
        return list(levels)
    paired: List[Optional[float]] = []
    for index in range(count):
        paired.append(levels[index] if index < len(levels) else 100.0)
    return paired


def qu_step_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any,
    ctx: Dict[str, Any],
    writes: Dict[str, Tuple[str, str]],
    *,
    project: str,
    async_always: bool,
    pairs: Optional[Sequence[Tuple[str, str, str]]] = None,
) -> Tuple[List[List[Any]], List[str]]:
    ladder = _pick(writes, ctx, "textEdit_VoltageLadder", "")
    percents = parse_voltage_ladder(ladder)
    if not percents:
        return [], []
    powers = _pair_powers(parse_voltage_ladder(_pick(writes, ctx, "textEdit_PowerLadder", "")), len(percents))
    phase, va, vb, vc, boot_freq = _startup_phase(actions, ctx)
    found = list(pairs or [])
    un_hits = _hits(found, "textEdit_VoltageLadder_Un")
    volt_hits = _hits(found, "VOLT")
    if un_hits:
        base_text = un_hits[-1][1]
    elif len(volt_hits) >= 2:
        base_text = volt_hits[-1][1]
    else:
        base_text = _pick(writes, ctx, "textEdit_VoltageLadder_Un", va)
    base = _fnum(base_text, _fnum(va, 230))
    base_b = _fnum(vb, base)
    base_c = _fnum(vc, base)
    fr_hits = _hits(found, "textEdit_VoltageLadder_FR")
    freq_hits = _hits(found, "FREQ")
    if fr_hits:
        freq = fr_hits[-1][1]
    elif len(freq_hits) >= 2:
        freq = freq_hits[-1][1]
    else:
        freq = _pick(writes, ctx, "textEdit_VoltageLadder_FR", boot_freq)
    boots = _hits(found, "BootTime")
    unit = _pick_unit(writes, ctx, "textEdit_VoltageLadder_TIME", "comboBox_VoltageLadder_TIME", "s")
    if boots:
        default_wait = boots[-1][1]
        unit = _unit(boots[-1][2], unit)
    else:
        default_wait = _pick(writes, ctx, "textEdit_VoltageLadder_TIME", "0")
    from utils.staticqu_recording import pair_row_waits

    dwell_hits = _hits(found, "textEdit_DwellLadder")
    dwell_raw = dwell_hits[-1][1] if dwell_hits else _pick(writes, ctx, "textEdit_DwellLadder", "")
    row_waits = pair_row_waits(dwell_raw, len(percents), default_wait)
    row_tenths = [wait_to_tenths(item, unit) or wait_to_tenths(default_wait, unit) for item in row_waits]
    chroma = _chroma(ctx)
    channels = [item for item in dc_channels(actions) if s1_dc_on(ctx, item[1])]
    s2 = _truthy(ctx.get("checkBox_S2"), True) if "checkBox_S2" in ctx else True
    wt_on, continuous = _record_flags(ctx)
    use_async = async_always or (wt_on and continuous)
    split_collect = (not async_always) and wt_on and (not continuous) and project == "静态QU"
    rows: List[List[Any]] = []
    errors: List[str] = []
    prev: Any = object()
    full_done = False
    for index, (power, pct) in enumerate(zip(powers, percents)):
        if power is not None and power != prev:
            if index == 0 and all(_pf_close(fields.get("pf"), power) for _equ, _num, fields in channels):
                prev = power
            else:
                for equ, _number, fields in channels:
                    added, err = iv_rows(store, equ, fields, power, full_chain=not full_done)
                    if err:
                        errors.append(err)
                        return rows, errors
                    rows.extend(added)
                full_done = True
                prev = power
        v1 = round(base * pct / 100.0, 2)
        v2 = round(base_b * pct / 100.0, 2)
        v3 = round(base_c * pct / 100.0, 2)
        append_ac_point(rows, phase, v1, v2, v3, freq, chroma)
        if use_async and index == 0:
            rows.append(row_wt_async_marker("ASYNC_START"))
        tenths = row_tenths[index] if index < len(row_tenths) else wait_to_tenths(default_wait, unit)
        if split_collect:
            collect = _empty()
            collect[0], collect[1], collect[2] = "AC", "query", "*IDN?"
            collect[6] = str(int(tenths))
            rows.append(collect)
        else:
            rows.append(bench_wait(tenths))
        if s2:
            targets = {1: v1} if phase == "单相" else {1: v1, 2: v2, 3: v3}
            rows.append(make_volt_check_row(project, power, pct, phase, freq, targets))
    if use_async and percents:
        rows.append(row_wt_async_marker("WAIT_END"))
    return rows, errors


def plan_qu_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
    *,
    project: str,
    async_always: bool,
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
    extra, step_errors = qu_step_rows(
        actions,
        store,
        ctx,
        writes,
        project=project,
        async_always=async_always,
        pairs=pairs,
    )
    if step_errors:
        return rows, skipped, list(errors) + step_errors
    return insert_before_ac_off(rows, extra), skipped, errors


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    return plan_qu_rows(actions, store, context, project="静态QU", async_always=False)
