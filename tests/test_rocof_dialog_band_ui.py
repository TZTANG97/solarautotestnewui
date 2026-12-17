# -*- coding: utf-8 -*-
"""ROCOF 对话框：扫频段 list 跟过频/重连同一套操作按钮。"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets

from dialogs.Dialog_thairocof import Ui_Dialog_thairocof
from utils.rocof_band_list import parse_rocof_band_list


def test_rocof_page_band_list_add_del_move():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thairocof()
    ui.setupUi(dialog)

    band = ui.rocofBandList
    assert band.btn_add.text() == "添加行"
    assert band.btn_del.text() == "删除行"
    assert band.btn_up.text() == "上移"
    assert band.btn_down.text() == "下移"
    assert len(band.rows()) == 4
    assert ui.textEdit_S3_rocof_hz_s_rocof.toPlainText() == "2"
    assert ui.checkBox_S7.isChecked() is False
    assert ui.ROCOF_BAND_LIST_JSON.isHidden()

    before = band.table.rowCount()
    band.btn_add.click()
    assert band.table.rowCount() == before + 1
    band.table.setCurrentCell(band.table.rowCount() - 1, 1)
    band.btn_del.click()
    assert band.table.rowCount() == before

    band.table.setCurrentCell(0, 1)
    band.btn_down.click()
    rows = band.rows()
    assert rows[0]["end"] == "48"
    assert rows[1]["end"] == "52"
    assert ui.textEdit_S3_freq_end_rocof.toPlainText() == "48"
    assert parse_rocof_band_list(ui.ROCOF_BAND_LIST_JSON.toPlainText())[0]["end"] == "48"

    card = ui.checkBox_S3
    parent = card.parent()
    while parent is not None and parent is not dialog:
        if isinstance(parent, QtWidgets.QWidget) and parent.isHidden():
            break
        parent = parent.parent()
    assert parent is not None and parent.isHidden()
    _ = app
