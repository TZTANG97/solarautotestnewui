# -*- coding: utf-8 -*-
import pytest
from PyQt5 import QtCore, QtWidgets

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


def test_meter_page_shows_wiring_rate_and_item_count(qapp):
    """接线方式、更新率、项目数和别的试验在同一页，不能被藏成空白。"""
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    dialog.resize(1400, 900)
    ui._switch_step(1)
    dialog.show()
    qapp.processEvents()
    group = dialog.findChild(QtWidgets.QGroupBox, "groupBox_AnalyzerWT")
    assert group is not None and group.isHidden() is False
    page = ui._wtStacked.widget(0)
    for name in (
        "groupBox_3",
        "comboBox_ReplaceRate",
        "comboBox_ProjectNum",
        "checkBox_SetElement1",
        "checkBox_SetP",
    ):
        widget = page.findChild(QtWidgets.QWidget, name)
        assert widget is not None and widget.isHidden() is False
    save_groups = [
        group for group in page.findChildren(QtWidgets.QGroupBox) if group.title() == "保存设置"
    ]
    assert save_groups and all(group.isHidden() for group in save_groups)
    stop = page.findChild(QtWidgets.QTextEdit, "textEdit_StopTime")
    path = page.findChild(QtWidgets.QTextEdit, "textEdit_SavePath")
    names = page.findChild(QtWidgets.QTextEdit, "textEdit_FileNameList")
    assert stop is not None and path is not None and names is not None
    assert stop.isVisible() is False
    assert path.isVisible() is False
    assert names.isVisible() is False
    side = page.findChild(QtWidgets.QComboBox, "comboBox_ConvM1_Side1")
    assert side is not None and side.isHidden() is False
    assert ui.checkBox_ConvM1_Ac1.isHidden()
    side.setCurrentText("交流")
    qapp.processEvents()
    assert ui.checkBox_ConvM1_Ac1.isChecked()
    assert page.findChild(QtWidgets.QCheckBox, "checkBox_SetElement1").isChecked()
    assert page.findChild(QtWidgets.QCheckBox, "checkBox_SetP").isChecked()
    tabs = dialog.findChild(QtWidgets.QTabWidget, "tabWidget_ConvMeters")
    tabs.setCurrentIndex(1)
    qapp.processEvents()
    other = ui._convDcStack.widget(0)
    for name in ("groupBox_3", "comboBox_ReplaceRate", "comboBox_ProjectNum"):
        widget = other.findChild(QtWidgets.QWidget, name)
        assert widget is not None and widget.isHidden() is False
    dialog.close()


def test_meter_channel_count_follows_the_model(qapp):
    """WT3000 是 4 路。WT1806E 是 6 路，WT5000 是 7 路，接线方式也要列到对应元件。"""
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    dialog.resize(1400, 900)
    ui._switch_step(1)
    dialog.show()
    qapp.processEvents()

    def visible_elements(page):
        found = []
        for number in range(1, 8):
            element = page.findChild(QtWidgets.QCheckBox, "checkBox_SetElement%d" % number)
            if element is not None and element.isHidden() is False:
                found.append(number)
        return found

    assert visible_elements(ui._wtStacked.widget(0)) == [1, 2, 3, 4]
    ui.radioButton_S2_WT1806E.setChecked(True)
    qapp.processEvents()
    page = ui._wtStacked.currentWidget()
    assert visible_elements(page) == [1, 2, 3, 4, 5, 6]
    side6 = page.findChild(QtWidgets.QComboBox, "comboBox_ConvM1_Side6")
    assert side6 is not None and side6.isHidden() is False
    ui.radioButton_S2_WT5000.setChecked(True)
    qapp.processEvents()
    page = ui._wtStacked.currentWidget()
    assert visible_elements(page) == [1, 2, 3, 4, 5, 6, 7]
    wiring = page.findChild(QtWidgets.QComboBox, "comboBox_SigmA2")
    assert [wiring.itemText(i) for i in range(wiring.count())] == [
        "Element1",
        "Element2",
        "Element3",
        "Element4",
        "Element5",
        "Element6",
        "Element7",
    ]
    dialog.close()


def test_one_meter_hides_the_second_page_and_drops_it_from_the_profile(qapp, tmp_path):
    """只用功率计 1 时，交流和直流都记在这一台上，开测配置里没有功率计 2。"""
    from utils.open_save_conversion_eff import read_conversion_eff_csv, write_conversion_eff_csv
    from utils.wt_pair_efficiency import pair_spec_from_ui

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    tabs = dialog.findChild(QtWidgets.QTabWidget, "tabWidget_ConvMeters")
    assert tabs.count() == 2
    ui.radioButton_ConvOneMeter.setChecked(True)
    qapp.processEvents()
    assert tabs.count() == 1
    assert tabs.tabText(0) == "功率计"
    assert "不用连接功率计 2" in ui.label_ConvMeterNote.text()
    ui.checkBox_ConvM1_Ac1.setChecked(True)
    ui.checkBox_ConvM1_Dc2.setChecked(True)
    ui.checkBox_ConvM2_Dc1.setChecked(True)
    ac_page = ui._wtStacked.widget(0)
    for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetElement2"):
        ac_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    spec = pair_spec_from_ui(ui)
    assert [meter["slot"] for meter in spec["meters"]] == ["wt1"]
    assert spec["meters"][0]["ac_elements"] == [1]
    assert spec["meters"][0]["dc_elements"] == [2]
    ui.checkBox_ConvM1_Dc2.setChecked(False)
    from utils.wt_pair_efficiency import wiring_gap

    assert wiring_gap(pair_spec_from_ui(ui)) == ""
    kept = build_conversion_efficiency_plan(ui, wt_config_dict={}, str_add_flag="0", project_change="0")
    assert "交流元件和直流元件" not in str(kept.get("error") or "")
    ui.checkBox_ConvM1_Dc2.setChecked(True)
    ui.radioButton_ConvTwoMeters.setChecked(True)
    qapp.processEvents()
    assert tabs.count() == 2
    ui.radioButton_ConvOneMeter.setChecked(True)
    path = tmp_path / "conv-one-meter.csv"
    write_conversion_eff_csv(str(path), ui)
    again = QtWidgets.QDialog()
    other = Ui_Dialog_thaiconversioneff()
    other.setupUi(again)
    assert read_conversion_eff_csv(str(path), other) == ""
    assert other.radioButton_ConvOneMeter.isChecked()
    assert other.tabWidget_ConvMeters.count() == 1
    dialog.close()
    again.close()


