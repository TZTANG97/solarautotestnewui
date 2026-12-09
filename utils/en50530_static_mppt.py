# -*- coding: utf-8 -*-
"""CGC/GF035：2013 静态 MPPT。

ΔU = Umppmax - Umppmin。
电压档是 Max、Min+0.7ΔU、Min+0.5ΔU、Min+0.3ΔU、Min。
功率点是 5%、10%、20%、30%、50%、75%、100%，没有 25%。
功率按额定 Pdc、功率百分比和辐照度（1000 W/m² 为额定）计算。
每个点测量 3 分钟。温度和采样周期只写进报告，曲线命令里没有对应寄存器。
每个功率点的 ηMPPT 要等回读，这里不编数。
"""
from __future__ import annotations

import csv
import os
from typing import Dict, List, Mapping, Optional, Sequence

LEVELS = (
    ("Max", "Max", 1.0),
    ("U07", "Min+0.7ΔU", 0.7),
    ("U05", "Min+0.5ΔU", 0.5),
    ("U03", "Min+0.3ΔU", 0.3),
    ("Min", "Min", 0.0),
)
NBT_LEVELS = ("Min", "U05", "Max")
PERCENTS = (5.0, 10.0, 20.0, 30.0, 50.0, 75.0, 100.0)
MEASURES = (
    ("Umpp", "Umpp"),
    ("Impp", "Impp"),
    ("Pmpp", "Pmpp"),
    ("U", "电压"),
    ("I", "电流"),
    ("P", "功率"),
    ("Eta", "MPPT效率"),
)


def level_vmp(umin: float, umax: float, ratio: float) -> float:
    return float(umin) + float(ratio) * (float(umax) - float(umin))


def active_levels(nbt: bool) -> Sequence[tuple]:
    if not nbt:
        return LEVELS
    allowed = set(NBT_LEVELS)
    return tuple(item for item in LEVELS if item[0] in allowed)


def point_power_w(pdc_w: float, percent: float, irradiance: float) -> float:
    sun = float(irradiance) / 1000.0 if float(irradiance) > 0 else 0.0
    return float(pdc_w) * float(percent) / 100.0 * sun


def report_rows(points: Sequence[Mapping], measures: Sequence[str]) -> tuple:
    """设定值写入 Umpp / Impp / Pmpp。电压、电流、功率、效率留空，等回读。"""
    chosen = [key for key in measures if key in {item[0] for item in MEASURES}]
    titles = {key: title for key, title in MEASURES}
    header = ["电压档", "功率%"] + [titles[key] for key in chosen] + ["进度"]
    rows: List[List[str]] = []
    for point in points:
        values = {
            "Umpp": "%.3f" % float(point["vmp"]),
            "Impp": "%.6g" % float(point["imp"]),
            "Pmpp": "%.6g" % (float(point["p_w"]) / 1000.0),
            "U": "",
            "I": "",
            "P": "",
            "Eta": "",
        }
        rows.append(
            [str(point.get("label") or point.get("band")), "%g" % float(point.get("percent", point.get("pn_pct")))]
            + [values[key] for key in chosen]
            + ["0%"]
        )
    return header, rows


def try_write_report(path: str, info: Mapping, points: Sequence[Mapping], measures: Sequence[str]) -> str:
    """空字符串表示写好了。目录无效时返回原因，不把开测命令挡掉。"""
    try:
        write_report(path, info, points, measures)
    except OSError as exc:
        return "报告没有写入：%s" % exc
    return ""


def write_report(path: str, info: Mapping, points: Sequence[Mapping], measures: Sequence[str]) -> str:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    header, rows = report_rows(points, measures)
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Umppmax_V", info.get("umax", "")])
        writer.writerow(["Umppmin_V", info.get("umin", "")])
        writer.writerow(["Pdc_kW", info.get("pdc_kw", "")])
        writer.writerow(["irradiance_W_m2", info.get("irradiance", "")])
        writer.writerow(["temperature_C", info.get("temperature", "")])
        writer.writerow(["material", info.get("material", "")])
        writer.writerow(["wait_s", info.get("wait_s", "")])
        writer.writerow(["point_s", info.get("point_s", "")])
        writer.writerow(["sample_s", info.get("sample_s", "")])
        writer.writerow(["nbt32004", info.get("nbt", "")])
        writer.writerow([])
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)
    return path
