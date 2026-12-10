# -*- coding: utf-8 -*-
"""转换效率设定档。文件头 ThaiConversionEff，不和静态 MPPT 的 CSV 混用。"""
from __future__ import annotations

import csv
from typing import List

from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QMessageBox,
    QRadioButton,
    QSpinBox,
    QTextEdit,
)

from dewetron_autotest import (
    PROJECT_SPECS,
    append_dewetron_tail_columns,
    extract_ui_config,
    extract_ui_mode,
    read_dewetron_tail_columns,
)

STYLE = "ThaiConversionEff"
_SPEC = PROJECT_SPECS["转换效率测试"]

_FIXED_NAMES = (
    "checkBox_S1",
    "comboBox_S1_AC",
    "textEdit_S1_AC_VOLT",
    "textEdit_S1_AC_VOLT_2",
    "textEdit_S1_AC_VOLT_3",
    "textEdit_S1_AC_FR",
    "comboBox_S1_AC_2",
    "textEdit_S1_ACWaitTIME",
    "comboBox_S1_ACWaitTIME",
    "textEdit_S1_TIME",
    "comboBox_S1_TIME",
    "checkBox_S2",
    "checkBox_S2_Pn_100",
    "checkBox_S2_Pn_75",
    "checkBox_S2_Pn_50",
    "checkBox_S2_Pn_30",
    "checkBox_S2_Pn_25",
    "checkBox_S2_Pn_20",
    "checkBox_S2_Pn_10",
    "checkBox_S2_Pn_5",
    "textEdit_S3_TOTAL_H",
    "textEdit_S3_TOTAL_M",
    "textEdit_S3_PER_H",
    "textEdit_S3_PER_M",
    "comboBox_S3_record_mode",
    "checkBox_S_End",
    "comboBox_S_End_AC",
    "checkBox_S_End_DC",
    "comboBox_S_End_DC",
    "checkBox_Analyzer",
    "radio_Mode_Bluesight",
    "radioButton_S2_WT3000",
    "radioButton_S2_WT1800",
    "radioButton_S2_WT1806E",
    "radioButton_S2_WT5000",
    "comboBox_ConvAcModel",
    "spinBox_ConvAcElements",
    "comboBox_ConvDcModel",
    "spinBox_ConvDcElements",
    "checkBox_ConvAutoRange",
    "textEdit_ConvSavePath",
    "textEdit_ConvFileName",
    "radioButton_ConvOneMeter",
    "radioButton_ConvTwoMeters",
)


def _channel_names() -> List[str]:
    from utils.dc_channels import channel_numbers

    names = []
    for number in channel_numbers():
        names.append("checkBox_S1_DC%d" % number)
        for band in ("Vmin", "Vnom", "Vmax"):
            names.append("checkBox_S1_DC%d_%s" % (number, band))
    return names


def _iv_names() -> List[str]:
    names = []
    for band in ("Vmin", "Vnom", "Vmax"):
        for suffix in ("Vmp", "Imp", "Voc", "Isc"):
            names.append("textEdit_BS_%s_%s" % (band, suffix))
    return names


def _wiring_names() -> List[str]:
    names = []
    for key in ("ConvM1", "ConvM2"):
        for side in ("Ac", "Dc"):
            for number in range(1, 8):
                names.append("checkBox_%s_%s%d" % (key, side, number))
    return names


def _control_names() -> List[str]:
    return list(_FIXED_NAMES) + _wiring_names() + _channel_names() + _iv_names()


def _read_value(widget) -> str:
    if widget is None:
        return ""
    if isinstance(widget, (QCheckBox, QRadioButton)):
        return "1" if widget.isChecked() else "0"
    if isinstance(widget, QSpinBox):
        return str(widget.value())
    if isinstance(widget, QComboBox):
        return widget.currentText()
    if isinstance(widget, QTextEdit):
        return widget.toPlainText()
    return ""


def _write_value(widget, value: str) -> None:
    if widget is None:
        return
    if isinstance(widget, (QCheckBox, QRadioButton)):
        widget.setChecked(str(value).strip() in {"1", "true", "True", "yes", "on"})
        return
    if isinstance(widget, QSpinBox):
        try:
            widget.setValue(int(float(str(value).strip() or "0")))
        except ValueError:
            pass
        return
    if isinstance(widget, QComboBox):
        index = widget.findText(str(value))
        if index >= 0:
            widget.setCurrentIndex(index)
        return
    if isinstance(widget, QTextEdit):
        widget.setPlainText(str(value))


def _meter_rate_fields(stack, prefix: str) -> List[tuple]:
    if stack is None:
        return []
    fields = []
    for index in range(stack.count()):
        page = stack.widget(index)
        rate = page.findChild(QComboBox, "comboBox_ReplaceRate")
        fields.append(("%s%d_rate" % (prefix, index), rate))
    return fields