def test_each_power_segment_gets_its_own_stop_time():
    """短段不能沿用长段的停机时间，否则下一段曲线会录进这个文件。"""
    from utils.conversion_efficiency import apply_segment_stop

    short = {}
    long = {}
    assert apply_segment_stop(short, 1 * 600) == "00:01:05"
    assert apply_segment_stop(long, 15 * 600) == "00:15:05"
    assert short["textEdit_StopTime"] != long["textEdit_StopTime"]

    def _seconds(stamp):
        hours, minutes, seconds = [int(part) for part in stamp.split(":")]
        return hours * 3600 + minutes * 60 + seconds

    # 多出来的时间必须落在录波收尾的 180 秒里，短段才能先停再发下一条曲线。
    assert 0 < _seconds(short["textEdit_StopTime"]) - 60 <= 180
    assert 0 < _seconds(long["textEdit_StopTime"]) - 15 * 60 <= 180


def test_two_meters_cannot_append_when_update_rates_differ(qapp):
    """两台更新率不同时，追加被拦住。只用功率计 1 时不查另一台。"""
    from utils.wt_pair_efficiency import rate_mismatch

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui.radioButton_ConvTwoMeters.setChecked(True)
    ac_page = ui._wtStacked.widget(0)
    dc_page = ui._convDcStack.widget(0)
    ac_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("1s")
    blocked = build_conversion_efficiency_plan(
        ui, wt_config_dict={}, str_add_flag="0", project_change="0"
    )
    assert blocked["ok"] is False
    assert blocked["error"] == rate_mismatch(ui)
    assert "100ms" in blocked["error"] and "1s" in blocked["error"]
    assert blocked.get("commands") in (None, [])
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    assert rate_mismatch(ui) == ""
    ui.radioButton_ConvOneMeter.setChecked(True)
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("1s")
    assert rate_mismatch(ui) == ""
    dialog.close()


def test_meter_pages_can_be_checked_before_reading_the_model(qapp):
    """两台都直接用别的试验那套勾选。没读型号时，按当前勾着的型号取测量项。"""
    from utils.wt_pair_efficiency import pair_spec_from_ui

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui.checkBox_ConvM1_Ac1.setChecked(True)
    ui.checkBox_ConvM1_Dc2.setChecked(True)
    ac_page = ui._wtStacked.widget(0)
    for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetElement2"):
        ac_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    ui.radioButton_ConvMeter2_WT1806E.setChecked(True)
    dc_page = ui._convDcStack.widget(2)
    dc_page.findChild(QtWidgets.QCheckBox, "checkBox_SetP").setChecked(True)
    dc_page.findChild(QtWidgets.QCheckBox, "checkBox_SetElement1").setChecked(True)
    ui.checkBox_ConvM2_Dc1.setChecked(True)
    spec = pair_spec_from_ui(ui)
    meters = {meter["slot"]: meter for meter in spec["meters"]}
    assert meters["wt1"]["model"] == "WT3000"
    assert meters["wt1"]["ac_elements"] == [1]
    assert meters["wt1"]["dc_elements"] == [2]
    assert meters["wt1"]["items"]
    assert meters["wt2"]["model"] == "WT1806E"
    assert meters["wt2"]["dc_elements"] == [1]
    assert meters["wt2"]["items"]
    dialog.close()


def test_meter1_keeps_every_checked_element(qapp):
    """功率计 1 勾了几路就导出几路。刷新通道时不能把没写下拉的元件清掉。"""
    from utils.wt_pair_efficiency import pair_spec_from_ui

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui._apply_meter_idn("ac", "YOKOGAWA,WT1806E,1,1.0")
    page = ui._wtStacked.widget(2)
    for name in (
        "checkBox_SetUrms",
        "checkBox_SetIrms",
        "checkBox_SetP",
        "checkBox_SetS",
        "checkBox_SetWP",
        "checkBox_SetElement1",
        "checkBox_SetElement2",
        "checkBox_SetElement3",
        "checkBox_SetSigma",
    ):
        page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    ui._show_channel_count("ConvM1", "WT1806E")
    spec = pair_spec_from_ui(ui)
    items = spec["meters"][0]["items"]
    assert "URMS,2" in items
    assert "URMS,3" in items
    assert "P,1" in items
    assert "S,1" in items
    assert any(item.startswith("WH,") or item.startswith("WP,") for item in items)
    assert any("SIGMA" in item for item in items)
    dialog.close()


def test_power_points_are_the_eight_sop_levels():
    assert set(POWER_PERCENTS) == {5.0, 10.0, 20.0, 25.0, 30.0, 50.0, 75.0, 100.0}
    assert SOP_POWER_ORDER == (5.0, 10.0, 20.0, 25.0, 30.0, 50.0, 75.0, 100.0)


def test_conversion_duration_counts_every_voltage_and_power():
    from utils.conversion_efficiency import estimate_conversion_duration, format_conversion_duration

    estimate = estimate_conversion_duration([2, 2, 2, 2, 2, 2, 2, 2], band_count=5, segment_wait_s=30)
    assert estimate["conditions"] == 40
    assert estimate["measure_min"] == 80
    assert abs(estimate["wait_min"] - 19.5) < 1e-9
    assert abs(estimate["total_min"] - 99.5) < 1e-9
    text = format_conversion_duration(estimate, 30)
    assert "总工况 40 个" in text
    assert "99.5 min" in text


def test_conversion_panel_duration_uses_five_bands(qapp):
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    panel = ui.staticMpptPanel
    panel.textEdit_Static_measure_min.setText("2")
    panel.textEdit_ConvSegWait.setText("30")
    text = panel.label_total_duration.text()
    assert "总工况 40 个" in text
    assert "99.5 min" in text
    dialog.close()


def test_dialog_defaults_to_three_minutes_and_two_meters(qapp):
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    assert dialog.windowTitle() == "转换效率测试"
    assert ui._step_labels[2].text() == "③ 直流电压和功率"
    assert ui.staticMpptPanel.label_eta.isHidden()
    assert ui.staticMpptPanel._plot_box.isHidden()
    assert ui._step_labels[3].isHidden()
    assert ui._step_labels[4].text() == "④ 关机"
    assert ui.textEdit_S3_PER_M.toPlainText() == "3"
    assert ui.textEdit_S3_TOTAL_H.toPlainText() == "2"
    assert ui._record_power_analyzer is True
    assert ui.comboBox_ConvAcModel.currentText() == ""
    assert ui.comboBox_ConvDcModel.currentText() == ""
    assert "未读取" in ui.label_ConvAcModel.text()
    assert "未读取" in ui.label_ConvDcModel.text()
    assert ui.checkBox_ConvM1_Ac1.isChecked() is False
    assert ui.checkBox_ConvM2_Dc1.isChecked() is False
    assert ui.checkBox_ConvM1_Ac4.isChecked() is False
    assert ui.textEdit_ConvFileName.toPlainText() == "ConvEff"
    assert ui.textEdit_ConvSavePath.toPlainText().strip()
    assert ui.textEdit_ConvSavePath.isHidden() is False
    assert ui.textEdit_ConvFileName.isHidden() is False
    assert ui.label_ConvAcModel.isHidden()
    power = ui.staticMpptPanel.tableWidget_StaticPower
    assert power.item(0, 2).flags() & QtCore.Qt.ItemIsEditable
    assert power.item(0, 3).flags() & QtCore.Qt.ItemIsEditable
    assert not (power.item(0, 1).flags() & QtCore.Qt.ItemIsEditable)
    power.item(0, 3).setText("1")
    assert ui.staticMpptPanel.point_minutes(100) == 1
    ui.textEdit_S3_PER_M.setPlainText("10")
    assert ui.staticMpptPanel.point_minutes(100) == 10
    assert ui.staticMpptPanel.point_minutes(5) == 10
    ui.textEdit_S3_PER_M.setPlainText("3")
    browse = dialog.findChild(QtWidgets.QPushButton, "pushButton_ConvBrowseSave")
    assert browse is not None and "选取" in browse.text()
    assert not ui._wtStacked.isHidden()
    assert not ui._convDcStack.isHidden()
    assert ui.radioButton_S2_WT3000.isChecked()
    assert ui.radioButton_ConvMeter2_WT3000.isChecked()
    assert dialog.findChild(QtWidgets.QPushButton, "pushButton_ConvReadModels") is not None
    assert ui.checkBox_S1_DC1.isChecked()
    assert not ui.checkBox_S1_DC2.isChecked()
    ui.pushButton_EnableAllDc.click()
    assert ui.checkBox_S1_DC2.isChecked()
    assert ui.checkBox_S1_DC2_Vnom.isChecked()
    assert not ui._step_labels[1].isHidden()
    rates = dialog.findChildren(QtWidgets.QComboBox, "comboBox_ReplaceRate")
    assert rates
    assert all(box.findText("200ms") < 0 for box in rates)
    assert all(box.currentIndex() == 0 for box in rates)
    assert ui.checkBox_ConvAutoRange.isChecked() is False
    dialog.close()


