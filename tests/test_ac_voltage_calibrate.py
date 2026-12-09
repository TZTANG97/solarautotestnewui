# -*- coding: utf-8 -*-
"""当前档交流电压按功率计校准：三相分开收，超差就停。"""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from utils.ac_voltage_calibrate import (
    calibrate_current,
    meter_looks_off,
    trim_setpoint,
    voltage_tokens,
)


def _run(targets, readings, *, attempts=5):
    """readings 依次是每次读到的功率计电压。写下去的设定记在 writes。"""
    writes = []
    cursor = {"n": 0}

    def write_volts(setpoints):
        writes.append(dict(setpoints))
        return True, ""

    def read_volts():
        index = cursor["n"]
        cursor["n"] += 1
        row = readings[min(index, len(readings) - 1)]
        return dict(row), ""

    result = calibrate_current(
        targets,
        write_volts,
        read_volts,
        lambda _seconds: None,
        attempts=attempts,
        settle_s=0,
    )
    return result, writes


def test_already_within_one_volt_stops_after_one_read():
    result, writes = _run({1: 230.0, 2: 230.0, 3: 230.0}, [{1: 229.4, 2: 230.6, 3: 229.2}])
    assert result["ok"] is True
    assert result["attempts"] == 1
    assert writes == [{1: 230.0, 2: 230.0, 3: 230.0}]


def test_each_phase_is_trimmed_on_its_own():
    # 相1 偏低 3 V，相2 正好，相3 偏高 2 V。下一次设定各加各的偏差。
    result, writes = _run(
        {1: 230.0, 2: 231.0, 3: 229.0},
        [
            {1: 227.0, 2: 231.0, 3: 231.0},
            {1: 230.2, 2: 230.8, 3: 228.6},
        ],
    )
    assert result["ok"] is True
    assert writes[1][1] == pytest.approx(233.0)
    assert writes[1][2] == pytest.approx(231.0)
    assert writes[1][3] == pytest.approx(227.0)


def test_stops_when_still_outside_after_five_tries():
    # 功率计一直比目标低 1.5 V，源怎么加都收不进 1 V。
    result, writes = _run({1: 230.0}, [{1: 228.5}] * 5)
    assert result["ok"] is False
    assert "试了 5 次" in result["message"]
    assert result["attempts"] == 5
    assert len(writes) == 5
    assert writes[-1][1] == pytest.approx(236.0)


def test_stops_at_the_twenty_volt_cap_instead_of_walking_further():
    result, writes = _run({1: 230.0}, [{1: 220.0}] * 5)
    assert result["ok"] is False
    assert "无法再调" in result["message"]
    assert writes[-1][1] == pytest.approx(250.0)
    assert result["attempts"] < 5


def test_stops_when_meter_is_near_zero():
    result, writes = _run({1: 230.0}, [{1: 0.2}])
    assert result["ok"] is False
    assert "接近 0" in result["message"]
    assert len(writes) == 1


def test_trim_quantizes_to_tenth_and_caps_at_twenty_volts():
    assert trim_setpoint(230.0, 230.0, 227.26) == pytest.approx(232.7)
    assert trim_setpoint(230.0, 230.0, 190.0) == pytest.approx(250.0)
    assert trim_setpoint(230.0, 230.0, 270.0) == pytest.approx(210.0)


def test_meter_off_only_when_target_is_a_real_grid_voltage():
    assert meter_looks_off({1: 0.4}, {1: 230.0}) is True
    assert meter_looks_off({1: 0.4}, {1: 10.0}) is False
    assert meter_looks_off({1: 229.0}, {1: 230.0}) is False


def _controller():
    import logging

    from devices.ac_controller import ACController

    return ACController(logging.getLogger("ac-cal"), lambda *args: None, lambda: "")


def test_three_phase_unequal_uses_legacy_each_then_edit_all():
    class _Handle:
        def __init__(self):
            self.commands = []

        def write(self, command):
            self.commands.append(command)

    ctrl = _controller()
    handle = _Handle()
    ctrl.handle = handle
    ok = ctrl.write_phase_volts("三相", "50", {1: 230.2, 2: 231.4, 3: 228.6})
    assert ok is True
    assert handle.commands[0] == "INST:PHAS THREE"
    assert handle.commands[1] == "INST:EDIT EACH"
    assert "INST:NSEL 2" in handle.commands
    assert handle.commands[-1] == "INST:EDIT ALL"


def test_three_phase_equal_voltage_is_one_edit_all():
    class _Handle:
        def __init__(self):
            self.commands = []

        def write(self, command):
            self.commands.append(command)

    ctrl = _controller()
    handle = _Handle()
    ctrl.handle = handle
    ok = ctrl.write_phase_volts("三相", "50", {1: 230, 2: 230, 3: 230})
    assert ok is True
    assert handle.commands == [
        "INST:PHAS THREE",
        "INST:EDIT ALL",
        "VOLT 230",
        "FREQ 50",
    ]


def test_write_failure_is_not_reported_as_success():
    class _Handle:
        def write(self, _command):
            raise OSError("link down")

    ctrl = _controller()
    ctrl.handle = _Handle()
    assert ctrl.apply_setpoints("230", "50", "单相") is False
    assert ctrl.write_phase_volts("单相", "50", {1: 230}) is False


