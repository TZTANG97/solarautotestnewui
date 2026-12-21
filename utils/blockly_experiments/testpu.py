# -*- coding: utf-8 -*-
"""Test_PU 积木队列。句子里的启机时长留成 BLOCKLY，每点驻留不发给交流源。"""
from __future__ import annotations

from typing import List, Tuple

from utils.blockly_experiments.staticmppt import (
    apply_sentence,
    apply_widgets,
    context_values,
    itech_factors,
    itech_resolver,
    open_dialog,
    queue_from_commands,
)


def dialog_command_rows(ui) -> Tuple[List[list], str]:
    """与 thaitestPUSend 同一套：上电、直流曲线、启机、电压功率扫描、关机。"""
    from utils.ac_scpi_commands import append_ac_startup_from_ui
    from utils.dc_channels import s1_dc_slots
    from utils.safe_shutdown import build_forced_shutdown_rows, enabled_shutdown_dc_channels
    from utils.test_pu_commands import build_pu_voltage_power_rows
    from utils.time_helpers import SetTimeFunction

    ladder = build_pu_voltage_power_rows(
        ui,
        phase_mode=ui.comboBox_S1_AC_2.currentText(),
        dc_iv_resolver=itech_resolver,
        record_meter=bool(ui.checkBox_S2.isChecked()),
    )
    if not ladder.get("ok", True):
        return [], ladder.get("error") or "PU 电压阶梯无效"
    if ladder.get("dc_errors"):
        return [], "；".join(ladder["dc_errors"])

    rows: List[list] = []
    if ui.checkBox_S2.isChecked() and ladder.get("use_voltage_ladder"):
        rows.append(_wt_row(ladder))
    if ui.checkBox_S1.isChecked():
        try:
            ac_wait = SetTimeFunction(
                float(ui.textEdit_S1_ACWaitTIME.toPlainText() or "0"),
                ui.comboBox_S1_ACWaitTIME.currentText(),
            )
            boot = SetTimeFunction(
                float(ui.textEdit_S1_TIME.toPlainText() or "0"),
                ui.comboBox_S1_TIME.currentText(),
            )
        except (TypeError, ValueError):
            return [], "Test_PU 启机或上电等待时间格式错误"
        append_ac_startup_from_ui(ui, rows, [])
        outp = [""] * 10
        outp[0], outp[1] = "AC", "write"
        outp[2] = "OUTP ON" if ui.comboBox_S1_AC.currentText() == "开启" else "OUTP OFF"
        outp[9] = ac_wait
        rows.append(outp)
        error = _append_startup_dc(ui, rows)
        if error:
            return [], error
        boot_row = [""] * 10
        boot_row[0], boot_row[1], boot_row[2], boot_row[9] = "AC", "query", "*IDN?", boot
        rows.append(boot_row)
    rows.extend(ladder.get("rows") or [])
    if getattr(ui, "checkBox_S_End", None) is not None and ui.checkBox_S_End.isChecked():
        rows.extend(
            build_forced_shutdown_rows(
                dc_channels=enabled_shutdown_dc_channels(ui),
                per_dc_factor=itech_factors(),
            )
        )
    return rows, ""


def fill_blank_dc_channels(ui, actions) -> None:
    """对话框直流栏是空的时，用积木句子里的 Vmp/Imp/Voc/Isc/功率。

    句子只带直流 1。其余仍勾着、又是空的通道用同一组数，否则功率档发不出曲线。
    栏里已经有数的通道不动。
    """
    values = {}
    for item in actions or []:
        if not isinstance(item, dict) or item.get("op") != "dc_iv_field":
            continue
        text = str(item.get("value") or "").strip()
        if text:
            values[str(item.get("field") or "")] = text
    if not values.get("vmp"):
        return
    from utils.dc_channels import channel_numbers

    fields = (("vmp", "VOLT"), ("imp", "CURR"), ("voc", "Voc"), ("isc", "Isc"), ("pf", "PF"))
    for channel in channel_numbers():
        volt = getattr(ui, "textEdit_S1_DC%d_VOLT" % channel, None)
        if volt is None or not hasattr(volt, "toPlainText") or volt.toPlainText().strip():
            continue
        for field, suffix in fields:
            widget = getattr(ui, "textEdit_S1_DC%d_%s" % (channel, suffix), None)
            if widget is None or not hasattr(widget, "setPlainText"):
                continue
            if widget.toPlainText().strip():
                continue
            if values.get(field):
                widget.setPlainText(values[field])


def plan_rows(actions, store, context):
    ui = open_dialog("dialogs.Dialog_thaitestPU", "Ui_Dialog_thaitestPU")
    apply_widgets(ui, context_values(context))
    apply_sentence(ui, actions)
    fill_blank_dc_channels(ui, actions)
    try:
        commands, error = dialog_command_rows(ui)
    except Exception as exc:
        return [], [], [str(exc)]
    if error:
        return [], [], [error]
    rows = queue_from_commands(commands, actions, ui)
    if not rows:
        return [], [], ["Test_PU 没有生成仪器命令"]
    return rows, [], []


def _append_startup_dc(ui, rows) -> str:
    from utils.dc_channels import s1_dc_slots

    for channel, device, dc_num, label in s1_dc_slots(ui):
        box = getattr(ui, "checkBox_S1_DC%d" % channel, None)
        if box is None or not box.isChecked():
            continue
        code, commands = itech_resolver(
            getattr(ui, "textEdit_S1_DC%d_VOLT" % channel).toPlainText(),
            getattr(ui, "textEdit_S1_DC%d_CURR" % channel).toPlainText(),
            getattr(ui, "textEdit_S1_DC%d_Voc" % channel).toPlainText(),
            getattr(ui, "textEdit_S1_DC%d_Isc" % channel).toPlainText(),
            getattr(ui, "textEdit_S1_DC%d_PF" % channel).toPlainText(),
            dc_num,
        )
        if code != "ok" or not commands:
            return "%s曲线赋值错误" % label
        rows.append(_gap(2))
        for command in commands:
            row = [""] * 10
            row[0], row[1], row[2] = device, "write", command
            rows.append(row)
        status = getattr(ui, "comboBox_S1_DC%d" % channel).currentText()
        outp = [""] * 10
        outp[0], outp[1], outp[2] = device, "write", "OUTP ON" if status == "开启" else "OUTP OFF"
        rows.append(outp)
        rows.append(_gap(2))
    return ""


def _gap(tenths: int) -> list:
    row = [""] * 10
    row[0], row[1], row[2], row[8] = "AC", "query", "*IDN?", tenths
    return row


def _wt_row(ladder) -> list:
    points = list(ladder.get("u_pct_list") or [])
    powers = len(ladder.get("power_levels") or []) or 1
    dwell = float(ladder.get("dwell_01s") or 0)
    stop_sec = int(round(len(points) * powers * (dwell / 10.0) + 5))
    if stop_sec < 10:
        stop_sec = 10
    hours, remain = divmod(stop_sec, 3600)
    minutes, seconds = divmod(remain, 60)
    row = [""] * 10
    row[0] = "Upper_WT_Config"
    row[3] = "config_dict"
    row[4] = {
        "textEdit_FileNameList": "PU_curve",
        "textEdit_StopTime": "%02d:%02d:%02d" % (hours, minutes, seconds),
        "comboBox_AutoSave": 1,
    }
    return row
