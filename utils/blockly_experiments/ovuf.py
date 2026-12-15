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


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """扫描段调用 append_ovuf_scan_list。列表是一段起止，不拆成重复的单点电压块。"""
    from dialogs.Dialog_thaiguoqianya_pin import Ui_Dialog_thaiguoqianya_pin
    from utils.ovuf_recording import append_ovuf_scan_list, read_ovuf_scan_rows
    from utils.reconnect_blockly import plan_reconnect_rows

    base = plan_reconnect_rows(actions, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaiguoqianya_pin, actions, context)
    _sync_scan_lists(ui, actions, context)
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
