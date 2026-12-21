# -*- coding: utf-8 -*-
"""实验直流保持自动化对话框原值，不用蓝点曲线换算覆盖。"""
from utils.bluesight_experiment_iv import experiment_dc1_widgets, overlay_experiment_dc1
from utils.status_json_devices import bluesight_iv_fields


def test_four_kw_sas_is_not_one_thousand_amps():
    """4 kW、360 V、填充因子 0.85 的电流是 11.1111 A，不是 1000 A。"""
    iv = bluesight_iv_fields({"mode": "sas", "pmpp_kw": 4.0, "umpp_v": 360.0, "ff": 0.85})
    assert iv["vmp"] == "360"
    assert iv["imp"] == "11.1111"
    assert iv["voc"] == "390.4748"
    assert iv["isc"] == "12.0517"
    dialog = {
        "textEdit_S1_DC1_VOLT": "360",
        "textEdit_S1_DC1_CURR": "11.1111",
        "textEdit_S1_DC1_Voc": "390.4748",
        "textEdit_S1_DC1_Isc": "12.0517",
        "textEdit_S1_DC1_PF": "100",
    }
    assert overlay_experiment_dc1(dialog, iv) == dialog
    assert experiment_dc1_widgets(iv) == {}


def test_sas_curve_is_not_written_into_experiment_fields():
    iv = bluesight_iv_fields({"mode": "sas", "pmpp_kw": 12.5, "umpp_v": 750.0, "ff": 0.8})
    assert experiment_dc1_widgets(iv) == {}


def test_overlay_keeps_dialog_dc_fields():
    iv = bluesight_iv_fields({"mode": "sas", "pmpp_kw": 8.0, "umpp_v": 650.0, "ff": 0.8})
    dialog = {
        "textEdit_S1_DC1_VOLT": "360",
        "textEdit_S1_DC1_CURR": "8",
        "textEdit_S1_DC1_Voc": "420",
        "textEdit_S1_DC1_Isc": "9",
        "textEdit_S1_DC1_PF": "100",
        "textEdit_S1_AC_VOLT": "230",
        "comboBox_Phase": "三相",
    }
    merged = overlay_experiment_dc1(dialog, iv)
    assert merged == dialog


def test_empty_sas_does_not_clear_existing_dc():
    merged = overlay_experiment_dc1(
        {"textEdit_S1_DC1_VOLT": "400"},
        {"vmp": "", "imp": "", "voc": "", "isc": "", "pf": ""},
    )
    assert merged["textEdit_S1_DC1_VOLT"] == "400"
