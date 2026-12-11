# -*- coding: utf-8 -*-
"""无仪器时模拟实时测量页：WT Soft Panel 数字块 + 量纲分栏曲线；德威创通道同理。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PyQt5 import QtCore, QtWidgets

from components.live_measure_page import LiveMeasurePage
from utils.live_measure_read import items_for_wt_checks
from utils.live_measure_sim import simulated_frame

OUT = ROOT / "code_example" / "media" / "live_measure_sim"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    """窗口一直开着，按当前选的 WT / 德威创灌数。关掉窗口即停。"""
    app = QtWidgets.QApplication(sys.argv)
    page = LiveMeasurePage()
    page.setWindowTitle("实时测量 · 模拟（无仪器）")
    page.resize(1320, 860)
    page.move(80, 40)
    page.show()
    page.raise_()
    page.activateWindow()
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
            sample, message = simulated_frame(checked, n, kind="dew")
            if sample:
                page._apply_sample(sample, message + "（按勾选；可在曲线上拖一段看平均）")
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
            sample, message = simulated_frame(wanted, n, kind="wt")
            if sample:
                page._apply_sample(sample, message + "（按左侧勾选，可切到德威创）")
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
