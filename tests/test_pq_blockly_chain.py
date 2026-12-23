# -*- coding: utf-8 -*-
"""闪变、谐波、固定 PF、直流分量：不勾积木不下发；勾了则和对话框同一套上电、步长、等待、关机。"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5 import QtWidgets

from utils.ac_scpi_commands import append_ac_startup_from_ui
from utils.blockly_bench_rows import iv_commands_for
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import execute_blockly_row, try_dispatch_blockly
from utils.dc_injection_commands import enabled_dc_injection_steps
from utils.time_helpers import SetTimeFunction
from utils.wt_recording_mode import collect_harmonic_power_percents

AC_PROFILE = {
    "equId": "AC1",
    "equFirmName": "ITECH",
    "equNum": "IT7800",
    "deviceType": "ac",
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
        {"key": "CURR", "aliases": ["CURR"], "comContent": "CURR {1}", "mode": "write"},
    ],
}

_HARM_CARDS = (
    ("checkBox_S3", "textEdit_S1_DC1_PF_2", "checkBox_S1_DC1_2"),
    ("checkBox_S3_2", "textEdit_S1_DC1_PF_3", "checkBox_S1_DC1_3"),
    ("checkBox_S3_3", "textEdit_S1_DC1_PF_4", "checkBox_S1_DC1_4"),
    ("checkBox_S3_4", "textEdit_S1_DC1_PF_5", "checkBox_S1_DC1_5"),
    ("checkBox_S3_5", "textEdit_S1_DC1_PF_6", "checkBox_S1_DC1_6"),
    ("checkBox_S3_10", "textEdit_S1_DC1_PF_10", "checkBox_S1_DC1_10"),
    ("checkBox_S3_6", "textEdit_S1_DC1_PF_9", "checkBox_S1_DC1_11"),
    ("checkBox_S3_7", "textEdit_S1_DC1_PF_7", "checkBox_S1_DC1_7"),
    ("checkBox_S3_9", "textEdit_S1_DC1_PF_11", "checkBox_S1_DC1_9"),
    ("checkBox_S3_8", "textEdit_S1_DC1_PF_8", "checkBox_S1_DC1_8"),
    ("checkBox_S3_11", "textEdit_S1_DC1_PF_12", "checkBox_S1_DC1_12"),
)


_IOT_PYTHON = Path(r"E:\IOT\iot\.venv\Scripts\python.exe")
_CLASSIC_LOADER = r"""
import importlib.util
import json
import sys
from pathlib import Path

