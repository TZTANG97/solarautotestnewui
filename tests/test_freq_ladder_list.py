# -*- coding: utf-8 -*-
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from utils.overfreq_ladder_commands import (
    append_freq_ladder_commands,
    collect_freq_points_with_per_step_dwell,
    freq_ladder_dwell_01s,
)
from utils.time_helpers import SetTimeFunction


class _Text:
    def __init__(self, text):
        self.text = text

    def toPlainText(self):
        return self.text

    def isChecked(self):
        return True


def test_table_points_keep_their_own_voltage():
    ui = type("U", (), {})()
    ui.checkBox_S3 = _Text("")
    ui.FREQ_LADDER_LIST_JSON = _Text(
        json.dumps(
            [
                {"enabled": True, "volt": "220", "freq": "50.3", "dwell": "120", "unit": "秒", "power": "100"},
                {"enabled": True, "volt": "210", "freq": "50.9", "dwell": "120", "unit": "秒", "power": "100"},
            ]
        )
    )
    ui.textEdit_FrequencyLadder = _Text("50")
    points, source = collect_freq_points_with_per_step_dwell(ui)
    assert source == "list"
    assert points[0][0] == "50.3" and points[0][1] == "220"
    assert points[1][1] == "210"
    assert points[0][3] == "100"


def test_three_phase_writes_volt_only_when_it_changes():
    rows = []
    append_freq_ladder_commands(
        rows,
        [],
        "三相",
        [("50.3", "220", 120, "100"), ("50.9", "210", 120, "100"), ("51.3", "210", 120, "100")],
        initial_freq="50",
        initial_volt="220",
    )
    commands = [row[2] for row in rows]
    assert "VOLT 220" not in commands
    assert commands.count("VOLT 210") == 1
    assert commands.index("VOLT 210") < commands.index("FREQ 50.9")
    assert "FREQ 51.3" in commands


def test_stop_time_sums_each_row_dwell():
    ui = type("U", (), {})()
    ui.checkBox_S3 = _Text("")
    ui.FREQ_LADDER_LIST_JSON = _Text(
        json.dumps(
            [
                {"enabled": True, "volt": "220", "freq": "50", "dwell": "5", "unit": "秒", "power": "100"},
                {"enabled": True, "volt": "220", "freq": "50.3", "dwell": "120", "unit": "秒", "power": "100"},
                {"enabled": True, "volt": "220", "freq": "52", "dwell": "10", "unit": "秒", "power": "100"},
            ]
        )
    )
    ui.textEdit_FrequencyLadder_TIME = _Text("5")
    total, count = freq_ladder_dwell_01s(ui)
    assert count == 3
    assert abs(total - (SetTimeFunction(5, "秒") + SetTimeFunction(120, "秒") + SetTimeFunction(10, "秒"))) < 1e-6


def test_plain_comma_list_still_uses_the_shared_dwell():
    ui = type("U", (), {})()

    class _Combo:
        def currentText(self):
            return "秒"

    ui.textEdit_FrequencyLadder = _Text("50,50.2,50.4")
    ui.textEdit_FrequencyLadder_TIME = _Text("2")
    ui.comboBox_FrequencyLadder_TIME = _Combo()
    total, count = freq_ladder_dwell_01s(ui)
    assert count == 3
    assert abs(total - SetTimeFunction(2.0, "秒") * 3) < 1e-6


def test_visible_switch_controls_the_table():
    from PyQt5 import QtWidgets

    from dialogs.Dialog_thaiguopinjiangzai import Ui_Dialog_thaiguopinjiangzai
    from dialogs.Dialog_thaiqianpinshengzai import Ui_Dialog_thaiqianpinshengzai

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    for ui_cls in (Ui_Dialog_thaiguopinjiangzai, Ui_Dialog_thaiqianpinshengzai):
        dialog = QtWidgets.QDialog()
        ui = ui_cls()
        ui.setupUi(dialog)
        assert ui.checkBox_S3.text() == "启用频率台阶"
        assert ui.freqLadderGroup.isEnabled()
        ui.checkBox_S3.setChecked(False)
        assert not ui.freqLadderGroup.isEnabled()
        points, _source = collect_freq_points_with_per_step_dwell(ui)
        assert points == []
        dialog.deleteLater()
    app.processEvents()
