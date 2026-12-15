# -*- coding: utf-8 -*-
"""对照：重连对话框追加 vs 积木解释器队列。只打印，不连仪器。"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets

from dialogs.Dialog_thaichonglian import Ui_Dialog_thaichonglian
from utils.ac_scpi_commands import append_freq_set, append_volt_set, append_ac_startup_from_ui
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import try_dispatch_blockly
from utils.reconnect_commands import append_reconnect_measure, reconnect_run_points
from utils.time_helpers import SetTimeFunction
from utils.matrix_recording_commands import get_record_mode
from utils.wt_recording_mode import MODE_CONTINUOUS


def _show(rows):
    out = []
    for row in rows:
        cells = [str(c) for c in row[:10]]
        while cells and cells[-1] == "":
            cells.pop()
        out.append(" | ".join(cells))
    return out


def dialog_rows(ui, *, chroma_61800=False):
    from utils.blockly_bench_rows import wt_config_row
    from utils.reconnect_commands import reconnect_run_points as _points

    rows = []
    phase = ui.comboBox_S1_AC_2.currentText()
    points = _points(ui)
    dew = bool(ui.radio_dewetron.isChecked())
    wt_on = bool(ui.checkBox_S2.isChecked() and not dew)
    continuous = get_record_mode(ui) == MODE_CONTINUOUS
    if wt_on:
        rows.append(
            wt_config_row(
                test_key="reconnect",
                continuous=continuous,
                step_nos=[item[0] for item in points],
                ctx={},
            )
        )
    if ui.checkBox_S1.isChecked():
        append_ac_startup_from_ui(ui, rows, [], chroma_61800=chroma_61800)
        wait = SetTimeFunction(
            float(ui.textEdit_S1_ACWaitTIME.toPlainText() or "0"),
            ui.comboBox_S1_ACWaitTIME.currentText(),
        )
        status = ui.comboBox_S1_AC.currentText()
        row = [""] * 10
        row[0], row[1] = "AC", "write"
        row[2] = "OUTP ON" if status == "开启" else "OUTP OFF"
        row[9] = wait
        rows.append(row)
        boot = [""] * 10
        boot[0], boot[1], boot[2] = "AC", "query", "*IDN?"
        boot[9] = SetTimeFunction(
            float(ui.textEdit_S1_TIME.toPlainText() or "0"),
            ui.comboBox_S1_TIME.currentText(),
        )
        rows.append(boot)
    steps = [item[0] for item in points]
    for index, (step_no, volt, freq, dwell, unit) in enumerate(points):
        append_volt_set(rows, phase, volt, chroma_61800=chroma_61800)
        append_freq_set(rows, phase, freq, chroma_61800=chroma_61800)
        tenths = SetTimeFunction(float(dwell), unit or "秒")
        append_reconnect_measure(
            rows,
            [],
            dwell_01s=tenths,
            wt_continuous=continuous,
            wt_on=wt_on,
            first_point=index == 0,
            last_point=index == len(points) - 1,
        )
    if ui.checkBox_S_End.isChecked():
        end = ui.comboBox_S_End_AC.currentText()
        row = [""] * 10
        row[0], row[1] = "AC", "write"
        row[2] = "OUTP ON" if end == "开启" else "OUTP OFF"
        rows.append(row)
        gap = [""] * 10
        gap[0], gap[1], gap[2], gap[8] = "AC", "query", "*IDN?", 5
        rows.append(gap)
    return rows, {
        "phase": phase,
        "points": points,
        "wt_on": wt_on,
        "continuous": continuous,
        "steps": steps,
        "ac_on": ui.comboBox_S1_AC.currentText(),
        "volt": ui.textEdit_S1_AC_VOLT.toPlainText(),
        "freq": ui.textEdit_S1_AC_FR.toPlainText(),
        "wait": ui.textEdit_S1_ACWaitTIME.toPlainText(),
        "wait_unit": ui.comboBox_S1_ACWaitTIME.currentText(),
    }


def blockly_code(info):
    unit = {"秒": "s", "分钟": "min", "毫秒": "ms"}.get(info["wait_unit"], "s")
    parts = [
        "EQID^AC1,write^Single_or_Three_Phase^%s^;" % ("Single" if info["phase"] == "单相" else "Three"),
        "EQID^AC1,write^VOLT^%s^;" % info["volt"],
        "EQID^AC1,write^FREQ^%s^;" % info["freq"],
        "EQID^AC1,write^OUTP^%s^;" % ("ON" if info["ac_on"] == "开启" else "OFF"),
        "EQID^AC1,write^WaitTime^%s^%s^;" % (info["wait"], unit),
    ]
    for index, (_step, volt, freq, dwell, dwell_unit) in enumerate(info["points"], start=1):
        du = {"秒": "s", "分钟": "min", "毫秒": "ms"}.get(dwell_unit, "s")
        parts.append("EQID^AC1,write^Reconn%dVolt^%s^;" % (index, volt))
        parts.append("EQID^AC1,write^Reconn%dFreq^%s^;" % (index, freq))
        parts.append("EQID^AC1,write^Reconn%dTime^%s^%s^;" % (index, dwell, du))
    parts.append("EQID^B1,write^solar_reconnect^;")
    parts.append("EQID^AC1,write^OUTP^OFF^;")
    return "".join(parts)


def run_case(ui, label, *, chroma_61800=False):
    dialog_queue, info = dialog_rows(ui, chroma_61800=chroma_61800)
    code = blockly_code(info)
    store = CommandProfileStore(persist=False)
    store.replace(
        {
            "equId": "AC1",
            "equFirmName": "CHROMA",
            "equNum": "61800",
            "deviceType": "AC",
            "matched": True,
            "commands": [
                {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
                {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
                {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
            ],
        }
    )
    _handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": code,
            "commandProfile": store,
            "chroma61800": chroma_61800,
            "checkBox_S2": bool(ui.checkBox_S2.isChecked()),
            "textEdit_S1_TIME": ui.textEdit_S1_TIME.toPlainText(),
            "comboBox_S1_TIME": ui.comboBox_S1_TIME.currentText(),
            "textEdit_S1_AC_VOLT_2": ui.textEdit_S1_AC_VOLT_2.toPlainText(),
            "textEdit_S1_AC_VOLT_3": ui.textEdit_S1_AC_VOLT_3.toPlainText(),
            "recordMode": "continuous" if info["continuous"] else "split",
            "checkBox_S_End": bool(ui.checkBox_S_End.isChecked()),
        },
        log=lambda _line: None,
        install_rows=lambda rows: setattr(run_case, "rows", list(rows)),
        store=store,
    )
    block_queue = getattr(run_case, "rows", [])
    print("CASE", label, "phase", info["phase"], "points", len(info["points"]), "wt", info["wt_on"], "continuous", info["continuous"], "61800", chroma_61800)
    print("BLOCKLY", msg, "rows", detail.get("rowCount"), "appended", detail.get("appended"))
    left = _show(dialog_queue)
    right = _show(block_queue)
    print("--- dialog %d ---" % len(left))
    for line in left:
        print("D", line)
    print("--- blockly %d ---" % len(right))
    for line in right:
        print("B", line)
    print("--- same", left == right)
    print()


def main():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaichonglian()
    ui.setupUi(dialog)
    run_case(ui, "default-single")
    ui.comboBox_S1_AC_2.setCurrentText("三相")
    run_case(ui, "three-phase")
    run_case(ui, "three-phase-61800", chroma_61800=True)


if __name__ == "__main__":
    main()
