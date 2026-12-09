# -*- coding: utf-8 -*-
"""转换效率整段模拟。弹出真实页面并按命令表往下走，不连接仪器。

每路 Pmpp 7.995 kW。勾三路时，这一拍直流源给出的功率是 7.995×3。
停留按真实分钟显示，画面上把每一步收成零点几秒。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt5 import QtCore, QtWidgets

from dialogs.Dialog_thaiconversioneff import Ui_Dialog_thaiconversioneff
from utils.conversion_efficiency import build_conversion_efficiency_plan
from utils.dc_parallel_batch import take_parallel_dc_writes
from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
from utils.static_mppt_commands import make_static_mppt_iv_resolver

PMPP_W = 7995.0
CHANNELS = (1, 2, 3)
# 画面上一步停这么久。真实停留仍写在状态栏里。
BEAT_MS = 700


def _fill(ui):
    panel = ui.staticMpptPanel
    panel.textEdit_Static_pmpp_w.setText("%.0f" % PMPP_W)
    panel.textEdit_Static_vmin.setText("500")
    panel.textEdit_Static_vnom.setText("650")
    panel.textEdit_Static_vmax.setText("750")
    panel.set_measure_minutes("3")
    for number in CHANNELS:
        box = getattr(ui, "checkBox_S1_DC%d" % number, None)
        if box is not None:
            box.setChecked(True)
        for band in ("Vmin", "Vnom", "Vmax"):
            band_box = getattr(ui, "checkBox_S1_DC%d_%s" % (number, band), None)
            if band_box is not None:
                band_box.setChecked(True)
    ui._push_static_mppt_panel()
    for number in (1, 2, 3):
        getattr(ui, "checkBox_ConvM1_Ac%d" % number).setChecked(True)
    ui.checkBox_ConvM2_Dc1.setChecked(True)
    ui._apply_meter_idn("ac", "YOKOGAWA,WT3000,1,1.0")
    ui._apply_meter_idn("dc", "YOKOGAWA,WT1806E,1,1.0")
    ac_page = ui._wtStacked.widget(0)
    dc_page = ui._convDcStack.widget(2)
    for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetElement2", "checkBox_SetElement3"):
        box = ac_page.findChild(QtWidgets.QCheckBox, name)
        if box is not None:
            box.setChecked(True)
    for name in ("checkBox_SetP", "checkBox_SetElement1"):
        box = dc_page.findChild(QtWidgets.QCheckBox, name)
        if box is not None:
            box.setChecked(True)
    ac_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")


def _plan(ui):
    from utils.Open_Save_ThaiWT3000_Config import WT3000E_params_config
    from utils.Open_Save_ThaiXieBoDianLiu import _PageWidgetFinder

    resolver = make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: ["BLUESIGHT:STC 0 0 0"],
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )
    page = _PageWidgetFinder(ui._wtStacked.widget(0))
    return build_conversion_efficiency_plan(
        ui,
        wt_config_dict=WT3000E_params_config(page),
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=resolver,
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
    )


def _kw_of(command: str):
    parts = str(command).split()
    if len(parts) >= 2 and parts[0].upper().startswith("BLUESIGHT:STC"):
        try:
            return float(parts[1])
        except ValueError:
            return None
    return None


def _wait_seconds(row):
    longest = 0.0
    for slot in (8, 9):
        if slot < len(row) and str(row[slot] or "").strip():
            try:
                longest = max(longest, int(float(row[slot])) * 0.1)
            except ValueError:
                pass
    return longest


class Walk(QtCore.QObject):
    def __init__(self, ui, commands, banner, log):
        super().__init__()
        self.ui = ui
        self.commands = commands
        self.banner = banner
        self.log = log
        self.index = 0
        self.recording = False
        self.pac_sum = 0.0
        self.pdc_sum = 0.0
        self.samples = 0
        self.point_kw = {}
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._beat)

    def start(self):
        self._say("模拟开始。不连接仪器。每路 Pmpp %.3f kW，三路合计 %.3f kW。" % (PMPP_W / 1000.0, 3 * PMPP_W / 1000.0))
        self.ui._switch_step(0)
        self._timer.start(BEAT_MS)

    def _say(self, text):
        self.banner.setText(text)
        self.log.appendPlainText(text)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def _beat(self):
        if self.index >= len(self.commands):
            self._finish()
            return
        batch = take_parallel_dc_writes(self.commands[self.index :])
        if batch is not None:
            groups, count = batch
            self._show_dc(groups)
            self.index += count
            return
        row = self.commands[self.index]
        self.index += 1
        self._show_row(row)

    def _show_dc(self, groups):
        lines = []
        total = 0.0
        seen = 0.0
        for channel, items in groups:
            command = items[-1][1]
            kw = _kw_of(command)
            if kw is None:
                lines.append("DC%d  %s" % (channel, command))
                continue
            seen = kw
            total += kw
            self.point_kw[channel] = kw
            lines.append("DC%d  %.3f kW" % (channel, kw))
        if len(groups) >= 2 and seen:
            self.ui._switch_step(2)
            head = "三路同时写曲线。每路 %.3f kW，合计 %.3f kW。" % (seen, total)
        elif seen:
            head = "这一路单独写。DC 功率 %.3f kW。" % seen
        else:
            head = "直流命令。"
        self._say(head + "  " + "    ".join(lines))

    def _show_row(self, row):
        kind = str(row[0] if row else "")
        command = str(row[2] if row and len(row) > 2 else "")
        marker = str(row[6]).strip().upper() if row and len(row) > 6 else ""
        if marker == "ASYNC_START":
            self.recording = True
            self.ui._switch_step(1)
            self._say("功率计开始录。交流、直流按元件分，同一台可以两种都接。")
            return
        if marker == "WAIT_END":
            self.recording = False
            self._say("功率计停表。读线程退出后写成一个 CSV。")
            return
        if kind == "AC" and command.startswith("OUTP ON"):
            self.ui._switch_step(0)
            self._say("交流源开机。230 V / 50 Hz。直流还没给曲线。")
            return
        if kind == "AC" and command.startswith("OUTP OFF"):
            self.ui._switch_step(4)
            self._say("交流源关机。")
            return
        if kind.startswith("DC") and command.startswith("OUTP OFF"):
            self._say("%s 关机。" % kind)
            return
        if kind.startswith("DC") and command.startswith("OUTP ON"):
            self._say("%s 输出打开。" % kind)
            return
        kw = _kw_of(command)
        if kw is not None and kind.startswith("DC"):
            self.point_kw = {int(kind[2:]): kw}
            self._say(
                "%s 单独写曲线 %.3f kW。启机是一路写完再写下一路，三路还没加在一起。"
                % (kind, kw)
            )
            return
        wait = _wait_seconds(row)
        if wait >= 1:
            self._dwell(wait)
            return
        if command:
            self._say("%s  %s" % (kind, command))

    def _dwell(self, seconds):
        minutes = seconds / 60.0
        if not self.recording or not self.point_kw:
            self._say("停留 %.1f 分钟（画面已加快）。功率计还没开始录。" % minutes)
            return
        each = next(iter(self.point_kw.values()))
        pdc_kw = sum(self.point_kw.values()) or each * len(CHANNELS)
        # 模拟逆变器大约拿走曲线功率的 96.5%。只用于看着，不是实测效率。
        pdc_w = pdc_kw * 1000.0
        pac_w = pdc_w * 0.965
        self.pdc_sum += pdc_w
        self.pac_sum += pac_w
        self.samples += 1
        self._say(
            "这一点停留 %.0f 分钟（画面已加快）。三路正在给 %.3f kW。"
            "模拟读数：直流 %.0f W，交流 %.0f W。整段效率停表后才算。"
            % (minutes, pdc_kw, pdc_w, pac_w)
        )

    def _finish(self):
        self._timer.stop()
        if self.samples and self.pdc_sum:
            eta = self.pac_sum / self.pdc_sum
            self._say(
                "模拟结束。一个 CSV。整段效率 %.2f%% = 交流总量 / 直流总量。"
                % (eta * 100.0)
            )
        else:
            self._say("模拟结束。")
        self.ui._switch_step(2)


def _bring_forward(window, app):
    window.setWindowFlags(window.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)
    screen = app.primaryScreen().availableGeometry()
    window.move(screen.x() + 60, screen.y() + 40)
    window.show()
    window.raise_()
    window.activateWindow()
    app.processEvents()


def main():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    splash = QtWidgets.QDialog()
    splash.setWindowTitle("转换效率模拟")
    splash.resize(640, 180)
    note = QtWidgets.QLabel("正在打开转换效率页面。这个窗口不连接仪器，请留在屏幕前。")
    note.setWordWrap(True)
    note.setStyleSheet("font-size: 18px; padding: 24px;")
    QtWidgets.QVBoxLayout(splash).addWidget(note)
    _bring_forward(splash, app)
    print("sim window shown", flush=True)
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    print("sim page ready", flush=True)
    _fill(ui)
    plan = _plan(ui)
    print("sim plan", plan.get("ok"), plan.get("error"), flush=True)
    dialog.setWindowTitle("转换效率测试  ·  模拟，不发仪器")
    dialog.resize(1280, 860)
    _bring_forward(dialog, app)
    splash.close()
    banner = QtWidgets.QLabel("正在生成命令…")
    banner.setWordWrap(True)
    banner.setStyleSheet(
        "background:#0f172a; color:#f8fafc; padding:10px 14px; font-size:15px;"
    )
    log = QtWidgets.QPlainTextEdit()
    log.setReadOnly(True)
    log.setMaximumHeight(160)
    log.setStyleSheet("font-size:13px;")
    layout = dialog.layout()
    layout.insertWidget(0, banner)
    layout.addWidget(log)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
    if not plan.get("ok"):
        banner.setText("命令没生成：" + str(plan.get("error")))
        log.appendPlainText(str(plan.get("dc_errors")))
    else:
        walk = Walk(ui, plan["commands"], banner, log)
        dialog._walk = walk
        QtCore.QTimer.singleShot(600, walk.start)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