def test_itech_translate_failure_stops():
    class _Itech:
        def __init__(self):
            self.commands = []

        def translate(self, command):
            self.commands.append(command)
            if command.startswith("VOLT"):
                return False, ["reg fail"]
            return True, []

    ctrl = _controller()
    ctrl.handle = object()
    ctrl._itech = _Itech()
    assert ctrl.write_phase_volts("三相", "50", {1: 220, 2: 230, 3: 240}) is False
    assert ctrl._itech.commands[0] == "INST:PHAS THREE"
    assert "INST:EDIT EACH" in ctrl._itech.commands
    assert ctrl._itech.commands[-1].startswith("VOLT")


def test_click_runs_on_the_device_io_thread(qapp, monkeypatch):
    import types

    from PyQt5.QtWidgets import QLabel, QPushButton

    import components.ac_volt_calibrate_button as calibrate_button
    from components.ac_volt_calibrate_button import _on_click, _widget_alive

    class _Box:
        @staticmethod
        def information(*_args, **_kwargs):
            return None

        @staticmethod
        def warning(*_args, **_kwargs):
            return None

    monkeypatch.setattr(calibrate_button.QtWidgets, "QMessageBox", _Box)

    class _Edit:
        def __init__(self, text):
            self._text = text

        def toPlainText(self):
            return self._text

    class _Combo:
        def currentText(self):
            return "单相"

    seen = {}

    def _runner(job_id, work):
        seen["job"] = job_id
        seen["inside"] = True
        return work()

    def _calibrate(targets, phase, freq):
        seen["from_runner"] = seen.get("inside") is True
        seen["target"] = targets[1]
        seen["phase"] = phase
        seen["freq"] = freq
        return {"ok": True, "message": "已校准到相差 1 V 以内"}

    mod = types.ModuleType("SCPITestWave")
    mod._run_device_io = _runner
    mod.strTestStatusFlag = ""
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", mod)
    monkeypatch.setattr(
        "components.ac_volt_calibrate_button._calibrate_connected",
        _calibrate,
    )

    ui = types.SimpleNamespace(
        textEdit_S1_AC_VOLT=_Edit("230"),
        textEdit_S1_AC_FR=_Edit("50"),
        comboBox_S1_AC_2=_Combo(),
    )
    button = QPushButton()
    label = QLabel()
    _on_click(ui, button, label)
    assert seen["job"] == "AcVoltCalibrate"
    assert seen["from_runner"] is True
    assert seen["target"] == 230.0
    assert label.text().startswith("已校准")
    assert button.isEnabled()
    assert _widget_alive(label) is True

    class _Closed:
        def objectName(self):
            raise RuntimeError("wrapped C/C++ object of type QPushButton has been deleted")

    assert _widget_alive(_Closed()) is False


def test_voltage_tokens_follow_meter_model():
    assert voltage_tokens("3000", [1, 2, 3]) == ["U,1,TOTAL", "U,2,TOTAL", "U,3,TOTAL"]
    assert voltage_tokens("1806", [1]) == ["URMS,1"]


def test_over_one_volt_is_remembered_and_prompted():
    from utils.ac_voltage_guard import (
        clear_findings,
        end_prompt,
        end_prompt_for_rows,
        list_errors,
        make_volt_check_row,
        note_check,
    )

    row = make_volt_check_row("动态QU", 5, 100, "三相", "50", {1: 230, 2: 230, 3: 230})
    other = make_volt_check_row("静态QU", 10, 90, "单相", "50", {1: 207})
    assert row[1] == "volt_check"
    clear_findings("动态QU")
    clear_findings("静态QU")
    assert note_check(row[2], {"URMS,1": 229.4, "URMS,2": 229.8, "URMS,3": 229.2}) == ""
    line = note_check(row[2], {"U,1,TOTAL": 218.5, "U,2,TOTAL": 229.6, "U,3,TOTAL": 216.2})
    assert "超过 1 V" in line
    assert "相1" in line and "相3" in line
    text = end_prompt("动态QU")
    assert "功率 5%" in text and "修复电压误差" in text
    assert end_prompt("静态QU") == ""
    # 界面切到别的项目时，提示仍跟命令里的项目走
    assert "功率 5%" in end_prompt_for_rows([row, other])
    assert list_errors("动态QU")

    clear_findings("动态QU")
    partial = note_check(row[2], {"URMS,1": 229.4})
    assert "没比全" in partial and "缺相2" in partial
    assert list_errors("动态QU") == []
    assert "不拿去修" in end_prompt("动态QU")

    clear_findings("动态QU")
    stale = note_check(
        row[2],
        {"URMS,1": 200, "URMS,2": 200, "URMS,3": 200},
        fresh=False,
    )
    assert "没比成" in stale
    assert list_errors("动态QU") == []


def test_repair_button_lives_on_the_experiment_page(qapp):
    from PyQt5.QtWidgets import QHBoxLayout, QWidget

    from components.ac_volt_calibrate_button import place_repair_button
    from utils.ac_voltage_guard import clear_findings

    host = QWidget()
    row = QHBoxLayout(host)

    class _Page:
        pass

    page = _Page()
    clear_findings("动态QU")
    button = place_repair_button(row, page, "动态QU")
    assert button.text() == "修复电压误差"
    assert page.pushButton_AcVoltRepair is button
    host.close()


@pytest.fixture(scope="module")
def qapp():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app