def test_gap_wait_holds_the_new_power_before_the_next_file(qapp):
    """10% 录完后切到 20%：先等设定时间，再开 20% 的文件。第一段前面不加这段等待。"""
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui.staticMpptPanel.textEdit_ConvSegWait.setText("30")
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: ["BLUESIGHT:STC 1 111 0.8"],
        per_dc_factor={"0": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight"},
    )
    assert plan["ok"], plan.get("error")
    rows = plan["commands"]
    dwell_at = [
        index for index, row in enumerate(rows)
        if row and str(row[3] if len(row) > 3 else "").startswith("CONV_SEG|")
    ]
    assert len(dwell_at) == 40

    def gap_before(index):
        earlier = rows[index - 1]
        if not earlier or earlier[0] != "AC" or earlier[1] != "query":
            return None
        if str(earlier[3] or "").startswith("CONV_SEG|"):
            return None
        return earlier

    assert gap_before(dwell_at[0]) is None
    for index in dwell_at[1:]:
        gap = gap_before(index)
        assert gap is not None
        assert gap[9] == 300
        assert gap[6] in ("", None)
        assert not str(gap[3] or "").startswith("CONV_SEG|")
    ui.staticMpptPanel.textEdit_ConvSegWait.setText("abc")
    bad = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight"},
    )
    assert bad["ok"] is False
    dialog.close()


def test_default_screen_runs_five_voltages_and_shuts_down(qapp):
    """默认页：交流开、五电压 × 八段功率、每点 3 分钟、按功率段分文件、最后关机。"""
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
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight"},
    )
    assert plan["ok"], plan.get("error")
    assert ui.staticMpptPanel.fill_factor() == 0.85
    assert len(plan["point_metas"]) == 40
    assert plan["dwell_01s"] == 3 * 600
    assert plan["wt_continuous"] is False
    assert plan["wt_rounds"] == 40
    assert plan["file_names"][0] == "ConvEff_Vmax_P5"
    assert plan["file_names"][7] == "ConvEff_Vmax_P100"
    assert plan["file_names"][-1] == "ConvEff_Vmin_P100"
    assert len(plan["file_names"]) == 40
    assert [m["pn_pct"] for m in plan["point_metas"][:8]] == list(SOP_POWER_ORDER)
    assert plan["point_metas"][0]["file"] == "ConvEff_Vmax_P5"
    assert plan["point_metas"][7]["file"] == "ConvEff_Vmax_P100"
    assert [m["band"] for m in plan["point_metas"]] == [
        band for band in ("Vmax", "V70", "V50", "V30", "Vmin") for _pct in range(8)
    ]
    assert all(str(m["file"]).startswith("ConvEff_") for m in plan["point_metas"])
    from utils.conversion_efficiency import stop_time_for_measure, stop_time_for_segment

    stops = [
        row[4].get("textEdit_StopTime")
        for row in plan["commands"]
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict)
    ]
    assert stops
    assert stops[-1] == stop_time_for_segment(3 * 600)
    assert stops[-1] != stop_time_for_measure(plan["measure_01s_total"])
    dc = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC1" and row[2]]
    stc = [cmd for cmd in dc if cmd.startswith("BLUESIGHT:STC")]
    assert len(stc) == 41
    assert len(set(stc)) == 40
    assert dc.count("OUTP ON") == 1
    assert "OUTP OFF" in dc
    ok, msg = validate_dc_cmds_for_brand("Bluesight", dc)
    assert ok, msg
    ac = [str(row[2]) for row in plan["commands"] if row and row[0] == "AC" and row[2]]
    assert "OUTP ON" in ac
    assert "OUTP OFF" in ac
    dwells = [
        row for row in plan["commands"]
        if row and row[0] == "AC" and row[1] == "query" and str(row[3] or "").startswith("CONV_SEG|")
    ]
    assert all(row[6] == 3 * 600 for row in dwells)
    assert not any(
        row and len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START"
        for row in plan["commands"]
    )
    assert len(dwells) == 40
    assert [row[3] for row in dwells[:8]] == [
        "CONV_SEG|Vmax|%g" % pct for pct in SOP_POWER_ORDER
    ]
    assert dwells[8][3] == "CONV_SEG|V70|5"
    assert dwells[-1][3] == "CONV_SEG|Vmin|100"
    assert not any(
        str(row[3] or "").startswith("CONV_SEG|")
        for row in plan["commands"]
        if row and row not in dwells
    )
    ui.staticMpptPanel.tableWidget_StaticPower.item(0, 3).setText("1")
    edited = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight"},
    )
    assert edited["ok"], edited.get("error")
    assert edited["measure_01s_total"] == 35 * 3 * 600 + 5 * 1 * 600
    dialog.close()


def _chroma_iv_tables(vmp, imp, voc, isc, pf, _dc_num):
    """转换效率给致茂的 128 点表在测试里缩成 40 点，仍够触发长表日志。"""
    try:
        scale = float(str(pf).strip().rstrip("%")) / 100.0
        vmp_f = float(vmp)
        imp_f = float(imp) * scale
        voc_f = float(voc)
        isc_f = float(isc) * scale
    except (TypeError, ValueError):
        return "1"
    if min(vmp_f, imp_f, voc_f, isc_f) <= 0 or imp_f >= isc_f or vmp_f >= voc_f:
        return "1"
    currents = ["%.3f" % (imp_f + (isc_f - imp_f) * i / 39.0) for i in range(40)]
    voltages = ["%.3f" % (vmp_f + (voc_f - vmp_f) * i / 39.0) for i in range(40)]
    return ["IVC:IT " + ",".join(currents), "IVC:VT " + ",".join(voltages)]