def _meter_item_fields(stack, prefix: str) -> List[tuple]:
    """每一页上的元件、有功、Sigma 都要进设定档，重新打开还在。"""
    if stack is None:
        return []
    fields = []
    for index in range(stack.count()):
        page = stack.widget(index)
        for box in page.findChildren(QCheckBox):
            name = box.objectName()
            if name.startswith("checkBox_Set"):
                fields.append(("%s%d_%s" % (prefix, index, name), box))
    return fields


def _wt_fields(ui) -> List[tuple]:
    stacked = getattr(ui, "_wtStacked", None)
    if stacked is None:
        return []
    fields = []
    for index in range(stacked.count()):
        page = stacked.widget(index)
        eta = page.findChild(QCheckBox, "checkBox_SetEta1")
        fields.append(("wt%d_eta1" % index, eta))
    fields.extend(_meter_rate_fields(stacked, "wt"))
    fields.extend(_meter_item_fields(stacked, "wt"))
    dc_stack = getattr(ui, "_convDcStack", None)
    fields.extend(_meter_rate_fields(dc_stack, "dcwt"))
    fields.extend(_meter_item_fields(dc_stack, "dcwt"))
    return fields


def _write_rate(widget, value: str) -> None:
    text = str(value or "").strip()
    if widget is None or not text:
        return
    index = widget.findText(text)
    if index < 0:
        widget.addItem(text)
        index = widget.findText(text)
    if index >= 0:
        widget.setCurrentIndex(index)


def _rows(ui):
    headers = ["Style"]
    values = [STYLE]
    for name in _control_names():
        widget = getattr(ui, name, None)
        if widget is None:
            continue
        headers.append(name)
        values.append(_read_value(widget))
    for key, widget in _wt_fields(ui):
        headers.append(key)
        values.append(_read_value(widget))
    section = getattr(ui, "analyzerModeSection", None)
    source = section if section is not None else ui
    append_dewetron_tail_columns(
        headers,
        values,
        extract_ui_config(source),
        mode=extract_ui_mode(source),
        test_type=_SPEC.test_type,
        profile=_SPEC.profile,
    )
    return headers, values


def write_conversion_eff_csv(path: str, ui) -> None:
    headers, values = _rows(ui)
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerow(values)


def read_conversion_eff_csv(path: str, ui) -> str:
    """读入设定。返回空字符串表示成功，否则是给操作员看的原因。"""
    with open(path, "r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    if len(rows) < 2:
        return "设定档是空的"
    headers, values = rows[0], rows[1]
    style = ""
    if headers and headers[0] == "Style":
        style = values[0] if values else ""
    if style == "ThaiStaticMPPTTest":
        return "这是静态MPPT测试的设定档，请在「静态MPPT测试」里打开"
    if style != STYLE:
        return "这不是转换效率设定档"
    paired = {
        header: values[index] if index < len(values) else ""
        for index, header in enumerate(headers)
    }
    for name, value in paired.items():
        if name in {"Style"} or name.startswith("wt") or name.startswith("dcwt"):
            continue
        _write_value(getattr(ui, name, None), value)
    widgets = {key: widget for key, widget in _wt_fields(ui)}
    for key, widget in widgets.items():
        if key not in paired:
            continue
        if key.endswith("_rate"):
            _write_rate(widget, paired[key])
        else:
            _write_value(widget, paired[key])
    try:
        mode, config = read_dewetron_tail_columns(headers, values)
    except (IndexError, TypeError, ValueError):
        mode, config = read_dewetron_tail_columns([], [])
    section = getattr(ui, "analyzerModeSection", None)
    if section is not None:
        set_config = getattr(section, "set_dewetron_config", None) or getattr(section, "set_config", None)
        if callable(set_config):
            set_config(config)
        set_mode = getattr(section, "set_mode", None)
        if callable(set_mode):
            set_mode(mode)
    sync = getattr(ui, "_sync_meter_pages_from_combos", None)
    if callable(sync):
        sync()
    return ""


def save_conversion_eff_file(_dialog, ui) -> None:
    directory, _selected = QFileDialog.getSaveFileName(None, "单个文件保存", "./", "Text Files(*.csv)")
    if not directory:
        return
    write_conversion_eff_csv(directory, ui)
    QMessageBox.information(None, "实验设定提示信息", "转换效率设定已保存", QMessageBox.Ok, QMessageBox.Ok)


def open_conversion_eff_file(_dialog, ui) -> None:
    directory, _selected = QFileDialog.getOpenFileName(None, "单个文件选择", "./", "Text Files(*.csv)")
    if not directory:
        return
    message = read_conversion_eff_csv(directory, ui)
    if message:
        QMessageBox.information(None, "实验设定提示信息", message, QMessageBox.Ok, QMessageBox.Ok)
        return
    QMessageBox.information(None, "实验设定提示信息", "转换效率设定已读取", QMessageBox.Ok, QMessageBox.Ok)
