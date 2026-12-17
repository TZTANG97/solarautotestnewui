# -*- coding: utf-8 -*-
"""快速电压变化对话框：阶跃 list 跟过频/重连同一套操作按钮。"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets

from dialogs.Dialog_thairapidvolt import Ui_Dialog_thairapidvolt
from utils.iot_ui_handoff import collect_widget_values
from utils.rapidvolt_band_list import parse_rapidvolt_band_list


def test_rapidvolt_page_band_list_add_del_move():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thairapidvolt()
    ui.setupUi(dialog)

    band = ui.rapidvoltBandList
    assert band.btn_add.text() == "添加行"
    assert band.btn_del.text() == "删除行"
    assert band.btn_up.text() == "上移"
    assert band.btn_down.text() == "下移"
    assert len(band.rows()) == 4
    assert ui.textEdit_S3_volt_end_rvc.toPlainText() == "207"
    assert ui.checkBox_S7.isChecked() is False
    assert ui.RAPIDVOLT_BAND_LIST_JSON.isHidden()

    before = band.table.rowCount()
    band.btn_add.click()
    assert band.table.rowCount() == before + 1
    band.table.setCurrentCell(band.table.rowCount() - 1, 1)
    band.btn_del.click()
    assert band.table.rowCount() == before

    band.table.setCurrentCell(0, 1)
    band.btn_down.click()
    rows = band.rows()
    assert rows[0]["end"] == "253"
    assert rows[1]["end"] == "207"
    assert ui.textEdit_S3_volt_end_rvc.toPlainText() == "253"
    assert parse_rapidvolt_band_list(ui.RAPIDVOLT_BAND_LIST_JSON.toPlainText())[0]["end"] == "253"

    card = ui.checkBox_S3
    parent = card.parent()
    while parent is not None and parent is not dialog:
        if isinstance(parent, QtWidgets.QWidget) and parent.isHidden():
            break
        parent = parent.parent()
    assert parent is not None and parent.isHidden()
    _ = app


def test_handoff_collects_rapidvolt_band_list_json():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thairapidvolt()
    ui.setupUi(dialog)
    ui.RAPIDVOLT_BAND_LIST_JSON.setPlainText(
        '[{"enabled":true,"start":"230","end":"199","pre":"1","pre_unit":"秒",'
        '"post":"3","post_unit":"秒","return_start":true}]'
    )
    out = collect_widget_values(ui)
    assert "RAPIDVOLT_BAND_LIST_JSON" in out
    assert parse_rapidvolt_band_list(out["RAPIDVOLT_BAND_LIST_JSON"])[0]["end"] == "199"
    _ = app


def test_refresh_band_list_from_slots_after_csv_style_write():
    from utils.rapidvolt_band_list import refresh_rapidvolt_band_list_from_slots

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thairapidvolt()
    ui.setupUi(dialog)
    for step in range(4, 9):
        getattr(ui, "checkBox_S%d" % step).setChecked(False)
        getattr(ui, "textEdit_S%d_volt_start_rvc" % step).setPlainText("")
        getattr(ui, "textEdit_S%d_volt_end_rvc" % step).setPlainText("")
    ui.checkBox_S3.setChecked(True)
    ui.textEdit_S3_volt_start_rvc.setPlainText("230")
    ui.textEdit_S3_volt_end_rvc.setPlainText("200")
    rows = refresh_rapidvolt_band_list_from_slots(ui)
    assert len(rows) == 1
    assert rows[0]["end"] == "200"
    assert parse_rapidvolt_band_list(ui.RAPIDVOLT_BAND_LIST_JSON.toPlainText())[0]["end"] == "200"
    assert ui.rapidvoltBandList.rows()[0]["end"] == "200"
    _ = app


def test_apply_widget_values_list_wins_over_slots():
    from utils.iot_ui_handoff import apply_widget_values

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thairapidvolt()
    ui.setupUi(dialog)
    apply_widget_values(
        ui,
        {
            "checkBox_S3": True,
            "textEdit_S3_volt_start_rvc": "230",
            "textEdit_S3_volt_end_rvc": "207",
            "RAPIDVOLT_BAND_LIST_JSON": (
                '[{"enabled":true,"start":"230","end":"188","pre":"1","pre_unit":"秒",'
                '"post":"3","post_unit":"秒","return_start":true}]'
            ),
        },
    )
    assert ui.textEdit_S3_volt_end_rvc.toPlainText() == "188"
    assert parse_rapidvolt_band_list(ui.RAPIDVOLT_BAND_LIST_JSON.toPlainText())[0]["end"] == "188"
    _ = app


def test_standard_explicit_empty_list_clears_slots():
    from utils.iot_rapidvolt_standard import apply_rapidvolt_standard_to_widgets

    out = apply_rapidvolt_standard_to_widgets(
        {
            "RAPIDVOLT_BAND_LIST_JSON": "[]",
            "checkBox_S3": True,
            "textEdit_S3_volt_start_rvc": "230",
            "textEdit_S3_volt_end_rvc": "207",
        },
        "thai",
        force=False,
    )
    assert out["checkBox_S3"] is False
    assert out["textEdit_S3_volt_start_rvc"] == ""
    assert parse_rapidvolt_band_list(out["RAPIDVOLT_BAND_LIST_JSON"]) == []
