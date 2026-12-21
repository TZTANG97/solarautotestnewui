# -*- coding: utf-8 -*-
"""过欠压_过欠频积木队列。上电和关机沿用通用规划，扫描段仍走列表。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

_SKIP_CONTEXT = {
    "widgets",
    "blocklyCode",
    "blockly_code",
    "commandProfile",
    "commandProfiles",
    "executionMode",
    "execution_mode",
    "chroma61800",
}


def _truthy(value: Any, default: bool = False) -> bool:
    from utils.reconnect_blockly import _truthy as truth

    return truth(value, default)


def context_map(context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from utils.reconnect_blockly import _context_map

    return _context_map(context)


def chroma_flag(context: Optional[Dict[str, Any]]) -> bool:
    ctx = context_map(context)
    if "chroma61800" in ctx:
        return _truthy(ctx.get("chroma61800"), False)
    from utils.ac_scpi_commands import resolve_chroma_61800

    return bool(resolve_chroma_61800())


def _ensure_app() -> None:
    from PyQt5.QtWidgets import QApplication

    if QApplication.instance() is None:
        QApplication([])


def _unit_label(unit: Any) -> str:
    text = str(unit or "").strip()
    low = text.lower()
    return {
        "s": "秒",
        "sec": "秒",
        "秒": "秒",
        "min": "分钟",
        "m": "分钟",
        "分钟": "分钟",
        "ms": "毫秒",
        "毫秒": "毫秒",
        "h": "小时",
        "hour": "小时",
        "小时": "小时",
    }.get(low, text)


def _set_combo(widget: Any, text: Any) -> None:
    shown = _unit_label(text)
    index = widget.findText(shown)
    if index < 0:
        index = widget.findText(str(text))
    if index >= 0:
        widget.setCurrentIndex(index)


def _apply_widget(widget: Any, value: Any) -> None:
    name = type(widget).__name__
    if name == "QRadioButton":
        return
    if hasattr(widget, "set_rows") and (
        isinstance(value, list)
        or (isinstance(value, str) and value.strip().startswith("["))
    ):
        rows = value
        if isinstance(value, str):
            import json

            try:
                rows = json.loads(value)
            except (TypeError, ValueError):
                return
        if isinstance(rows, list):
            widget.set_rows(rows)
        return
    if name == "QCheckBox" and hasattr(widget, "setChecked"):
        widget.setChecked(_truthy(value))
        return
    if name == "QComboBox":
        _set_combo(widget, "" if value is None else str(value))
        return
    if hasattr(widget, "setPlainText") and not isinstance(value, (list, dict)):
        widget.setPlainText("" if value is None else str(value))
        return
    if name == "QLineEdit" and not isinstance(value, (list, dict)):
        widget.setText("" if value is None else str(value))
        return
    if name == "QSpinBox":
        try:
            widget.setValue(int(float(value)))
        except (TypeError, ValueError):
            return


def _overlay_sentence(ui: Any, actions: Sequence[Dict[str, Any]]) -> None:
    volt_done = False
    freq_done = False
    ac_out_done = False
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = item.get("op")
        if op == "reconnect_phase":
            phase = "单相" if str(item.get("value") or "").lower() in ("single", "1", "单相") else "三相"
            combo = getattr(ui, "comboBox_S1_AC_2", None)
            if combo is not None:
                _set_combo(combo, phase)
            continue
        if op == "ac_phase_volt":
            name = "textEdit_S1_AC_VOLT_3" if item.get("phase") == "c" else "textEdit_S1_AC_VOLT_2"
            widget = getattr(ui, name, None)
            if widget is not None and hasattr(widget, "setPlainText"):
                widget.setPlainText(str(item.get("value") or ""))
            continue
        if op == "write":
            key = str(item.get("key") or "").upper()
            args = list(item.get("args") or [])
            equ = str(item.get("equId") or "").upper()
            if key == "VOLT" and not volt_done and args:
                ui.textEdit_S1_AC_VOLT.setPlainText(str(args[0]))
                volt_done = True
            elif key == "FREQ" and not freq_done and args:
                ui.textEdit_S1_AC_FR.setPlainText(str(args[0]))
                freq_done = True
            elif key == "OUTP" and not ac_out_done and not equ.startswith("DC"):
                combo = getattr(ui, "comboBox_S1_AC", None)
                if combo is not None and args:
                    _set_combo(combo, "开启" if str(args[0]).upper() == "ON" else "关闭")
                ac_out_done = True
            continue
        if op != "unmapped":
            continue
        key = str(item.get("key") or "")
        args = list(item.get("args") or [])
        if not key or not args:
            continue
        widget = getattr(ui, key, None)
        if widget is None:
            continue
        _apply_widget(widget, args[0])
        if len(args) < 2 or not key.startswith("textEdit_"):
            continue
        combo = getattr(ui, "comboBox_" + key[len("textEdit_") :], None)
        if combo is not None and type(combo).__name__ == "QComboBox":
            _set_combo(combo, args[1])


def prepare_bench_ui(ui_cls: Any, actions: Sequence[Dict[str, Any]], context: Optional[Dict[str, Any]]) -> Any:
    """用同一份 widgets 填对话框，再用句子覆盖白名单字段。信号先挡住，避免勾选把文本清掉。"""
    _ensure_app()
    from PyQt5.QtWidgets import QDialog, QWidget

    dialog = QDialog()
    ui = ui_cls()
    ui.setupUi(dialog)
    ui._protect_dialog = dialog
    kids = dialog.findChildren(QWidget)
    for widget in kids:
        widget.blockSignals(True)
    try:
        ctx = context_map(context)
        for key, value in ctx.items():
            if key in _SKIP_CONTEXT or str(key).startswith("_"):
                continue
            widget = getattr(ui, key, None)
            if widget is None:
                continue
            _apply_widget(widget, value)
        _overlay_sentence(ui, actions)
    finally:
        for widget in kids:
            widget.blockSignals(False)
    return ui


def blockly_wait(tenths: int) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[3] = "BLOCKLY", "wait", str(int(tenths))
    return row


def bench_boot_row(ui: Any) -> Optional[List[Any]]:
    """启机时长跟对话框 SetTimeFunction，积木侧写成台架等待，不发给交流源。"""
    box = getattr(ui, "checkBox_S1", None)
    if box is not None and not box.isChecked():
        return None
    from utils.time_helpers import SetTimeFunction

    text = ui.textEdit_S1_TIME.toPlainText().strip()
    if not text:
        return None
    try:
        ticks = int(SetTimeFunction(float(text), ui.comboBox_S1_TIME.currentText()))
    except (TypeError, ValueError):
        return None
    if ticks <= 0:
        return None
    return blockly_wait(ticks)


def ac_waits_to_blockly(rows: Sequence[Sequence[Any]]) -> List[List[Any]]:
    """对话框里的 AC wait 改成 BLOCKLY wait。*IDN? 驻留保持原样。"""
    out: List[List[Any]] = []
    for row in rows:
        if row and row[0] == "AC" and row[1] == "wait":
            raw = row[9] if len(row) > 9 else ""
            try:
                ticks = int(float(raw or 0))
            except (TypeError, ValueError):
                ticks = 0
            if ticks > 0:
                out.append(blockly_wait(ticks))
            continue
        out.append(list(row))
    return out


def insert_before_ac_off(rows: Sequence[Sequence[Any]], extra: Sequence[Sequence[Any]]) -> List[Any]:
    for index, row in enumerate(rows):
        if row and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP OFF":
            return list(rows[:index]) + list(extra) + list(rows[index:])
    return list(rows) + list(extra)


def _sentence_args(actions: Sequence[Dict[str, Any]]) -> Dict[str, List[Any]]:
    found: Dict[str, List[Any]] = {}
    for item in actions or []:
        if not isinstance(item, dict) or item.get("op") != "unmapped":
            continue
        key = str(item.get("key") or "")
        args = list(item.get("args") or [])
        if key and args and key not in found:
            found[key] = args
    return found


def _sync_scan_lists(ui: Any, actions: Sequence[Dict[str, Any]], context: Optional[Dict[str, Any]]) -> None:
    """widgets 已带 ovufScanList 时保留列表。没有列表时，才用句子里的起止合成一段范围。"""
    provided = context_map(context)
    bag = _sentence_args(actions)
    for step in (3, 4, 5, 6):
        key = "ovufScanListS%d" % step
        if key in provided:
            continue
        volt_key = "textEdit_S%d_AC_VOLT_Start" % step
        freq_key = "textEdit_S%d_AC_FR_Start" % step
        if volt_key not in bag and freq_key not in bag:
            continue
        widget = getattr(ui, key, None)
        if widget is None or not hasattr(widget, "set_rows"):
            continue
        volt_s = (bag.get(volt_key) or ["230"])[0]
        volt_e = (bag.get("textEdit_S%d_AC_VOLT_End" % step) or [volt_s])[0]
        freq_s = (bag.get(freq_key) or ["50"])[0]
        freq_e = (bag.get("textEdit_S%d_AC_FR_End" % step) or [freq_s])[0]
        step_size = (bag.get("textEdit_S%d_Step_Size" % step) or ["5"])[0]
        dwell_args = bag.get("textEdit_S%d_TIME" % step) or ["3", "s"]
        widget.set_rows(
            [
                {
                    "enabled": True,
                    "volt_start": str(volt_s),
                    "volt_end": str(volt_e),
                    "freq_start": str(freq_s),
                    "freq_end": str(freq_e),
                    "step": str(step_size),
                    "dwell": str(dwell_args[0]),
                    "unit": _unit_label(dwell_args[1] if len(dwell_args) > 1 else "s"),
                    "l1": True,
                    "l2": True,
                    "l3": True,
                }
            ]
        )


def _finish(
    base: Tuple[List[List[Any]], List[str], List[str]],
    extra: Sequence[Sequence[Any]],
    error: str = "",
) -> Tuple[List[List[Any]], List[str], List[str]]:
    rows, skipped, errors = base
    if errors:
        return rows, skipped, errors
    if error:
        return rows, skipped, [error]
    return insert_before_ac_off(rows, ac_waits_to_blockly(extra)), skipped, []


def split_power_program(actions: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """上电和关机留给通用规划。BootTime、后续电压频率、Un/UList/Dwell 留给本试验。"""
    power: List[Dict[str, Any]] = []
    program: List[Dict[str, Any]] = []
    seen_out = False
    taking = False
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        key = str(item.get("key") or "")
        if op == "bench_test":
            taking = False
            power.append(item)
            continue
        if taking:
            if op == "write" and key.upper() == "OUTP":
                taking = False
                power.append(item)
                continue
            program.append(item)
            continue
        if not seen_out:
            if op == "write" and key.upper() == "OUTP":
                seen_out = True
            power.append(item)
            continue
        if _is_program_item(item):
            taking = True
            program.append(item)
            continue
        power.append(item)
    return power, program


def _is_program_item(item: Dict[str, Any]) -> bool:
    op = str(item.get("op") or "")
    key = str(item.get("key") or "").lower()
    if op in ("boot_time", "reconnect_dwell", "ac_phase_volt"):
        return True
    if op == "write" and key in ("volt", "freq"):
        return True
    if op == "unmapped" and key in ("un", "ulist", "dwell", "ovufvolt", "ovuffreq", "ovufstep", "ovufphase"):
        return True
    return False


def _muted(ui: Any):
    from contextlib import contextmanager
    from PyQt5.QtWidgets import QWidget

    @contextmanager
    def _guard():
        dialog = getattr(ui, "_protect_dialog", None)
        kids = dialog.findChildren(QWidget) if dialog is not None else []
        for widget in kids:
            widget.blockSignals(True)
        try:
            yield
        finally:
            for widget in kids:
                widget.blockSignals(False)

    return _guard()


def _set_plain(ui: Any, name: str, value: Any) -> None:
    widget = getattr(ui, name, None)
    if widget is not None and hasattr(widget, "setPlainText"):
        widget.setPlainText("" if value is None else str(value))


def _apply_time(ui: Any, text_name: str, combo_name: str, amount: Any, unit: Any) -> None:
    _set_plain(ui, text_name, amount)
    combo = getattr(ui, combo_name, None)
    if combo is not None:
        _set_combo(combo, unit)


def apply_boot(ui: Any, program: Sequence[Dict[str, Any]], index: int, text_name: str, combo_name: str) -> None:
    boots = [item for item in program if item.get("op") == "boot_time"]
    if index >= len(boots):
        return
    item = boots[index]
    _apply_time(ui, text_name, combo_name, item.get("amount"), item.get("unit"))


def enabled_steps(ui: Any, steps: Sequence[int]) -> List[int]:
    found: List[int] = []
    for step in steps:
        box = getattr(ui, "checkBox_S%d" % step, None)
        if box is not None and box.isChecked():
            found.append(step)
    return found


def page_on(ui: Any, name: str, default: bool = True) -> bool:
    box = getattr(ui, name, None)
    if box is None:
        return default
    return bool(box.isChecked())


def program_volt_points(program: Sequence[Dict[str, Any]]) -> List[Dict[str, str]]:
    points: List[Dict[str, str]] = []
    current: Optional[Dict[str, str]] = None
    for item in program:
        op = str(item.get("op") or "")
        key = str(item.get("key") or "").upper()
        if op == "write" and key == "VOLT":
            args = list(item.get("args") or [""])
            current = {
                "volt": str(args[0] if args else ""),
                "b": "",
                "c": "",
                "amount": "",
                "unit": "",
            }
            points.append(current)
            continue
        if current is None:
            continue
        if op == "ac_phase_volt":
            if item.get("phase") == "c":
                current["c"] = str(item.get("value") or "")
            else:
                current["b"] = str(item.get("value") or "")
        elif op == "reconnect_dwell" and not current["amount"]:
            current["amount"] = str(item.get("amount") or "")
            current["unit"] = str(item.get("unit") or "s")
    return points


def program_freq_pairs(program: Sequence[Dict[str, Any]]) -> List[Tuple[str, str, Optional[Tuple[str, str]]]]:
    """逗号留在同一格。freq@秒@功率也不在这里拆点。"""
    freqs: List[str] = []
    dwells: List[Tuple[str, str]] = []
    for item in program:
        op = str(item.get("op") or "")
        key = str(item.get("key") or "").upper()
        if op == "write" and key == "FREQ":
            args = [str(part) for part in (item.get("args") or []) if str(part) != ""]
            if not args:
                freqs.append("")
            elif len(args) > 1 and args[1] not in ("s", "min", "ms", "h"):
                freqs.append(",".join(args))
            else:
                freqs.append(args[0])
        elif op == "reconnect_dwell":
            dwells.append((str(item.get("amount") or ""), str(item.get("unit") or "s")))
    pairs: List[Tuple[str, str, Optional[Tuple[str, str]]]] = []
    index = 0
    while index < len(freqs):
        start = freqs[index]
        if index + 1 < len(freqs):
            end = freqs[index + 1]
            index += 2
        else:
            end = start
            index += 1
        dwell = dwells[len(pairs)] if len(pairs) < len(dwells) else None
        pairs.append((start, end, dwell))
    return pairs


def apply_volt_steps(ui: Any, program: Sequence[Dict[str, Any]], steps: Sequence[int]) -> None:
    for step, point in zip(steps, program_volt_points(program)):
        volt = point["volt"]
        _set_plain(ui, "textEdit_S%d_AC_VOLT" % step, volt)
        _set_plain(ui, "textEdit_S%d_AC_VOLT_2" % step, point["b"] or volt)
        _set_plain(ui, "textEdit_S%d_AC_VOLT_3" % step, point["c"] or volt)
        if point["amount"]:
            _apply_time(
                ui,
                "textEdit_S%d_TIME" % step,
                "comboBox_S%d_TIME" % step,
                point["amount"],
                point["unit"],
            )


def apply_named_pairs(ui: Any, program: Sequence[Dict[str, Any]], names: Sequence[Tuple[str, str, str, str]]) -> None:
    for name, pair in zip(names, program_freq_pairs(program)):
        _set_plain(ui, name[0], pair[0])
        _set_plain(ui, name[1], pair[1])
        if pair[2] and name[2]:
            _apply_time(ui, name[2], name[3], pair[2][0], pair[2][1])


def program_texts(program: Sequence[Dict[str, Any]], key: str) -> List[str]:
    found: List[str] = []
    for item in program:
        if str(item.get("op") or "") != "unmapped":
            continue
        if str(item.get("key") or "").lower() != key.lower():
            continue
        args = [str(part) for part in (item.get("args") or []) if str(part) != ""]
        if not args:
            continue
        if len(args) > 1 and args[-1] in ("s", "min", "ms", "h"):
            found.append(",".join(args[:-1]))
        else:
            found.append(",".join(args))
    return found


def apply_voltage_lists(ui: Any, program: Sequence[Dict[str, Any]]) -> None:
    lists = program_texts(program, "UList")
    sides: List[str] = []
    if page_on(ui, "checkBox_guoya_page", True):
        sides.append("guoya")
    if page_on(ui, "checkBox_qianya_page", False):
        sides.append("qianya")
    for side, text in zip(sides, lists):
        if str(text).strip():
            _set_plain(ui, "textEdit_VoltageLadder_%s" % side, text)


_OVUF_TOKEN_RE = __import__("re").compile(
    r"^(?P<vs>[-+]?\d+(?:\.\d+)?)-(?P<ve>[-+]?\d+(?:\.\d+)?)"
    r"@(?P<step>[-+]?\d+(?:\.\d+)?)"
    r"@(?P<fs>[-+]?\d+(?:\.\d+)?)-(?P<fe>[-+]?\d+(?:\.\d+)?)"
    r"@(?P<dwell>[-+]?\d+(?:\.\d+)?)"
    r"@(?P<unit>s|min|ms|h)"
    r"(?:@L(?P<phases>[123]*))?$"
)


def parse_ovuf_ulist(text: str) -> List[Dict[str, Any]]:
    """一段起止。保留 264.5、312 的原文，不按百分比改数。"""
    rows: List[Dict[str, Any]] = []
    for chunk in str(text or "").replace("，", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        matched = _OVUF_TOKEN_RE.match(chunk)
        if not matched:
            return []
        phases = matched.group("phases")
        if phases is None:
            flags = (True, True, True)
        else:
            flags = ("1" in phases, "2" in phases, "3" in phases)
        rows.append(
            {
                "enabled": True,
                "volt_start": matched.group("vs"),
                "volt_end": matched.group("ve"),
                "freq_start": matched.group("fs"),
                "freq_end": matched.group("fe"),
                "step": matched.group("step"),
                "dwell": matched.group("dwell"),
                "unit": _unit_label(matched.group("unit")),
                "l1": flags[0],
                "l2": flags[1],
                "l3": flags[2],
            }
        )
    return rows


_SPAN_RE = __import__("re").compile(
    r"^(?P<a>[-+]?\d+(?:\.\d+)?)-(?P<b>[-+]?\d+(?:\.\d+)?)$"
)


def _span(text: Any, fallback: str) -> Tuple[str, str]:
    raw = str(text or "").strip()
    matched = _SPAN_RE.match(raw)
    if matched:
        return matched.group("a"), matched.group("b")
    value = raw or fallback
    return value, value


def _phase_flags(text: Any) -> Tuple[bool, bool, bool]:
    raw = str(text or "").strip()
    if not raw or raw == "123":
        return True, True, True
    return ("1" in raw, "2" in raw, "3" in raw)


def _blank_scan_row() -> Dict[str, Any]:
    return {
        "enabled": True,
        "volt_start": "230",
        "volt_end": "230",
        "freq_start": "50",
        "freq_end": "50",
        "step": "",
        "dwell": "3",
        "unit": "秒",
        "l1": True,
        "l2": True,
        "l3": True,
    }


def _finish_scan_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """没写步长时，起止不同按桌面空单元格默认 5；单点保持 0。写成 0 的不改。"""
    row.pop("_volt", None)
    step = str(row.get("step") or "").strip()
    spanned = str(row.get("volt_start")) != str(row.get("volt_end")) or str(row.get("freq_start")) != str(
        row.get("freq_end")
    )
    row["step"] = step if step else ("5" if spanned else "0")
    return row


def _rows_from_plain_scans(program: Sequence[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    """电压、频率、步长、驻留按段间等待分成多段。启机在第一段电压之前，不当成分段。"""
    steps: List[List[Dict[str, Any]]] = []
    rows: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    seen_scan = False

    def flush_row() -> None:
        nonlocal current
        if current and (current.get("volt_start") or current.get("freq_start")):
            rows.append(current)
        current = None

    def flush_step() -> None:
        nonlocal rows
        flush_row()
        if rows:
            steps.append(rows)
        rows = []

    for item in program:
        op = str(item.get("op") or "")
        key = str(item.get("key") or "").lower()
        if op == "boot_time":
            if seen_scan:
                flush_step()
            continue
        if op != "unmapped":
            continue
        args = [str(part) for part in (item.get("args") or [])]
        if key == "ovufvolt":
            if current and current.get("_volt"):
                flush_row()
            if current is None:
                current = _blank_scan_row()
            start, end = _span(args[0] if args else "", "230")
            current["volt_start"] = start
            current["volt_end"] = end
            current["_volt"] = True
            seen_scan = True
        elif key == "ovuffreq":
            if current is None:
                current = _blank_scan_row()
            start, end = _span(args[0] if args else "", "50")
            current["freq_start"] = start
            current["freq_end"] = end
            seen_scan = True
        elif key == "ovufstep":
            if current is None:
                current = _blank_scan_row()
            current["step"] = args[0] if args else "0"
        elif key == "ovufphase":
            if current is None:
                current = _blank_scan_row()
            current["l1"], current["l2"], current["l3"] = _phase_flags(args[0] if args else "")
        elif key == "dwell":
            if current is None:
                current = _blank_scan_row()
            current["dwell"] = args[0] if args else "3"
            if len(args) > 1:
                current["unit"] = _unit_label(args[1])
            flush_row()
    flush_step()
    for group in steps:
        for row in group:
            _finish_scan_row(row)
    return steps


def _has_plain_scan(program: Sequence[Dict[str, Any]]) -> bool:
    for item in program:
        if str(item.get("op") or "") != "unmapped":
            continue
        if str(item.get("key") or "").lower() in ("ovufvolt", "ovuffreq"):
            return True
    return False


def apply_ovuf_program(ui: Any, program: Sequence[Dict[str, Any]]) -> str:
    apply_boot(ui, program, 0, "textEdit_S1_TIME", "comboBox_S1_TIME")
    apply_boot(ui, program, 1, "textEdit_ovuf_grid_wait", "comboBox_ovuf_grid_wait")
    steps = enabled_steps(ui, (3, 4, 5, 6, 7, 8))
    if _has_plain_scan(program):
        groups = _rows_from_plain_scans(program)
        for step, rows in zip(steps, groups):
            widget = getattr(ui, "ovufScanListS%d" % step, None)
            if widget is not None and hasattr(widget, "set_rows") and rows:
                widget.set_rows(rows)
        return ""
    lists = program_texts(program, "UList")
    if not lists:
        return ""
    for step, text in zip(steps, lists):
        rows = parse_ovuf_ulist(text)
        if str(text).strip() and not rows:
            return "过欠压扫描列表无法识别"
        widget = getattr(ui, "ovufScanListS%d" % step, None)
        if widget is not None and hasattr(widget, "set_rows") and rows:
            widget.set_rows(rows)
    return ""


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """扫描段调用 append_ovuf_scan_list。列表是一段起止，不拆成重复的单点电压块。"""
    from dialogs.Dialog_thaiguoqianya_pin import Ui_Dialog_thaiguoqianya_pin
    from utils.ovuf_recording import append_ovuf_scan_list, read_ovuf_scan_rows
    from utils.reconnect_blockly import plan_reconnect_rows

    power, program = split_power_program(actions)
    base = plan_reconnect_rows(power, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaiguoqianya_pin, power, context)
    _sync_scan_lists(ui, actions, context)
    with _muted(ui):
        error = apply_ovuf_program(ui, program)
    if error:
        return _finish(base, [], error)
    phase = ui.comboBox_S1_AC_2.currentText()
    chroma = chroma_flag(context)
    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    for step in (3, 4, 5, 6):
        box = getattr(ui, "checkBox_S%d" % step, None)
        if box is None or not box.isChecked():
            continue
        append_ovuf_scan_list(
            extra,
            [],
            ui,
            phase,
            step,
            read_ovuf_scan_rows(ui, step),
            chroma_61800=chroma,
        )
    return _finish(base, extra)
