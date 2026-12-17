# -*- coding: utf-8 -*-
"""电压适应性对话框：压带 list 跟过频/重连同一套操作按钮。"""
from PyQt5 import QtWidgets

from dialogs.Dialog_thaivoltageadaptability import Ui_Dialog_thaivoltageadaptability
from utils.voltage_adapt_band_list import parse_voltage_adapt_bands


def test_guoya_page_band_list_add_del_move():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaivoltageadaptability()
    ui.setupUi(dialog)

    assert ui.textEdit_VoltageLadder_guoya.isHidden()
    rows = parse_voltage_adapt_bands(ui.textEdit_VoltageLadder_guoya.toPlainText())
    assert rows == [("230", "253", "30"), ("253", "230", "30")]

    band = ui.voltageAdaptBandList_guoya
    assert band.btn_add.text() == "添加行"
    assert band.btn_del.text() == "删除行"
    assert band.btn_up.text() == "上移"
    assert band.btn_down.text() == "下移"
    assert band.table.columnCount() == 4
    assert band.table.rowCount() >= 2

    before = band.table.rowCount()
    band.btn_add.click()
    assert band.table.rowCount() == before + 1
    assert "230-253@30" in ui.textEdit_VoltageLadder_guoya.toPlainText().replace("\n", ",")

    band.table.setCurrentCell(band.table.rowCount() - 1, 0)
    band.btn_del.click()
    assert band.table.rowCount() == before

    card = ui.checkBox_S3
    parent = card.parent()
    while parent is not None and parent is not dialog:
        if isinstance(parent, QtWidgets.QWidget) and parent.isHidden():
            break
        parent = parent.parent()
    assert parent is not None and parent.isHidden()
    _ = app


def test_collect_ladder_still_reads_hidden_text():
    from utils.voltage_adaptability_commands import collect_voltage_ladder_bands

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaivoltageadaptability()
    ui.setupUi(dialog)
    bands = collect_voltage_ladder_bands(ui, "guoya")
    assert bands[0][0] == "230" and bands[0][1] == "253"
    assert bands[1][0] == "253" and bands[1][1] == "230"
    _ = app