def test_chroma_conversion_plan_sends_iv_tables_not_stc(qapp):
    """已识别为致茂时，转换效率发 IV 表，每个工况都重新选曲线。"""
    from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    tips = [label.text() for label in dialog.findChildren(QtWidgets.QLabel)]
    assert any("致茂发 IV 曲线表" in text for text in tips)
    assert "致茂写 IV 表" in ui.staticMpptPanel._hint.text()
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=_chroma_iv_tables,
        per_dc_factor={"0": "Chroma"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Chroma"},
    )
    assert plan["ok"], plan.get("error")
    dc = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC1" and row[2]]
    ivc_it = [cmd for cmd in dc if cmd.startswith("IVC:IT")]
    ivc_vt = [cmd for cmd in dc if cmd.startswith("IVC:VT")]
    select = [cmd for cmd in dc if "IVCurve:SELect" in cmd]
    assert len(ivc_it) == 41
    assert len(ivc_vt) == 41
    assert len(select) == 41
    # 启机和第一工况都会切 TABLE；后面各点沿用，不再重复发模式。
    assert dc.count("OUTP:MODE TABLE") == 2
    last_mode = max(i for i, cmd in enumerate(dc) if cmd == "OUTP:MODE TABLE")
    assert "OUTP:MODE TABLE" not in dc[last_mode + 1 :]
    assert not any(cmd.startswith("BLUESIGHT:STC") for cmd in dc)
    assert dc.count("OUTP ON") == 1
    assert "OUTP OFF" in dc
    ok, msg = validate_dc_cmds_for_brand("Chroma", dc)
    assert ok, msg
    for index, cmd in enumerate(dc):
        if cmd.startswith("IVC:IT"):
            later = dc[index : index + 4]
            assert any(item.startswith("IVC:VT") for item in later)
            assert any("IVCurve:SELect" in item for item in later)
    dialog.close()


def test_unidentified_dc_blocks_conversion_chroma_fallback(qapp):
    """厂家没识别时，转换效率不能按致茂 IV 表静默下发。"""
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: "3",
        per_dc_factor={"0": ""},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": ""},
    )
    assert plan["ok"] is False
    assert "厂家" in str(plan.get("error") or "")
    assert not any(
        row and str(row[2]).startswith("IVC:")
        for row in (plan.get("commands") or [])
    )
    dialog.close()


def test_mixed_chroma_and_bluesight_keep_each_brand(qapp):
    """同一轮转换效率里，致茂和蓝点各走自己的曲线命令。"""
    from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui.checkBox_S1_DC2.setChecked(True)

    def _iv(vmp, imp, voc, isc, pf, dc_num):
        if str(dc_num) == "0":
            return _chroma_iv_tables(vmp, imp, voc, isc, pf, dc_num)
        return ["BLUESIGHT:STC 1 600 0.85"]

    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=_iv,
        per_dc_factor={"0": "Chroma", "1": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Chroma", "1": "Bluesight"},
    )
    assert plan["ok"], plan.get("error")
    dc1 = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC1" and row[2]]
    dc2 = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC2" and row[2]]
    assert any(cmd.startswith("IVC:IT") for cmd in dc1)
    assert not any(cmd.startswith("BLUESIGHT:STC") for cmd in dc1)
    assert any(cmd.startswith("BLUESIGHT:STC") for cmd in dc2)
    assert not any(cmd.startswith("IVC:") for cmd in dc2)
    ok1, msg1 = validate_dc_cmds_for_brand("Chroma", dc1)
    ok2, msg2 = validate_dc_cmds_for_brand("Bluesight", dc2)
    assert ok1, msg1
    assert ok2, msg2
    dialog.close()


def _itech_iv(vmp, imp, voc, isc, pf, _dc_num):
    scale = float(str(pf).strip().rstrip("%")) / 100.0
    return [
        "SOL:USER:VOC %s" % voc,
        "SOL:USER:IMP %s" % (float(imp) * scale),
        "SOL:USER:VMP %s" % vmp,
        "SOL:USER:ISC %s" % (float(isc) * scale),
    ]


def _keysight_iv(vmp, imp, voc, isc, pf, _dc_num):
    scale = float(str(pf).strip().rstrip("%")) / 100.0
    currents = ["%.3f" % ((float(imp) * scale) * (1.0 - i / 39.0)) for i in range(40)]
    voltages = ["%.3f" % (float(vmp) + (float(voc) - float(vmp)) * i / 39.0) for i in range(40)]
    return [
        "SAS:TABL1:VOLT " + ",".join(voltages),
        "SAS:TABL1:CURR " + ",".join(currents),
    ]


def test_itech_conversion_plan_sends_sol_user_and_activates(qapp):
    """已识别为爱科时，转换效率先切用户曲线，每个工况写 SOL:USER 后再 SOL 1。"""
    from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    tips = [label.text() for label in dialog.findChildren(QtWidgets.QLabel)]
    assert any("爱科发 SOL:USER" in text for text in tips)
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=_itech_iv,
        per_dc_factor={"0": "Itech"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Itech"},
    )
    assert plan["ok"], plan.get("error")
    dc = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC1" and row[2]]
    # 启机和第一工况都会进用户曲线模式；后面各点沿用，只重写 SOL:USER 再 SOL 1。
    assert dc.count("SOL 0") == 2
    assert dc.count("SOL 1") == 41
    last_mode = max(i for i, cmd in enumerate(dc) if cmd == "SOL 0")
    assert "SOL 0" not in dc[last_mode + 1 :]
    assert sum(1 for cmd in dc if cmd.startswith("SOL:USER:VMP")) == 41
    assert not any(cmd.startswith("IVC:") or cmd.startswith("BLUESIGHT:") for cmd in dc)
    ok, msg = validate_dc_cmds_for_brand("Itech", dc)
    assert ok, msg
    first_vmp = next(i for i, cmd in enumerate(dc) if cmd.startswith("SOL:USER:VMP"))
    assert dc[first_vmp + 2] == "SOL 1" or "SOL 1" in dc[first_vmp : first_vmp + 4]
    dialog.close()


