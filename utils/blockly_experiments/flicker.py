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


def _dc_out(channel: int, state: str) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[2] = "DC%d" % channel, "write", "OUTP %s" % state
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


def _gt75_mode(ctx: Dict[str, Any]) -> bool:
    if _on(ctx, "radio_gt75", False):
        return True
    return str(ctx.get("_mode") or "").strip().lower() == "gt75"


def _wt_mode(ctx: Dict[str, Any]) -> bool:
    if _gt75_mode(ctx):
        return False
    if _on(ctx, "radio_dewetron", False):
        return False
    return str(ctx.get("_mode") or "").strip().lower() != "dewetron"


def _flicker_count_text(ctx: Dict[str, Any]) -> str:
    if _on(ctx, "checkBox_S3"):
        raw = str(ctx.get("textEdit_S3_CYCLE_TIME") or "").strip()
        if raw:
            return raw
    return "12"


def _split_clocks(actions: Sequence[Dict[str, Any]]):
    """采集、等待按句子走。后一笔电压、频率盖过上电，不再当成重联点另发一次。"""
    volts: List[str] = []
    freqs: List[str] = []
    boots: List[Any] = []
    measures: List[Any] = []
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        key = str(item.get("key") or "").upper()
        if op == "boot_time":
            boots.append((item.get("amount"), item.get("unit") or "min"))
            continue
        if op == "reconnect_dwell":
            measures.append((item.get("amount"), item.get("unit") or "s"))
            continue
        args = list(item.get("args") or [])
        text = str(args[0] if args else "").strip()
        if op == "write" and key == "VOLT" and text:
            volts.append(text)
        elif op == "write" and key == "FREQ" and text:
            freqs.append(text)
    kept: List[Dict[str, Any]] = []
    volt_used = False
    freq_used = False
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        key = str(item.get("key") or "").upper()
        if op in ("boot_time", "reconnect_dwell"):
            continue
        if op == "write" and key == "VOLT":
            if volt_used:
                continue
            volt_used = True
            if len(volts) > 1:
                item = dict(item)
                item["args"] = [volts[-1]]
            kept.append(item)
            continue
        if op == "write" and key == "FREQ":
            if freq_used:
                continue
            freq_used = True
            if len(freqs) > 1:
                item = dict(item)
                item["args"] = [freqs[-1]]
            kept.append(item)
            continue
        kept.append(item)
    return kept, volts, freqs, boots, measures


def _clock_tenths(pairs, index, ctx, amount_key, unit_key, default_unit):
    from utils.blockly_dispatch import wait_to_tenths

    if 0 <= index < len(pairs):
        amount, unit = pairs[index]
        if amount is None or str(amount).strip() == "":
            return 0
        return wait_to_tenths(amount, unit or default_unit)
    return _tenths(ctx, amount_key, unit_key, default_unit)


def _cycle_times(ctx: Dict[str, Any]) -> int:
    """对话框在次数大于 1 时把已经生成的一组再复制。1、2、3 都复制。"""
    raw = str(ctx.get("textEdit_S3_CYCLE_TIME") or "").strip()
    try:
        times = int(float(raw))
    except ValueError:
        return 1
    return times if times > 0 else 1


def _pulses_per_group(ctx: Dict[str, Any]) -> int:
    per = str(ctx.get("comboBox_S2_PER_FLICK_COUNT") or "3").strip()
    return {"1": 1, "2": 2, "3": 3}.get(per, 0)


def _cycle_seconds(ctx: Dict[str, Any]) -> int:
    raw = ctx.get("_flicker_cycle_sec")
    try:
        if raw not in (None, ""):
            return int(float(raw))
    except (TypeError, ValueError):
        pass
    return 600


def _dc_switch_rows(ctx: Dict[str, Any], second: bool) -> List[List[Any]]:
    rows: List[List[Any]] = []
    for channel in (1, 2, 3, 4):
        if not _on(ctx, "checkBox_S1_DC%d" % channel, channel == 1):
            continue
        if second:
            flag = "checkBox_S3_DC%d_2" % channel
            combo = "comboBox_S3_DC%d_2" % channel
        else:
            flag = "checkBox_S3_DC%d" % channel
            combo = "comboBox_S3_DC%d" % channel
        if not _on(ctx, flag, channel == 1):
            continue
        state = _out_state(ctx.get(combo))
        if state:
            rows.append(_dc_out(channel, state))
    return rows


def _group_wait_tenths(row: Sequence[Any]) -> int:
    if row and row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]).strip():
        return int(float(row[3]))
    return 0


def _append_cycle_padding(step: List[List[Any]], cycle_seconds: int) -> None:
    """和对话框一样，一组用掉的等待不够一个周期时，末尾补到周期。"""
    used_seconds = sum(_group_wait_tenths(row) for row in step) / 10.0
    remain = int(max(0.0, float(cycle_seconds) - used_seconds))
    if remain > 0:
        step.append(_blockly_wait(remain * 10))


def _one_flicker_group(
    ctx: Dict[str, Any], first_gap: int, dwell: int, between: int
) -> List[List[Any]]:
    """每组 1 只有一次闪变，不用组间间隔。每组 2、3 在相邻两次之间放闪变间隔，最后一次后面不放。"""
    pulses = _pulses_per_group(ctx)
    step: List[List[Any]] = []
    for index in range(pulses):
        gap = first_gap if index == 0 else between
        if gap:
            step.append(_blockly_wait(gap))
        step.extend(_dc_switch_rows(ctx, False))
        if dwell:
            step.append(_blockly_wait(dwell))
        step.extend(_dc_switch_rows(ctx, True))
    _append_cycle_padding(step, _cycle_seconds(ctx))
    return step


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


