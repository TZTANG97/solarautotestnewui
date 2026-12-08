# -*- coding: utf-8 -*-
import pytest
from PyQt5 import QtWidgets

from dialogs.Dialog_thaiconversioneff import Ui_Dialog_thaiconversioneff
from utils.conversion_efficiency import (
    POWER_PERCENTS,
    SOP_POWER_ORDER,
    build_conversion_efficiency_plan,
    retag_static_mppt_plan,
)


@pytest.fixture(scope="module")
def qapp():
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    return app


def test_power_points_are_the_eight_sop_levels():
    assert set(POWER_PERCENTS) == {5.0, 10.0, 20.0, 25.0, 30.0, 50.0, 75.0, 100.0}
    assert SOP_POWER_ORDER == (5.0, 10.0, 20.0, 25.0, 30.0, 50.0, 75.0, 100.0)


def test_dialog_defaults_to_three_minutes_and_two_meters(qapp):
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    assert dialog.windowTitle() == "转换效率测试"
    assert ui.textEdit_S3_PER_M.toPlainText() == "3"
    assert ui.textEdit_S3_TOTAL_H.toPlainText() == "2"
    assert ui._record_power_analyzer is True
    assert ui.comboBox_ConvAcModel.currentText() == ""
    assert ui.comboBox_ConvDcModel.currentText() == ""
    assert "未读取" in ui.label_ConvAcModel.text()
    assert "未读取" in ui.label_ConvDcModel.text()
    assert ui._wtStacked.isHidden()
    assert ui._convDcStack.isHidden()
    assert dialog.findChild(QtWidgets.QPushButton, "pushButton_ConvReadModels") is not None
    assert ui.checkBox_S1_DC1.isChecked()
    assert not ui.checkBox_S1_DC2.isChecked()
    ui.pushButton_EnableAllDc.click()
    assert ui.checkBox_S1_DC2.isChecked()
    assert ui.checkBox_S1_DC2_Vnom.isChecked()
    assert not ui._step_labels[1].isHidden()
    rates = dialog.findChildren(QtWidgets.QComboBox, "comboBox_ReplaceRate")
    assert rates
    assert all(box.currentText() == "200ms" for box in rates)
    dialog.close()


def test_default_screen_runs_three_voltages_and_shuts_down(qapp):
    """默认页：交流开、三电压 × 八段功率、每点 3 分钟、连续录 ConvEff、最后关机。"""
    from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: ["BLUESIGHT:STC 1 111 0.8"],
        per_dc_factor={"0": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1", "comboBox_ReplaceRate": "200ms"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight"},
    )
    assert plan["ok"], plan.get("error")
    assert len(plan["point_metas"]) == 24
    assert plan["dwell_01s"] == 3 * 600
    assert plan["file_names"] == ["ConvEff_BR"]
    assert plan["wt_continuous"] is True
    assert [m["pn_pct"] for m in plan["point_metas"][:8]] == list(SOP_POWER_ORDER)
    assert plan["point_metas"][0]["file"] == "ConvEff_Vmin_P5"
    assert plan["point_metas"][7]["file"] == "ConvEff_Vmin_P100"
    assert [m["band"] for m in plan["point_metas"]] == [
        band for band in ("Vmin", "Vnom", "Vmax") for _pct in range(8)
    ]
    assert all(str(m["file"]).startswith("ConvEff_") for m in plan["point_metas"])
    dc = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC1" and row[2]]
    stc = [cmd for cmd in dc if cmd.startswith("BLUESIGHT:STC")]
    assert len(stc) == 25
    assert len(set(stc)) == 24
    assert dc.count("OUTP ON") == 1
    assert "OUTP OFF" in dc
    ok, msg = validate_dc_cmds_for_brand("Bluesight", dc)
    assert ok, msg
    ac = [str(row[2]) for row in plan["commands"] if row and row[0] == "AC" and row[2]]
    assert "OUTP ON" in ac
    assert "OUTP OFF" in ac
    dwells = [
        row for row in plan["commands"]
        if row and row[0] == "AC" and row[1] == "query" and row[9] == 3 * 600
    ]
    assert len(dwells) == 24
    dialog.close()