def test_keysight_conversion_plan_sends_sas_tables_and_activates(qapp):
    """已识别为是德时，转换效率写 SAS 表，每个工况都再激活表格。"""
    from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    tips = [label.text() for label in dialog.findChildren(QtWidgets.QLabel)]
    assert any("是德发 SAS 表" in text for text in tips)
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=_keysight_iv,
        per_dc_factor={"0": "Keysight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict={"checkBox_SetEta1": "1"},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Keysight"},
    )
    assert plan["ok"], plan.get("error")
    dc = [str(row[2]) for row in plan["commands"] if row and row[0] == "DC1" and row[2]]
    assert dc.count("SAS:MODE TABL") == 2
    assert sum(1 for cmd in dc if cmd.startswith("SAS:TABL1:VOLT")) == 41
    assert sum(1 for cmd in dc if cmd.startswith("SAS:TABL1:CURR")) == 41
    assert dc.count("SAS:TABL:ACT 1") == 41
    assert not any(cmd.startswith("IVC:") or cmd.startswith("BLUESIGHT:") for cmd in dc)
    ok, msg = validate_dc_cmds_for_brand("Keysight", dc)
    assert ok, msg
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


def test_middle_voltage_boxes_fill_from_min_and_max(qapp):
    """最小、最大一改，中间三档立刻显示出算出来的电压。"""
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    panel = ui.staticMpptPanel
    assert panel.textEdit_Conv_V70.text() == "675"
    assert panel.textEdit_Conv_V50.text() == "625"
    assert panel.textEdit_Conv_V30.text() == "575"
    panel.textEdit_Static_vmin.setText("600")
    panel.textEdit_Static_vmax.setText("750")
    assert panel.textEdit_Conv_V70.text() == "705"
    assert panel.textEdit_Conv_V50.text() == "675"
    assert panel.textEdit_Conv_V30.text() == "645"
    dialog.close()


def test_middle_voltages_come_from_min_and_max():
    from utils.conversion_efficiency import conversion_voltage_points

    points = {item["band"]: item["vmp"] for item in conversion_voltage_points(500, 900)}
    assert points == {"Vmax": 900, "V70": 780, "V50": 700, "V30": 620, "Vmin": 500}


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
    ui.checkBox_ConvM1_Dc2.setChecked(True)
    ui.textEdit_ConvFileName.setPlainText("MyEff")
    ui.textEdit_ConvSavePath.setPlainText(r"D:\EnergyTest\conv")
    ui.checkBox_ConvAutoRange.setChecked(True)
    ui._wtStacked.widget(0).findChild(
        QtWidgets.QComboBox, "comboBox_ReplaceRate"
    ).setCurrentText("100ms")
    ui._convDcStack.widget(2).findChild(
        QtWidgets.QComboBox, "comboBox_ReplaceRate"
    ).setCurrentText("1s")
    write_conversion_eff_csv(str(path), ui)
    assert read_conversion_eff_csv(str(path), other) == ""
    assert other.checkBox_ConvAutoRange.isChecked() is True
    assert other.checkBox_ConvM1_Dc2.isChecked() is True
    assert other.textEdit_ConvFileName.toPlainText() == "MyEff"
    assert other.textEdit_ConvSavePath.toPlainText() == r"D:\EnergyTest\conv"
    assert other._wtStacked.widget(0).findChild(
        QtWidgets.QComboBox, "comboBox_ReplaceRate"
    ).currentText() == "100ms"
    assert other._convDcStack.widget(2).findChild(
        QtWidgets.QComboBox, "comboBox_ReplaceRate"
    ).currentText() == "1s"
    ui._wtStacked.widget(0).findChild(QtWidgets.QCheckBox, "checkBox_SetP").setChecked(True)
    ui._wtStacked.widget(0).findChild(QtWidgets.QCheckBox, "checkBox_SetElement1").setChecked(True)
    ui._wtStacked.widget(0).findChild(QtWidgets.QCheckBox, "checkBox_SetSigma").setChecked(True)
    ui._convDcStack.widget(2).findChild(QtWidgets.QCheckBox, "checkBox_SetElement6").setChecked(True)
    write_conversion_eff_csv(str(path), ui)
    assert read_conversion_eff_csv(str(path), other) == ""
    restored_ac = other._wtStacked.widget(0)
    restored_dc = other._convDcStack.widget(2)
    assert restored_ac.findChild(QtWidgets.QCheckBox, "checkBox_SetP").isChecked()
    assert restored_ac.findChild(QtWidgets.QCheckBox, "checkBox_SetElement1").isChecked()
    assert restored_ac.findChild(QtWidgets.QCheckBox, "checkBox_SetSigma").isChecked()
    assert restored_ac.findChild(QtWidgets.QCheckBox, "checkBox_SetElement2").isChecked() is True
    assert restored_dc.findChild(QtWidgets.QCheckBox, "checkBox_SetElement6").isChecked()
    assert restored_dc.findChild(QtWidgets.QCheckBox, "checkBox_SetP").isChecked() is False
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

    功率计只生成一份配置：两台有功按勾选来，更新率按各台下拉框，按功率段分文件。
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
    ui.staticMpptPanel.textEdit_Conv_FF.setText("0.80")
    for band in ("Vmin", "V70", "V50", "V30"):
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
    for number in (1, 2, 3):
        getattr(ui, "checkBox_ConvM1_Dc%d" % number).setChecked(True)
    for number in range(1, 7):
        getattr(ui, "checkBox_ConvM2_Ac%d" % number).setChecked(True)
    ac_page = ui._wtStacked.widget(0)
    dc_page = ui._convDcStack.widget(2)
    for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetElement2", "checkBox_SetElement3"):
        ac_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    for name in ["checkBox_SetP"] + ["checkBox_SetElement%d" % i for i in range(1, 7)]:
        dc_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    page = _PageWidgetFinder(ac_page)
    ac_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    ui.checkBox_ConvAutoRange.setChecked(True)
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
    segment_at = next(
        index for index, row in enumerate(plan["commands"])
        if row and str(row[3] if len(row) > 3 else "").startswith("CONV_SEG|")
    )
    assert str(plan["commands"][segment_at - 1][2]).startswith("BLUESIGHT:STC")
    assert plan["commands"][segment_at][6] == 3 * 600
    first_point_stc = [
        index for index, row in enumerate(plan["commands"])
        if row and str(row[0]).startswith("DC") and str(row[2]).startswith("BLUESIGHT:STC") and index < segment_at
    ]
    assert len(first_point_stc) >= 6
    assert plan["file_names"][0] == "ConvEff_Vmax_P5"
    assert plan["file_names"][-1] == "ConvEff_Vmax_P100"
    assert len(plan["file_names"]) == 8
    assert plan["wt_continuous"] is False
    assert [m["pn_pct"] for m in plan["point_metas"]] == list(SOP_POWER_ORDER)
    configs = [row[4] for row in plan["commands"] if row and row[0] == "Upper_WT_Config"]
    assert len(configs) == 1
    pair = configs[0]["wt_pair"]
    meters = {meter["slot"]: meter for meter in pair["meters"]}
    assert meters["wt2"]["ac_elements"] == [1, 2, 3, 4, 5, 6]
    assert meters["wt2"]["items"] == ["P,%d" % i for i in range(1, 7)]
    assert meters["wt2"]["rate"] == "100ms"
    assert meters["wt1"]["dc_elements"] == [1, 2, 3]
    assert meters["wt1"]["rate"] == "100ms"
    assert meters["wt1"]["items"] == ["P,1,TOTAL", "P,2,TOTAL", "P,3,TOTAL"]
    assert pair["auto_range"] is True
    assert "rate" not in pair
    assert configs[0]["textEdit_FileNameList"] == ",".join(plan["file_names"])
    from utils.conversion_efficiency import stop_time_for_segment

    assert configs[0]["textEdit_StopTime"] == stop_time_for_segment(3 * 600)
    assert configs[0]["textEdit_StopTime"] != "00:05:00"
    assert configs[0]["textEdit_SavePath"]
    assert configs[0]["wt_acquire_mode"] == "scpi"
    assert page.comboBox_ReplaceRate.currentText() == "100ms"

    full = bluesight_stc_from_iv(
        ui.textEdit_BS_Vmax_Vmp.toPlainText(),
        ui.textEdit_BS_Vmax_Imp.toPlainText(),
        ui.textEdit_BS_Vmax_Voc.toPlainText(),
        ui.textEdit_BS_Vmax_Isc.toPlainText(),
        "100",
        ff="0.80",
    )
    light = bluesight_stc_from_iv(
        ui.textEdit_BS_Vmax_Vmp.toPlainText(),
        ui.textEdit_BS_Vmax_Imp.toPlainText(),
        ui.textEdit_BS_Vmax_Voc.toPlainText(),
        ui.textEdit_BS_Vmax_Isc.toPlainText(),
        "5",
        ff="0.80",
    )
    assert full is not None and light is not None
    ff_token = ui.textEdit_BS_FF.toPlainText().strip()
    full_cmd = "BLUESIGHT:STC %s %s %s" % (full[0], full[1], ff_token)
    light_cmd = "BLUESIGHT:STC %s %s %s" % (light[0], light[1], ff_token)
    assert full_cmd != light_cmd

    def stc_of(device):
        return [
            str(row[2]) for row in plan["commands"]
            if row and row[0] == device and str(row[2]).startswith("BLUESIGHT:STC")
        ]

    dc1, dc2, dc3 = stc_of("DC1"), stc_of("DC2"), stc_of("DC3")
    assert dc1 == dc2 == dc3
    assert len(dc1) == 9
    assert dc1[0] == light_cmd
    assert full_cmd in dc1
    assert dc1.count(light_cmd) == 2
    assert dc1.count(full_cmd) == 1
    for device, cmds in (("DC1", dc1), ("DC2", dc2), ("DC3", dc3)):
        ok, msg = validate_dc_cmds_for_brand("Bluesight", [
            str(row[2]) for row in plan["commands"] if row and row[0] == device and row[2]
        ])
        assert ok, msg
        assert cmds
    dialog.close()


