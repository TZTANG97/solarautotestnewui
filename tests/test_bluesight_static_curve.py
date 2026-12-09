# -*- coding: utf-8 -*-
"""蓝电静态 MPPT：Pmpp / Umpp / FF 生成曲线，并经过最大功率点。"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import QApplication, QDialog

from dialogs.Dialog_thaistaticmppttest import Ui_Dialog_thaistaticmppttest
from utils.bluesight_static_curve import endpoints_from_pmpp, iv_samples, nearest_current


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_endpoints_keep_power_and_voltage():
    ends = endpoints_from_pmpp(650, 8.0, 0.8)
    assert ends["vmp"] == 650
    assert ends["imp"] == pytest.approx(8000 / 650)
    assert ends["voc"] > ends["vmp"]
    assert ends["isc"] > ends["imp"]
    assert (ends["vmp"] * ends["imp"]) / (ends["voc"] * ends["isc"]) == pytest.approx(0.8)


def test_curve_passes_through_mpp():
    volts, amps = iv_samples(650, 12.3, 800, 13.5)
    assert volts[0] == 0
    assert amps[-1] == pytest.approx(0, abs=1e-6)
    assert nearest_current(volts, amps, 650) == pytest.approx(12.3, rel=0.02)


def test_static_dialog_previews_curve_from_pmpp(qapp):
    dialog = QDialog()
    ui = Ui_Dialog_thaistaticmppttest()
    ui.setupUi(dialog)
    assert ui.stackedWidget.currentIndex() == 2
    assert not ui.staticMpptPanel.isHidden()
    assert ui.staticMpptPanel.tableWidget_StaticPower.rowCount() == 8
    assert ui.textEdit_BS_Pmpp.toPlainText().startswith("7.99")
    powers = []
    for band in ("Vmin", "Vnom", "Vmax"):
        powers.append(
            float(getattr(ui, "textEdit_BS_%s_Vmp" % band).toPlainText())
            * float(getattr(ui, "textEdit_BS_%s_Imp" % band).toPlainText())
            / 1000.0
        )
    assert powers[0] == pytest.approx(powers[1])
    assert powers[2] == pytest.approx(powers[1])
    vmp = float(ui.textEdit_BS_Vnom_Vmp.toPlainText())
    imp = float(ui.textEdit_BS_Vnom_Imp.toPlainText())
    voc = float(ui.textEdit_BS_Vnom_Voc.toPlainText())
    isc = float(ui.textEdit_BS_Vnom_Isc.toPlainText())
    assert (vmp * imp) / (voc * isc) == pytest.approx(0.8, abs=1e-6)
    ui.textEdit_BS_Pmpp.setPlainText("8")
    vnom = float(ui.textEdit_BS_Vnom_Vmp.toPlainText())
    assert float(ui.textEdit_BS_Vnom_Imp.toPlainText()) == pytest.approx(8000 / vnom, rel=1e-3)
    voc = float(ui.textEdit_BS_Vnom_Voc.toPlainText())
    isc = float(ui.textEdit_BS_Vnom_Isc.toPlainText())
    imp = float(ui.textEdit_BS_Vnom_Imp.toPlainText())
    assert (vnom * imp) / (voc * isc) == pytest.approx(0.8, abs=1e-6)
    panel = ui.staticMpptPanel
    assert panel.ivPlot._volts
    assert "ηMPPT" in panel.ivPlot._caption
    assert panel.ivPlot._vmp == pytest.approx(float(panel.textEdit_MpptUmax.text()))
    panel.textEdit_MpptUmax.setText("1480")
    assert panel.ivPlot._vmp == pytest.approx(1480)
    panel.comboBox_MpptMaterial.setCurrentText("Thin Film")
    assert "Thin Film" in panel.label_eta.text()
    panel._select_preview(4, 100)
    assert panel.ivPlot._vmp == pytest.approx(float(panel.textEdit_MpptUmin.text()))
