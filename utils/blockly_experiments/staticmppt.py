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
    """第一条采集之前的 BootTime 是启机，秒和毫秒也算。

    采集之后的 BootTime 是点间等待。句子里没有启机时，不把对话框里的 5 分钟补回来。
    """
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = item.get("op")
        if op == "reconnect_dwell":
            return False
        if op == "boot_time":
            return True
    return False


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
    panel = getattr(ui, "staticMpptPanel", None)
    for name, value in values.items():
        widget = getattr(ui, name, None)
        if widget is None and panel is not None:
            widget = getattr(panel, name, None)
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


def apply_sentence(ui, actions: Sequence[Any]) -> None:
    """句子里的电压、频率、采集、等待和功率点/时序表盖过对话框里的旧值。"""
    from PyQt5.QtWidgets import QWidget

    host = getattr(ui, "_blockly_host", None)
    kids = host.findChildren(QWidget) if host is not None else []
    for widget in kids:
        widget.blockSignals(True)
    try:
        _overlay_actions(ui, actions)
    finally:
        for widget in kids:
            widget.blockSignals(False)


def _overlay_actions(ui, actions: Sequence[Any]) -> None:
    volts: List[str] = []
    freq_done = False
    measures: List[Dict[str, Any]] = []
    waits: List[Dict[str, Any]] = []
    bag: Dict[str, List[Any]] = {}
    seen_measure = False
    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = item.get("op")
        if op == "write":
            key = str(item.get("key") or "").upper()
            args = [str(part) for part in (item.get("args") or []) if str(part) != ""]
            if key == "VOLT" and args:
                volts.append(args[0])
            elif key == "FREQ" and args and not freq_done:
                _overlay_unless_default(ui, "textEdit_S1_AC_FR", args[0], "50")
                freq_done = True
            elif key == "VOLT_B" and args:
                _overlay_unless_default(ui, "textEdit_S1_AC_VOLT_2", args[0], "230")
            elif key == "VOLT_C" and args:
                _overlay_unless_default(ui, "textEdit_S1_AC_VOLT_3", args[0], "230")
            continue
        if op == "ac_phase_volt":
            name = "textEdit_S1_AC_VOLT_3" if item.get("phase") == "c" else "textEdit_S1_AC_VOLT_2"
            _set_plain(ui, name, item.get("value"))
            continue
        if op == "reconnect_dwell":
            measures.append(item)
            seen_measure = True
            continue
        if op == "boot_time":
            amount = str(item.get("amount") or "").strip()
            if not seen_measure and amount:
                _set_plain(ui, "textEdit_S1_TIME", amount)
                _set_unit(ui, "comboBox_S1_TIME", item.get("unit") or "min")
            else:
                waits.append(item)
            continue
        if op == "unmapped" and str(item.get("key") or "").upper() == "VOLT":
            args = [str(part) for part in (item.get("args") or []) if str(part) != ""]
            if args:
                volts.append(args[0])
            continue
        if op != "unmapped":
            continue
        key = str(item.get("key") or "")
        args = list(item.get("args") or [])
        if key and args:
            bag[key] = args
    if volts:
        _overlay_unless_default(ui, "textEdit_S1_AC_VOLT", volts[0], "230")
    _apply_power_points(ui, (bag.get("textEdit_PowerPoints") or [""])[0])
    _apply_timing(ui, (bag.get("textEdit_TimingProfile") or [""])[0])
    _apply_dynamic(ui, (bag.get("textEdit_DynamicProfile") or [""])[0], volts)
    _apply_pu(ui, bag)
    _apply_step_volts(ui, volts[1:])
    _apply_collect(ui, measures, waits)
    _apply_conversion_bands(ui, volts[1:])