def test_sigma_stays_on_the_meter_that_checked_it(qapp):
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui._apply_meter_idn("ac", "YOKOGAWA,WT3000,1,1.0")
    ui._apply_meter_idn("dc", "YOKOGAWA,WT1806E,1,1.0")
    ui.checkBox_ConvM1_Ac1.setChecked(True)
    ui.checkBox_ConvM2_Dc1.setChecked(True)
    ac_page = ui._wtStacked.widget(0)
    dc_page = ui._convDcStack.widget(2)
    for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetSigma"):
        ac_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    for name in ("checkBox_SetP", "checkBox_SetElement1"):
        dc_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    from utils.wt_pair_efficiency import pair_spec_from_ui

    pair = pair_spec_from_ui(ui)
    meters = {meter["slot"]: meter for meter in pair["meters"]}
    assert "P,SIGMA,TOTAL" in meters["wt1"]["items"]
    assert meters["wt1"]["ac_elements"] == [1]
    assert all("SIGMA" not in item for item in meters["wt2"]["items"])
    assert meters["wt2"]["dc_elements"] == [1]
    dialog.close()


def _execute_like_run_project(commands):
    """跟执行器同一条规则：够两路才并行，带停留的行留在批外面，下一条等这批最慢的一路。"""
    import threading
    import time

    from utils.dc_channels import parse_dc_token
    from utils.dc_parallel_batch import run_dc_write_groups, take_parallel_dc_writes

    events = []
    index = 0
    clock = 0.0
    step = 0.01
    while index < len(commands):
        batch = take_parallel_dc_writes(commands[index:])
        if batch is not None:
            groups, count = batch
            base = clock
            local = {}
            lock = threading.Lock()

            def write_one(channel, command, _base=base):
                with lock:
                    start = local.get(channel, _base)
                time.sleep(step)
                with lock:
                    local[channel] = start + step
                    events.append(
                        {
                            "kind": "dc",
                            "ch": channel,
                            "cmd": command,
                            "t0": start,
                            "t1": start + step,
                        }
                    )
                return True

            run_dc_write_groups(groups, write_one)
            clock = max(local.values()) if local else clock
            index += count
            continue
        row = commands[index]
        wait = 0.0
        for slot in (6, 8, 9):
            if slot < len(row) and str(row[slot] or "").strip().lstrip("-").isdigit():
                wait = max(wait, int(float(row[slot])) * 0.1)
        marker = str(row[6]).strip().upper() if len(row) > 6 else ""
        if marker in ("ASYNC_START", "WAIT_END"):
            wait = 0.0
        channel = parse_dc_token(row[0]) if row else 0
        events.append(
            {
                "kind": "dc" if channel else str(row[0] if row else ""),
                "ch": channel,
                "cmd": str(row[2] if row and len(row) > 2 else ""),
                "marker": marker,
                "t0": clock,
                "t1": clock + wait,
            }
        )
        clock += wait
        index += 1
    return events


