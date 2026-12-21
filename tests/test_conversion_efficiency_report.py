# -*- coding: utf-8 -*-
import csv
from pathlib import Path

from openpyxl import load_workbook

from utils.conversion_efficiency_report import (
    discover_point_csvs,
    load_points,
    parse_point_name,
    point_metrics,
    write_conversion_efficiency_report,
)


def _viewer_header():
    from utils.conversion_efficiency_report import _RAW_HEADER

    return list(_RAW_HEADER)


def _write_viewer_csv(path: Path, *, ac0, ac1, dc_channels, p_dc, hours=0.05, inf_power=False):
    header = _viewer_header()
    rows = []
    steps = 5
    dt = hours * 3600.0 / (steps - 1)
    for index in range(steps):
        frac = index / (steps - 1)
        row = [""] * len(header)
        row[0] = index + 1
        row[header.index("Time [s]")] = "%.3f" % (index * dt)
        ac = ac0 + (ac1 - ac0) * frac
        row[header.index("WT1:WP-1")] = ac / 3.0
        row[header.index("WT1:WP-2")] = ac / 3.0
        row[header.index("WT1:WP-3")] = ac / 3.0
        row[header.index("WT1:WP-SIGMA")] = ac
        for number, (start, end) in dc_channels.items():
            energy = start + (end - start) * frac
            row[header.index("WT2:WP-%d" % number)] = energy
            if inf_power:
                row[header.index("WT2:P-%d" % number)] = "inf"
            else:
                row[header.index("WT2:P-%d" % number)] = p_dc[number]
            row[header.index("WT2:Urms-%d" % number)] = 1200 if "Vmax" in path.name else 860
        rows.append(row)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _write_wired_csv(path: Path):
    header = [
        "Abs Time",
        "Time [s]",
        "功率计1_WP,1",
        "功率计1_WP,2",
        "功率计1_WP,3",
        "功率计1_P,1",
        "功率计1_P,2",
        "功率计1_P,3",
        "功率计2_WP,1",
        "功率计2_WP,2",
        "功率计2_P,1",
        "功率计2_P,2",
        "功率计2_URMS,1",
        "功率计2_URMS,2",
    ]
    rows = []
    for index, stamp in enumerate((0.0, 90.0, 180.0)):
        frac = stamp / 180.0
        rows.append(
            [
                "2026/12/18 15:42:46.363",
                "%.3f" % stamp,
                10 + 90 * frac,
                10 + 90 * frac,
                10 + 90 * frac,
                3000,
                3000,
                3000,
                20 + 80 * frac,
                20 + 80 * frac,
                4000,
                4000,
                860,
                860,
            ]
        )
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def test_point_name_reads_band_and_percent():
    assert parse_point_name("ConvEff_Vmax_P5_181053.csv") == ("Vmax", 5.0)
    assert parse_point_name("MyEff_Vmin_P25_090001.csv") == ("Vmin", 25.0)
    assert parse_point_name("notes.csv") is None