body = json.loads(sys.stdin.read())
path = Path(r"E:\IOT\iot\app\services\solar_blockly_classic.py")
spec = importlib.util.spec_from_file_location("pq_chain_iot_classic", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
code = module.build_classic_workspace_code(
    ac_equ_id="AC1",
    bench_equ_id="B1",
    test_blockly_name=body["block_name"],
    widgets=body["widgets"],
    dc_equ_id="DC1",
    wt_equ_id="WT1",
    test_type=body["test_type"],
)
sys.stdout.write(code)
"""


def _load_classic():
    """当前解释器能导入就直接加载；Python 3.14 与 IOT 的 SQLAlchemy 不兼容时改走 IOT 解释器。"""
    name = "pq_chain_iot_classic"
    cached = sys.modules.get(name)
    if cached is not None:
        return cached
    root = r"E:\IOT\iot"
    if root not in sys.path:
        sys.path.insert(0, root)
    path = Path(root) / "app" / "services" / "solar_blockly_classic.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _base_widgets():
    return {
        "comboBox_S1_AC_2": "三相",
        "comboBox_S1_AC": "开启",
        "textEdit_S1_AC_VOLT": "230",
        "textEdit_S1_AC_VOLT_2": "230",
        "textEdit_S1_AC_VOLT_3": "230",
        "textEdit_S1_AC_FR": "50",
        "textEdit_S1_ACWaitTIME": "3",
        "comboBox_S1_ACWaitTIME": "秒",
        "textEdit_S1_TIME": "2",
        "comboBox_S1_TIME": "分钟",
        "checkBox_S1": True,
        "checkBox_S2": True,
        "checkBox_S1_DC1": True,
        "checkBox_S1_DC2": False,
        "checkBox_S1_DC3": False,
        "checkBox_S1_DC4": False,
        "textEdit_S1_DC1_VOLT": "400",
        "textEdit_S1_DC1_CURR": "10",
        "textEdit_S1_DC1_Voc": "450",
        "textEdit_S1_DC1_Isc": "12",
        "textEdit_S1_DC1_PF": "100",
        "comboBox_S1_DC1": "开启",
        "checkBox_S_End": True,
        "comboBox_S_End_AC": "关闭",
        "checkBox_S_End_DC1": True,
        "comboBox_S_End_DC1": "关闭",
        "radio_wt": True,
        "radio_dewetron": False,
        "textEdit_S3_TIME_2": "90",
        "comboBox_S3_TIME_2": "秒",
        "textEdit_S3_TIME_3": "20",
        "comboBox_S3_TIME_3": "秒",
    }


def _apply(ui, widgets):
    for name, value in widgets.items():
        widget = getattr(ui, name, None)
        if widget is None:
            continue
        if isinstance(value, bool) and hasattr(widget, "setChecked"):
            widget.setChecked(value)
        elif hasattr(widget, "setPlainText"):
            widget.setPlainText(str(value))
        elif hasattr(widget, "setCurrentText"):
            widget.setCurrentText(str(value))
        elif hasattr(widget, "setText"):
            widget.setText(str(value))


def _read_back(ui, widgets):
    out = dict(widgets)
    for name in widgets:
        widget = getattr(ui, name, None)
        if widget is None:
            continue
        if isinstance(widgets[name], bool) and hasattr(widget, "isChecked"):
            out[name] = bool(widget.isChecked())
        elif hasattr(widget, "toPlainText"):
            out[name] = widget.toPlainText()
        elif hasattr(widget, "currentText"):
            out[name] = widget.currentText()
    return out


def _prefer_continuous(ui):
    combo = getattr(ui, "comboBox_S3_record_mode", None)
    if combo is None:
        return
    for index in range(combo.count()):
        if "连续" in combo.itemText(index):
            combo.setCurrentIndex(index)
            return


def _ui(cls):
    dialog = QtWidgets.QDialog()
    ui = cls()
    ui.setupUi(dialog)
    ui._hold = dialog
    return ui


def _sentence_via_iot(test_type, block_name, widgets):
    env = dict(os.environ)
    env["PYTHONPATH"] = r"E:\IOT\iot"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [str(_IOT_PYTHON), "-c", _CLASSIC_LOADER],
        input=json.dumps(
            {"test_type": test_type, "block_name": block_name, "widgets": widgets},
            ensure_ascii=False,
        ),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-2000:] or proc.stdout[-2000:])
    return proc.stdout


def _sentence(test_type, block_name, widgets):
    # uv 的 Python 3.14 载入 IOT 自带 SQLAlchemy 会在类型检查处失败，句子改由 IOT 解释器生成。
    if sys.version_info >= (3, 13) and _IOT_PYTHON.is_file():
        return _sentence_via_iot(test_type, block_name, widgets)
    classic = _load_classic()
    return classic.build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        test_blockly_name=block_name,
        widgets=widgets,
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_type=test_type,
    )


def _dispatch(code, widgets, mode):
    store = CommandProfileStore(persist=False)
    store.replace(AC_PROFILE)
    store.replace(DC_PROFILE)
    installed = []
    body = {"executionMode": mode, "blocklyCode": code}
    body.update(widgets)
    handled, msg, detail = try_dispatch_blockly(
        body,
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    rows = installed[0] if installed else []
    return handled, msg, detail, rows, store


def _prepare(cls, test_type, block_name, widgets):
    ui = _ui(cls)
    _apply(ui, widgets)
    _prefer_continuous(ui)
    synced = _read_back(ui, widgets)
    if hasattr(ui, "comboBox_S3_record_mode"):
        synced["comboBox_S3_record_mode"] = ui.comboBox_S3_record_mode.currentText()
    code = _sentence(test_type, block_name, synced)
    return ui, synced, code


def _startup_cmds(ui):
    rows = []
    append_ac_startup_from_ui(ui, rows, [])
    return [row[2] for row in rows]


def _ac_until_outp(rows):
    found = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            found.append(row[2])
            if row[2] == "OUTP ON":
                break
    return found


def _outp_on(rows):
    return next(row for row in rows if row[0] == "AC" and row[2] == "OUTP ON")


def _tenths_of(ui, text_name, combo_name):
    return SetTimeFunction(float(getattr(ui, text_name).toPlainText()), getattr(ui, combo_name).currentText())


def _blockly_waits(rows):
    return [
        int(float(row[3]))
        for row in rows
        if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]).strip()
    ]


def _query_slot(rows, slot):
    found = []
    for row in rows:
        if row[0] != "AC" or row[1] != "query" or row[2] != "*IDN?":
            continue
        raw = row[slot]
        if raw in ("", None):
            continue
        found.append(int(float(raw)))
    return found


def _dc_writes(rows):
    return [str(row[2]) for row in rows if str(row[0]).startswith("DC") and row[1] == "write"]


def _curve(store, ui, pf):
    commands, err, _column = iv_commands_for(
        store,
        "DC1",
        {
            "vmp": ui.textEdit_S1_DC1_VOLT.toPlainText(),
            "imp": ui.textEdit_S1_DC1_CURR.toPlainText(),
            "voc": ui.textEdit_S1_DC1_Voc.toPlainText(),
            "isc": ui.textEdit_S1_DC1_Isc.toPlainText(),
            "pf": pf,
        },
    )
    assert not err, err
    return commands


def _assert_subseq(haystack, needle):
    start = 0
    for command in needle:
        found = None
        for index in range(start, len(haystack)):
            if haystack[index] == command:
                found = index
                break
        assert found is not None, command
        start = found + 1


def _assert_shutdown(rows):
    ac_off = max(i for i, row in enumerate(rows) if row[0] == "AC" and str(row[2]).strip() == "OUTP OFF")
    dc_off = max(
        i
        for i, row in enumerate(rows)
        if str(row[0]).startswith("DC") and str(row[2]).strip() == "OUTP OFF"
    )
    assert ac_off < dc_off


def _walk_queue(rows):
    waited = 0
    for row in rows:
        assert len(row) >= 10
        if row[1] == "write":
            assert str(row[2]).strip()
        if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]).strip():
            waited += int(float(row[3]))
            result = execute_blockly_row(row, sleep_fn=lambda _sec: None)
            assert result in ("ok", None, "")
        for col in (8, 9):
            raw = row[col]
            if raw in ("", None):
                continue
            waited += int(float(raw))
    return waited


def _assert_power_on(ui, rows):
    assert _ac_until_outp(rows) == _startup_cmds(ui) + ["OUTP ON"]
    assert _outp_on(rows)[9] == _tenths_of(ui, "textEdit_S1_ACWaitTIME", "comboBox_S1_ACWaitTIME")


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_dialog_mode_does_not_enter_interpreter():
    for test_type, block_name in (
        ("flicker", "solar_flicker"),
        ("harmonic", "solar_harmonic"),
        ("fixedpf", "solar_fixedpf"),
        ("dccomponent", "solar_dccomponent"),
    ):
        code = _sentence(test_type, block_name, _base_widgets())
        handled, _msg, detail, rows, _store = _dispatch(code, _base_widgets(), "dialog_append")
        assert handled is False
        assert detail == {}
        assert rows == []


def _flicker_widgets(cycle):
    widgets = _base_widgets()
    widgets.update(
        {
            "textEdit_S2_TIME": "4",
            "comboBox_S2_TIME": "分钟",
            "comboBox_S2_WT": "三相",
            "comboBox_S2_PER_FLICK_COUNT": "3",
            "textEdit_S3_TIME": "15",
            "comboBox_S3_TIME": "秒",
            "textEdit_S3_TIME_2": "3",
            "comboBox_S3_TIME_2": "分钟",
            "textEdit_S3_CYCLE_TIME": str(cycle),
            "checkBox_S2": True,
            "checkBox_S3": True,
            "comboBox_S3_DC1": "关闭",
            "comboBox_S3_DC1_2": "开启",
            "checkBox_S3_DC1": True,
            "checkBox_S3_DC1_2": True,
            "radio_dewetron": False,
        }
    )
    return widgets


def _wt_writes(rows):
    return [row for row in rows if row[0] == "WT3000" and row[1] == "write"]


def _three_phase_flicker_group(volt, freq, count):
    count = str(count)
    return [
        (":COMMunicate:REMote ON", "", 5),
        ("DISPLAY:MODE FLICker", "", ""),
        ("FLICKER:DISPLAY:ELEMENT 1", "", 1),
        ("FLICKER:ELEMENT1 ON", "", ""),
        ("FLICKER:ELEMENT2 ON", "", ""),
        ("FLICKER:ELEMENT3 ON", "", ""),
        ("FLICKER:RESET", "", ""),
        ("FLICKER:INTerval 10:00", "", ""),
        ("FLICKER:COUNT " + count, "", ""),
        ("FLICKER:UN:VALue " + volt, "", 2),
        ("FLICKER:FREQuency " + freq, "", 2),
        ("FLICKER:INITIALIZE", "", 300),
        ("FLICKER:COUNT " + count, "", 5),
        (":COMMunicate:REMote ON", "", 5),
        ("FLICKER:START", "", 20),
    ]


def _assert_flicker_wt(rows, ui, count):
    writes = _wt_writes(rows)
    group = _three_phase_flicker_group(
        ui.textEdit_S1_AC_VOLT.toPlainText(),
        ui.textEdit_S1_AC_FR.toPlainText(),
        count,
    )
    assert len(writes) == len(group)
    for row, (command, col8, col9) in zip(writes, group):
        assert row[2] == command
        assert row[8] == col8
        assert row[9] == col9
    assert [row[2] for row in writes].count("FLICKER:START") == 1
    assert any(row[2] == "FLICKER:COUNT " + str(count) for row in writes)


def _flicker_group_waits(gap, dwell, between, pulses, cycle_seconds=600):
    """对话框一组：开头用首次间隔，后面每次之间用闪变间隔，最后一次后面不放间隔，再补齐周期。"""
    waits = []
    for index in range(pulses):
        hold = gap if index == 0 else between
        if hold:
            waits.append(hold)
        if dwell:
            waits.append(dwell)
    remain = int(max(0.0, float(cycle_seconds) - sum(waits) / 10.0))
    if remain:
        waits.append(remain * 10)
    return waits


def _assert_flicker_timing(ui, rows, count):
    _assert_power_on(ui, rows)
    boot = _tenths_of(ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    gap = _tenths_of(ui, "textEdit_S2_TIME", "comboBox_S2_TIME")
    dwell = _tenths_of(ui, "textEdit_S3_TIME", "comboBox_S3_TIME")
    between = _tenths_of(ui, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2")
    pulses = {"1": 1, "2": 2, "3": 3}[ui.comboBox_S2_PER_FLICK_COUNT.currentText()]
    group = _flicker_group_waits(gap, dwell, between, pulses)
    assert _blockly_waits(rows) == [boot] + group * count
    # 启动曲线开一次，每组每次闪变关一次再开一次，关机再关一次。
    assert _dc_writes(rows).count("OUTP OFF") == pulses * count + 1
    assert _dc_writes(rows).count("OUTP ON") == pulses * count + 1
    _assert_shutdown(rows)
    assert _walk_queue(rows) > 0


def test_flicker_gt75_blockly_records_each_power_bin(qapp):
    from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian

    widgets = _flicker_widgets(2)
    widgets.update(
        {
            "radio_gt75": True,
            "radio_wt": False,
            "radio_dewetron": False,
            "textEdit_GT75_LEVELS": "0,100",
            "textEdit_GT75_DWELL": "10",
            "comboBox_GT75_DWELL": "分钟",
            "textEdit_GT75_SETTLE": "30",
            "comboBox_GT75_SETTLE": "秒",
            "textEdit_S1_DC1_VOLT": "400",
            "textEdit_S1_DC1_CURR": "10",
            "textEdit_S1_DC1_Voc": "450",
            "textEdit_S1_DC1_Isc": "12",
            "checkBox_S1_DC1": True,
        }
    )
    ui, synced, code = _prepare(
        Ui_Dialog_thaiguodianyashanbian, "flicker", "solar_flicker", widgets
    )
    assert "flicker_gt75" in code or "textEdit_GT75_LEVELS" in code
    handled, msg, _detail, rows, _store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True
    assert msg == "ok_blockly_dispatch", msg
    dew = [str(row[2]) for row in rows if row[0] == "DEWETRON" and row[1] == "write"]
    assert dew.count(":ACQUISITION:START") == 2
    assert dew.count(":ACQUISITION:STOP") == 2
    assert not any(str(row[2]).startswith("FLICKER:") for row in rows if row[0] == "WT3000")
    dc = [str(row[2]) for row in rows if str(row[0]).startswith("DC") and row[1] == "write"]
    assert "OUTP OFF" in dc
    assert any(cmd != "OUTP OFF" and cmd != "OUTP ON" for cmd in dc)
    waits = _blockly_waits(rows)
    assert 300 in waits
    assert 6000 in waits
    _assert_shutdown(rows)
    _ = ui


def test_flicker_blockly_matches_dialog_timing(qapp):
    from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian

    ui, synced, code = _prepare(
        Ui_Dialog_thaiguodianyashanbian, "flicker", "solar_flicker", _flicker_widgets(2)
    )
    handled, msg, detail, rows, _store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    _assert_flicker_timing(ui, rows, 2)
    _assert_flicker_wt(rows, ui, 2)


def test_flicker_per1_repeats_without_between(qapp):
    from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian

    widgets = _flicker_widgets(10)
    widgets.update(
        {
            "comboBox_S2_PER_FLICK_COUNT": "1",
            "textEdit_S2_TIME": "10",
            "comboBox_S2_TIME": "分钟",
            "textEdit_S3_TIME": "10",
            "comboBox_S3_TIME": "秒",
            "textEdit_S3_TIME_2": "5",
            "comboBox_S3_TIME_2": "分钟",
        }
    )
    ui, synced, code = _prepare(
        Ui_Dialog_thaiguodianyashanbian, "flicker", "solar_flicker", widgets
    )
    handled, msg, detail, rows, _store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    _assert_flicker_timing(ui, rows, 10)
    _assert_flicker_wt(rows, ui, 10)
    between = _tenths_of(ui, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2")
    assert between not in _blockly_waits(rows)


def test_flicker_per2_pads_one_cycle(qapp):
    from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian

    widgets = _flicker_widgets(2)
    widgets.update(
        {
            "comboBox_S2_PER_FLICK_COUNT": "2",
            "textEdit_S2_TIME": "1",
            "comboBox_S2_TIME": "分钟",
            "textEdit_S3_TIME": "15",
            "comboBox_S3_TIME": "秒",
            "textEdit_S3_TIME_2": "1",
            "comboBox_S3_TIME_2": "分钟",
        }
    )
    ui, synced, code = _prepare(
        Ui_Dialog_thaiguodianyashanbian, "flicker", "solar_flicker", widgets
    )
    handled, msg, _detail, rows, _store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    _assert_flicker_timing(ui, rows, 2)
    _assert_flicker_wt(rows, ui, 2)


def test_flicker_cycle_once_starts_once(qapp):
    from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian

    ui, synced, code = _prepare(
        Ui_Dialog_thaiguodianyashanbian, "flicker", "solar_flicker", _flicker_widgets(1)
    )
    handled, msg, detail, rows, _store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    _assert_flicker_timing(ui, rows, 1)
    _assert_flicker_wt(rows, ui, 1)


def test_harmonic_blockly_matches_dialog_points(qapp):
    from dialogs.Dialog_thaixiebodianliu import Ui_Dialog_thaixiebodianliu

    widgets = _base_widgets()
    for card, _pf, dc_key in _HARM_CARDS:
        widgets[card] = False
        widgets[dc_key] = False
    widgets.update(
        {
            "checkBox_S3": True,
            "checkBox_S1_DC1_2": True,
            "textEdit_S1_DC1_PF_2": "100",
            "checkBox_S3_2": True,
            "checkBox_S1_DC1_3": True,
            "textEdit_S1_DC1_PF_3": "50",
        }
    )
    ui, synced, code = _prepare(Ui_Dialog_thaixiebodianliu, "harmonic", "solar_harmonic", widgets)
    handled, msg, detail, rows, store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    _assert_power_on(ui, rows)
    percents = collect_harmonic_power_percents(ui)
    assert percents == [100.0, 50.0]
    writes = _dc_writes(rows)
    for pf in percents:
        _assert_subseq(writes, _curve(store, ui, pf))
    boot = _tenths_of(ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    pause = _tenths_of(ui, "textEdit_S3_TIME_3", "comboBox_S3_TIME_3")
    collect = _tenths_of(ui, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2")
    assert _blockly_waits(rows) == [boot, pause, pause]
    assert _query_slot(rows, 7).count(collect) == 2
    assert _query_slot(rows, 8).count(10) >= 2
    _assert_shutdown(rows)
    assert _walk_queue(rows) > 0


def test_fixedpf_blockly_matches_dialog_points(qapp):
    from dialogs.Dialog_thaifixedPF import Ui_Dialog_thaifixedPF

    widgets = _base_widgets()
    for step in range(4, 9):
        widgets["checkBox_S%d" % step] = False
        widgets["checkBox_S1_DC1_%d" % step] = False
    widgets.update(
        {
            "checkBox_S4": True,
            "checkBox_S1_DC1_4": True,
            "textEdit_S1_DC1_PF_4": "100",
            "checkBox_S5": True,
            "checkBox_S1_DC1_5": True,
            "textEdit_S1_DC1_PF_5": "50",
        }
    )
    ui, synced, code = _prepare(Ui_Dialog_thaifixedPF, "fixedpf", "solar_fixedpf", widgets)
    handled, msg, detail, rows, store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    _assert_power_on(ui, rows)
    levels = []
    for step in range(4, 9):
        if not getattr(ui, "checkBox_S%d" % step).isChecked():
            continue
        levels.append(getattr(ui, "textEdit_S1_DC1_PF_%d" % step).toPlainText())
    assert levels == ["100", "50"]
    writes = _dc_writes(rows)
    for pf in levels:
        _assert_subseq(writes, _curve(store, ui, pf))
    boot = _tenths_of(ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    pause = _tenths_of(ui, "textEdit_S3_TIME_3", "comboBox_S3_TIME_3")
    collect = _tenths_of(ui, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2")
    assert _blockly_waits(rows) == [boot, pause, pause]
    assert _query_slot(rows, 9).count(collect) == 2
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)
    _assert_shutdown(rows)
    assert _walk_queue(rows) > 0


def test_dccomponent_blockly_matches_dialog_points(qapp):
    from dialogs.Dialog_thaizhiliufenliang import Ui_Dialog_thaizhiliufenliang

    widgets = _base_widgets()
    widgets.update(
        {
            "checkBox_S3": True,
            "checkBox_S3_DC1": True,
            "textEdit_S3_DC_PF": "100",
            "checkBox_S4": True,
            "checkBox_S4_DC1": True,
            "textEdit_S4_DC_PF": "66",
            "checkBox_S5": False,
            "checkBox_S6": False,
            "textEdit_S3_TIME_3": "1",
            "comboBox_S3_TIME_3": "分钟",
        }
    )
    ui, synced, code = _prepare(Ui_Dialog_thaizhiliufenliang, "dccomponent", "solar_dccomponent", widgets)
    handled, msg, detail, rows, store = _dispatch(code, synced, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    _assert_power_on(ui, rows)
    steps = enabled_dc_injection_steps(ui)
    assert [step for step, _pf in steps] == [3, 4]
    assert [pf for _step, pf in steps] == [100.0, 66.0]
    writes = _dc_writes(rows)
    startup = _curve(store, ui, ui.textEdit_S1_DC1_PF.toPlainText())
    changed = _curve(store, ui, "66")
    _assert_subseq(writes, startup)
    _assert_subseq(writes, changed)
    assert writes.count(startup[2]) == 1
    boot = _tenths_of(ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    pause = _tenths_of(ui, "textEdit_S3_TIME_3", "comboBox_S3_TIME_3")
    collect = _tenths_of(ui, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2")
    assert _blockly_waits(rows) == [boot, pause]
    assert _query_slot(rows, 9).count(collect) == 2
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)
    _assert_shutdown(rows)
    assert _walk_queue(rows) > 0


def _replace_nth(text, old, new, nth):
    start = 0
    found = -1
    for _index in range(nth):
        found = text.find(old, start)
        if found < 0:
            raise AssertionError(old)
        start = found + len(old)
    return text[:found] + new + text[found + len(old) :]


def test_sentence_clocks_override_stale_widgets(qapp):
    """改句子里的电压、采集、等待或功率点，表单仍是旧值，队列跟句子。"""
    from dialogs.Dialog_thaifixedPF import Ui_Dialog_thaifixedPF
    from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian
    from dialogs.Dialog_thaixiebodianliu import Ui_Dialog_thaixiebodianliu
    from dialogs.Dialog_thaizhiliufenliang import Ui_Dialog_thaizhiliufenliang

    ui, synced, code = _prepare(
        Ui_Dialog_thaiguodianyashanbian, "flicker", "solar_flicker", _flicker_widgets(2)
    )
    changed = _replace_nth(code, "write^VOLT^230^", "write^VOLT^231^", 2)
    changed = changed.replace("write^BootTime^15^s", "write^BootTime^16^s", 1)
    _handled, msg, _detail, rows, _store = _dispatch(changed, synced, "blockly_interpret")
    assert msg == "ok_blockly_dispatch", msg
    assert any(row[2] == "VOLT 231" for row in rows if row[0] == "AC" and row[1] == "write")
    assert any(row[2] == "FLICKER:UN:VALue 231" for row in rows)
    assert "FLICKER:UN:VALue 230" not in [row[2] for row in rows]
    boot = _tenths_of(ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    gap = _tenths_of(ui, "textEdit_S2_TIME", "comboBox_S2_TIME")
    between = _tenths_of(ui, "textEdit_S3_TIME_2", "comboBox_S3_TIME_2")
    assert _blockly_waits(rows) == [boot] + [gap, 160, between, 160, between, 160] * 2
    assert [row[2] for row in rows if row[0] == "WT3000"].count("FLICKER:START") == 1

    widgets = _base_widgets()
    for card, _pf, dc_key in _HARM_CARDS:
        widgets[card] = False
        widgets[dc_key] = False
    widgets.update(
        {
            "checkBox_S3": True,
            "checkBox_S1_DC1_2": True,
            "textEdit_S1_DC1_PF_2": "100",
            "checkBox_S3_2": True,
            "checkBox_S1_DC1_3": True,
            "textEdit_S1_DC1_PF_3": "50",
        }
    )
    ui, synced, code = _prepare(Ui_Dialog_thaixiebodianliu, "harmonic", "solar_harmonic", widgets)
    changed = code.replace("write^MeasTime^90^s", "write^MeasTime^45^s", 1)
    changed = changed.replace("write^textEdit_S1_DC1_PF_3^50^;", "write^textEdit_S1_DC1_PF_3^80^;", 1)
    _handled, msg, _detail, rows, store = _dispatch(changed, synced, "blockly_interpret")
    assert msg == "ok_blockly_dispatch", msg
    assert _query_slot(rows, 7).count(450) == 2
    assert 900 not in _query_slot(rows, 7)
    writes = _dc_writes(rows)
    _assert_subseq(writes, _curve(store, ui, "80"))
    assert ui.textEdit_S1_DC1_PF_3.toPlainText() == "50"
    assert ui.textEdit_S3_TIME_2.toPlainText() == "90"

    widgets = _base_widgets()
    for step in range(4, 9):
        widgets["checkBox_S%d" % step] = False
        widgets["checkBox_S1_DC1_%d" % step] = False
    widgets.update(
        {
            "checkBox_S4": True,
            "checkBox_S1_DC1_4": True,
            "textEdit_S1_DC1_PF_4": "100",
            "checkBox_S5": True,
            "checkBox_S1_DC1_5": True,
            "textEdit_S1_DC1_PF_5": "50",
        }
    )
    fixed_ui, synced, code = _prepare(Ui_Dialog_thaifixedPF, "fixedpf", "solar_fixedpf", widgets)
    changed = code.replace("write^BootTime^20^s", "write^BootTime^21^s", 1)
    _handled, msg, _detail, rows, _store = _dispatch(changed, synced, "blockly_interpret")
    assert msg == "ok_blockly_dispatch", msg
    boot = _tenths_of(fixed_ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    assert _blockly_waits(rows) == [boot, 210, 210]
    assert fixed_ui.textEdit_S3_TIME_3.toPlainText() == "20"

    widgets = _base_widgets()
    widgets.update(
        {
            "checkBox_S3": True,
            "checkBox_S3_DC1": True,
            "textEdit_S3_DC_PF": "100",
            "checkBox_S4": True,
            "checkBox_S4_DC1": True,
            "textEdit_S4_DC_PF": "66",
            "checkBox_S5": False,
            "checkBox_S6": False,
            "textEdit_S3_TIME_3": "1",
            "comboBox_S3_TIME_3": "分钟",
        }
    )
    ui, synced, code = _prepare(
        Ui_Dialog_thaizhiliufenliang, "dccomponent", "solar_dccomponent", widgets
    )
    changed = code.replace("write^BootTime^1^min", "write^BootTime^3^min", 1)
    _handled, msg, _detail, rows, _store = _dispatch(changed, synced, "blockly_interpret")
    assert msg == "ok_blockly_dispatch", msg
    boot = _tenths_of(ui, "textEdit_S1_TIME", "comboBox_S1_TIME")
    assert _blockly_waits(rows) == [boot, 1800]
    assert ui.textEdit_S3_TIME_3.toPlainText() == "1"