def test_three_dc_and_two_meters_wait_for_the_slowest_channel(qapp):
    """三路直流同一工步一起写，停留和功率计触发都在三路都写完之后。"""
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.Open_Save_ThaiWT3000_Config import WT3000E_params_config
    from utils.Open_Save_ThaiXieBoDianLiu import _PageWidgetFinder
    from utils.static_mppt_commands import make_static_mppt_iv_resolver

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    for number in (1, 2, 3):
        getattr(ui, "checkBox_S1_DC%d" % number).setChecked(True)
    for band in ("Vmin", "V70", "V50", "V30"):
        for number in (1, 2, 3):
            getattr(ui, "checkBox_S1_DC%d_%s" % (number, band)).setChecked(False)
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: ["BLUESIGHT:STC 0 0 0"],
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    ui._apply_meter_idn("ac", "YOKOGAWA,WT3000,1,1.0")
    ui._apply_meter_idn("dc", "YOKOGAWA,WT1806E,1,1.0")
    ui.checkBox_ConvM1_Ac1.setChecked(True)
    ui.checkBox_ConvM2_Dc1.setChecked(True)
    ac_page = ui._wtStacked.widget(0)
    dc_page = ui._convDcStack.widget(2)
    for name in ("checkBox_SetP", "checkBox_SetElement1"):
        ac_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
        dc_page.findChild(QtWidgets.QCheckBox, name).setChecked(True)
    ac_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    plan = build_conversion_efficiency_plan(
        ui,
        wt_config_dict=WT3000E_params_config(_PageWidgetFinder(ac_page)),
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
    )
    assert plan["ok"], plan.get("error")
    commands = plan["commands"]
    segment_index = next(
        index
        for index, row in enumerate(commands)
        if row and str(row[3] if len(row) > 3 else "").startswith("CONV_SEG|")
    )
    startup = commands[:segment_index]
    gaps = [
        index
        for index, row in enumerate(startup)
        if row and str(row[0]) == "AC" and str(row[8] or "").strip()
    ]
    assert len(gaps) >= 2
    first_stc = [
        index
        for index, row in enumerate(startup)
        if row and str(row[2]).startswith("BLUESIGHT:STC")
    ]
    assert len(first_stc) >= 3
    assert any(first_stc[0] < gap < first_stc[1] for gap in gaps)

    events = _execute_like_run_project(commands)
    segment_at = next(
        event for event in events
        if str(event.get("marker") or "").strip().replace(".", "", 1).isdigit()
        and float(event["marker"]) > 0
    )
    before = [
        event
        for event in events
        if event["kind"] == "dc" and event["t1"] <= segment_at["t0"] + 1e-9
    ]
    shared = [
        event
        for event in before
        if any(
            other["ch"] != event["ch"] and abs(other["t0"] - event["t0"]) < 1e-6
            for other in before
        )
    ]
    assert shared
    batch_start = min(event["t0"] for event in shared)
    batched = [event for event in before if event["t0"] + 1e-9 >= batch_start]
    assert {event["ch"] for event in batched} == {1, 2, 3}
    for channel in (1, 2, 3):
        ordered = [event["cmd"] for event in batched if event["ch"] == channel]
        mode_at = next((index for index, cmd in enumerate(ordered) if cmd.startswith("SYST:MODE")), None)
        stc_at = next((index for index, cmd in enumerate(ordered) if cmd.startswith("BLUESIGHT:STC")), None)
        assert stc_at is not None
        if mode_at is not None:
            assert mode_at < stc_at
    assert segment_at["t0"] + 1e-9 >= max(event["t1"] for event in batched)
    dwell = segment_at
    assert dwell["t0"] + 1e-9 >= max(event["t1"] for event in batched)
    startup_stc = {}
    for event in events:
        if event["kind"] != "dc" or not str(event["cmd"]).startswith("BLUESIGHT:STC"):
            continue
        if event["t0"] >= batch_start:
            continue
        startup_stc.setdefault(event["ch"], event)
    assert set(startup_stc) == {1, 2, 3}
    assert startup_stc[1]["t1"] <= startup_stc[2]["t0"]
    assert startup_stc[2]["t1"] <= startup_stc[3]["t0"]
    dialog.close()


