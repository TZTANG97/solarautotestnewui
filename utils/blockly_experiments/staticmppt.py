# -*- coding: utf-8 -*-
"""静态 MPPT 积木队列。句子里没有启机时长，不补 5 分钟。"""
from __future__ import annotations

import os
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Sequence

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_SKIP_CONTEXT = {
    "executionMode",
    "execution_mode",
    "blocklyCode",
    "blockly_code",
    "commandProfile",
    "commandProfiles",
    "widgets",
    "devices",
    "instruments",
    "equs",
}


def itech_resolver(vmp, imp, voc, isc, pf, dc_num):
    """离线爱科 IT6000 曲线，形状与对话框 DCGetIVValueFunction 一致。"""
    from utils.blockly_bench_rows import local_iv_commands

    commands = local_iv_commands("Itech", vmp, imp, voc, isc, pf)
    if not commands:
        return "err1", None
    return "ok", list(commands)


def itech_get_iv(vmp, imp, voc, isc, pf, dc_num):
    code, commands = itech_resolver(vmp, imp, voc, isc, pf, dc_num)
    if code != "ok" or not commands:
        return "1"
    return list(commands)


def itech_factors() -> Dict[str, str]:
    from utils.dc_channels import channel_numbers

    return {str(number - 1): "Itech" for number in channel_numbers()}


def has_boot(actions: Sequence[Any]) -> bool:
    return any(isinstance(item, dict) and item.get("op") == "boot_time" for item in actions or [])


def boot_01s(ui) -> int:
    from utils.time_helpers import SetTimeFunction

    try:
        return int(
            SetTimeFunction(
                float(ui.textEdit_S1_TIME.toPlainText() or "0"),
                ui.comboBox_S1_TIME.currentText(),
            )
        )
    except (AttributeError, TypeError, ValueError):
        return 0


def context_values(context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(context, dict):
        return {}
    found: Dict[str, Any] = {}
    nested = context.get("widgets")
    if isinstance(nested, dict):
        for key, value in nested.items():
            if _scalar(value):
                found[str(key)] = value
    for key, value in context.items():
        if key in _SKIP_CONTEXT or not _scalar(value):
            continue
        found.setdefault(str(key), value)
    return found


def open_dialog(module_name: str, class_name: str):
    import importlib

    from PyQt5.QtWidgets import QApplication, QDialog

    QApplication.instance() or QApplication([])
    ui = getattr(importlib.import_module(module_name), class_name)()
    dialog = QDialog()
    ui.setupUi(dialog)
    ui._blockly_host = dialog
    return ui


def apply_widgets(ui, values: Dict[str, Any]) -> None:
    """把同一份 widgets 写回新对话框。信号先挡住，避免面板把默认值再改一遍。"""
    from PyQt5.QtWidgets import (
        QCheckBox,
        QComboBox,
        QDoubleSpinBox,
        QLineEdit,
        QPlainTextEdit,
        QRadioButton,
        QSpinBox,
        QTextEdit,
    )

    chosen = []
    for name, value in values.items():
        widget = getattr(ui, name, None)
        if widget is None or not _scalar(value):
            continue
        if isinstance(
            widget,
            (QCheckBox, QRadioButton, QComboBox, QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox),
        ) or callable(getattr(widget, "setPlainText", None)):
            chosen.append((widget, value))
    blocked = [(widget, widget.blockSignals(True)) for widget, _value in chosen]
    try:
        switches = [item for item in chosen if isinstance(item[0], (QCheckBox, QRadioButton))]
        for widget, value in switches:
            if not _as_bool(value):
                widget.setChecked(False)
        for widget, value in switches:
            if _as_bool(value):
                widget.setChecked(True)
        for widget, value in chosen:
            if isinstance(widget, (QCheckBox, QRadioButton)):
                continue
            _write_text(widget, value)
    finally:
        for widget, previous in blocked:
            widget.blockSignals(previous)


def settle_tenths(ui, plan: Dict[str, Any]) -> List[int]:
    """EN50530 每个功率点曲线发出后的台架等待。采集时长另留在原查询行。"""
    panel = getattr(ui, "staticMpptPanel", None)
    active = getattr(panel, "en50530_active", None)
    if panel is None or not callable(active) or not active():
        return []
    try:
        wait = int(panel.wait_dwell_01s())
    except (TypeError, ValueError):
        return []
    count = len(plan.get("point_metas") or [])
    if wait <= 0 or count <= 0:
        return []
    return [wait] * count


def adapt_queue(
    rows: Sequence[Sequence[Any]],
    *,
    keep_boot: bool,
    boot_01s: int,
    handle_boot: bool,
    bench_tenths: Sequence[int] = (),
) -> List[List[Any]]:
    """台架等待改成 BLOCKLY。采集查询、段标记和上电后的 OUTP 计数保持原样。

    句子里没有启机时长时，对话框多出来的那条启机等待直接丢掉。
    关机改成先交流 OUTP OFF，再关直流。
    """
    bench = Counter(int(item) for item in bench_tenths)
    adapted: List[List[Any]] = []
    boot_done = False
    for row in rows or []:
        if not row:
            continue
        if str(row[0]) == "BLOCKLY" or _keep_marker(row):
            adapted.append(_copy_row(row))
            continue
        if _is_ac_wait(row):
            adapted.append(_blockly_wait(_wait_tenths(row)))
            continue
        if _is_gap(row):
            adapted.append(_copy_row(row))
            continue
        tenths = _plain_tenths(row)
        if tenths is None:
            adapted.append(_copy_row(row))
            continue
        if handle_boot and not boot_done and tenths == int(boot_01s):
            boot_done = True
            if keep_boot:
                adapted.append(_blockly_wait(tenths))
            continue
        if bench[tenths] > 0:
            bench[tenths] -= 1
            adapted.append(_blockly_wait(tenths))
            continue
        adapted.append(_copy_row(row))
    return _ac_off_before_dc(adapted)


def queue_from_commands(commands, actions, ui, bench: Sequence[int] = ()):
    return adapt_queue(
        commands,
        keep_boot=has_boot(actions),
        boot_01s=boot_01s(ui),
        handle_boot=bool(getattr(ui, "checkBox_S1", None) and ui.checkBox_S1.isChecked()),
        bench_tenths=bench,
    )


def plan_rows(actions, store, context):
    from utils.static_mppt_commands import build_static_mppt_bluesight_plan

    ui = open_dialog(
        "dialogs.Dialog_thaistaticmppttest",
        "Ui_Dialog_thaistaticmppttest",
    )
    apply_widgets(ui, context_values(context))
    try:
        plan = build_static_mppt_bluesight_plan(
            ui,
            wt_config_dict={},
            dc_iv_resolver=itech_resolver,
            per_dc_factor=itech_factors(),
        )
    except Exception as exc:
        return [], [], [str(exc)]
    if not plan.get("ok"):
        return [], [], [plan.get("error") or "静态 MPPT 计划失败"]
    rows = queue_from_commands(
        plan.get("commands") or [],
        actions,
        ui,
        settle_tenths(ui, plan),
    )
    if not rows:
        return [], [], ["静态 MPPT 没有生成仪器命令"]
    return rows, [], []


def _scalar(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool))


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on", "开启")


