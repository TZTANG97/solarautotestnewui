# -*- coding: utf-8 -*-
from utils.live_measure_chart import (
    format_clock,
    format_tick,
    group_series,
    indices_between,
    range_stats,
    short_label,
    y_range,
)
from utils.live_measure_read import DEW_LIVE_GROUPS


def test_group_series_by_quantity():
    names = [
        "U,1,TOTAL",
        "I,1,TOTAL",
        "P,SIGMA,TOTAL",
        "LAMBDA,1,TOTAL",
        "FU,1",
        "AI 1/U1",
        "AI 1/I1",
        "P_t@POWER/0",
        "Q_fund@POWER/0",
        "PF@POWER/0",
        "F@POWER/0",
    ]
    groups = dict(group_series(names))
    assert "U,1,TOTAL" in groups["电压 U"]
    assert "AI 1/U1" in groups["电压 U"]
    assert "I,1,TOTAL" in groups["电流 I"]
    assert "AI 1/I1" in groups["电流 I"]
    assert "P,SIGMA,TOTAL" in groups["功率 P/S/Q"]
    assert "P_t@POWER/0" in groups["功率 P/S/Q"]
    assert "Q_fund@POWER/0" in groups["功率 P/S/Q"]
    assert "LAMBDA,1,TOTAL" in groups["功率因数 / 相位"]
    assert "PF@POWER/0" in groups["功率因数 / 相位"]
    assert "FU,1" in groups["频率"]
    assert "F@POWER/0" in groups["频率"]


def test_two_meter_names_stay_on_the_same_axis():
    names = ["URMS,1|功率计1", "URMS,1|功率计2", "P,4|功率计2"]
    groups = dict(group_series(names))
    assert names[0] in groups["电压 U"]
    assert names[1] in groups["电压 U"]
    assert names[2] in groups["功率 P/S/Q"]
    assert short_label(names[0]) == "URMS1 · 功率计1"
    assert short_label(names[1]) == "URMS1 · 功率计2"
    assert short_label("U,1,TOTAL") == "U1"


def test_short_label_and_y_range():
    assert short_label("U,1,TOTAL") == "U1"
    assert short_label("U,SIGMA,TOTAL") == "UΣ"
    assert short_label("AI 1/U1") == "U1"
    assert short_label("P_t@POWER/0") == "P_t"
    assert short_label("PF@POWER/0") == "PF"
    low, high = y_range([229.0, 231.0])
    assert low < 229.0
    assert high > 231.0
    assert "e" not in format_tick(1984).lower()


def test_indices_between_uses_time_not_shifting_slots():
    times = [100.0, 100.4, 100.8, 101.2]
    assert indices_between(times, 100.4, 100.8) == (1, 2)
    assert indices_between(times, 90.0, 99.0) is None
    assert format_clock(100.46).count(":") == 2


def test_range_stats_average_of_dragged_window():
    series = {"U1_tRMS": [230.0, 232.0, float("nan"), 234.0], "I1_tRMS": [8.0, 10.0]}
    rows = {row["name"]: row for row in range_stats(series, 0, 2)}
    assert rows["U1_tRMS"]["avg"] == 231.0
    assert rows["U1_tRMS"]["min"] == 230.0
    assert rows["U1_tRMS"]["max"] == 232.0
    assert rows["I1_tRMS"]["n"] == 2.0


def test_dewetron_catalog_includes_common_power_items():
    names = [name for _title, rows in DEW_LIVE_GROUPS for name, _checked in rows]
    for required in ("U1_tRMS", "U2_tRMS", "U3_tRMS", "I1_tRMS", "P_t", "Q_t", "S_t", "PF_t", "F_fund"):
        assert required in names
    assert len(names) > 20
    groups = dict(group_series(["U1_tRMS", "P_t", "PF_t", "F_fund", "W_t"]))
    assert "U1_tRMS" in groups["电压 U"]
    assert "P_t" in groups["功率 P/S/Q"]
    assert "PF_t" in groups["功率因数 / 相位"]
    assert "F_fund" in groups["频率"]
    assert "W_t" in groups["电能"]
