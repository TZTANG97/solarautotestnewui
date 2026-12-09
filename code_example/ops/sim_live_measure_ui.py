# -*- coding: utf-8 -*-
"""无仪器时模拟实时测量页：WT Soft Panel 数字块 + 量纲分栏曲线；德威创通道同理。"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PyQt5 import QtCore, QtWidgets

from components.live_measure_page import LiveMeasurePage
from utils.live_measure_read import items_for_wt_checks

# 按通道根名给一个能看的数。勾哪一项，就只出哪一项。
_BASE = {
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


def _wave(name: str, step: int) -> float:
    t = step * 0.5
    root = name.split(",")[0].strip().upper()
    base, amp = _BASE.get(root, (1.0, 0.05))
    phase = 0.2
    parts = [part.strip() for part in name.split(",")]
    if len(parts) > 1 and parts[1].isdigit():
        phase += 0.55 * int(parts[1])
        if root in ("P", "S", "Q", "I"):
            base = base * (0.34 * int(parts[1]))
    elif len(parts) > 1 and parts[1].upper().startswith("SIGM"):
        phase += 0.35
    return base + amp * math.sin(t / 3.0 + phase)

OUT = ROOT / "code_example" / "media" / "live_measure_sim"
OUT.mkdir(parents=True, exist_ok=True)


def _dew_wave(name: str, step: int) -> float:
    """按 Oxygen 通道名给数。电能随时间往上走，拖一段能看出平均不一样。"""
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


def main() -> int:
    """窗口一直开着，按当前选的 WT / 德威创灌数。关掉窗口即停。"""
    app = QtWidgets.QApplication(sys.argv)
    page = LiveMeasurePage()
    page.setWindowTitle("实时测量 · 模拟（无仪器）")
    page.resize(1320, 860)
    page.show()
    page.radio_dew.setChecked(True)
    page._polling = True
    page.btn_start.setText("停止查看")
    page.btn_start.setStyleSheet(
        "QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 8px; padding: 7px 16px; font-weight: 700; }"
        "QPushButton:hover { background-color: #b91c1c; }"
    )

    state = {"n": 0, "dew": False}

    def feed() -> None:
        if not page._polling:
            return
        state["n"] += 1
        n = state["n"]
        if page.radio_dew.isChecked():
            if not state["dew"]:
                state["dew"] = True
                state["n"] = 1
                n = 1
                page._history.clear()
                page._times.clear()
                page._color_of.clear()
                page._clear_values()
                page.chart.clear_selection()
                page._kind = "dew"
                if not any(token.startswith("U1_") for token in page._boxes):
                    page._fill_dew_checks()
            checked = [token for token, box in page._boxes.items() if box.isChecked()]
            sample = {name: _dew_wave(name, n) for name in checked}
            if sample:
                page._apply_sample(sample, f"模拟 德威创 · 第 {n} 帧（按勾选；可在曲线上拖一段看平均）")
            else:
                page._history.clear()
                page._times.clear()
                page._clear_values()
                page.chart.clear_selection()
                page.chart.set_series({})
                page.status.setText("先勾选测量项")
            if n in (8, 40):
                path = OUT / "live_measure_sim_dew.png"
                page.grab().save(str(path), "PNG")
                print(f"saved {path}", flush=True)
        else:
            if state["dew"]:
                state["dew"] = False
                state["n"] = 1
                n = 1
                page._history.clear()
                page._times.clear()
                page._color_of.clear()
                page._clear_values()
                page.chart.clear_selection()
                page._kind = "wt"
                page._fill_wt_checks()
            wanted = items_for_wt_checks(page._wt_config(), "3000")
            sample = {name: _wave(name, n) for name in wanted}
            if sample:
                page._apply_sample(sample, f"模拟 WT · 第 {n} 帧（按左侧勾选，可切到德威创）")
            else:
                page._history.clear()
                page._times.clear()
                page._clear_values()
                page.chart.clear_selection()
                page.chart.set_series({})
                page.status.setText("先勾选测量项")
            if n in (8, 40):
                path = OUT / "live_measure_sim_wt.png"
                page.grab().save(str(path), "PNG")
                print(f"saved {path}", flush=True)

    page._kick = lambda: None  # type: ignore[method-assign]
    page._timer.stop()

    timer = QtCore.QTimer()
    timer.setInterval(400)
    timer.timeout.connect(feed)
    QtCore.QTimer.singleShot(200, timer.start)
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