def test_standard_dropdown_does_not_rewrite_startup(qapp):
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    dialog.show()
    assert not ui.comboBox_SolarStandard.isVisible()
    assert not ui.radio_Mode_SoftPanel.isVisible()
    assert not ui.checkBox_S1_DC1_Vdc1.isVisible()
    assert not ui.checkBox_S1_DC1_Vdc1.isChecked()
    assert ui.checkBox_S1_DC1_Vmin.isVisible()
    startup = ui.textEdit_S1_TIME.toPlainText()
    index = ui.comboBox_SolarStandard.findData("de_vde")
    ui.comboBox_SolarStandard.setCurrentIndex(index)
    ui.comboBox_SolarStandard.setCurrentIndex(0)
    assert ui.textEdit_S1_TIME.toPlainText() == startup
    assert ui.comboBox_S1_TIME.currentText() == "分钟"
    assert ui.textEdit_S3_PER_M.toPlainText() == "3"
    dialog.close()


def test_setting_file_keeps_curve_and_rejects_static_mppt(qapp, tmp_path):
    from utils.open_save_conversion_eff import read_conversion_eff_csv, write_conversion_eff_csv

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui.textEdit_BS_Vnom_Vmp.setPlainText("555")
    ui.textEdit_S3_PER_M.setPlainText("3")
    path = tmp_path / "conv.csv"
    write_conversion_eff_csv(str(path), ui)

    again = QtWidgets.QDialog()
    other = Ui_Dialog_thaiconversioneff()
    other.setupUi(again)
    other.textEdit_BS_Vnom_Vmp.setPlainText("650")
    assert read_conversion_eff_csv(str(path), other) == ""
    assert other.textEdit_BS_Vnom_Vmp.toPlainText() == "555"
    assert other.textEdit_S3_PER_M.toPlainText() == "3"
    assert other.comboBox_ConvAcModel.currentText() == ""
    assert other.spinBox_ConvDcElements.value() == 0
    rates = again.findChildren(QtWidgets.QComboBox, "comboBox_ReplaceRate")
    assert rates and all(box.currentText() == "200ms" for box in rates)
    text = path.read_text(encoding="utf-8-sig")
    assert "ThaiConversionEff" in text
    assert "conversion-efficiency" in text
    assert "ThaiStaticMPPTTest" not in text

    foreign = tmp_path / "mppt.csv"
    foreign.write_text("Style\nThaiStaticMPPTTest\n", encoding="utf-8")
    assert "静态MPPT" in read_conversion_eff_csv(str(foreign), other)
    dialog.close()
    again.close()