def test_report_keeps_formulas_and_wires_every_point(tmp_path):
    dc = {1: (1.0, 51.0), 2: (1.0, 51.0)}
    power = {1: 1000.0, 2: 1000.0}
    # 上一轮的旧文件不能盖住本轮同一点。
    _write_viewer_csv(
        tmp_path / "ConvEff_Vmax_P5_110000.csv",
        ac0=1,
        ac1=2,
        dc_channels=dc,
        p_dc=power,
    )
    _write_viewer_csv(
        tmp_path / "ConvEff_Vmax_P5_120000.csv",
        ac0=10,
        ac1=109,
        dc_channels=dc,
        p_dc=power,
    )
    _write_viewer_csv(
        tmp_path / "ConvEff_Vmin_P100_120000.csv",
        ac0=20,
        ac1=118,
        dc_channels=dc,
        p_dc=power,
    )
    _write_viewer_csv(
        tmp_path / "ConvEff_Vmax_P25_120000.csv",
        ac0=5,
        ac1=104,
        dc_channels=dc,
        p_dc=power,
    )
    found = discover_point_csvs(tmp_path)
    names = {Path(item["path"]).name for item in found}
    assert "ConvEff_Vmax_P5_120000.csv" in names
    assert "ConvEff_Vmax_P5_110000.csv" not in names
    assert len(found) == 3

    target = write_conversion_efficiency_report(tmp_path, umax=1320, umin=860)
    assert target is not None and target.is_file()
    wb = load_workbook(target, data_only=False)
    assert wb.sheetnames[:5] == ["能效加权结果", "静态效率", "转换效率", "原始计算", "原始"]
    assert "原始_Vmax_P5" in wb.sheetnames
    assert "原始_Vmin_P100" in wb.sheetnames
    assert "原始_Vmax_P25" in wb.sheetnames

    weighted = wb["能效加权结果"]
    assert weighted["J4"].value == "=SUM(C4:I4)"
    assert weighted["C8"].value == "=转换效率!D4"
    assert weighted["J8"].value.startswith('=IF(COUNT(C8:I8)<7,"",0.02*C8+')
    assert weighted["L8"].value == "=静态效率!D4"
    assert "0.15*I8*R8" in weighted["K8"].value

    static = wb["静态效率"]
    assert static["B4"].value == 1320
    assert static["B8"].value == 860
    assert static["B5"].value == "=$B$8+0.7*$B$9"
    assert static["B9"].value == '=IF(OR(B4="",B8=""),"",B4-B8)'
    assert "MATCH(\"Vmax|5\"" in static["D4"].value
    assert static["D4"].value.startswith("=IFERROR(INDEX(原始计算!$M$")
    assert static["K4"].value.startswith("=IFERROR(INDEX(原始计算!$M$")  # 25%

    conv = wb["转换效率"]
    assert conv["B4"].value == "=静态效率!B4"
    assert conv["D4"].value.startswith("=IFERROR(INDEX(原始计算!$L$")
    assert conv["G4"].value in ("", None)  # 30% 没测

    calc = wb["原始计算"]
    assert calc["A2"].value == "Vmax|5"
    assert calc["L2"].value == '=IF(K2=0,"",J2/K2*100)'
    assert "PERCENTILE('原始_Vmax_P5'!BM2:BM6,0.95)" in calc["V2"].value
    assert calc["M2"].value.startswith("=MIN(")
    raw = wb["原始_Vmax_P5"]
    assert raw["X1"].value == "WT1:WP-SIGMA"
    assert raw["BM1"].value == "WT2:P-1"
    assert raw["BY1"].value == "WT2:WP-1"
    assert raw.max_row == 6

    points = load_points(found)
    by_key = {(item["band"], item["pct"]): item for item in points}
    metrics = by_key[("Vmax", 5.0)]["metrics"]
    # 交流电量 99，直流两路各 50，转换效率 99%。
    assert metrics["conversion"] == 99.0
    # 理论电量 = 1000 W * 0.05 h = 50 Wh，通道效率 100%，静态效率取最小。
    assert abs(metrics["static"] - 100.0) < 1e-6


def test_wired_csv_and_blank_sigma_still_form_energy(tmp_path):
    _write_wired_csv(tmp_path / "ConvEff_Vmin_P50_153931.csv")
    target = write_conversion_efficiency_report(tmp_path, umax=750, umin=500)
    wb = load_workbook(target, data_only=False)
    raw = wb["原始_Vmin_P50"]
    assert raw["X2"].value == 30  # 10+10+10
    assert raw["BY2"].value == 20
    points = load_points(discover_point_csvs(tmp_path))
    metrics = points[0]["metrics"]
    # 交流 270，直流两路各 80，效率 270/160*100。
    assert abs(metrics["conversion"] - (270.0 / 160.0 * 100.0)) < 1e-6


def test_inf_power_is_rebuilt_from_wp(tmp_path):
    dc = {1: (0.0, 50.0)}
    _write_viewer_csv(
        tmp_path / "ConvEff_V70_P10_101010.csv",
        ac0=0,
        ac1=49,
        dc_channels=dc,
        p_dc={1: 1000.0},
        inf_power=True,
    )
    points = load_points(discover_point_csvs(tmp_path))
    assert points[0]["reconstructed_p"] is True
    metrics = point_metrics(points[0]["recording"])
    assert metrics["conversion"] == 98.0
    assert metrics["static"] is not None
    assert metrics["static"] > 90.0
    target = write_conversion_efficiency_report(tmp_path)
    wb = load_workbook(target, data_only=False)
    assert wb["原始计算"]["O2"].value == "积分反推"
    assert "PERCENTILE" in str(wb["原始计算"]["V2"].value)


def test_truncated_tail_is_not_used_as_the_end_row(tmp_path):
    dc = {1: (0.0, 50.0), 2: (0.0, 50.0)}
    path = tmp_path / "ConvEff_Vmin_P75_120000.csv"
    _write_viewer_csv(
        path,
        ac0=0,
        ac1=98,
        dc_channels=dc,
        p_dc={1: 1000.0, 2: 1000.0},
        hours=65.0 / 3600.0,
    )
    with path.open("a", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", 10, "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", 9, "", "", "", 9])
    points = load_points(discover_point_csvs(tmp_path))
    assert points[0]["last_row"] == 6
    metrics = points[0]["metrics"]
    assert metrics["hours"] is not None and metrics["hours"] < 0.03
    assert metrics["static"] is not None and metrics["static"] > 90
