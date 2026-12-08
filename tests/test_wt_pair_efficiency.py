# -*- coding: utf-8 -*-
from utils.wt_pair_efficiency import (
    auto_range_commands,
    build_paired_table,
    clamp_elements,
    efficiency_from_sums,
    integration_start_commands,
    model_name_from_idn,
    power_tokens,
)


def test_model_comes_from_idn_and_blank_stays_blank():
    assert model_name_from_idn("YOKOGAWA,WT1806E,1,1.0") == "WT1806E"
    assert model_name_from_idn("YOKOGAWA,WT3004E,1,1.0") == "WT3000"
    assert model_name_from_idn("YOKOGAWA,WT5000,1,1.0") == "WT5000"
    assert model_name_from_idn("") == ""
    assert model_name_from_idn("CHROMA,62000") == ""


def test_checked_items_keep_voltage_out_of_the_power_sum():
    ac_rows = [(0.0, [10, 230, 20])]
    dc_rows = [(0.0, [40])]
    header, rows, eta = build_paired_table(
        ac_rows,
        dc_rows,
        3,
        1,
        ac_items=["P,1,TOTAL", "U,1,TOTAL", "P,2,TOTAL"],
        dc_items=["P,1"],
    )
    assert header[1:4] == ["AC_P,1,TOTAL", "AC_U,1,TOTAL", "AC_P,2,TOTAL"]
    assert rows[0][-3] == "30"
    assert rows[0][-2] == "40"
    assert eta == 30 / 40


def test_auto_range_uses_checked_elements_and_integration_is_before_measure():
    assert auto_range_commands("WT3000", ["P,1,TOTAL", "U,1,TOTAL", "P,3,TOTAL"]) == [
        ":VOLTAGE:RANGE:ELEMENT1 AUTO",
        ":CURRENT:RANGE:ELEMENT1 AUTO",
        ":VOLTAGE:RANGE:ELEMENT3 AUTO",
        ":CURRENT:RANGE:ELEMENT3 AUTO",
    ]
    assert auto_range_commands("WT1806E", ["P,2"]) == [
        ":INPUT:VOLTAGE:RANGE:ELEMENT2 AUTO",
        ":INPUT:CURRENT:RANGE:ELEMENT2 AUTO",
    ]
    assert integration_start_commands() == [":INTEGRATE:RESET", ":INTEGRATE:START"]


def test_power_tokens_follow_the_model():
    assert power_tokens("WT3000", 3) == ["P,1,TOTAL", "P,2,TOTAL", "P,3,TOTAL"]
    assert power_tokens("WT1806E", 6) == ["P,%d" % i for i in range(1, 7)]
    assert power_tokens("WT5000", 7) == ["P,%d" % i for i in range(1, 8)]
    assert clamp_elements("WT3000", 6, 6) == 4
    assert power_tokens("WT1800", 6)[-1] == "P,6"


def test_efficiency_is_the_ratio_of_averages():
    assert efficiency_from_sums([10, 30], [20, 20]) == 1.0
    assert efficiency_from_sums([9, 11], [20, 20]) == 0.5
    assert efficiency_from_sums([], [1]) is None
    assert efficiency_from_sums([1], [0, 0]) is None


def test_csv_splices_ac_on_the_left_and_repeats_eta():
    ac_rows = [(0.0, [1, 2, 3]), (0.25, [3, 3, 3])]
    dc_rows = [(0.0, [2, 2, 2, 2, 2, 2]), (0.25, [4, 4, 4, 4, 4, 4])]
    header, rows, eta = build_paired_table(ac_rows, dc_rows, 3, 6)
    assert header[:4] == ["Time [s]", "AC_P1", "AC_P2", "AC_P3"]
    assert header[4] == "DC_P1"
    assert header[-3:] == ["Pac_sum", "Pdc_sum", "Eta"]
    assert rows[0][1:4] == ["1", "2", "3"]
    assert rows[0][4] == "2"
    assert rows[0][-3] == "6"
    assert rows[1][-2] == "24"
    assert eta == 7.5 / 18.0
    assert rows[0][-1] == rows[1][-1]