def _wt_group(ctx: Dict[str, Any], volt: str, freq: str) -> List[List[Any]]:
    count = _flicker_count_text(ctx)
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


def _gt75_seconds(ctx: Dict[str, Any], amount_key: str, unit_key: str, default_s: float) -> float:
    raw = ctx.get(amount_key)
    try:
        value = float(str(raw).strip()) if raw not in (None, "") else float(default_s)
    except (TypeError, ValueError):
        value = float(default_s)
    unit = str(ctx.get(unit_key) or "").strip()
    if unit in ("分钟", "min", "m"):
        return value * 60.0
    if unit in ("毫秒", "ms"):
        return value / 1000.0
    return value


def _gt75_dc_rows(
    ctx: Dict[str, Any], store: Any, level: int, errors: List[str]
) -> List[List[Any]]:
    """0% 关直流。其它档按该功率百分比写 IV，再打开输出。"""
    from utils.blockly_bench_rows import append_dc_setup, iv_commands_for

    rows: List[List[Any]] = []
    for channel in (1, 2, 3, 4):
        if not _on(ctx, "checkBox_S1_DC%d" % channel, channel == 1):
            continue
        if level <= 0:
            rows.append(_dc_out(channel, "OFF"))
            continue
        commands, err, column = iv_commands_for(
            store,
            "DC%d" % channel,
            {
                "vmp": ctx.get("textEdit_S1_DC%d_VOLT" % channel),
                "imp": ctx.get("textEdit_S1_DC%d_CURR" % channel),
                "voc": ctx.get("textEdit_S1_DC%d_Voc" % channel),
                "isc": ctx.get("textEdit_S1_DC%d_Isc" % channel),
                "pf": str(level),
            },
        )
        if err or not commands:
            errors.append(err or "DC%d 在 %d%% 曲线未写入" % (channel, level))
            continue
        append_dc_setup(rows, equ_id="DC%d" % channel, commands=commands, output_on=True, column=column)
    return rows


def _dew_acq(command: str) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[2] = "DEWETRON", "write", command
    return row


def _append_gt75_rows(
    ctx: Dict[str, Any], store: Any, errors: List[str]
) -> List[List[Any]]:
    from utils.flicker_gt75 import parse_levels, plan_gt75_steps, seconds_to_ticks

    levels = parse_levels(str(ctx.get("textEdit_GT75_LEVELS") or ""))
    if not levels:
        errors.append("EN 50549 >75A 功率档为空，请填写 0–100 的百分数")
        return []
    dwell_s = _gt75_seconds(ctx, "textEdit_GT75_DWELL", "comboBox_GT75_DWELL", 600)
    settle_s = _gt75_seconds(ctx, "textEdit_GT75_SETTLE", "comboBox_GT75_SETTLE", 30)
    if dwell_s < 60:
        errors.append("EN 50549 >75A 每档 Pst 至少 60 秒")
        return []
    extra: List[List[Any]] = []
    for step in plan_gt75_steps(levels, dwell_s=dwell_s, settle_s=settle_s):
        kind = step.get("kind")
        if kind == "power":
            extra.extend(_gt75_dc_rows(ctx, store, int(step.get("level") or 0), errors))
        elif kind == "wait":
            tenths = seconds_to_ticks(float(step.get("seconds") or 0))
            if tenths:
                extra.append(_blockly_wait(tenths))
        elif kind == "dew_start":
            extra.append(_dew_acq(":ACQUISITION:START"))
        elif kind == "dew_stop":
            extra.append(_dew_acq(":ACQUISITION:STOP"))
    return extra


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
    """通用上电和关机之外，补启机。闪变指令只写一次。每组 1/2/3 都按循环次数复制整组。"""
    from utils.reconnect_blockly import plan_reconnect_rows

    kept, volts, freqs, boots, _measures = _split_clocks(actions)
    rows, skipped, errors = plan_reconnect_rows(kept, store, context)
    if errors:
        return rows, skipped, errors
    ctx = _merged(actions, context)
    volt = volts[-1] if volts else str(ctx.get("textEdit_S1_AC_VOLT") or "").strip()
    freq = freqs[-1] if freqs else str(ctx.get("textEdit_S1_AC_FR") or "").strip()
    head, tail = _before_ac_off(rows)
    extra: List[Any] = []
    if _on(ctx, "checkBox_S1", True):
        boot = _clock_tenths(boots, 0, ctx, "textEdit_S1_TIME", "comboBox_S1_TIME", "分钟")
        if boot:
            extra.append(_blockly_wait(boot))
    if _gt75_mode(ctx):
        extra.extend(_append_gt75_rows(ctx, store, errors))
        return head + extra + tail, skipped, errors
    if _on(ctx, "checkBox_S2", True) and _wt_mode(ctx):
        extra.extend(_wt_group(ctx, volt, freq))
    if _on(ctx, "checkBox_S3", True) and _pulses_per_group(ctx):
        first_gap = _clock_tenths(boots, 1, ctx, "textEdit_S2_TIME", "comboBox_S2_TIME", "分钟")
        dwell = _clock_tenths(boots, 2, ctx, "textEdit_S3_TIME", "comboBox_S3_TIME", "秒")
        between = _clock_tenths(boots, 3, ctx, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2", "分钟")
        step = _one_flicker_group(ctx, first_gap, dwell, between)
        for _ in range(_cycle_times(ctx)):
            extra.extend(list(row) for row in step)
    return head + extra + tail, skipped, errors