def _apply_power_points(ui, text: str) -> None:
    wanted = _percent_set(text)
    if not wanted:
        return
    panel = getattr(ui, "staticMpptPanel", None)
    if panel is not None and bool(getattr(panel, "en50530_active", lambda: False)()):
        from utils.en50530_static_mppt import PERCENTS

        for boxes in getattr(panel, "_cell_boxes", []):
            for pct, box in zip(PERCENTS, boxes):
                box.setChecked(float(pct) in wanted)
        return
    for pct in (100, 75, 50, 30, 25, 20, 10, 5):
        box = getattr(ui, "checkBox_S2_Pn_%s" % pct, None)
        if box is not None:
            box.setChecked(float(pct) in wanted)
    if panel is None:
        return
    from components.bluesight_static_mppt_panel import POWER_PERCENTS

    for pct, box in zip(POWER_PERCENTS, getattr(panel, "_enable_boxes", [])):
        box.setChecked(float(pct) in wanted)


def _apply_timing(ui, text: str) -> None:
    table = getattr(ui, "timingProfileTable", None)
    if table is None or not str(text or "").strip() or not hasattr(table, "from_json"):
        return
    if hasattr(table, "get_bundle_dict"):
        return
    from utils.timing_profile import profile_from_json

    try:
        incoming = profile_from_json(text, table.schema)
    except Exception:
        return
    current = table.get_profile(allow_empty=True) if hasattr(table, "get_profile") else []
    if _profile_same(current, incoming):
        return
    table.from_json(text)


def _apply_dynamic(ui, text: str, volts: Sequence[str]) -> None:
    panel = getattr(ui, "en50530Panel", None)
    if panel is None:
        return
    found = _pairs(text)
    if len(volts) >= 2:
        found["vmp"] = volts[1]
    if "vmp" in found and hasattr(panel, "textEdit_S3_vmp"):
        panel.textEdit_S3_vmp.setText(found["vmp"])
    if "pmpp" in found and hasattr(panel, "textEdit_S3_pmpp"):
        panel.textEdit_S3_pmpp.setText(found["pmpp"])


def _apply_pu(ui, bag: Dict[str, List[Any]]) -> None:
    mapping = (
        ("Un", "textEdit_VoltageLadder_Un"),
        ("PuFreq", "textEdit_VoltageLadder_FR"),
        ("UList", "textEdit_VoltageLadder"),
        ("Dwell", "textEdit_VoltageLadder_TIME"),
    )
    for key, name in mapping:
        args = bag.get(key) or []
        if not args:
            continue
        _set_plain(ui, name, args[0])
        if key == "Dwell" and len(args) > 1:
            _set_unit(ui, "comboBox_VoltageLadder_TIME", args[1])


def _apply_step_volts(ui, extra: Sequence[str]) -> None:
    if not hasattr(ui, "textEdit_S3_volt_end_rvc"):
        return
    steps = []
    for number in range(3, 9):
        box = getattr(ui, "checkBox_S%d" % number, None)
        if box is not None and not box.isChecked():
            continue
        steps.append(number)
    pairs = list(zip(extra[0::2], extra[1::2]))
    for number, (start, end) in zip(steps, pairs):
        _set_plain(ui, "textEdit_S%d_volt_start_rvc" % number, start)
        _set_plain(ui, "textEdit_S%d_volt_end_rvc" % number, end)


def _apply_collect(ui, measures: Sequence[Dict[str, Any]], waits: Sequence[Dict[str, Any]]) -> None:
    panel = getattr(ui, "staticMpptPanel", None)
    if panel is None or not measures:
        return
    amount = str(measures[0].get("amount") or "")
    unit = str(measures[0].get("unit") or "s")
    if not amount or any(str(item.get("amount") or "") != amount for item in measures):
        return
    seconds = _to_seconds(amount, unit)
    if bool(getattr(panel, "en50530_active", lambda: False)()):
        if hasattr(panel, "textEdit_MpptPoint"):
            panel.textEdit_MpptPoint.setText("%g" % seconds)
        if waits:
            panel.textEdit_MpptWait.setText("%g" % _to_seconds(waits[0].get("amount"), waits[0].get("unit")))
        return
    minutes = seconds / 60.0
    if hasattr(panel, "set_measure_minutes"):
        panel.set_measure_minutes("%g" % minutes)
    _set_plain(ui, "textEdit_S3_PER_M", "%g" % minutes)
    _set_plain(ui, "textEdit_S3_PER_H", "0")