def test_six_dc_and_two_meters_merge_into_one_file(qapp, tmp_path):
    """现场：6 路直流各发同一条曲线。每个功率段一个文件，这一段里两台读数写在一起。"""
    from utils.dc_channels import config_path, set_channel_count
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
    from utils.static_mppt_commands import make_static_mppt_iv_resolver
    from utils.wt_acquire_mode import resolve_csv_path
    from utils.wt_pair_efficiency import (
        build_wired_table,
        pair_connection_problems,
        pair_spec_from_ui,
        write_paired_csv,
    )

    path = config_path()
    existed = path.is_file()
    previous = path.read_text(encoding="utf-8") if existed else None
    set_channel_count(6)
    dialog = QtWidgets.QDialog()
    try:
        ui = Ui_Dialog_thaiconversioneff()
        ui.setupUi(dialog)
        assert [ui.checkBox_S1_DC1, ui.checkBox_S1_DC6]
        ui.pushButton_EnableAllDc.click()
        for number in range(1, 7):
            assert ui.__dict__["checkBox_S1_DC%d" % number].isChecked()
        panel = ui.staticMpptPanel
        panel.textEdit_Static_pmpp_w.setText("7995")
        panel.textEdit_Static_vmin.setText("500")
        panel.textEdit_Static_vnom.setText("650")
        panel.textEdit_Static_vmax.setText("750")
        panel.set_measure_minutes("3")
        ui.textEdit_ConvSavePath.setPlainText(str(tmp_path))
        ui.textEdit_ConvFileName.setPlainText("ConvEff_6DC")
        ui._apply_meter_idn("ac", "YOKOGAWA,WT3000,1,1.0")
        ui._apply_meter_idn("dc", "YOKOGAWA,WT1806E,1,1.0")
        ac_page = ui._wtStacked.widget(0)
        dc_page = ui._convDcStack.widget(2)
        for number in (1, 2, 3):
            ac_page.findChild(QtWidgets.QComboBox, "comboBox_ConvM1_Side%d" % number).setCurrentText("交流")
        for number in range(1, 7):
            dc_page.findChild(QtWidgets.QComboBox, "comboBox_ConvM2_Side%d" % number).setCurrentText("直流")
        qapp.processEvents()
        ac_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
        dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")

        spec = pair_spec_from_ui(ui)
        meters = {meter["slot"]: meter for meter in spec["meters"]}
        assert meters["wt1"]["ac_elements"] == [1, 2, 3]
        assert meters["wt1"]["dc_elements"] == []
        assert meters["wt2"]["ac_elements"] == []
        assert meters["wt2"]["dc_elements"] == [1, 2, 3, 4, 5, 6]
        assert meters["wt2"]["items"] == ["P,%d" % i for i in range(1, 7)]
        assert meters["wt1"]["rate"] == "100ms"
        assert meters["wt2"]["rate"] == "100ms"

        class _Connected:
            connected = True

        assert pair_connection_problems(spec, {"wt1": _Connected(), "wt2": _Connected()}) == ""

        resolver = make_static_mppt_iv_resolver(
            get_iv_fn=lambda *_args: ["BLUESIGHT:STC 0 0 0"],
            per_dc_factor={str(i): "Bluesight" for i in range(6)},
            command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
        )
        plan = build_conversion_efficiency_plan(
            ui,
            wt_config_dict={"checkBox_SetEta1": "1"},
            str_add_flag="0",
            project_change="0",
            dc_iv_resolver=resolver,
            per_dc_factor={str(i): "Bluesight" for i in range(6)},
        )
        assert plan["ok"], plan.get("error")
        assert len(plan["point_metas"]) == 40
        assert [m["pn_pct"] for m in plan["point_metas"][:8]] == list(SOP_POWER_ORDER)
        assert plan["file_names"][0] == "ConvEff_6DC_Vmax_P5"
        assert plan["file_names"][-1] == "ConvEff_6DC_Vmin_P100"
        assert len(plan["file_names"]) == 40
        assert plan["wt_continuous"] is False
        assert plan["measure_01s_total"] == 40 * 3 * 600
        configs = [
            row[4]
            for row in plan["commands"]
            if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict)
        ]
        assert len(configs) == 1
        assert configs[0]["textEdit_SavePath"] == str(tmp_path)
        assert configs[0]["textEdit_FileNameList"] == ",".join(plan["file_names"])
        from utils.conversion_efficiency import stop_time_for_segment

        stop = configs[0]["textEdit_StopTime"]
        hours, minutes, seconds = [int(part) for part in stop.split(":")]
        stop_sec = hours * 3600 + minutes * 60 + seconds
        assert stop == stop_time_for_segment(3 * 600)
        assert stop_sec < 24 * 3 * 60
        assert stop != "00:05:00"
        csv_path = resolve_csv_path(configs[0], 0)
        assert csv_path.endswith("ConvEff_6DC_Vmax_P5.csv")
        assert str(tmp_path) in csv_path

        stc = [
            (str(row[0]), str(row[2]))
            for row in plan["commands"]
            if row and str(row[2]).startswith("BLUESIGHT:STC")
        ]
        assert len(stc) == 6 * 41
        by_channel = {}
        for device, cmd in stc:
            by_channel.setdefault(device, []).append(cmd)
        assert set(by_channel) == {"DC%d" % n for n in range(1, 7)}
        assert by_channel["DC1"] == by_channel["DC6"]
        powers = [float(cmd.split()[1]) for cmd in by_channel["DC1"]]
        full = max(powers)
        assert full == pytest.approx(7.995, rel=0.02)
        assert powers[0] == pytest.approx(full * 0.05, rel=0.02)
        assert powers[-1] == pytest.approx(full, rel=1e-6)
        on_count = {}
        off_count = {}
        for row in plan["commands"]:
            if not row or str(row[2]) not in ("OUTP ON", "OUTP OFF"):
                continue
            bucket = on_count if row[2] == "OUTP ON" else off_count
            bucket[str(row[0])] = bucket.get(str(row[0]), 0) + 1
        assert {key: on_count.get(key) for key in ["DC%d" % n for n in range(1, 7)]} == {
            "DC%d" % n: 1 for n in range(1, 7)
        }
        assert on_count.get("AC") == 1
        assert {key: off_count.get(key) for key in ["DC%d" % n for n in range(1, 7)]} == {
            "DC%d" % n: 1 for n in range(1, 7)
        }
        assert off_count.get("AC") == 1

        events = _execute_like_run_project(plan["commands"])
        segment_at = next(
            event for event in events
            if str(event.get("marker") or "").strip().replace(".", "", 1).isdigit()
            and float(event["marker"]) > 0
        )
        first_curve = [
            event
            for event in events
            if str(event.get("cmd", "")).startswith("BLUESIGHT:STC") and event["t1"] <= segment_at["t0"] + 1e-9
        ]
        assert {event["ch"] for event in first_curve} == set(range(1, 7))
        grouped = {}
        for event in events:
            if not str(event.get("cmd", "")).startswith("BLUESIGHT:STC"):
                continue
            grouped.setdefault(round(event["t0"], 6), set()).add(event["ch"])
        alone = [channels for channels in grouped.values() if len(channels) == 1]
        together = [channels for channels in grouped.values() if channels == set(range(1, 7))]
        assert {channel for channels in alone for channel in channels} == set(range(1, 7))
        assert together

        ac_rows = [(index / 10.0, [1000.0, 1000.0, 1000.0]) for index in range(601)]
        dc_rows = [(float(index), [600.0] * 6) for index in range(61)]
        header, table, eta = build_wired_table(
            [
                {
                    "slot": "wt1",
                    "label": "功率计1",
                    "items": meters["wt1"]["items"],
                    "ac_elements": [1, 2, 3],
                    "dc_elements": [],
                    "rows": ac_rows,
                },
                {
                    "slot": "wt2",
                    "label": "功率计2",
                    "items": meters["wt2"]["items"],
                    "ac_elements": [],
                    "dc_elements": [1, 2, 3, 4, 5, 6],
                    "rows": dc_rows,
                },
            ]
        )
        assert header[0] == "Time [s]"
        assert header[-3:] == ["Pac_sum", "Pdc_sum", "Eta"]
        assert any(name.startswith("功率计1_") for name in header)
        assert any(name.startswith("功率计2_") for name in header)
        assert abs(eta - (3000.0 / 3600.0)) / (3000.0 / 3600.0) < 0.02
        saved = write_paired_csv(csv_path, header, table)
        assert saved == csv_path
        lines = [
            line
            for line in tmp_path.joinpath("ConvEff_6DC_Vmax_P5.csv").read_text(encoding="utf-8-sig").splitlines()
            if line.strip()
        ]
        assert len(lines) == 1 + len(table)
        assert list(tmp_path.glob("*.csv")) == [tmp_path / "ConvEff_6DC_Vmax_P5.csv"]
    finally:
        dialog.close()
        if previous is None:
            if path.is_file():
                path.unlink()
        else:
            path.write_text(previous, encoding="utf-8")


def test_handoff_writes_panel_voltage_and_meter_items(qapp):
    """IOT 追加时，电压功率写进第③步，功率计测量项写进当前型号页。"""
    from utils.blockly_experiments.conversioneff import plan_rows
    from utils.iot_ui_handoff import apply_widget_values
    from utils.wt_pair_efficiency import pair_spec_from_ui

    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    widgets = {
        "radioButton_ConvOneMeter": True,
        "radioButton_ConvTwoMeters": False,
        "checkBox_S1_DC1": True,
        "checkBox_S1_DC2": False,
        "checkBox_ConvM1_Ac1": True,
        "checkBox_ConvM1_Dc2": True,
        "checkBox_SetP": True,
        "checkBox_SetWP": True,
        "checkBox_SetElement1": True,
        "checkBox_SetElement2": True,
        "comboBox_ReplaceRate": "100ms",
        "textEdit_Static_vmin": "480",
        "textEdit_Static_vmax": "720",
        "textEdit_Static_pmpp_w": "6000",
    }
    missing = apply_widget_values(ui, widgets)
    assert "textEdit_Static_vmin" not in missing
    assert ui.staticMpptPanel.textEdit_Static_vmin.text() == "480"
    assert ui.staticMpptPanel.textEdit_Static_vmax.text() == "720"
    assert ui.staticMpptPanel.textEdit_Static_pmpp_w.text() == "6000"
    spec = pair_spec_from_ui(ui)
    meter = spec["meters"][0]
    assert meter["ac_elements"] == [1]
    assert meter["dc_elements"] == [2]
    assert "P,1,TOTAL" in meter["items"]
    assert "WH,2" in meter["items"]
    assert meter["rate"] == "100ms"

    rows, _notes, errors = plan_rows(
        [],
        None,
        {"widgets": widgets, "test_type": "conversioneff"},
    )
    assert not errors, errors
    pair = None
    for row in rows:
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict):
            pair = row[4].get("wt_pair")
            break
    assert pair is not None
    planned = pair["meters"][0]
    assert planned["items"], planned
    assert "WH,1" in planned["items"] or "WP,1" in planned["items"]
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
