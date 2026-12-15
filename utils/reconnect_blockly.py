# -*- coding: utf-8 -*-
"""重连积木：按对话框同一套交流命令规划直接写入队列，不回填对话框。"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.ac_scpi_commands import (
    append_ac_startup_setpoints,
    append_freq_set,
    append_volt_set,
    resolve_chroma_61800,
)
from utils.reconnect_commands import append_reconnect_measure
from utils.wt_recording_mode import MODE_CONTINUOUS, MODE_SPLIT


def _empty_row() -> List[Any]:
    return ["" for _ in range(10)]


def _truthy(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("", "0", "false", "no", "off", "关闭", "否", "关"):
        return False
    if text in ("1", "true", "yes", "on", "开启", "是", "开"):
        return True
    return bool(value)


def phase_mode_text(value: Any) -> str:
    text = str(value or "").strip()
    if text.lower() in ("single", "1") or text == "单相":
        return "单相"
    if text.lower() in ("three", "3") or text == "三相":
        return "三相"
    return "单相"


def _context_map(context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(context, dict):
        return {}
    out: Dict[str, Any] = {}
    widgets = context.get("widgets")
    if isinstance(widgets, dict):
        out.update(widgets)
    for key, value in context.items():
        if key in ("widgets", "blocklyCode", "blockly_code", "commandProfile", "commandProfiles"):
            continue
        out.setdefault(key, value)
    return out


def _unit_text(value: Any, default: str = "秒") -> str:
    if value in (0, "0"):
        return "分钟" if default == "分钟" else "秒"
    text = str(value or "").strip()
    if not text:
        return default
    return text


def _dwell_tenths(amount: Any, unit: Any) -> Optional[int]:
    from utils.blockly_dispatch import wait_to_tenths

    text = str(amount if amount is not None else "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if value < 0:
        return None
    if value == 0:
        return 0
    return wait_to_tenths(value, unit)


def _record_flags(ctx: Dict[str, Any]) -> Tuple[bool, bool]:
    wt_on = True
    if "checkBox_S2" in ctx:
        wt_on = _truthy(ctx.get("checkBox_S2"), True)
    analyzer = str(ctx.get("analyzerMode") or ctx.get("_mode") or "").strip().lower()
    if analyzer in ("dew", "dewetron") or _truthy(ctx.get("radio_dewetron")):
        wt_on = False
    raw = ctx.get("recordMode")
    if raw is None:
        raw = ctx.get("comboBox_analyzer_recording_mode", ctx.get("comboBox_S3_record_mode"))
    continuous = True
    if raw is not None and str(raw).strip() != "":
        text = str(raw).strip().lower()
        if text in ("1", MODE_SPLIT, "split", "分开", "分开录") or "分开" in text:
            continuous = False
        elif text in ("0", MODE_CONTINUOUS, "continuous", "async") or "连续" in text:
            continuous = True
    return wt_on, continuous


def _enabled_list_rows(ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = ctx.get("RECONNECT_POINT_LIST_JSON")
    if isinstance(raw, list):
        data = raw
    else:
        text = str(raw or "").strip()
        if not text or text == "[]":
            return []
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return []
    if not isinstance(data, list):
        return []
    rows: List[Dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if not _truthy(item.get("enabled", True), True):
            continue
        volt = str(item.get("volt", "") or "").strip()
        freq = str(item.get("freq", "") or "").strip()
        if not volt and not freq:
            continue
        rows.append(
            {
                "volt": volt or "230",
                "freq": freq or "50",
                "dwell": str(item.get("dwell", "") or "").strip() or "0",
                "unit": str(item.get("unit") or "秒"),
            }
        )
    return rows


def _with_list_tail(actions: Sequence[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """句子里已有的点保持原样。列表更长时，把多出来的点接在后面。"""
    rows = [item for item in actions if isinstance(item, dict)]
    listed = _enabled_list_rows(ctx)
    if not listed:
        return rows
    present = 0
    for item in rows:
        if item.get("op") not in ("reconnect_volt", "reconnect_freq", "reconnect_dwell"):
            continue
        try:
            present = max(present, int(item.get("point") or 0))
        except (TypeError, ValueError):
            continue
    if len(listed) <= present:
        return rows
    extra: List[Dict[str, Any]] = []
    for index, row in enumerate(listed[present:], start=present + 1):
        extra.append({"op": "reconnect_volt", "point": index, "value": row["volt"], "equId": "AC1"})
        extra.append({"op": "reconnect_freq", "point": index, "value": row["freq"], "equId": "AC1"})
        extra.append(
            {
                "op": "reconnect_dwell",
                "point": index,
                "amount": row["dwell"],
                "unit": row["unit"],
                "equId": "AC1",
            }
        )
    last_point = -1
    for index, item in enumerate(rows):
        if item.get("op") in ("reconnect_volt", "reconnect_freq", "reconnect_dwell"):
            last_point = index
    if last_point < 0:
        return rows + extra
    return rows[: last_point + 1] + extra + rows[last_point + 1 :]


def _has_bench_program(actions: Sequence[Dict[str, Any]]) -> bool:
    """经典链：相数、直流 IV 或试验块。单纯一条 VOLT 仍走配置档原文。"""
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        if item.get("op") in ("dc_iv_field", "bench_test", "reconnect_phase"):
            return True
    return False


def _is_reconnect_program(actions: Sequence[Dict[str, Any]]) -> bool:
    for item in actions or []:
        if isinstance(item, dict) and item.get("op") in (
            "reconnect_volt",
            "reconnect_freq",
            "reconnect_dwell",
        ):
            return True
    return False


def _append_generic(
    item: Dict[str, Any],
    rows: List[List[Any]],
    skipped: List[str],
    errors: List[str],
    store: Any,
) -> None:
    from utils.blockly_dispatch import _blockly_row, _device_row, device_column

    op = str(item.get("op") or "")
    if op in ("struct", "reconnect_phase"):
        return
    if op == "unmapped":
        key = str(item.get("key") or "")
        equ_id = str(item.get("equId") or "")
        if item.get("role") == "not_instrument":
            skipped.append("%s %s" % (equ_id, key))
            return
        errors.append("缺命令 %s %s" % (equ_id, key))
        return
    if op == "wait":
        dwell = wait_to_tenths(item.get("amount"), item.get("unit"))
        if dwell <= 0:
            return
        rows.append(_blockly_row("wait", command=str(dwell)))
        return
    if op == "compare":
        equ_id = str(item.get("equId") or "")
        column = device_column(equ_id, store)
        key = str(item.get("key") or "")
        command = ""
        if store is not None and key:
            found = store.lookup(equ_id, key)
            if found:
                command = str(found.get("comContent") or "")
        if not column or not command:
            errors.append("比较对不上设备或命令 %s %s" % (equ_id, key))
            return
        rows.append(
            _blockly_row(
                "compare",
                column,
                command,
                str(item.get("cmp") or ""),
                str(item.get("value") or ""),
            )
        )
        return
    if op not in ("write", "query"):
        return
    equ_id = str(item.get("equId") or "")
    column = device_column(equ_id, store)
    command = str(item.get("command") or item.get("comContent") or "").strip()
    if not column or not command:
        errors.append("命令对不上设备 %s %s" % (equ_id, item.get("key") or ""))
        return
    if op == "query":
        rows.append(_blockly_row("query", column, command))
        return
    rows.append(_device_row(column, "write", command))


def _interpreter_wait(tenths: int) -> List[Any]:
    """台架自己等待。运行环认 BLOCKLY wait，不发给交流源。"""
    row = _empty_row()
    row[0], row[1], row[3] = "BLOCKLY", "wait", str(int(tenths))
    return row


def _boot_row(ctx: Dict[str, Any]) -> Optional[List[Any]]:
    if "checkBox_S1" in ctx and not _truthy(ctx.get("checkBox_S1"), True):
        return None
    amount = ctx.get("textEdit_S1_TIME", "5")
    unit = _unit_text(ctx.get("comboBox_S1_TIME", "分钟"), "分钟")
    tenths = _dwell_tenths(amount, unit)
    if tenths is None or tenths <= 0:
        return None
    return _interpreter_wait(tenths)


def _shutdown_gap() -> List[Any]:
    row = _empty_row()
    row[0], row[1], row[2], row[8] = "AC", "query", "*IDN?", 5
    return row


def plan_reconnect_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """重连句子收成和 thaichonglianAppend 相同的交流行。"""
    ctx = _context_map(context)
    phase = "单相"
    for item in actions or []:
        if isinstance(item, dict) and item.get("op") == "reconnect_phase":
            phase = phase_mode_text(item.get("value"))
            break
    if "comboBox_S1_AC_2" in ctx and not any(
        isinstance(item, dict) and item.get("op") == "reconnect_phase" for item in actions or []
    ):
        phase = phase_mode_text(ctx.get("comboBox_S1_AC_2"))
    chroma = resolve_chroma_61800()
    if "chroma61800" in ctx:
        chroma = _truthy(ctx.get("chroma61800"))
    wt_on, continuous = _record_flags(ctx)
    planned = _with_list_tail(actions, ctx)
    dwells = [item for item in planned if item.get("op") == "reconnect_dwell"]
    dwell_at = 0
    last_reconn = -1
    for index, item in enumerate(planned):
        if item.get("op") in ("reconnect_volt", "reconnect_freq", "reconnect_dwell"):
            last_reconn = index
    rows: List[List[Any]] = []
    skipped: List[str] = []
    errors: List[str] = []
    from utils.blockly_bench_rows import (
        append_dc_setup,
        append_dc_shutdown,
        iv_commands_for,
        test_key_from_block,
        wt_config_row,
    )

    test_key = "reconnect" if _is_reconnect_program(planned) else ""
    for item in planned:
        if item.get("op") == "bench_test":
            test_key = test_key_from_block(item.get("key")) or test_key
    step_nos = []
    for item in planned:
        if item.get("op") != "reconnect_dwell":
            continue
        try:
            step_nos.append(int(item.get("point") or 0) + 2)
        except (TypeError, ValueError):
            continue
    explicit_wt_off = "checkBox_S2" in ctx and not _truthy(ctx.get("checkBox_S2"), True)
    if wt_on and not explicit_wt_off and (_is_reconnect_program(planned) or test_key):
        rows.append(
            wt_config_row(
                test_key=test_key or "reconnect",
                continuous=continuous,
                step_nos=step_nos,
                ctx=ctx,
            )
        )
    pending_iv: Dict[str, Dict[str, Any]] = {}
    started_dc: List[str] = []
    pending_volt: Optional[str] = None
    seen_point = False
    startup_done = False
    boot_done = False
    volt_b = str(ctx.get("textEdit_S1_AC_VOLT_2") or "").strip()
    volt_c = str(ctx.get("textEdit_S1_AC_VOLT_3") or "").strip()
    sentence_boot = None
    reconnect_program = _is_reconnect_program(planned)
    ac_is_off = False

    def flush_volt() -> None:
        nonlocal pending_volt
        if pending_volt is None:
            return
        append_volt_set(rows, phase, pending_volt, chroma_61800=chroma)
        pending_volt = None

    def _dc_number(equ_id: str) -> int:
        text = str(equ_id or "DC1").upper()
        if text.startswith("DC") and text[2:].isdigit():
            return int(text[2:])
        return 1

    def flush_iv(equ_id: str, output_on: Optional[bool] = None) -> None:
        fields = pending_iv.pop(equ_id, None)
        if not fields:
            return
        number = _dc_number(equ_id)
        if not _truthy(ctx.get("checkBox_S1_DC%d" % number), True) and (
            "checkBox_S1_DC%d" % number
        ) in ctx:
            return
        missing = [name for name in ("vmp", "imp", "voc", "isc", "pf") if name not in fields]
        if missing:
            errors.append("直流%d曲线缺 %s，未开始" % (number, ",".join(missing)))
            return
        commands, err, column = iv_commands_for(store, equ_id or "DC1", fields)
        if err or not commands:
            errors.append(err or "直流%d曲线无法生成" % number)
            return
        number = int(column[2:]) if str(column).startswith("DC") and str(column)[2:].isdigit() else number
        if output_on is None:
            end_key = "comboBox_S1_DC%d" % number
            output_on = str(ctx.get(end_key) or "开启").strip() not in ("关闭", "OFF", "off")
        column = append_dc_setup(
            rows,
            equ_id=equ_id or "DC1",
            commands=commands,
            output_on=output_on,
            column=column,
        )
        if column not in started_dc:
            started_dc.append(column)

    def flush_all_iv() -> None:
        for equ_id in list(pending_iv):
            flush_iv(equ_id)

    def maybe_boot() -> None:
        nonlocal boot_done
        if boot_done or not startup_done or seen_point or ac_is_off:
            return
        if sentence_boot is not None:
            boot_done = True
            amount, unit = sentence_boot
            tenths = _dwell_tenths(amount, unit or "min")
            if not tenths:
                return
            rows.append(_interpreter_wait(tenths))
            return
        # 5 分钟启机是重连对话框的步骤。静态 MPPT 等经典链没有这句话，也不能在关机后再补。
        if not reconnect_program:
            return
        boot_done = True
        boot = _boot_row(ctx)
        if boot is not None:
            rows.append(boot)

    dc_equ_ids = {
        str(item.get("equId") or "")
        for item in planned
        if isinstance(item, dict) and item.get("op") == "dc_iv_field" and item.get("equId")
    }

    def outp_column(equ_id: str) -> str:
        from utils.blockly_bench_rows import resolve_dc_binding
        from utils.blockly_command_profile import _profile_family
        from utils.blockly_dispatch import device_column

        profile = store.profile_for(equ_id) if store is not None and hasattr(store, "profile_for") else None
        if isinstance(profile, dict) and _profile_family(profile) == "ac":
            return "AC"
        if isinstance(profile, dict) and _profile_family(profile) == "dc":
            column, _index, _brand = resolve_dc_binding(store, equ_id)
            return column or "DC1"
        column = device_column(equ_id, store)
        if column == "AC" or (str(column).startswith("DC") and str(column)[2:].isdigit()):
            return column
        if equ_id in dc_equ_ids:
            column, _index, _brand = resolve_dc_binding(store, equ_id)
            return column or "DC1"
        return "AC"

    explicit_dc_out = set()
    for item in planned:
        if not isinstance(item, dict):
            continue
        if str(item.get("op") or "") == "write" and str(item.get("key") or "").upper() == "OUTP":
            column = outp_column(str(item.get("equId") or ""))
            if str(column).startswith("DC"):
                explicit_dc_out.add(column)

    index = 0
    while index < len(planned):
        item = planned[index]
        op = str(item.get("op") or "")
        if op == "reconnect_phase":
            phase = phase_mode_text(item.get("value"))
            index += 1
            continue
        if op == "ac_phase_volt":
            value = str(item.get("value") or "").strip()
            if item.get("phase") == "c":
                volt_c = value or volt_c
            else:
                volt_b = value or volt_b
            index += 1
            continue
        if op == "boot_time":
            sentence_boot = (item.get("amount"), item.get("unit") or "min")
            flush_all_iv()
            if startup_done and not seen_point:
                maybe_boot()
            index += 1
            continue
        if op == "dc_iv_field":
            flush_volt()
            equ_id = str(item.get("equId") or "DC1")
            bucket = pending_iv.setdefault(equ_id, {})
            if bucket and item.get("field") in bucket:
                flush_iv(equ_id)
                bucket = pending_iv.setdefault(equ_id, {})
            bucket[str(item.get("field") or "")] = item.get("value")
            if all(name in bucket for name in ("vmp", "imp", "voc", "isc", "pf")):
                output_on = None
                step = 1
                nxt = planned[index + 1] if index + 1 < len(planned) else None
                if (
                    isinstance(nxt, dict)
                    and str(nxt.get("op") or "") == "write"
                    and str(nxt.get("key") or "").upper() == "OUTP"
                    and str(outp_column(str(nxt.get("equId") or ""))).startswith("DC")
                ):
                    state = str((nxt.get("args") or ["ON"])[0] or "ON").strip()
                    output_on = state not in ("关闭", "OFF", "off", "0")
                    step = 2
                flush_iv(equ_id, output_on)
                index += step
                continue
            index += 1
            continue
        if op == "bench_test":
            index += 1
            continue
        if op == "reconnect_volt":
            flush_volt()
            flush_all_iv()
            maybe_boot()
            seen_point = True
            append_volt_set(rows, phase, item.get("value"), chroma_61800=chroma)
            index += 1
            continue
        if op == "reconnect_freq":
            flush_volt()
            flush_all_iv()
            maybe_boot()
            seen_point = True
            append_freq_set(rows, phase, item.get("value"), chroma_61800=chroma)
            index += 1
            continue
        if op == "reconnect_dwell":
            flush_volt()
            flush_all_iv()
            maybe_boot()
            seen_point = True
            tenths = _dwell_tenths(item.get("amount"), item.get("unit"))
            if tenths is None:
                errors.append("重联%s采集时长无效" % (item.get("point") or ""))
                index += 1
                continue
            append_reconnect_measure(
                rows,
                [],
                dwell_01s=tenths,
                wt_continuous=continuous,
                wt_on=wt_on,
                first_point=dwell_at == 0,
                last_point=dwell_at == len(dwells) - 1,
            )
            dwell_at += 1
            index += 1
            continue
        key = str(item.get("key") or "")
        if op == "write" and key.upper() == "VOLT" and (startup_done or seen_point):
            flush_volt()
            flush_all_iv()
            maybe_boot()
            seen_point = True
            args = item.get("args") or []
            append_volt_set(rows, phase, args[0] if args else "", chroma_61800=chroma)
            index += 1
            continue
        if op == "write" and key.upper() == "FREQ" and (startup_done or seen_point):
            flush_volt()
            flush_all_iv()
            maybe_boot()
            seen_point = True
            args = item.get("args") or []
            append_freq_set(rows, phase, args[0] if args else "", chroma_61800=chroma)
            index += 1
            continue
        if op == "write" and key.upper() == "VOLT" and not seen_point:
            if pending_volt is not None:
                flush_volt()
            args = item.get("args") or []
            pending_volt = str(args[0] if args else "").strip()
            index += 1
            continue
        if op == "write" and key.upper() == "FREQ" and not seen_point and not startup_done and pending_volt is not None:
            args = item.get("args") or []
            freq = str(args[0] if args else "").strip()
            va = pending_volt
            pending_volt = None
            append_ac_startup_setpoints(
                rows,
                phase,
                va,
                volt_b or va,
                volt_c or va,
                freq,
                chroma_61800=chroma,
            )
            startup_done = True
            index += 1
            continue
        if op == "write" and key.upper() == "OUTP":
            flush_volt()
            args = item.get("args") or []
            state = str(args[0] if args else "").strip() or "OFF"
            column = outp_column(str(item.get("equId") or ""))
            if str(column).startswith("DC"):
                row = _empty_row()
                row[0], row[1], row[2] = column, "write", "OUTP %s" % state
                rows.append(row)
                rows.append(_shutdown_gap())
                index += 1
                continue
            row = _empty_row()
            row[0], row[1], row[2] = "AC", "write", "OUTP %s" % state
            nxt = planned[index + 1] if index + 1 < len(planned) else None
            consumed = 1
            if isinstance(nxt, dict) and nxt.get("op") == "wait":
                tenths = _dwell_tenths(nxt.get("amount"), nxt.get("unit"))
                if tenths:
                    row[9] = tenths
                consumed = 2
            rows.append(row)
            later_point = False
            later_ac_out = False
            for later in planned[index + consumed :]:
                later_op = str(later.get("op") or "")
                if later_op in ("reconnect_volt", "reconnect_freq", "reconnect_dwell"):
                    later_point = True
                    break
                if later_op == "write" and str(later.get("key") or "").upper() in (
                    "VOLT",
                    "FREQ",
                ):
                    later_point = True
                    break
                if later_op == "write" and str(later.get("key") or "").upper() == "OUTP":
                    if outp_column(str(later.get("equId") or "")) == "AC":
                        later_ac_out = True
                        break
            if state in ("OFF", "关闭", "off", "0") and not later_point:
                ac_is_off = True
            if (
                not later_point
                and not later_ac_out
                and ("checkBox_S_End" not in ctx or _truthy(ctx.get("checkBox_S_End"), True))
            ):
                rows.append(_shutdown_gap())
                ending = []
                for started in started_dc:
                    if started in explicit_dc_out:
                        continue
                    digits = str(started)[2:]
                    number = int(digits) if digits.isdigit() else 1
                    end_key = "checkBox_S_End_DC%d" % number
                    if end_key in ctx and not _truthy(ctx.get(end_key), True):
                        continue
                    combo = str(ctx.get("comboBox_S_End_DC%d" % number) or "关闭").strip()
                    ending.append((started, combo in ("开启", "ON", "on")))
                append_dc_shutdown(rows, ending)
            index += consumed
            continue
        flush_volt()
        flush_all_iv()
        if op == "wait" and startup_done and not seen_point and not boot_done:
            # 启机等待已经写进 OUTP 那一行时不会走到这里。单独的等待仍先入队，再补启机查询。
            _append_generic(item, rows, skipped, errors, store)
            maybe_boot()
            index += 1
            continue
        _append_generic(item, rows, skipped, errors, store)
        index += 1
    flush_volt()
    flush_all_iv()
    maybe_boot()
    return rows, skipped, errors
