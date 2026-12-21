# -*- coding: utf-8 -*-
"""启机 BootTime 用秒或毫秒时仍留在队列里。点间的秒不算启机。"""
from utils.blockly_experiments.staticmppt import (
    adapt_queue,
    apply_sentence,
    boot_01s,
    has_boot,
)
from utils.static_mppt_commands import _row_ac_wait_idn


class _Edit:
    def __init__(self, text):
        self.text = text

    def toPlainText(self):
        return self.text

    def setPlainText(self, text):
        self.text = text


class _Combo:
    def __init__(self, text):
        self.items = ["秒", "分钟", "毫秒", "小时"]
        self.idx = self.items.index(text)

    def currentText(self):
        return self.items[self.idx]

    def findText(self, text):
        return self.items.index(text) if text in self.items else -1

    def setCurrentIndex(self, index):
        self.idx = index


class _Ui:
    def __init__(self):
        self.textEdit_S1_TIME = _Edit("5")
        self.comboBox_S1_TIME = _Combo("分钟")


def test_second_and_millisecond_boot_before_measure_is_startup():
    for amount, unit, shown, tenths in (("30", "s", "秒", 300), ("500", "ms", "毫秒", 5)):
        actions = [{"op": "boot_time", "amount": amount, "unit": unit}]
        ui = _Ui()
        apply_sentence(ui, actions)
        assert ui.textEdit_S1_TIME.toPlainText() == amount
        assert ui.comboBox_S1_TIME.currentText() == shown
        assert has_boot(actions) is True
        adapted = adapt_queue(
            [_row_ac_wait_idn(boot_01s(ui))],
            keep_boot=has_boot(actions),
            boot_01s=boot_01s(ui),
            handle_boot=True,
        )
        assert adapted[0][0] == "BLOCKLY"
        assert adapted[0][3] == str(tenths)


def test_gap_after_measure_is_not_startup():
    actions = [
        {"op": "reconnect_dwell", "amount": "3", "unit": "min"},
        {"op": "boot_time", "amount": "150", "unit": "s"},
    ]
    ui = _Ui()
    apply_sentence(ui, actions)
    assert ui.textEdit_S1_TIME.toPlainText() == "5"
    assert ui.comboBox_S1_TIME.currentText() == "分钟"
    assert has_boot(actions) is False
    adapted = adapt_queue(
        [_row_ac_wait_idn(3000), _row_ac_wait_idn(1500)],
        keep_boot=has_boot(actions),
        boot_01s=boot_01s(ui),
        handle_boot=True,
    )
    assert all(row[9] != 3000 for row in adapted)
    assert any(row[9] == 1500 for row in adapted)


def test_bare_boot_marker_still_counts():
    assert has_boot([{"op": "boot_time"}]) is True
