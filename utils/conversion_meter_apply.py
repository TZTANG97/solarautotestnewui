# -*- coding: utf-8 -*-
"""把转换效率表单上的功率计勾选写到当前型号页。

积木字段叫 checkBox_ConvM1_SetP，页面上的控件仍叫 checkBox_SetP。
几套型号页同名，必须写进当前型号那一页，计划才读得到测量项。
"""
from __future__ import annotations

from typing import Any, Dict, Optional


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _page_name(key: str, meter: int) -> Optional[str]:
    prefix = "checkBox_ConvM%d_" % meter
    text_prefix = "textEdit_ConvM%d_" % meter
    combo_prefix = "comboBox_ConvM%d_" % meter
    if key.startswith(prefix):
        return "checkBox_" + key[len(prefix) :]
    if key.startswith(text_prefix):
        return "textEdit_" + key[len(text_prefix) :]
    if key.startswith(combo_prefix):
        return "comboBox_" + key[len(combo_prefix) :]
    if meter == 1 and (
        key.startswith("checkBox_Set")
        or key.startswith("textEdit_Set")
        or key == "comboBox_ReplaceRate"
    ):
        return key
    return None


def _write_page(page, name: str, value: Any) -> None:
    from PyQt5.QtWidgets import QCheckBox, QComboBox, QLineEdit, QTextEdit

    if page is None or not name:
        return
    check = page.findChild(QCheckBox, name)
    if check is not None:
        check.setChecked(_truthy(value))
        return
    combo = page.findChild(QComboBox, name)
    if combo is not None:
        text = str(value or "").strip()
        index = combo.findText(text)
        if index >= 0:
            combo.setCurrentIndex(index)
        return
    edit = page.findChild(QTextEdit, name)
    if edit is not None:
        edit.setPlainText("" if value is None else str(value))
        return
    line = page.findChild(QLineEdit, name)
    if line is not None:
        line.setText("" if value is None else str(value))


def _select_model(ui, meter: int, values: Dict[str, Any]) -> None:
    if meter == 1:
        radios = (
            ("radioButton_S2_WT5000", "WT5000"),
            ("radioButton_S2_WT1806E", "WT1806E"),
            ("radioButton_S2_WT1800", "WT1800"),
            ("radioButton_S2_WT3000", "WT3000"),
            ("radio_S2_WT5000", "WT5000"),
            ("radio_S2_WT1806E", "WT1806E"),
            ("radio_S2_WT1800", "WT1800"),
            ("radio_S2_WT3000", "WT3000"),
        )
        combo_name = "comboBox_ConvAcModel"
    else:
        radios = tuple(
            ("radioButton_ConvMeter2_%s" % model, model)
            for model in ("WT5000", "WT1806E", "WT1800", "WT3000")
        )
        combo_name = "comboBox_ConvDcModel"
    chosen = ""
    for radio_name, model in radios:
        if radio_name in values and _truthy(values.get(radio_name)):
            chosen = model
            radio = getattr(ui, radio_name, None)
            if radio is not None and hasattr(radio, "setChecked"):
                radio.setChecked(True)
            break
    if not chosen:
        chosen = str(values.get(combo_name) or "").strip()
    combo = getattr(ui, combo_name, None)
    if chosen and combo is not None and hasattr(combo, "findText"):
        index = combo.findText(chosen)
        if index >= 0:
            combo.setCurrentIndex(index)
    stack = getattr(ui, "_wtStacked" if meter == 1 else "_convDcStack", None)
    if chosen and stack is not None:
        from utils.wt_pair_efficiency import MODEL_PAGE

        page_index = MODEL_PAGE.get(chosen)
        if page_index is not None and 0 <= page_index < stack.count():
            stack.setCurrentIndex(page_index)


def apply_conversion_meter_widgets(ui, values: Optional[Dict[str, Any]]) -> None:
    """写到转换效率当前型号页。没有这套功率计页时直接返回。"""
    if ui is None or not isinstance(values, dict):
        return
    if getattr(ui, "radioButton_ConvOneMeter", None) is None:
        return
    from utils.wt_pair_efficiency import _side_page, uses_one_meter

    if "radioButton_ConvOneMeter" in values:
        radio = getattr(ui, "radioButton_ConvOneMeter", None)
        two = getattr(ui, "radioButton_ConvTwoMeters", None)
        one = _truthy(values.get("radioButton_ConvOneMeter"))
        if radio is not None:
            radio.setChecked(one)
        if two is not None:
            two.setChecked(not one)
        apply_count = getattr(ui, "_apply_meter_count", None)
        if callable(apply_count):
            apply_count()

    meters = (1,) if uses_one_meter(ui) else (1, 2)
    for meter in meters:
        _select_model(ui, meter, values)
        role = "ac" if meter == 1 else "dc"
        _model, page = _side_page(ui, role)
        for key, value in values.items():
            name = _page_name(str(key), meter)
            if name:
                _write_page(page, name, value)
