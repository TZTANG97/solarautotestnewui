# -*- coding: utf-8 -*-
"""数据测量的模拟数据源。按通道名给一帧数，不访问仪器。"""
from __future__ import annotations

import math
from typing import Dict, Iterable, Mapping

# 按通道根名给一个能看的数。勾哪一项，就只出哪一项。
_WT_BASE = {
    "U": (230.0, 1.2),
    "I": (8.5, 0.35),
    "P": (1950.0, 40.0),
    "S": (2100.0, 30.0),
    "Q": (160.0, 12.0),
    "LAMBDA": (0.98, 0.01),
    "FU": (50.0, 0.04),
    "FI": (50.0, 0.05),
    "PHI": (12.0, 1.2),
    "UPPEAK": (325.0, 3.0),
    "UMPEAK": (-324.0, 3.0),
    "IPPEAK": (12.0, 0.4),
    "IMPEAK": (-11.8, 0.4),
    "CFU": (1.41, 0.02),
    "CFI": (1.52, 0.02),
    "PC": (18.0, 1.0),
    "WP": (120.0, 2.0),
    "WS": (130.0, 2.0),
    "WQ": (9.0, 0.3),
    "UK": (2.2, 0.15),
    "IK": (0.12, 0.02),
    "PK": (28.0, 2.0),
    "SK": (30.0, 2.0),
    "QK": (4.0, 0.3),
    "PFK": (0.97, 0.01),
    "UTHD": (1.6, 0.08),
    "ITHD": (3.1, 0.12),
    "PTHD": (2.4, 0.1),
    "UTHF": (1.4, 0.05),
    "ITHF": (2.8, 0.08),
    "UFND": (229.0, 1.0),
    "IFND": (8.2, 0.3),
    "PFND": (1880.0, 25.0),
    "LAMBDAFND": (0.99, 0.005),
}


def _wt_point(name: str, step: int) -> float:
    t = step * 0.5
    root = name.split(",")[0].strip().upper()
    base, amp = _WT_BASE.get(root, (1.0, 0.05))
    phase = 0.2
    parts = [part.strip() for part in name.split(",")]
    if len(parts) > 1 and parts[1].isdigit():
        phase += 0.55 * int(parts[1])
        if root in ("P", "S", "Q", "I"):
            base = base * (0.34 * int(parts[1]))
    elif len(parts) > 1 and parts[1].upper().startswith("SIGM"):
        phase += 0.35
    if root in ("WP", "WS", "WQ"):
        return base + step * 1.2 + amp * math.sin(t / 3.0 + phase)
    return base + amp * math.sin(t / 3.0 + phase)


def _dew_point(name: str, step: int) -> float:
    """按 Oxygen 通道名给数。电能随时间往上走。"""
    t = step * 0.5
    text = name.upper()
    phase = 0.0
    if len(name) > 1 and name[1].isdigit():
        phase = 0.45 * int(name[1])
    if text.startswith("U"):
        base, amp = (398.0, 1.5) if any(pair in text for pair in ("12", "23", "31")) else (230.0, 1.2)
    elif text.startswith("I"):
        base, amp = 8.4, 0.35
    elif text.startswith("S"):
        base, amp = (5600.0, 60.0) if text.startswith("S_") else (1900.0, 30.0)
    elif text.startswith("Q"):
        base, amp = 140.0, 12.0
    elif text.startswith("PF"):
        base, amp = 0.98, 0.008
    elif text.startswith("P") and "FLUC" not in text:
        base, amp = (5600.0, 80.0) if text.startswith("P_") else (1900.0, 40.0)
    elif text.startswith("F"):
        base, amp = 50.0, 0.04
    elif text.startswith("W"):
        return 20.0 + step * 1.5 + phase
    elif "THD" in text:
        base, amp = 1.8, 0.12
    elif "FLUC" in text or "PST" in text:
        base, amp = 0.25, 0.04
    else:
        base, amp = 1.0, 0.05
    return base + amp * math.sin(t / 3.0 + phase)


def simulated_sample(names: Iterable[str], step: int, *, kind: str = "wt") -> Dict[str, float]:
    """当前勾选的通道各给一个数。kind 为 dew 时按德威创通道名。"""
    point = _dew_point if str(kind or "").strip().lower() == "dew" else _wt_point
    out: Dict[str, float] = {}
    for raw in names:
        name = str(raw or "").strip()
        if name:
            out[name] = float(point(name, int(step)))
    return out


def simulated_frame(
    names: Iterable[str],
    step: int,
    *,
    kind: str = "wt",
) -> tuple[Dict[str, float], str]:
    sample = simulated_sample(names, step, kind=kind)
    label = "德威创" if str(kind or "").strip().lower() == "dew" else "WT"
    if not sample:
        return {}, "先勾选测量项"
    return sample, f"模拟 {label} · 第 {int(step)} 帧"