def _write_text(widget, value: Any) -> None:
    from PyQt5.QtWidgets import QComboBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit, QSpinBox, QTextEdit

    if isinstance(widget, QComboBox):
        widget.setCurrentText(str(value))
        return
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        widget.setValue(float(value) if isinstance(widget, QDoubleSpinBox) else int(float(value)))
        return
    if isinstance(widget, QLineEdit):
        widget.setText(str(value))
        return
    if isinstance(widget, (QTextEdit, QPlainTextEdit)) or callable(getattr(widget, "setPlainText", None)):
        widget.setPlainText(str(value))


def _copy_row(row: Sequence[Any]) -> List[Any]:
    data = list(row)
    if len(data) < 10:
        data.extend([""] * (10 - len(data)))
    return data


def _blockly_wait(tenths: int) -> List[Any]:
    row = [""] * 10
    row[0] = "BLOCKLY"
    row[1] = "wait"
    row[3] = str(int(tenths))
    return row


def _num(value: Any) -> Optional[int]:
    if isinstance(value, bool) or value in ("", None):
        return None
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def _slot(row: Sequence[Any], index: int) -> Any:
    if len(row) <= index:
        return ""
    return row[index]


def _keep_marker(row: Sequence[Any]) -> bool:
    if str(_slot(row, 3) or "").startswith("CONV_SEG"):
        return True
    marker = str(_slot(row, 6) or "").strip().upper()
    if marker in ("ASYNC_START", "WAIT_END"):
        return True
    if str(_slot(row, 1) or "") == "volt_check":
        return True
    return str(_slot(row, 0) or "") == "Upper_WT_Config"


def _is_ac_wait(row: Sequence[Any]) -> bool:
    return str(_slot(row, 0) or "") == "AC" and str(_slot(row, 1) or "") == "wait"


def _is_gap(row: Sequence[Any]) -> bool:
    if str(_slot(row, 0) or "") != "AC" or str(_slot(row, 1) or "") != "query":
        return False
    if str(_slot(row, 2) or "").strip().upper() != "*IDN?":
        return False
    if _num(_slot(row, 9)) is not None or _num(_slot(row, 6)) is not None:
        return False
    return _num(_slot(row, 8)) in (2, 5)


def _wait_tenths(row: Sequence[Any]) -> int:
    for index in (9, 6, 8):
        value = _num(_slot(row, index))
        if value is not None:
            return value
    return 0


def _plain_tenths(row: Sequence[Any]) -> Optional[int]:
    if str(_slot(row, 0) or "") != "AC" or str(_slot(row, 1) or "") != "query":
        return None
    if str(_slot(row, 2) or "").strip().upper() != "*IDN?":
        return None
    if _keep_marker(row) or _is_gap(row):
        return None
    return _wait_tenths(row) if any(_num(_slot(row, index)) is not None for index in (9, 6, 8)) else None


def _is_outp(row: Sequence[Any]) -> bool:
    return str(_slot(row, 1) or "") == "write" and str(_slot(row, 2) or "").strip().upper().startswith("OUTP")


def _ac_off_before_dc(rows: List[List[Any]]) -> List[List[Any]]:
    end = len(rows)
    while end > 0 and (_is_outp(rows[end - 1]) or _is_gap(rows[end - 1])):
        end -= 1
    head = rows[:end]
    tail = rows[end:]
    if not tail:
        return head
    pieces = []
    index = 0
    while index < len(tail):
        row = tail[index]
        if not _is_outp(row):
            pieces.append(("GAP", [row]))
            index += 1
            continue
        chunk = [row]
        index += 1
        if index < len(tail) and _is_gap(tail[index]):
            chunk.append(tail[index])
            index += 1
        column = str(row[0] or "")
        if column == "AC":
            kind = "AC"
        elif column.startswith("DC"):
            kind = "DC"
        else:
            kind = "OTHER"
        pieces.append((kind, chunk))
    ordered = [chunk for kind, chunk in pieces if kind == "AC"]
    ordered += [chunk for kind, chunk in pieces if kind == "DC"]
    ordered += [chunk for kind, chunk in pieces if kind not in ("AC", "DC")]
    merged = list(head)
    for chunk in ordered:
        merged.extend(chunk)
    return merged