def test_one_iv_table_goes_to_every_dc_and_eta_is_on_the_single_wt(qapp):
    """多路直流只填一张蓝电电压点。勾上的每一路收到同一条 STC。

    功率计只生成一份配置：两台有功、更新率 200 ms、连续录 ConvEff_BR。
    """
    from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE, bluesight_stc_from_iv
    from utils.Open_Save_ThaiWT3000_Config import WT3000E_params_config
    from utils.Open_Save_ThaiXieBoDianLiu import _PageWidgetFinder
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    for n in (1, 2, 3):
        getattr(ui, "checkBox_S1_DC%d" % n).setChecked(True)
    ui.textEdit_BS_Vnom_Vmp.setPlainText("600")
    ui.textEdit_BS_Vnom_Imp.setPlainText("10")
    ui.textEdit_BS_Vnom_Voc.setPlainText("750")
    ui.textEdit_BS_Vnom_Isc.setPlainText("12")
    for band in ("Vmin", "Vmax"):
        for suffix in ("Vmp", "Imp", "Voc", "Isc"):
            getattr(ui, "textEdit_BS_%s_%s" % (band, suffix)).setPlainText("")
        getattr(ui, "checkBox_S1_DC1_%s" % band).setChecked(False)
        getattr(ui, "checkBox_S1_DC2_%s" % band).setChecked(False)
        getattr(ui, "checkBox_S1_DC3_%s" % band).setChecked(False)

    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: ["BLUESIGHT:STC 0 0 0"],
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    ui._apply_meter_idn("ac", "YOKOGAWA,WT3000,1,1.0")
    ui._apply_meter_idn("dc", "YOKOGAWA,WT1806E,1,1.0")
    ac_page = ui._wtStacked.widget(0)
    dc_page = ui._convDcStack.widget(2)
    for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetElement2", "checkBox_SetElement3"):
        ac_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    for name in ["checkBox_SetP"] + ["checkBox_SetElement%d" % i for i in range(1, 7)]:
        dc_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    page = _PageWidgetFinder(ac_page)
    wt_config = WT3000E_params_config(page)
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict=wt_config,
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
    )
    assert plan["ok"], plan.get("error")
    ac_writes = [
        (index, str(row[2]))
        for index, row in enumerate(plan["commands"])
        if row and row[0] == "AC" and row[1] == "write"
    ]
    volt_at = next(index for index, cmd in ac_writes if "VOLT" in cmd)
    outp_at = next(index for index, cmd in ac_writes if cmd.startswith("OUTP ON"))
    assert volt_at < outp_at
    first_stc = next(
        index for index, row in enumerate(plan["commands"])
        if row and str(row[2]).startswith("BLUESIGHT:STC")
    )
    first_dc_out = next(
        index for index, row in enumerate(plan["commands"])
        if row and str(row[0]).startswith("DC") and str(row[2]).startswith("OUTP ON")
    )
    assert outp_at < first_stc < first_dc_out
    async_at = next(
        index for index, row in enumerate(plan["commands"])
        if row and len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START"
    )
    assert str(plan["commands"][async_at - 1][2]).startswith("BLUESIGHT:STC")
    assert plan["file_names"] == ["ConvEff_BR"]
    assert plan["wt_continuous"] is True
    assert [m["pn_pct"] for m in plan["point_metas"]] == list(SOP_POWER_ORDER)
    configs = [row[4] for row in plan["commands"] if row and row[0] == "Upper_WT_Config"]
    assert len(configs) == 1
    pair = configs[0]["wt_pair"]
    assert pair["ac"]["elements"] == 3
    assert pair["ac"]["items"] == ["P,1,TOTAL", "P,2,TOTAL", "P,3,TOTAL"]
    assert pair["rate"] == "200ms"
    assert pair["dc"]["elements"] == 6
    assert pair["dc"]["items"] == ["P,%d" % i for i in range(1, 7)]
    assert configs[0]["wt_acquire_mode"] == "scpi"
    assert page.comboBox_ReplaceRate.currentText() == "200ms"

    full = bluesight_stc_from_iv("600", "10", "750", "12", "100", ff="0.80")
    light = bluesight_stc_from_iv("600", "10", "750", "12", "5", ff="0.80")
    assert full is not None and light is not None
    full_cmd = "BLUESIGHT:STC %s %s %s" % (full[0], full[1], "0.80")
    light_cmd = "BLUESIGHT:STC %s %s %s" % (light[0], light[1], "0.80")
    assert full_cmd != light_cmd

    def stc_of(device):
        return [
            str(row[2]) for row in plan["commands"]
            if row and row[0] == device and str(row[2]).startswith("BLUESIGHT:STC")
        ]

    dc1, dc2, dc3 = stc_of("DC1"), stc_of("DC2"), stc_of("DC3")
    assert dc1 == dc2 == dc3
    assert len(dc1) == 9
    assert dc1[0] == full_cmd
    assert light_cmd in dc1
    assert dc1.count(full_cmd) == 2
    for device, cmds in (("DC1", dc1), ("DC2", dc2), ("DC3", dc3)):
        ok, msg = validate_dc_cmds_for_brand("Bluesight", [
            str(row[2]) for row in plan["commands"] if row and row[0] == device and row[2]
        ])
        assert ok, msg
        assert cmds
    dialog.close()


def test_retag_keeps_the_original_plan():
    plan = {
        "file_names": ["StaticMPPT_BR"],
        "point_metas": [{"band": "Vnom", "pn_pct": 5.0, "file": "StaticMPPT_Vnom_P5"}],
    }
    renamed = retag_static_mppt_plan(plan)
    assert renamed["file_names"] == ["ConvEff_BR"]
    assert renamed["point_metas"][0]["file"] == "ConvEff_Vnom_P5"
    assert plan["file_names"] == ["StaticMPPT_BR"]