def _apply_conversion_bands(ui, extra: Sequence[str]) -> None:
    panel = getattr(ui, "staticMpptPanel", None)
    if panel is None or bool(getattr(panel, "en50530_active", lambda: False)()):
        return
    if len(extra) < 3:
        return
    bands = (
        ("Vmin", extra[0]),
        ("Vnom", extra[1]),
        ("Vmax", extra[2]),
    )
    for band, value in bands:
        edit = getattr(panel, "textEdit_Static_%s" % band.lower(), None)
        if edit is not None and hasattr(edit, "setText"):
            edit.setText(str(value))
        _set_plain(ui, "textEdit_BS_%s_Vmp" % band, value)


def _percent_set(text: str) -> set:
    found = set()
    for part in str(text or "").replace("，", ",").split(","):
        part = part.strip().rstrip("%")
        if not part:
            continue
        try:
            found.add(float(part))
        except ValueError:
            continue
    return found


def _pairs(text: str) -> Dict[str, str]:
    found: Dict[str, str] = {}
    for part in str(text or "").split(","):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        found[key.strip()] = value.strip()
    return found


def _profile_same(current, incoming) -> bool:
    keys = (
        "enabled",
        "t_pre",
        "t_dwell",
        "t_post",
        "u_pu",
        "phase_deg",
        "l1",
        "l2",
        "l3",
        "repeats",
        "p_pct",
    )
    left = list(current or [])
    right = list(incoming or [])
    if len(left) != len(right):
        return False
    for one, two in zip(left, right):
        for key in keys:
            if key not in one and key not in two:
                continue
            if _same_cell(one.get(key), two.get(key)) is False:
                return False
    return True


def _same_cell(left, right) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return bool(left) == bool(right)
    try:
        return float(left) == float(right)
    except (TypeError, ValueError):
        return str(left or "") == str(right or "")


def _to_seconds(amount, unit) -> float:
    value = float(amount or 0)
    text = str(unit or "s").strip().lower()
    if text in ("min", "m", "分", "分钟"):
        return value * 60.0
    if text in ("ms", "毫秒"):
        return value / 1000.0
    if text in ("h", "小时"):
        return value * 3600.0
    return value


def _overlay_unless_default(ui, name: str, value, default: str) -> None:
    """表单是空的、句子只是积木默认值时，保持对话框原样。句子改过才盖上去。"""
    if _plain_text(ui, name) == "" and str(value) == default:
        return
    _set_plain(ui, name, value)


def _plain_text(ui, name: str) -> str:
    widget = getattr(ui, name, None)
    if widget is None:
        return ""
    if hasattr(widget, "toPlainText"):
        return str(widget.toPlainText() or "").strip()
    if hasattr(widget, "text"):
        return str(widget.text() or "").strip()
    return ""


def _set_plain(ui, name: str, value) -> None:
    widget = getattr(ui, name, None)
    if widget is None or value is None:
        return
    text = str(value)
    if hasattr(widget, "setPlainText"):
        widget.setPlainText(text)
        return
    if hasattr(widget, "setText"):
        widget.setText(text)


def _set_unit(ui, name: str, unit) -> None:
    widget = getattr(ui, name, None)
    if widget is None or not hasattr(widget, "findText"):
        return
    text = str(unit or "").strip().lower()
    shown = {"s": "秒", "sec": "秒", "min": "分钟", "m": "分钟", "ms": "毫秒", "h": "小时"}.get(text, str(unit))
    index = widget.findText(shown)
    if index < 0:
        index = widget.findText(str(unit))
    if index >= 0:
        widget.setCurrentIndex(index)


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
    apply_sentence(ui, actions)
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
