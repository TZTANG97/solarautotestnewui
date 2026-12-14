# -*- coding: utf-8 -*-
"""选中应力标准后，对话框默认被整表替换。"""
from utils.iot_reconnect_standard import (
    apply_reconnect_standard_to_widgets,
    list_reconnect_standard_options,
)
from utils.iot_ovuf_standard import apply_ovuf_standard_to_widgets


def test_reconnect_combo_offers_stress_standards():
    ids = [row["id"] for row in list_reconnect_standard_options()]
    assert "it_cei016" in ids
    assert "th_mea230" in ids
    assert ids.index("thai") < ids.index("it_cei016")


def test_cei016_reconnect_replaces_points_and_clears_the_fifth():
    current = apply_reconnect_standard_to_widgets({}, "thai", force=True)
    assert current["checkBox_S7"] is True
    replaced = apply_reconnect_standard_to_widgets(current, "it_cei016", force=True)
    assert replaced["solarStandard"] == "it_cei016"
    assert replaced["textEdit_S3_AC_VOLT"] == "204.7"
    assert replaced["textEdit_S3_TIME"] == "30"
    assert replaced["textEdit_S6_TIME"] == "600"
    assert replaced["checkBox_S7"] is False


def test_mea_ovuf_keeps_voltage_and_frequency_in_their_slots():
    widgets = apply_ovuf_standard_to_widgets({}, "th_mea230", force=True)
    scan = widgets["OVUF_SCAN_LIST_JSON"]
    assert [row["volt_end"] for row in scan["3"]] == ["241", "312"]
    assert [row["volt_end"] for row in scan["4"]] == ["199", "114"]
    assert [row["freq_end"] for row in scan["5"]] == ["52.1"]
    assert [row["freq_end"] for row in scan["6"]] == ["46.9"]
    assert all(row["freq_start"] == row["freq_end"] == "50" for row in scan["3"])
    assert widgets["checkBox_S7"] is False
    assert widgets["checkBox_S8"] is False
    assert widgets["textEdit_ovuf_grid_wait"] == "5"
    assert widgets["_ovufDwellSec"] == "5"


def test_pea_ovuf_does_not_put_voltage_on_frequency_slots():
    widgets = apply_ovuf_standard_to_widgets({}, "th_pea2026", force=True)
    scan = widgets["OVUF_SCAN_LIST_JSON"]
    assert [row["volt_end"] for row in scan["3"]] == ["264", "286"]
    assert [row["volt_end"] for row in scan["4"]] == ["176", "110", "88"]
    assert scan["5"] == []
    assert scan["6"] == []
    assert widgets["checkBox_S5"] is False
    assert widgets["checkBox_S6"] is False
    assert widgets["textEdit_S1_AC_VOLT"] == "220"
    assert widgets["textEdit_ovuf_grid_wait"] == "5"
