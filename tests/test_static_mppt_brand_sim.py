# -*- coding: utf-8 -*-
"""静态 MPPT 离屏模拟：CGC/GF035 五档电压 × 七个功率点 × 3 分钟，把蓝电和致茂命令跑完。

对照以前实验里已经踩过的点：
- 致茂每次改 IVC 后必须再发 IVCurve:SELect，否则输出口停在上一档
- 蓝电每个电压、每个功率都要写新的 BLUESIGHT:STC，不能沿用第一点的电压和功率
- 5% 功率只缩电流，Imp/Isc 仍须能生成曲线
- 命令不能混进另一家的语句
- 连续录波停止时间要盖住 24 个点
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import QApplication, QDialog

from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
from utils.dc_iv_curve import sas_iv_table
from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
from utils.static_mppt_commands import (
    build_static_mppt_bluesight_plan,
    make_static_mppt_iv_resolver,
)

COMMAND_LIST = {brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()}
PN = (100.0, 75.0, 50.0, 30.0, 25.0, 20.0, 10.0, 5.0)
BANDS = {
    "Vmin": (500.0, 650.0),
    "Vnom": (650.0, 800.0),
    "Vmax": (750.0, 900.0),
}


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _make_dialog(qapp, *, dc2=False):
    from dialogs.Dialog_thaistaticmppttest import Ui_Dialog_thaistaticmppttest

    ui = Ui_Dialog_thaistaticmppttest()
    dialog = QDialog()
    ui.setupUi(dialog)
    ui.checkBox_S1_DC2.setChecked(dc2)
    return ui, dialog


def _chroma_iv(trace, *, limit_a=40.0):
    def iv(vmp, imp, voc, isc, pf, dc_num):
        f_pf = float(pf)
        if 0 < f_pf <= 1:
            f_pf *= 100.0
        scale = f_pf / 100.0
        f_vmp = float(vmp)
        f_imp = float(imp) * scale
        f_voc = float(voc)
        f_isc = float(isc) * scale
        if min(f_vmp, f_imp, f_voc, f_isc) <= 0:
            return "1"
        if f_imp >= f_isc or f_vmp >= f_voc:
            return "1"
        if f_imp / f_isc >= 0.999 or f_vmp / f_voc >= 0.999:
            return "1"
        if limit_a <= f_isc:
            return "2"
        currents, voltages = sas_iv_table(f_vmp, f_imp, f_voc, f_isc, 128)
        if float(voltages[0]) > 5.0 or float(voltages[-1]) > f_voc * 1.2:
            return "1"
        trace.append((f_vmp, f_voc, f_imp, f_isc))
        return ["IVC:IT " + ",".join(currents), "IVC:VT " + ",".join(voltages)]

    return iv


def _plan_channels(ui, brand, channels, get_iv):
    factors = {str(n - 1): brand for n in channels}
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=get_iv,
        per_dc_factor=factors,
        command_list_dc=COMMAND_LIST,
    )
    return build_static_mppt_bluesight_plan(
        ui,
        wt_config_dict={"textEdit_FileNameList": ""},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor=factors,
    )


def _check_channels(ui, channels):
    for n in range(1, 17):
        box = getattr(ui, "checkBox_S1_DC%d" % n, None)
        if box is None:
            continue
        box.setChecked(n in channels)


def _plan(ui, brand, get_iv, *, dc2=False):
    factors = {"0": brand}
    if dc2:
        factors["1"] = brand
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=get_iv,
        per_dc_factor=factors,
        command_list_dc=COMMAND_LIST,
    )
    return build_static_mppt_bluesight_plan(
        ui,
        wt_config_dict={"textEdit_FileNameList": ""},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor=factors,
    )


def _dc_cmds(plan, device):
    return [str(row[2]) for row in plan["commands"] if row and row[0] == device and row[2]]


def test_eight_dc_sources_each_get_a_curve(qapp, monkeypatch, tmp_path):
    cfg = tmp_path / "dc_channels.json"
    cfg.write_text('{"channels": [1, 2, 3, 4, 5, 6, 7, 8]}\n', encoding="utf-8")
    monkeypatch.setattr("utils.dc_channels._CONFIG", cfg)
    ui, _dialog = _make_dialog(qapp)
    for n in range(1, 9):
        box = getattr(ui, "checkBox_S1_DC%d" % n)
        box.setChecked(True)
        assert getattr(ui, "checkBox_S1_DC%d_Vnom" % n).isChecked()
    factors = {str(i): "Bluesight" for i in range(8)}
    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_a: ["BLUESIGHT:STC 1 111 0.8"],
        per_dc_factor=factors,
        command_list_dc=COMMAND_LIST,
    )
    plan = build_static_mppt_bluesight_plan(
        ui,
        wt_config_dict={"textEdit_FileNameList": ""},
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor=factors,
    )
    assert plan["ok"], plan.get("error")
    for n in range(1, 9):
        stc = [c for c in _dc_cmds(plan, "DC%d" % n) if c.startswith("BLUESIGHT:STC")]
        assert len(stc) == 36, n


def _home_ui():
    from PyQt5 import QtWidgets

    from components.extra_dc_pages import install_extra_dc_pages

    ui = QtWidgets.QWidget()
    ui.stackedWidget = QtWidgets.QStackedWidget()
    ui.stackedWidget.addWidget(QtWidgets.QWidget())
    host = QtWidgets.QWidget()
    ui._menu_host = host
    lay = QtWidgets.QVBoxLayout(host)
    ui._dev_menu_layout = lay
    anchor = QtWidgets.QPushButton("DL850")
    anchor._nav_base_style = ""
    lay.addWidget(anchor)
    ui._dl850_nav_item = anchor
    ui.make_nav_item = lambda text, page_index, key=None: QtWidgets.QPushButton(text)
    ui.set_nav_active_by_key = lambda key: None
    install_extra_dc_pages(ui)
    return ui


def test_dc1_card_does_not_list_later_sources(qapp, monkeypatch, tmp_path):
    """直流电源5～8 只出现在自己的卡片里，不能克隆进直流电源1。"""
    import re

    from PyQt5 import QtWidgets

    from components.dc_channel_rows import ensure_dc_channels, refresh_known_uis
    from utils.dc_channels import set_channel_count

    cfg = tmp_path / "dc_channels.json"
    cfg.write_text('{"channels": [1, 2, 3, 4]}\n', encoding="utf-8")
    monkeypatch.setattr("utils.dc_channels._CONFIG", cfg)
    static, dialog = _make_dialog(qapp)
    ensure_dc_channels(static)
    stray = QtWidgets.QCheckBox("直流电源5")
    stray.setObjectName("checkBox_S1_DC5")
    combo = QtWidgets.QComboBox()
    combo.setObjectName("comboBox_S1_DC5_PORT")
    dc1_grid = static._static_dc_groups[1].layout()
    dc1_grid.addWidget(stray, 9, 0)
    dc1_grid.addWidget(combo, 9, 2)
    setattr(static, "checkBox_S1_DC5", stray)
    set_channel_count(8)
    refresh_known_uis()
    static.sync_dc_source_panels()

    names = []
    for i in range(dc1_grid.count()):
        widget = dc1_grid.itemAt(i).widget()
        if widget is not None:
            names.append(widget.objectName() or "")
    for n in range(2, 9):
        assert not any(re.search(r"DC%d(?!\d)" % n, name) for name in names), names
    box = static.checkBox_S1_DC5
    assert box is not stray
    assert box.parentWidget() is static._static_dc_groups[5]
    assert not box.isChecked()
    assert dialog is not None


def test_select_count_then_whole_static_plan(qapp, monkeypatch, tmp_path):
    """首页先选 8 台，再改成只勾其中几台、再改成 6 台，整段命令跟着变。"""
    cfg = tmp_path / "dc_channels.json"
    cfg.write_text('{"channels": [1, 2, 3, 4]}\n', encoding="utf-8")
    monkeypatch.setattr("utils.dc_channels._CONFIG", cfg)
    static, _dialog = _make_dialog(qapp)
    from components.dc_channel_rows import ensure_dc_channels
    from components.extra_dc_pages import apply_dc_source_count

    ensure_dc_channels(static)
    home = _home_ui()
    assert apply_dc_source_count(home, 8) == 8
    for n in range(5, 9):
        assert getattr(home, "pushButton_ConnectEQUDC%d" % n, None) is not None
        assert getattr(static, "checkBox_S1_DC%d_Vmin" % n).isChecked()
        assert not getattr(static, "checkBox_S1_DC%d" % n).isChecked()

    _check_channels(static, set(range(1, 9)))
    bluesight = _plan_channels(
        static, "Bluesight", range(1, 9), lambda *_a: ["BLUESIGHT:STC 1 111 0.8"]
    )
    assert bluesight["ok"], bluesight.get("error")
    assert len(bluesight["point_metas"]) == 35
    assert bluesight["dwell_01s"] == 1800
    dwells = [
        row for row in bluesight["commands"]
        if row[2] == "*IDN?" and row[9] == 1800
    ]
    assert len(dwells) == 35
    for n in range(1, 9):
        cmds = _dc_cmds(bluesight, "DC%d" % n)
        stc = [c for c in cmds if c.startswith("BLUESIGHT:STC")]
        assert len(stc) == 36, n
        assert "111" not in " ".join(stc)
        assert cmds.count("OUTP ON") == 1
        assert "OUTP OFF" in cmds
        ok, msg = validate_dc_cmds_for_brand("Bluesight", cmds)
        assert ok, msg
        assert not any(c.startswith("IVC:") or "SELect" in c for c in cmds)
    assert _dc_cmds(bluesight, "DC1") == _dc_cmds(bluesight, "DC8")

    _check_channels(static, {2, 5, 8})
    picked = _plan_channels(
        static, "Bluesight", range(1, 9), lambda *_a: ["BLUESIGHT:STC 1 111 0.8"]
    )
    assert picked["ok"], picked.get("error")
    for n in (2, 5, 8):
        assert any(c.startswith("BLUESIGHT:STC") for c in _dc_cmds(picked, "DC%d" % n))
    for n in (1, 3, 4, 6, 7):
        assert _dc_cmds(picked, "DC%d" % n) == []

    _check_channels(static, set(range(1, 9)))
    chroma = _plan_channels(static, "Chroma", range(1, 9), _chroma_iv([]))
    assert chroma["ok"], chroma.get("error")
    for n in range(1, 9):
        cmds = _dc_cmds(chroma, "DC%d" % n)
        ivc = [i for i, c in enumerate(cmds) if c.startswith("IVC:IT")]
        assert len(ivc) == 36, n
        for i, idx in enumerate(ivc):
            nxt = ivc[i + 1] if i + 1 < len(ivc) else len(cmds)
            assert any("SELect" in c for c in cmds[idx:nxt])
        ok, msg = validate_dc_cmds_for_brand("Chroma", cmds)
        assert ok, msg
        assert not any("BLUESIGHT" in c for c in cmds)

    assert apply_dc_source_count(home, 6) == 6
    assert not static.checkBox_S1_DC7.isChecked()
    assert not static.checkBox_S1_DC8.isChecked()
    assert not static._static_dc_groups[7].isVisible()
    assert not static._static_dc_groups[8].isVisible()
    after = _plan_channels(
        static, "Bluesight", range(1, 9), lambda *_a: ["BLUESIGHT:STC 1 111 0.8"]
    )
    assert after["ok"], after.get("error")
    for n in range(1, 7):
        assert any(c.startswith("BLUESIGHT:STC") for c in _dc_cmds(after, "DC%d" % n))
    assert _dc_cmds(after, "DC7") == []
    assert _dc_cmds(after, "DC8") == []
    assert 7 not in home._extra_dc_pages
    assert 8 not in home._extra_dc_pages


def test_dialog_defaults_match_en50530(qapp):
    ui, _dialog = _make_dialog(qapp)
    assert ui.radio_Mode_Bluesight.isChecked()
    for band in ("Vmin", "Vnom", "Vmax"):
        assert getattr(ui, "checkBox_S1_DC1_%s" % band).isChecked()
    assert not ui.checkBox_S1_DC1_Vdc1.isChecked()
    for name in ("100", "75", "50", "30", "20", "10", "5"):
        assert getattr(ui, "checkBox_S2_Pn_%s" % name).isChecked()
    assert not ui.checkBox_S2_Pn_25.isChecked()
    assert ui._step_labels[3].isHidden()
    assert ui.textEdit_S3_PER_M.toPlainText() == "3"
    assert ui.textEdit_S3_TOTAL_H.toPlainText() == "9"
    assert ui.textEdit_S3_TOTAL_M.toPlainText() == "0"
    assert ui.comboBox_S1_Vdc_Count.currentText() == "3"


def test_bluesight_each_voltage_and_power_writes_new_stc(qapp):
    ui, _dialog = _make_dialog(qapp)

    def frozen(*_args):
        return ["BLUESIGHT:STC 1 111 0.8"]

    plan = _plan(ui, "Bluesight", frozen)
    assert plan["ok"], plan.get("error")
    assert plan["point_metas"]
    assert len(plan["point_metas"]) == 35
    assert plan["dwell_01s"] == 1800
    assert plan["wt_is_checked"] == "0"
    assert not any(row and row[0] == "Upper_WT_Config" for row in plan["commands"])
    assert len(plan["file_names"]) == 35
    assert [m["band"] for m in plan["point_metas"][:7]] == ["Max"] * 7
    assert [m["pn_pct"] for m in plan["point_metas"][:7]] == [5.0, 10.0, 20.0, 30.0, 50.0, 75.0, 100.0]

    cmds = _dc_cmds(plan, "DC1")
    stc = [c for c in cmds if c.startswith("BLUESIGHT:STC")]
    assert not any(c.startswith("IVC:") or "SELect" in c for c in cmds)
    ok, msg = validate_dc_cmds_for_brand("Bluesight", cmds)
    assert ok, msg
    # 启机第一个功率点，再把 5 档 × 7 个功率各写一次
    assert len(stc) == 36
    parsed = []
    for line in stc:
        _tag, pmpp, umpp, _ff = line.split()
        parsed.append((round(float(pmpp), 5), round(float(umpp), 1)))
    assert parsed[0] == parsed[1]
    expect = []
    for meta in plan["point_metas"]:
        expect.append((round(float(meta["p_w"]) / 1000.0, 5), round(float(meta["vmp"]), 1)))
    assert parsed[1:] == expect
    assert all(float(line.split()[3]) == pytest.approx(0.8) for line in stc)
    assert "111" not in " ".join(stc)
    stop_sec = int(round(35 * plan["dwell_01s"] / 10.0 + 90))
    assert stop_sec == 35 * 180 + 90


def test_chroma_reselects_curve_at_every_power(qapp):
    ui, _dialog = _make_dialog(qapp)
    trace = []
    plan = _plan(ui, "Chroma", _chroma_iv(trace))
    assert plan["ok"], plan.get("error")
    assert len(plan["point_metas"]) == 35
    cmds = _dc_cmds(plan, "DC1")
    ok, msg = validate_dc_cmds_for_brand("Chroma", cmds)
    assert ok, msg
    assert not any("BLUESIGHT" in c or c.startswith("SOL") for c in cmds)
    ivc = [i for i, c in enumerate(cmds) if c.startswith("IVC:IT")]
    assert len(ivc) == 36
    assert cmds.count("IVCurve:SELect 1") >= len(ivc)
    for n, idx in enumerate(ivc):
        nxt = ivc[n + 1] if n + 1 < len(ivc) else len(cmds)
        assert any("SELect" in c for c in cmds[idx:nxt]), cmds[idx:nxt]
    vocs = []
    for line in cmds:
        if not line.startswith("IVC:VT"):
            continue
        vocs.append(float(line.split(",")[-1]))
    # 启机与第一个点相同，都是 Umppmax 的 5%。同一档 100% 在第 7 个功率点。
    assert vocs[0] == pytest.approx(vocs[1])
    assert vocs[7] != pytest.approx(vocs[8])
    isc = [item[3] for item in trace]
    assert isc[0] == pytest.approx(isc[1])
    assert isc[7] == pytest.approx(isc[1] * 20.0, rel=1e-3)


def test_default_bluesight_screen_can_finish_without_path_boxes(qapp):
    """操作员看到的默认页：路径框锁住，五档电压和七个功率点能排完。"""
    ui, _dialog = _make_dialog(qapp)
    assert ui.radio_Mode_Bluesight.isChecked()
    for name in (
        "textEdit_S2_Vmin_PATH",
        "textEdit_S2_Vnom_PATH",
        "textEdit_S2_Vmax_PATH",
        "textEdit_S2_Vdc1_PATH",
        "textEdit_S2_Vdc2_PATH",
        "textEdit_S2_Vdc3_PATH",
    ):
        box = getattr(ui, name)
        assert not box.isEnabled()
        assert box.toPlainText().strip() == ""

    plan = _plan(ui, "Bluesight", lambda *_a: ["BLUESIGHT:STC 1 111 0.8"])
    assert plan["ok"], plan.get("error")
    assert not any(row and row[3] == "file_path" for row in plan["commands"])
    assert len(plan["point_metas"]) == 35
    assert plan["dwell_01s"] == 1800
    assert [m["band"] for m in plan["point_metas"][:7]] == ["Max"] * 7

    dwells = [
        row for row in plan["commands"]
        if row and row[0] == "AC" and row[1] == "query" and row[9] == 1800
    ]
    assert len(dwells) == 35
    stc = [c for c in _dc_cmds(plan, "DC1") if c.startswith("BLUESIGHT:STC")]
    assert len(stc) == 36
    assert len(set(stc)) == 35
    assert stc[0] == stc[1]
    assert any(row and row[0] == "DC1" and row[2] == "OUTP OFF" for row in plan["commands"])
    assert any(row and row[0] == "AC" and row[2] == "OUTP OFF" for row in plan["commands"])
    run_min = 5 + 35 * 3
    assert run_min < 9 * 60

    blocked = _plan(ui, "", lambda *_a: ["BLUESIGHT:STC 1 111 0.8"])
    assert not blocked["ok"]
    assert "厂家" in (blocked.get("error") or "")


def test_two_channels_keep_their_own_curves(qapp):
    ui, _dialog = _make_dialog(qapp, dc2=True)
    plan = _plan(ui, "Chroma", _chroma_iv([]), dc2=True)
    assert plan["ok"], plan.get("error")
    for device in ("DC1", "DC2"):
        cmds = _dc_cmds(plan, device)
        ivc = [i for i, c in enumerate(cmds) if c.startswith("IVC:IT")]
        assert len(ivc) == 36
        for n, idx in enumerate(ivc):
            nxt = ivc[n + 1] if n + 1 < len(ivc) else len(cmds)
            assert any("SELect" in c for c in cmds[idx:nxt])
    bluesight = _plan(ui, "Bluesight", lambda *_a: ["BLUESIGHT:STC 1 111 0.8"], dc2=True)
    assert bluesight["ok"], bluesight.get("error")
    assert len(_dc_cmds(bluesight, "DC2")) > 0
    assert len([c for c in _dc_cmds(bluesight, "DC2") if c.startswith("BLUESIGHT:STC")]) == 36


def test_gf035_chain_is_one_page_and_complete(qapp):
    """GF035 只有一页。命令按交流开机、曲线、等待、测量 3 分钟、关机排完，不带功率计。"""
    ui, _dialog = _make_dialog(qapp)
    panel = ui.staticMpptPanel
    assert ui._step_labels[2].text().startswith("③ GF035")
    assert ui._step_labels[3].isHidden()
    assert panel.en50530_active()
    assert not panel._en_page.isHidden()
    from PyQt5.QtWidgets import QLabel

    title = panel.findChild(QLabel, "label_MpptParamTitle")
    assert title is not None and title.text() == "测试参数设置"
    assert not title.isHidden()
    assert not panel.textEdit_MpptUmax.isHidden()
    assert not panel.textEdit_MpptReport.isHidden()
    assert panel.textEdit_MpptPoint.text() == "180"
    assert panel.textEdit_MpptSample.text() == "0.1"
    assert panel.textEdit_MpptWait.text() == "150"
    headers = [
        panel.tableWidget_MpptMatrix.horizontalHeaderItem(col).text()
        for col in range(panel.tableWidget_MpptMatrix.columnCount())
    ]
    assert "25%" not in headers
    assert headers[2:9] == ["5%", "10%", "20%", "30%", "50%", "75%", "100%"]
    points = panel.schedule_points()
    assert len(points) == 35
    assert panel.tableWidget_MpptResult.rowCount() == 35
    labels = []
    for point in points:
        if point["label"] not in labels:
            labels.append(point["label"])
    assert labels == ["Max", "Min+0.7ΔU", "Min+0.5ΔU", "Min+0.3ΔU", "Min"]

    plan = _plan(ui, "Bluesight", lambda *_a: ["BLUESIGHT:STC 1 111 0.8"])
    assert plan["ok"], plan.get("error")
    assert plan["wt_is_checked"] == "0"
    assert not any(row and row[0] == "Upper_WT_Config" for row in plan["commands"])
    seq = [
        (row[0], str(row[2]), row[9])
        for row in plan["commands"]
        if row and row[0] in ("AC", "DC1")
    ]
    first_stc = next(i for i, item in enumerate(seq) if item[1].startswith("BLUESIGHT:STC"))
    assert any(item[0] == "AC" and item[1] == "OUTP ON" for item in seq[:first_stc])
    on_at = next(i for i, item in enumerate(seq) if item[0] == "DC1" and item[1] == "OUTP ON")
    assert on_at > first_stc
    cycles = 0
    rest = seq[on_at + 1 :]
    for index, item in enumerate(rest):
        if not item[1].startswith("BLUESIGHT:STC"):
            continue
        window = rest[index + 1 : index + 6]
        wait_at = next(pos for pos, step in enumerate(window) if step[2] == 1500)
        measure_at = next(pos for pos, step in enumerate(window) if step[2] == 1800)
        assert wait_at < measure_at
        cycles += 1
    assert cycles == 35
    assert any(item[0] == "DC1" and item[1] == "OUTP OFF" for item in seq)
    assert any(item[0] == "AC" and item[1] == "OUTP OFF" for item in seq)

    from utils.en50530_static_mppt import report_rows

    header, rows = report_rows(points, panel.selected_measures())
    assert len(rows) == 35
    eta_at = header.index("MPPT效率")
    assert all(row[eta_at] == "" for row in rows)

    from dialogs.Dialog_thaiconversioneff import Ui_Dialog_thaiconversioneff

    conversion = Ui_Dialog_thaiconversioneff()
    conversion_dialog = QDialog()
    conversion.setupUi(conversion_dialog)
    assert conversion._step_labels[3].isHidden()
    assert conversion._step_labels[4].text() == "④ 关机"
    assert not conversion.staticMpptPanel.en50530_active()
    assert conversion.staticMpptPanel._en_page.isHidden()
