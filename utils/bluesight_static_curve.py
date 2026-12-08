"""蓝电静态 MPPT 曲线：由 Pmpp、Umpp、填充因子得到 IV，并标出最大功率点。

ηMPPT 用直流源自己的曲线：实取能量 / (Pmpp × 时间)。这里只生成曲线和理论 MPP，
不读功率计。
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple


def normalize_fill_factor(ff: float) -> float:
    """0.80 与 80 都收成 0~1 之间的填充因子。"""

    fill = float(ff)
    if fill > 1.0 and fill <= 100.0:
        fill = fill / 100.0
    if not (0.0 < fill < 1.0):
        raise ValueError("填充因子必须在 0~1 之间")
    return fill


def endpoints_from_pmpp(umpp_v: float, pmpp_kw: float, ff: float) -> dict:
    """Umpp、Pmpp(kW)、FF → Vmp/Imp/Voc/Isc。

    Imp = Pmpp / Umpp。Voc、Isc 按同一比例拆开，使 Vmp×Imp/(Voc×Isc) 等于填入的填充因子。
    """

    umpp = float(umpp_v)
    pmpp_w = float(pmpp_kw) * 1000.0
    fill = normalize_fill_factor(ff)
    if umpp <= 0 or pmpp_w <= 0:
        raise ValueError("Umpp、Pmpp 必须大于 0")
    imp = pmpp_w / umpp
    root = math.sqrt(fill)
    voc = umpp / root
    isc = imp / root
    return {"vmp": umpp, "imp": imp, "voc": voc, "isc": isc, "ff": fill}


def iv_samples(
    vmp: float,
    imp: float,
    voc: float,
    isc: float,
    *,
    count: int = 80,
) -> Tuple[List[float], List[float]]:
    """单二极管近似，曲线经过 (Vmp, Imp)，两端是 (0, Isc) 与 (Voc, 0)。"""

    try:
        vmp_f = float(vmp)
        imp_f = float(imp)
        voc_f = float(voc)
        isc_f = float(isc)
    except (TypeError, ValueError):
        return [], []
    if min(vmp_f, imp_f, voc_f, isc_f) <= 0 or vmp_f >= voc_f or imp_f >= isc_f:
        return [], []
    ratio = 1.0 - imp_f / isc_f
    if ratio <= 0:
        return [], []
    try:
        c2 = (vmp_f / voc_f - 1.0) / math.log(ratio)
    except (ValueError, ZeroDivisionError):
        return [], []
    if c2 <= 0:
        return [], []
    c1 = ratio * math.exp(-vmp_f / (c2 * voc_f))
    volts: List[float] = []
    amps: List[float] = []
    steps = max(8, int(count))
    for index in range(steps + 1):
        voltage = voc_f * index / steps
        current = isc_f * (1.0 - c1 * (math.exp(voltage / (c2 * voc_f)) - 1.0))
        if current < 0 or index == steps:
            current = 0.0
        volts.append(voltage)
        amps.append(current)
    return volts, amps


def scale_for_percent(
    imp: float, isc: float, percent: float
) -> Tuple[float, float]:
    """功率百分比只缩放电流，电压点不动。与静态计划里缩放 Imp/Isc 一致。"""

    scale = float(percent) / 100.0
    if scale <= 0:
        scale = 1.0
    return float(imp) * scale, float(isc) * scale


def nearest_current(volts: Sequence[float], amps: Sequence[float], voltage: float) -> float:
    if not volts or len(volts) != len(amps):
        return 0.0
    best = min(range(len(volts)), key=lambda i: abs(volts[i] - voltage))
    return float(amps[best])
