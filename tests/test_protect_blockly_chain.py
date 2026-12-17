# -*- coding: utf-8 -*-
"""过欠压、10min过压、巴西过欠频、ROCOF、频率适应性、电压适应性的积木下发链路。"""
from __future__ import annotations

import importlib.util
import os
import sys
import types
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SOLAR = Path(r"E:\solarautotestnewui")
IOT = Path(r"E:\IOT\iot")
for _path in (str(SOLAR), str(IOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def _install_iot_stubs() -> None:
    """classic 会拉到 catalog。挡住 sqlalchemy 和 app.models，避免连库。"""
    if "sqlalchemy" not in sys.modules:
        sa = types.ModuleType("sqlalchemy")

        def _column(*_args, **_kwargs):
            return None

        sa.Column = _column
        sa.BigInteger = _column
        sa.Integer = _column
        sa.String = _column
        sa.DateTime = _column
        sa.Text = _column
        sa.select = lambda *_a, **_k: None
        exc = types.ModuleType("sqlalchemy.exc")

        class OperationalError(Exception):
            pass

        exc.OperationalError = OperationalError
        ext = types.ModuleType("sqlalchemy.ext")
        asyncio_mod = types.ModuleType("sqlalchemy.ext.asyncio")

        class AsyncSession:
            pass

        asyncio_mod.AsyncSession = AsyncSession
        asyncio_mod.create_async_engine = lambda *_a, **_k: None
        ext.asyncio = asyncio_mod
        orm = types.ModuleType("sqlalchemy.orm")
        orm.sessionmaker = lambda *_a, **_k: None
        orm.declarative_base = lambda: type("Base", (), {})
        sys.modules["sqlalchemy"] = sa
        sys.modules["sqlalchemy.exc"] = exc
        sys.modules["sqlalchemy.ext"] = ext
        sys.modules["sqlalchemy.ext.asyncio"] = asyncio_mod
        sys.modules["sqlalchemy.orm"] = orm
    import app.services  # noqa: F401

    if "app.database" not in sys.modules:
        database = types.ModuleType("app.database")
        database.Base = type("Base", (), {})
        database.engine = None
        sys.modules["app.database"] = database
    if "app.models" not in sys.modules:
        models = types.ModuleType("app.models")
        models.__path__ = [str(IOT / "app" / "models")]
        models.__package__ = "app.models"
        sys.modules["app.models"] = models


def _load_classic():
    _install_iot_stubs()
    spec = importlib.util.spec_from_file_location(
        "_iot_classic_protect",
        str(IOT / "app" / "services" / "solar_blockly_classic.py"),
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["_iot_classic_protect"] = module
    spec.loader.exec_module(module)
    return module


_CLASSIC = _load_classic()

import pytest

from utils.ac_scpi_commands import append_ac_startup_from_ui
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import execute_blockly_row, try_dispatch_blockly
from utils.time_helpers import SetTimeFunction

AC_PROFILE = {
    "equId": "AC1",
    "equFirmName": "ITECH",
    "equNum": "IT7800",
    "deviceType": "AC",
    "matched": True,
    "commands": [
        {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
        {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
        {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
    ],
}
DC_PROFILE = {
    "equId": "DC1",
    "equFirmName": "ITECH",
    "equNum": "IT6000",
    "deviceType": "dc",
    "matched": True,
    "commands": [
        {"key": "CURR", "comContent": "CURR {1}", "mode": "write"},
        {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
    ],
}

_READY = {}


@pytest.fixture(scope="module")
def qapp():
    from PyQt5.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _block(ui):
    from PyQt5.QtWidgets import QWidget

    kids = ui._protect_dialog.findChildren(QWidget)
    for widget in kids:
        widget.blockSignals(True)
    return kids


def _unblock(kids):
    for widget in kids:
        widget.blockSignals(False)


def _text(ui, name, value):
    getattr(ui, name).setPlainText(str(value))


def _combo(ui, name, text):
    widget = getattr(ui, name)
    index = widget.findText(text)
    assert index >= 0, name
    widget.setCurrentIndex(index)


def _open(ui_cls):
    from PyQt5.QtWidgets import QApplication, QDialog

    app = QApplication.instance() or QApplication([])
    dialog = QDialog()
    ui = ui_cls()
    ui.setupUi(dialog)
    ui._protect_dialog = dialog
    ui._protect_app = app
    return ui


def _base_power(ui):
    ui.checkBox_S1.setChecked(True)
    _combo(ui, "comboBox_S1_AC_2", "三相")
    _combo(ui, "comboBox_S1_AC", "开启")
    _text(ui, "textEdit_S1_AC_VOLT", "230")
    _text(ui, "textEdit_S1_AC_VOLT_2", "230")
    _text(ui, "textEdit_S1_AC_VOLT_3", "230")
    _text(ui, "textEdit_S1_AC_FR", "50")
    _text(ui, "textEdit_S1_ACWaitTIME", "3")
    _combo(ui, "comboBox_S1_ACWaitTIME", "秒")
    _text(ui, "textEdit_S1_TIME", "2")
    _combo(ui, "comboBox_S1_TIME", "秒")
    ui.checkBox_S1_DC1.setChecked(True)
    _combo(ui, "comboBox_S1_DC1", "开启")
    _text(ui, "textEdit_S1_DC1_VOLT", "400")
    _text(ui, "textEdit_S1_DC1_CURR", "10")
    _text(ui, "textEdit_S1_DC1_Voc", "450")
    _text(ui, "textEdit_S1_DC1_Isc", "12")
    _text(ui, "textEdit_S1_DC1_PF", "80")
    for channel in (2, 3, 4):
        box = getattr(ui, "checkBox_S1_DC%d" % channel, None)
        if box is not None:
            box.setChecked(False)
    ui.checkBox_S2.setChecked(True)
    ui.checkBox_S_End.setChecked(True)
    _combo(ui, "comboBox_S_End_AC", "关闭")
    if hasattr(ui, "checkBox_S_End_DC1"):
        ui.checkBox_S_End_DC1.setChecked(True)
        _combo(ui, "comboBox_S_End_DC1", "关闭")


def _tune_ovuf(ui):
    ui.checkBox_S3.setChecked(True)
    for step in (4, 5, 6, 7, 8):
        box = getattr(ui, "checkBox_S%d" % step, None)
        if box is not None:
            box.setChecked(False)
    _text(ui, "textEdit_ovuf_grid_wait", "5")
    _combo(ui, "comboBox_ovuf_grid_wait", "秒")
    ui.ovufScanListS3.set_rows(
        [
            {
                "enabled": True,
                "volt_start": "230",
                "volt_end": "264.5",
                "freq_start": "50",
                "freq_end": "50",
                "step": "34.5",
                "dwell": "1",
                "unit": "秒",
                "l1": True,
                "l2": True,
                "l3": True,
            },
            {
                "enabled": True,
                "volt_start": "312",
                "volt_end": "312",
                "freq_start": "50",
                "freq_end": "50",
                "step": "0",
                "dwell": "1",
                "unit": "秒",
                "l1": True,
                "l2": True,
                "l3": True,
            },
        ]
    )


def _tune_voltprotect(ui):
    ui.checkBox_S3.setChecked(True)
    ui.checkBox_S4.setChecked(True)
    for name, value in (
        ("textEdit_S3_AC_VOLT", "312"),
        ("textEdit_S3_AC_VOLT_2", "312"),
        ("textEdit_S3_AC_VOLT_3", "312"),
        ("textEdit_S4_AC_VOLT", "264.5"),
        ("textEdit_S4_AC_VOLT_2", "264.5"),
        ("textEdit_S4_AC_VOLT_3", "264.5"),
    ):
        _text(ui, name, value)
    _text(ui, "textEdit_S3_TIME", "10")
    _combo(ui, "comboBox_S3_TIME", "秒")
    _text(ui, "textEdit_S4_TIME", "5")
    _combo(ui, "comboBox_S4_TIME", "秒")


def _tune_immun(ui):
    ui.checkBox_RATE.setChecked(True)
    _text(ui, "textEdit_S2_RATE_TIME", "0.5")
    _combo(ui, "comboBox_S2_RATE_TIME", "秒")
    ui.checkBox_S3.setChecked(True)
    ui.checkBox_S3_RATE.setChecked(True)
    _text(ui, "textEdit_S3_AC_FR_Start", "50")
    _text(ui, "textEdit_S3_AC_FR_End", "50.2")
    _text(ui, "textEdit_S3_TIME", "1")
    _combo(ui, "comboBox_S3_TIME", "秒")
    for step in range(4, 12):
        getattr(ui, "checkBox_S%d" % step).setChecked(False)


def _tune_frequency(ui):
    ui.checkBox_S2_update_rate.setChecked(False)
    ui.checkBox_guopin_page.setChecked(True)
    ui.checkBox_qianpin_page.setChecked(False)
    ui.checkBox_S3.setChecked(True)
    ui.checkBox_S3_RATE.setChecked(False)
    _text(ui, "textEdit_S3_freq_start_guopin", "50")
    _text(ui, "textEdit_S3_freq_end_guopin", "51.5")
    _text(ui, "textEdit_S3_test_duration_guopin", "1")
    _combo(ui, "comboBox_S3_test_time_unit_guopin", "秒")
    for step in range(4, 12):
        getattr(ui, "checkBox_S%d" % step).setChecked(False)


def _tune_voltage(ui):
    ui.checkBox_S2_update_rate.setChecked(False)
    ui.checkBox_guoya_page.setChecked(True)
    ui.checkBox_qianya_page.setChecked(False)
    if hasattr(ui, "checkBox_S2_split_ov_uv_files"):
        ui.checkBox_S2_split_ov_uv_files.setChecked(False)
    _text(ui, "textEdit_VoltageLadder_guoya", "230-240@2,264.5-264.5@1,312-312@1")


def _tune_rocof(ui):
    from utils.rocof_band_list import sync_rocof_rows_to_ui

    ui.checkBox_S2_update_rate.setChecked(False)
    ui.checkBox_rocof_page.setChecked(True)
    rows = [
        {
            "enabled": True,
            "start": "50",
            "end": "50.2",
            "rate": "2",
            "dwell": "2",
            "unit": "秒",
        }
    ]
    # setup 时可能挡住信号，set_rows 不会自动写回卡片/JSON，这里强制同步。
    band = getattr(ui, "rocofBandList", None)
    if band is not None and hasattr(band, "set_rows"):
        band.set_rows(rows)
    sync_rocof_rows_to_ui(ui, rows)


_CASES = {
    "ovuf": ("dialogs.Dialog_thaiguoqianya_pin", "Ui_Dialog_thaiguoqianya_pin", _tune_ovuf),
    "voltprotect10min": (
        "dialogs.Dialog_thaivoltprotect10min",
        "Ui_Dialog_thaivoltprotect10min",
        _tune_voltprotect,
    ),
    "guoqianpin_immun": (
        "dialogs.Dialog_thaiguoqianpin_immun",
        "Ui_Dialog_thaiguoqianpin_immun",
        _tune_immun,
    ),
    "rocof": ("dialogs.Dialog_thairocof", "Ui_Dialog_thairocof", _tune_rocof),
    "frequencyadaptability": (
        "dialogs.Dialog_thaifrequencyadaptability",
        "Ui_Dialog_thaifrequencyadaptability",
        _tune_frequency,
    ),
    "voltageadaptability": (
        "dialogs.Dialog_thaivoltageadaptability",
        "Ui_Dialog_thaivoltageadaptability",
        _tune_voltage,
    ),
}


def _read_widget(widget):
    name = type(widget).__name__
    if name in ("QCheckBox", "QRadioButton"):
        return widget.isChecked()
    if name == "QComboBox":
        return widget.currentText()
    if hasattr(widget, "get_rows") and name not in ("QTextEdit", "QPlainTextEdit"):
        return list(widget.get_rows() or [])
    if hasattr(widget, "toPlainText"):
        return widget.toPlainText()
    if hasattr(widget, "text"):
        return widget.text()
    return None


def _harvest(ui):
    from PyQt5 import QtWidgets

    found = {}
    for widget in ui._protect_dialog.findChildren(QtWidgets.QWidget):
        name = widget.objectName()
        if not name or name in found:
            continue
        kind = type(widget).__name__
        if kind == "QTextEdit":
            found[name] = widget.toPlainText()
        elif kind == "QLineEdit":
            found[name] = widget.text()
        elif kind == "QComboBox":
            found[name] = widget.currentText()
        elif kind in ("QCheckBox", "QRadioButton"):
            found[name] = widget.isChecked()
        elif hasattr(widget, "get_rows"):
            found[name] = list(widget.get_rows() or [])
    for step in (3, 4, 5, 6):
        widget = getattr(ui, "ovufScanListS%d" % step, None)
        if widget is not None and hasattr(widget, "get_rows"):
            found["ovufScanListS%d" % step] = list(widget.get_rows() or [])
    return found


def _prepare(key, qapp):
    del qapp
    if key in _READY:
        return _READY[key]
    module_name, class_name, tune = _CASES[key]
    module = __import__(module_name, fromlist=[class_name])
    ui = _open(getattr(module, class_name))
    kids = _block(ui)
    try:
        _base_power(ui)
        tune(ui)
    finally:
        _unblock(kids)
    widgets = _harvest(ui)
    for name in dir(ui):
        if name.startswith("_"):
            continue
        widget = getattr(ui, name)
        if not hasattr(widget, "objectName"):
            continue
        if widget.objectName() != name and not name.startswith("ovufScanList"):
            continue
        value = _read_widget(widget)
        if value is not None:
            widgets[name] = value
    code = _CLASSIC.build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_blockly_name="solar_" + key,
        test_type=key,
        widgets=widgets,
    )
    _READY[key] = (ui, widgets, code)
    return _READY[key]


def _store():
    store = CommandProfileStore(persist=False)
    store.replace(AC_PROFILE)
    store.replace(DC_PROFILE)
    return store


def _dispatch(code, widgets, mode):
    installed = []
    handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": mode,
            "blocklyCode": code,
            "widgets": widgets,
            "chroma61800": False,
            "commandProfiles": [AC_PROFILE, DC_PROFILE],
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    return handled, msg, detail, installed


def _boot_ticks(ui):
    return int(SetTimeFunction(float(ui.textEdit_S1_TIME.toPlainText()), ui.comboBox_S1_TIME.currentText()))


def _power_ticks(ui):
    return int(
        SetTimeFunction(
            float(ui.textEdit_S1_ACWaitTIME.toPlainText()),
            ui.comboBox_S1_ACWaitTIME.currentText(),
        )
    )


def _startup_writes(rows):
    found = []
    col9 = None
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            found.append(row[2])
        if row[0] == "AC" and row[2] == "OUTP ON":
            col9 = row[9]
            break
    return found, col9


def _between(rows):
    seen = False
    found = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP ON":
            seen = True
            continue
        if seen and row[0] == "AC" and row[1] == "write" and str(row[2]).strip() == "OUTP OFF":
            break
        if seen:
            found.append(row)
    return found


def _signature(rows):
    found = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            found.append(("w", str(row[2]).strip()))
            continue
        if row[0] == "BLOCKLY" and row[1] == "wait":
            found.append(("wait", int(float(row[3] or 0))))
            continue
        if row[0] == "AC" and row[1] == "wait":
            found.append(("wait", int(float(row[9] or 0))))
            continue
        if row[0] == "AC" and row[1] == "query" and row[2] == "*IDN?":
            mark = row[6]
            if isinstance(mark, str) and mark.strip().upper() in ("ASYNC_START", "WAIT_END"):
                found.append(("mark", mark.strip().upper()))
                continue
            if isinstance(mark, str) and mark.strip().isdigit():
                found.append(("dwell", int(float(mark))))
            elif mark not in ("", None) and not isinstance(mark, str):
                found.append(("dwell", int(float(mark))))
            if row[9] not in ("", None):
                found.append(("dwell", int(float(row[9]))))
    return found


def _expect_ovuf(ui):
    from utils.ovuf_recording import append_ovuf_scan_list, read_ovuf_scan_rows

    rows = []
    phase = ui.comboBox_S1_AC_2.currentText()
    for step in (3, 4, 5, 6):
        box = getattr(ui, "checkBox_S%d" % step, None)
        if box is None or not box.isChecked():
            continue
        append_ovuf_scan_list(
            rows, [], ui, phase, step, read_ovuf_scan_rows(ui, step), chroma_61800=False
        )
    return rows


def _expect_voltprotect(ui):
    from utils.ac_scpi_commands import append_volt_set
    from utils.ac_volt_helpers import format_volt_for_scpi, resolve_ac_volt_input

    phase = ui.comboBox_S1_AC_2.currentText()
    un = float(ui.textEdit_S1_AC_VOLT.toPlainText())
    rows = []
    wt = ui.checkBox_S2.isChecked()
    s3 = ui.checkBox_S3.isChecked()
    s4 = ui.checkBox_S4.isChecked()
    armed = False
    if wt and (s3 or s4) and ui.checkBox_S1.isChecked():
        rows.append(["AC", "query", "*IDN?", "", "", "", "ASYNC_START", "", "", ""])
        armed = True

    def one(step):
        raw = getattr(ui, "textEdit_S%d_AC_VOLT" % step).toPlainText()
        volt = format_volt_for_scpi(resolve_ac_volt_input(raw, un))
        append_volt_set(rows, phase, volt, chroma_61800=False)
        ticks = int(
            SetTimeFunction(
                float(getattr(ui, "textEdit_S%d_TIME" % step).toPlainText()),
                getattr(ui, "comboBox_S%d_TIME" % step).currentText(),
            )
        )
        hold = ["" for _ in range(10)]
        hold[0], hold[1], hold[9] = "AC", "wait", ticks
        rows.append(hold)

    if s3:
        one(3)
    if s4:
        one(4)
    if armed:
        rows.append(["AC", "query", "*IDN?", "", "", "", "WAIT_END", "", "", ""])
    return rows


def _expect_immun(ui):
    from utils.ac_scpi_commands import append_freq_set
    from utils.immun_freq_sweep import build_immun_freq_sweep_points

    phase = ui.comboBox_S1_AC_2.currentText()
    rows = []
    rate_s = None
    if ui.checkBox_RATE.isChecked():
        tenths = int(
            SetTimeFunction(
                float(ui.textEdit_S2_RATE_TIME.toPlainText()),
                ui.comboBox_S2_RATE_TIME.currentText(),
            )
        )
        rate_s = tenths / 10.0
    rate_wait = int(round((rate_s or 1.0) * 10))
    for step in range(3, 12):
        if not getattr(ui, "checkBox_S%d" % step).isChecked():
            continue
        ticks = int(
            SetTimeFunction(
                float(getattr(ui, "textEdit_S%d_TIME" % step).toPlainText()),
                getattr(ui, "comboBox_S%d_TIME" % step).currentText(),
            )
        )
        step_rate = getattr(ui, "checkBox_S%d_RATE" % step).isChecked()
        points = build_immun_freq_sweep_points(
            float(getattr(ui, "textEdit_S%d_AC_FR_Start" % step).toPlainText()),
            float(getattr(ui, "textEdit_S%d_AC_FR_End" % step).toPlainText()),
            duration_s=ticks / 10.0,
            rate_s=float(rate_s or 1.0),
            use_rate=bool(rate_s) and bool(step_rate),
        )
        dwell = rate_wait if step_rate else ticks
        for index, point in enumerate(points):
            append_freq_set(rows, phase, str(point), edit_all=True, chroma_61800=False)
            row = ["" for _ in range(10)]
            row[0], row[1], row[2] = "AC", "query", "*IDN?"
            if step == 3 and index == 0:
                row[6] = dwell
            else:
                row[9] = dwell
            rows.append(row)
    return rows


def _expect_frequency(ui):
    from utils.frequency_adaptability_commands import (
        _row_wt_async_marker,
        append_enabled_bands,
        read_update_rate,
    )

    ok, err, interval, per = read_update_rate(ui)
    assert ok, err
    phase = ui.comboBox_S1_AC_2.currentText()
    rows = []
    armed = ui.checkBox_S2.isChecked()
    rate_on = interval is not None
    ok, err, _metas, armed = append_enabled_bands(
        ui, rows, phase, list(range(3, 12)), "guopin", "checkBox_guopin_page",
        rate_interval_s=interval, per_second_range=per, global_rate_on=rate_on, wt_armed=armed,
    )
    assert ok, err
    ok, err, _metas, armed = append_enabled_bands(
        ui, rows, phase, list(range(12, 21)), "qianpin", "checkBox_qianpin_page",
        rate_interval_s=interval, per_second_range=per, global_rate_on=rate_on, wt_armed=armed,
    )
    assert ok, err
    if ui.checkBox_S2.isChecked() and any(
        len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in rows
    ):
        rows.append(_row_wt_async_marker("WAIT_END"))
    return rows


def _expect_voltage(ui):
    from utils.voltage_adaptability_commands import (
        _row_wt_async_marker,
        append_enabled_bands,
        read_update_rate,
        want_split_ov_uv_recording,
    )

    ok, err, interval, per = read_update_rate(ui)
    assert ok, err
    phase = ui.comboBox_S1_AC_2.currentText()
    rows = []
    armed = ui.checkBox_S2.isChecked()
    kw = {
        "rate_interval_s": interval,
        "per_second_range": per,
        "global_rate_on": interval is not None,
        "chroma_61800": False,
    }
    if want_split_ov_uv_recording(ui):
        ok, err, metas, armed = append_enabled_bands(
            ui, rows, phase, list(range(3, 12)), "guoya", "checkBox_guoya_page", wt_armed=armed, **kw
        )
        assert ok, err
        if metas and ui.checkBox_S2.isChecked():
            rows.append(_row_wt_async_marker("WAIT_END"))
            armed = True
        ok, err, metas, armed = append_enabled_bands(
            ui, rows, phase, list(range(12, 21)), "qianya", "checkBox_qianya_page", wt_armed=armed, **kw
        )
        assert ok, err
        if metas and ui.checkBox_S2.isChecked():
            rows.append(_row_wt_async_marker("WAIT_END"))
    else:
        ok, err, _metas, armed = append_enabled_bands(
            ui, rows, phase, list(range(3, 12)), "guoya", "checkBox_guoya_page", wt_armed=armed, **kw
        )
        assert ok, err
        ok, err, _metas, armed = append_enabled_bands(
            ui, rows, phase, list(range(12, 21)), "qianya", "checkBox_qianya_page", wt_armed=armed, **kw
        )
        assert ok, err
        if ui.checkBox_S2.isChecked() and any(
            len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in rows
        ):
            rows.append(_row_wt_async_marker("WAIT_END"))
    return rows


def _expect_rocof(ui):
    from utils.frequency_adaptability_commands import _row_wt_async_marker, read_update_rate
    from utils.rocof_commands import append_enabled_rocof_bands

    ok_rate, _err, interval, _per = read_update_rate(ui)
    if not ok_rate:
        interval = 0.05
    dt_s = float(interval) if interval else 0.05
    rows = []
    ok, err, _metas, _armed, _sweep = append_enabled_rocof_bands(
        ui,
        rows,
        ui.comboBox_S1_AC_2.currentText(),
        list(range(3, 9)),
        dt_s=dt_s,
        wt_armed=ui.checkBox_S2.isChecked(),
        chroma_61800=False,
    )
    assert ok, err
    if ui.checkBox_S2.isChecked() and any(
        len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in rows
    ):
        rows.append(_row_wt_async_marker("WAIT_END"))
    return rows


_EXPECT = {
    "ovuf": _expect_ovuf,
    "voltprotect10min": _expect_voltprotect,
    "guoqianpin_immun": _expect_immun,
    "rocof": _expect_rocof,
    "frequencyadaptability": _expect_frequency,
    "voltageadaptability": _expect_voltage,
}


def _walk(rows):
    waited = 0
    for row in rows:
        assert len(row) >= 10
        if row[0] == "BLOCKLY":
            assert execute_blockly_row(row, sleep_fn=lambda _sec: None, flag_fn=lambda: "") == "ok"
        if row[1] == "write":
            assert str(row[2]).strip()
        if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]).strip():
            waited += int(float(row[3]))
        for col in (8, 9):
            raw = row[col]
            if raw in ("", None):
                continue
            if isinstance(raw, str) and not raw.strip():
                continue
            waited += int(float(raw))
    return waited


@pytest.mark.parametrize("key", list(_CASES))
def test_dialog_append_does_not_enter_interpreter(qapp, key):
    _ui, widgets, code = _prepare(key, qapp)
    handled, _msg, detail, installed = _dispatch(code, widgets, "dialog_append")
    assert handled is False
    assert detail == {}
    assert installed == []


@pytest.mark.parametrize("key", list(_CASES))
def test_blockly_chain_matches_dialog_steps(qapp, monkeypatch, key):
    monkeypatch.setattr("utils.ac_scpi_commands.resolve_chroma_61800", lambda: False)
    ui, widgets, code = _prepare(key, qapp)
    handled, msg, detail, installed = _dispatch(code, widgets, "blockly_interpret")
    missing = [item.get("key") for item in (detail.get("missing") or [])][:8]
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch", (msg, missing, detail.get("errors"))
    assert detail.get("appended") is True
    assert installed, msg
    rows = installed[0]

    startup, col9 = _startup_writes(rows)
    dialog_startup = []
    append_ac_startup_from_ui(ui, dialog_startup, [], chroma_61800=False)
    assert startup == [row[2] for row in dialog_startup] + ["OUTP ON"]
    assert startup == ["INST:PHAS THREE", "INST:EDIT ALL", "VOLT 230", "FREQ 50", "OUTP ON"]
    assert col9 == _power_ticks(ui) == 30

    expected = [("wait", _boot_ticks(ui))] + _signature(_EXPECT[key](ui))
    assert _boot_ticks(ui) == 20
    actual = _signature(_between(rows))
    assert actual == expected

    writes = [item[1] for item in actual if item[0] == "w"]
    blob = "\n".join(writes)
    assert "VOLT 311" not in blob
    assert "VOLT 265.5" not in blob
    if key in ("ovuf", "voltprotect10min", "voltageadaptability"):
        assert "VOLT 264.5" in writes
        assert "VOLT 312" in writes
    if key == "ovuf":
        assert "VOLT 253" not in writes
        assert len(ui.ovufScanListS3.get_rows()) == 2

    ac_off = next(i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF")
    dc_off = next(i for i, row in enumerate(rows) if row[0] == "DC1" and row[2] == "OUTP OFF")
    assert ac_off < dc_off
    assert _walk(rows) > 0


def _replace_nth(text, old, new, nth):
    start = 0
    found = -1
    for _ in range(nth):
        found = text.find(old, start)
        assert found >= 0, old
        start = found + len(old)
    return text[:found] + new + text[found + len(old) :]


# 改句子里的电压或频率。表单 widgets 保持原值，队列必须跟着句子。
_OVERRIDE = (
    ("ovuf", "264.5", "260.5", 1, "VOLT"),
    ("voltprotect10min", "312", "300", 1, "VOLT"),
    ("guoqianpin_immun", "50.2", "49.7", 1, "FREQ"),
    ("frequencyadaptability", "write^FREQ^50^;", "write^FREQ^48^;", 2, "FREQ"),
    ("rocof", "50.2", "50.05", 1, "FREQ"),
    ("rocof", "write^RocofRate^2^;", "write^RocofRate^1^;", 1, "RATE"),
    ("voltageadaptability", "264.5-264.5", "261.5-261.5", 1, "VOLT"),
)


@pytest.mark.parametrize("key,old,new,nth,kind", _OVERRIDE)
def test_sentence_value_overrides_form(qapp, monkeypatch, key, old, new, nth, kind):
    monkeypatch.setattr("utils.ac_scpi_commands.resolve_chroma_61800", lambda: False)
    _ui, widgets, code = _prepare(key, qapp)
    changed = _replace_nth(code, old, new, nth)
    assert changed != code
    handled, msg, detail, installed = _dispatch(changed, widgets, "blockly_interpret")
    missing = [item.get("key") for item in (detail.get("missing") or [])][:8]
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch", (msg, missing, detail.get("errors"))
    rows = installed[0]
    startup, _col9 = _startup_writes(rows)
    assert "VOLT 230" in startup and "FREQ 50" in startup
    writes = [item[1] for item in _signature(_between(rows)) if item[0] == "w"]
    if kind == "FREQ" and key == "frequencyadaptability":
        assert "FREQ 48" in writes
        assert "FREQ 50" not in writes
        return
    if kind == "RATE" and key == "rocof":
        # 50→50.2 @1Hz/s、dt=0.05 → 步长 0.05，比 @2Hz/s 多中间点。
        assert "FREQ 50.05" in writes
        assert "FREQ 50.1" in writes
        assert "FREQ 50.2" in writes
        assert _walk(rows) > 0
        return
    token = new.split("^")[-1].strip(";") if kind == "FREQ" and "write^" in new else new
    if key == "voltageadaptability":
        token = "261.5"
    if key == "ovuf":
        token = "260.5"
    assert "%s %s" % (kind, token) in writes
    old_token = old.split("-")[0] if key == "voltageadaptability" else old
    if key != "voltageadaptability":
        assert "%s %s" % (kind, old_token) not in writes
    else:
        assert "VOLT 264.5" not in writes
        assert "VOLT 312" in writes
    assert _walk(rows) > 0


def test_ovuf_old_ulist_and_plain_scans_both_parse():
    """旧扫描串仍能认出 264.5 和 312。新句子按段间等待分成多段，单点不带步长。"""
    from utils.blockly_experiments.ovuf import _rows_from_plain_scans, parse_ovuf_ulist

    old = parse_ovuf_ulist("230-264.5@34.5@50-50@1@s,312-312@0@50-50@1@s")
    assert [row["volt_end"] for row in old] == ["264.5", "312"]
    assert old[0]["step"] == "34.5" and old[1]["step"] == "0"
    assert "311" not in str(old) and "265.5" not in str(old)

    program = [
        {"op": "boot_time", "amount": "5", "unit": "min"},
        {"op": "unmapped", "key": "OvufVolt", "args": ["241"]},
        {"op": "unmapped", "key": "OvufFreq", "args": ["50"]},
        {"op": "unmapped", "key": "Dwell", "args": ["2", "s"]},
        {"op": "boot_time", "amount": "5", "unit": "s"},
        {"op": "unmapped", "key": "OvufVolt", "args": ["230-253"]},
        {"op": "unmapped", "key": "OvufFreq", "args": ["50"]},
        {"op": "unmapped", "key": "OvufStep", "args": ["5"]},
        {"op": "unmapped", "key": "Dwell", "args": ["3", "s"]},
    ]
    groups = _rows_from_plain_scans(program)
    assert len(groups) == 2
    assert groups[0][0]["volt_start"] == "241" and groups[0][0]["step"] == "0"
    assert groups[0][0]["dwell"] == "2" and groups[0][0]["unit"] == "秒"
    assert groups[1][0]["volt_end"] == "253" and groups[1][0]["step"] == "5"

    bare = _rows_from_plain_scans(
        [
            {"op": "unmapped", "key": "OvufVolt", "args": ["230-253"]},
            {"op": "unmapped", "key": "OvufFreq", "args": ["50"]},
            {"op": "unmapped", "key": "Dwell", "args": ["3", "s"]},
            {"op": "boot_time", "amount": "5", "unit": "s"},
            {"op": "unmapped", "key": "OvufVolt", "args": ["230-253"]},
            {"op": "unmapped", "key": "OvufStep", "args": ["0"]},
            {"op": "unmapped", "key": "Dwell", "args": ["3", "s"]},
        ]
    )
    assert bare[0][0]["step"] == "5"
    assert bare[1][0]["step"] == "0"

    # 扫描点长块仍下发 OvufVolt/Freq/Step/Phase；三相写 123，不能当成缺相。
    phased = _rows_from_plain_scans(
        [
            {"op": "unmapped", "key": "OvufVolt", "args": ["241"]},
            {"op": "unmapped", "key": "OvufFreq", "args": ["50"]},
            {"op": "unmapped", "key": "OvufStep", "args": ["0"]},
            {"op": "unmapped", "key": "OvufPhase", "args": ["123"]},
            {"op": "unmapped", "key": "Dwell", "args": ["2", "s"]},
            {"op": "unmapped", "key": "OvufVolt", "args": ["190"]},
            {"op": "unmapped", "key": "OvufFreq", "args": ["50"]},
            {"op": "unmapped", "key": "OvufStep", "args": ["0"]},
            {"op": "unmapped", "key": "OvufPhase", "args": ["1"]},
            {"op": "unmapped", "key": "Dwell", "args": ["1", "s"]},
        ]
    )
    assert phased[0][0]["l1"] and phased[0][0]["l2"] and phased[0][0]["l3"]
    assert phased[0][1]["l1"] and not phased[0][1]["l2"] and not phased[0][1]["l3"]
