# -*- coding: utf-8 -*-
from utils.en50530_static_mppt import active_levels, level_vmp, point_power_w, report_rows


def test_five_voltage_levels_and_nbt_keeps_three():
    assert [item[0] for item in active_levels(False)] == ["Max", "U07", "U05", "U03", "Min"]
    assert [item[0] for item in active_levels(True)] == ["Max", "U05", "Min"]
    assert level_vmp(950, 1480, 1.0) == 1480
    assert level_vmp(950, 1480, 0.0) == 950
    assert level_vmp(950, 1480, 0.7) == 950 + 0.7 * (1480 - 950)
    assert point_power_w(78000, 10, 1000) == 7800
    assert point_power_w(78000, 100, 500) == 39000


def test_report_keeps_setpoints_and_leaves_efficiency_blank():
    header, rows = report_rows(
        [{"label": "Umppmax", "percent": 5, "vmp": 1480, "imp": 2.5, "p_w": 3700, "pn_pct": 5}],
        ["Umpp", "Impp", "Pmpp", "Eta"],
    )
    assert header[:5] == ["电压档", "功率%", "Umpp", "Impp", "Pmpp"]
    assert rows[0][0] == "Umppmax"
    assert rows[0][2] == "1480.000"
    assert rows[0][-2] == ""
    assert rows[0][-1] == "0%"


def test_bad_report_path_does_not_raise(tmp_path):
    from utils.en50530_static_mppt import try_write_report

    blocker = tmp_path / "not-a-folder"
    blocker.write_text("x", encoding="utf-8")
    reason = try_write_report(str(blocker / "report.csv"), {}, [], ["Umpp"])
    assert reason.startswith("报告没有写入")
