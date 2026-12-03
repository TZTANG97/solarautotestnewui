# -*- coding: utf-8 -*-
"""动态 MPPT 离屏模拟：致茂 / 蓝电按 EN 50530 默认表把命令生成跑完。

对照以前实验里已经踩过的点：
- 致茂每次改 IVC 后必须再发 IVCurve:SELect，否则输出口停在上一档
- 蓝电每个辐照点都要写新的 BLUESIGHT:STC，不能沿用第一点的 Pmpp
- 低辐照（启停机 10 W/m²）曲线不能把短路端电压放大
- 命令不能混进另一家的语句
- 录波停止时间要盖住整段等待
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import QApplication, QDialog

from utils.dc_brand_cmd_guard import validate_dc_cmds_for_brand
from utils.dc_iv_curve import sas_iv_table
from utils.en50530_dynamic_mppt import estimate_en50530_total_duration_s, validate_en50530_bundle
from utils.guochan_sim_matrix import DC_MODE_PREAMBLE

COMMAND_LIST = {brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()}


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _fill(ui, *, dc2: bool = False):
    ui.checkBox_S1.setChecked(True)
    ui.comboBox_S1_AC.setCurrentText("开启")
    ui.comboBox_S1_AC_2.setCurrentText("三相")
    ui.textEdit_S1_AC_VOLT.setPlainText("230")
    ui.textEdit_S1_AC_VOLT_2.setPlainText("230")
    ui.textEdit_S1_AC_VOLT_3.setPlainText("230")
    ui.textEdit_S1_AC_FR.setPlainText("50")
    for ch in range(1, 5):
        getattr(ui, "checkBox_S1_DC%d" % ch).setChecked(False)
        getattr(ui, "checkBox_S3_DC%d" % ch).setChecked(False)
    ui.checkBox_S1_DC1.setChecked(True)
    ui.comboBox_S1_DC1.setCurrentText("开启")
    ui.textEdit_S1_DC1_VOLT.setPlainText("650")
    ui.textEdit_S1_DC1_CURR.setPlainText("12")
    ui.textEdit_S1_DC1_Voc.setPlainText("720")
    ui.textEdit_S1_DC1_Isc.setPlainText("13")
    ui.textEdit_S1_DC1_PF.setPlainText("100")
    if dc2:
        ui.checkBox_S1_DC2.setChecked(True)
        ui.comboBox_S1_DC2.setCurrentText("开启")
        ui.textEdit_S1_DC2_VOLT.setPlainText("650")
        ui.textEdit_S1_DC2_CURR.setPlainText("12")
        ui.textEdit_S1_DC2_Voc.setPlainText("720")
        ui.textEdit_S1_DC2_Isc.setPlainText("13")
        ui.textEdit_S1_DC2_PF.setPlainText("100")
        ui.checkBox_S3_DC2.setChecked(True)
    ui.checkBox_S2.setChecked(True)
    ui.radioButton_S2_WT1806E.setChecked(True)
    ui.checkBox_S3.setChecked(True)
    ui.checkBox_S3_DC1.setChecked(True)
    ui.checkBox_S_End.setChecked(False)


def _bench_iv(factors, trace, *, limit_a: float = 40.0):
    """按厂家分支，对齐 DCGetIVValueFunction：致茂只回 IVC，蓝电回 STC。"""

    def iv(vmp, imp, voc, isc, pf, dc_num):
        brand = factors.get(str(int(dc_num)), "")
        f_pf = float(pf)
        if 0 < f_pf <= 1:
            f_pf *= 100.0
        scale = f_pf / 100.0
        if brand == "Bluesight":
            pmpp = float(vmp) * float(imp) * scale
            if pmpp <= 0 or float(vmp) <= 0:
                return "1"
            return ["BLUESIGHT:STC %s %s %s" % (pmpp, float(vmp), 0.8)]
        f_vmp, f_imp, f_voc, f_isc = float(vmp), float(imp) * scale, float(voc), float(isc) * scale
        if min(f_vmp, f_imp, f_voc, f_isc) <= 0:
            return "1"
        if f_imp >= f_isc or f_vmp >= f_voc:
            return "1"
        if f_imp / f_isc >= 0.999 or f_vmp / f_voc >= 0.999:
            return "1"
        if limit_a <= f_isc:
            return "2"
        try:
            currents, voltages = sas_iv_table(f_vmp, f_imp, f_voc, f_isc, 128)
        except (ValueError, ZeroDivisionError, OverflowError):
            return "1"
        if float(voltages[0]) > 5.0 or float(voltages[-1]) > f_voc * 1.2:
            return "1"
        trace.append(f_imp)
        return ["IVC:IT " + ",".join(currents), "IVC:VT " + ",".join(voltages)]

    return iv


def _make_ui(qapp, *, dc2: bool = False, bundle=None, tab=None):
    from dialogs.Dialog_thaidynamicmppt import Ui_Dialog_thaidynamicmppt

    ui = Ui_Dialog_thaidynamicmppt()
    dialog = QDialog()
    ui.setupUi(dialog)
    _fill(ui, dc2=dc2)
    if bundle is not None:
        ui.en50530Panel.set_bundle_dict(bundle)
    if tab is not None:
        for index, (tab_id, _label) in enumerate(
            [("10_50", ""), ("30_100", ""), ("startup_shutdown", "")]
        ):
            if tab_id == tab:
                ui.en50530Panel.tabWidget_EN50530.setCurrentIndex(index)
    return ui, dialog


def _short_bundle(tab):
    bounds = {"10_50": 400.0, "30_100": 700.0, "startup_shutdown": 90.0}
    dwell = 30.0 if tab == "startup_shutdown" else 1.0
    slope = 0.1 if tab == "startup_shutdown" else bounds[tab]
    return {
        "active_tab": tab,
        "stc": {
            "initial_setup_s": 1,
            "vmp": 100,
            "pmpp": 600,
            "ff": 0.8,
            "ff_label": "c-Si",
            "irr_stc_wm2": 1000,
        },
        "tabs": {
            "10_50": [],
            "30_100": [],
            "startup_shutdown": [],
            tab: [
                {
                    "enabled": True,
                    "repetitions": 1,
                    "slope_wm2_s": slope,
                    "dwell_up_s": dwell,
                    "dwell_dn_s": dwell,
                }
            ],
        },
        "wt_filename": "DynamicMPPT_SIM",
    }


def _run(ui, brand, trace=None):
    from utils.dynamic_mppt_plan import build_dynamic_mppt_plan

    factors = {"0": brand, "1": brand, "2": brand, "3": brand}
    get_iv = _bench_iv(factors, trace if trace is not None else [])
    return build_dynamic_mppt_plan(
        ui,
        get_iv_fn=get_iv,
        per_dc_factor=factors,
        command_list_dc=COMMAND_LIST,
        wt_config_dict={"textEdit_FileNameList": "", "textEdit_StopTime": "00:00:10"},
        str_add_flag="0",
    )


def _groups(commands):
    groups = []
    current = []
    for row in commands:
        if len(row) != 10:
            raise AssertionError("命令不是 10 列: %r" % (row,))
        if str(row[0]).startswith("DC") and row[1] == "write":
            current.append(str(row[2]))
            continue
        if current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def _assert_brand_groups(groups, brand):
    curves = 0
    for index, group in enumerate(groups, 1):
        ok, message = validate_dc_cmds_for_brand(brand, group)
        assert ok, "第%d组 %s" % (index, message)
        if brand == "Chroma":
            tables = [cmd for cmd in group if cmd.startswith("IVC:IT")]
            if not tables:
                continue
            curves += len(tables)
            text = "\n".join(group).upper()
            assert "IVC:VT" in text
            assert text.count("SELECT") >= len(tables), "第%d组改了 IV 但没重发 SELect" % index
            assert "BLUESIGHT:" not in text
        else:
            stc = [cmd for cmd in group if cmd.startswith("BLUESIGHT:STC")]
            if not stc:
                continue
            curves += len(stc)
            assert not any("IVC:" in cmd for cmd in group)
    assert curves > 0
    return curves


def _pmpp_series(groups):
    values = []
    for group in groups:
        for cmd in group:
            if cmd.startswith("BLUESIGHT:STC"):
                values.append(float(cmd.split()[1]))
                break
    return values


def _profile_from(values, low):
    """启机先在 STC 下发一次，动态段从低辐照开始。"""

    for index, value in enumerate(values):
        if value == pytest.approx(low, rel=1e-3, abs=1e-9):
            return values[index:]
    raise AssertionError("没有进入低辐照 %s，开头是 %s" % (low, values[:4]))


def _assert_up_then_down(values, low, high):
    profile = _profile_from(values, low)
    assert profile[1] > profile[0]
    assert max(profile) == pytest.approx(high, rel=1e-3, abs=1e-6)
    assert profile[-1] == pytest.approx(low, rel=1e-3, abs=1e-9)


@pytest.mark.parametrize("tab", ["30_100", "10_50", "startup_shutdown"])
def test_chroma_short_sequence_completes(qapp, tab):
    ui, _dialog = _make_ui(qapp, bundle=_short_bundle(tab))
    trace = []
    plan = _run(ui, "Chroma", trace)
    assert plan["ok"], plan.get("error")
    groups = _groups(plan["commands"])
    _assert_brand_groups(groups, "Chroma")
    low, high = {
        "30_100": (1.8, 6.0),
        "10_50": (0.6, 3.0),
        "startup_shutdown": (0.06, 0.6),
    }[tab]
    _assert_up_then_down(trace, low, high)
    assert plan["band_duration_01s"] > 0


@pytest.mark.parametrize("tab", ["30_100", "10_50", "startup_shutdown"])
def test_bluesight_short_sequence_completes(qapp, tab):
    ui, _dialog = _make_ui(qapp, bundle=_short_bundle(tab))
    plan = _run(ui, "Bluesight")
    assert plan["ok"], plan.get("error")
    groups = _groups(plan["commands"])
    _assert_brand_groups(groups, "Bluesight")
    low, high = {
        "30_100": (180.0, 600.0),
        "10_50": (60.0, 300.0),
        "startup_shutdown": (6.0, 60.0),
    }[tab]
    _assert_up_then_down(_pmpp_series(groups), low, high)


def test_two_channels_each_brand_updates_every_step(qapp):
    ui, _dialog = _make_ui(qapp, dc2=True, bundle=_short_bundle("30_100"))
    for brand in ("Chroma", "Bluesight"):
        plan = _run(ui, brand)
        assert plan["ok"], "%s %s" % (brand, plan.get("error"))
        groups = _groups(plan["commands"])
        _assert_brand_groups(groups, brand)
        devices = {str(row[0]) for row in plan["commands"] if str(row[0]).startswith("DC")}
        assert devices == {"DC1", "DC2"}


@pytest.mark.parametrize("tab", ["30_100", "10_50", "startup_shutdown"])
@pytest.mark.parametrize("brand", ["Chroma", "Bluesight"])
def test_default_standard_table_runs_to_end(qapp, tab, brand):
    ui, _dialog = _make_ui(qapp, tab=tab)
    plan = _run(ui, brand)
    assert plan["ok"], "%s %s %s" % (brand, tab, plan.get("error"))
    groups = _groups(plan["commands"])
    _assert_brand_groups(groups, brand)
    bundle = validate_en50530_bundle(ui.en50530Panel.get_bundle_dict())
    assert bundle.active_tab == tab
    setups = [m for m in plan["profile_metas"] if m.get("name") == "InitialSetup"]
    assert len(setups) == len(bundle.enabled_rows_for_active_tab())
    expected = estimate_en50530_total_duration_s(bundle)
    actual = plan["band_duration_01s"] / 10.0
    edges = sum(int(r["repetitions"]) * 2 for r in bundle.enabled_rows_for_active_tab())
    assert actual == pytest.approx(expected, abs=edges * 0.51 + 1)
    from utils.Open_Save_ThaiDynamicMPPT import apply_send_wt_metadata

    stop = apply_send_wt_metadata(plan)
    assert stop
    hh, mm, ss = [int(part) for part in stop.split(":")]
    assert hh * 3600 + mm * 60 + ss >= int(actual)
