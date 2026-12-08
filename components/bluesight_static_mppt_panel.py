# -*- coding: utf-8 -*-
"""静态 MPPT 参数页。版式与动态 MPPT 的 Test Setup 一致，表是功率段，不是斜坡。"""

from __future__ import annotations

from typing import List, Optional

from PyQt5 import QtCore, QtWidgets

from components.bluesight_iv_plot import BluesightIvPlot
from utils.bluesight_static_curve import endpoints_from_pmpp

POWER_PERCENTS = (100, 75, 50, 30, 25, 20, 10, 5)
FF_BY_MATERIAL = {"c-Si": 0.8, "a-Si": 0.75, "Thin Film": 0.7}

_GROUP_STYLE = (
    "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px;"
    " margin-top: 8px; padding-top: 10px; font-weight: bold; }"
)


class BluesightStaticMpptPanel(QtWidgets.QWidget):
    """Vmin/Vnom/Vmax、一个 Pmpp、材料填充因子、八段功率，旁边是 IV/PV。"""

    profile_changed = QtCore.pyqtSignal()

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("bluesightStaticMpptPanel")
        self._loading = False
        self._enable_boxes: List[QtWidgets.QCheckBox] = []

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        setup = QtWidgets.QGroupBox("Test Setup（与动态 MPPT 左栏同一套；静态是三个电压点）")
        setup.setStyleSheet(_GROUP_STYLE)
        grid = QtWidgets.QGridLayout(setup)
        self.textEdit_Static_measure_min = self._line("textEdit_Static_measure_min", "15")
        self.textEdit_Static_vmin = self._line("textEdit_Static_vmin", "500")
        self.textEdit_Static_vnom = self._line("textEdit_Static_vnom", "650")
        self.textEdit_Static_vmax = self._line("textEdit_Static_vmax", "750")
        self.textEdit_Static_pmpp_w = self._line("textEdit_Static_pmpp_w", "7995")
        self.comboBox_Static_ff = QtWidgets.QComboBox()
        self.comboBox_Static_ff.setObjectName("comboBox_Static_ff")
        self.comboBox_Static_ff.addItems(list(FF_BY_MATERIAL))
        grid.addWidget(QtWidgets.QLabel("每点测量时间 (min)"), 0, 0)
        grid.addWidget(self.textEdit_Static_measure_min, 0, 1)
        grid.addWidget(QtWidgets.QLabel("Vmin (V)"), 1, 0)
        grid.addWidget(self.textEdit_Static_vmin, 1, 1)
        grid.addWidget(QtWidgets.QLabel("Vnom (V)"), 1, 2)
        grid.addWidget(self.textEdit_Static_vnom, 1, 3)
        grid.addWidget(QtWidgets.QLabel("Vmax (V)"), 1, 4)
        grid.addWidget(self.textEdit_Static_vmax, 1, 5)
        grid.addWidget(QtWidgets.QLabel("Pmpp (W)"), 2, 0)
        grid.addWidget(self.textEdit_Static_pmpp_w, 2, 1)
        grid.addWidget(QtWidgets.QLabel("FF"), 2, 2)
        grid.addWidget(self.comboBox_Static_ff, 2, 3)
        root.addWidget(setup)

        hint = QtWidgets.QLabel(
            "按 EN 50530 静态 MPPT：三个电压点共用这一个 Pmpp。"
            "功率段是 100%、75%、50%、30%、25%、20%、10%、5%，只改百分比，电流随电压变。"
            "IV/PV 红点是最大功率点。ηMPPT = 实取能量 / (Pmpp × 时间)，由蓝电按曲线计算，不用功率计。"
            "直流通道在① AC/DC 电源里勾选。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #64748b; font-weight: normal;")
        root.addWidget(hint)

        body = QtWidgets.QHBoxLayout()
        self.tableWidget_StaticPower = QtWidgets.QTableWidget(len(POWER_PERCENTS), 5)
        self.tableWidget_StaticPower.setObjectName("tableWidget_StaticPower")
        self.tableWidget_StaticPower.setHorizontalHeaderLabels(
            ["Enable", "P/Pn (%)", "P (W)", "测量 (min)", "时长 (s)"]
        )
        self.tableWidget_StaticPower.horizontalHeader().setStretchLastSection(True)
        self.tableWidget_StaticPower.verticalHeader().setVisible(False)
        self.tableWidget_StaticPower.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tableWidget_StaticPower.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        for row, pct in enumerate(POWER_PERCENTS):
            box = QtWidgets.QCheckBox()
            box.setChecked(True)
            box.setObjectName("checkBox_StaticPower_%s" % pct)
            self._enable_boxes.append(box)
            holder = QtWidgets.QWidget()
            lay = QtWidgets.QHBoxLayout(holder)
            lay.setContentsMargins(8, 0, 0, 0)
            lay.addWidget(box)
            lay.addStretch()
            self.tableWidget_StaticPower.setCellWidget(row, 0, holder)
            self._set_cell(row, 1, "%g" % pct)
            self._set_cell(row, 2, "")
            self._set_cell(row, 3, "")
            self._set_cell(row, 4, "")
            box.toggled.connect(lambda _c=False: self._emit())
        self.tableWidget_StaticPower.selectRow(0)
        self.tableWidget_StaticPower.itemSelectionChanged.connect(self._refresh_plot)
        body.addWidget(self.tableWidget_StaticPower, 3)

        plot_box = QtWidgets.QWidget()
        plot_layout = QtWidgets.QVBoxLayout(plot_box)
        plot_layout.setContentsMargins(0, 0, 0, 0)
        self.ivPlot = BluesightIvPlot()
        self.ivPlot.setMinimumWidth(380)
        plot_layout.addWidget(self.ivPlot, 1)
        self.label_eta = QtWidgets.QLabel("ηMPPT = 实取能量 / (Pmpp × 时间)")
        self.label_eta.setObjectName("label_StaticMpptEta")
        self.label_eta.setWordWrap(True)
        self.label_eta.setStyleSheet("color: #0f766e; font-weight: bold;")
        plot_layout.addWidget(self.label_eta)
        body.addWidget(plot_box, 2)
        root.addLayout(body, 1)

        self.label_total_duration = QtWidgets.QLabel("")
        self.label_total_duration.setObjectName("label_StaticMppt_total_duration")
        self.label_total_duration.setStyleSheet("color: #0f766e; font-weight: bold;")
        root.addWidget(self.label_total_duration)

        for edit in (
            self.textEdit_Static_measure_min,
            self.textEdit_Static_vmin,
            self.textEdit_Static_vnom,
            self.textEdit_Static_vmax,
            self.textEdit_Static_pmpp_w,
        ):
            edit.textChanged.connect(lambda _t=None: self._emit())
        self.comboBox_Static_ff.currentIndexChanged.connect(lambda _i: self._emit())
        self._refresh()

    def set_measure_minutes(self, minutes: str) -> None:
        self.textEdit_Static_measure_min.setText(str(minutes))

    def fill_factor(self) -> float:
        return FF_BY_MATERIAL.get(self.comboBox_Static_ff.currentText(), 0.8)

    def pmpp_w(self) -> float:
        return self._float(self.textEdit_Static_pmpp_w.text(), 7995.0)

    def measure_minutes(self) -> float:
        return self._float(self.textEdit_Static_measure_min.text(), 15.0)

    def enabled_percents(self) -> List[float]:
        enabled = []
        for pct, box in zip(POWER_PERCENTS, self._enable_boxes):
            if box.isChecked():
                enabled.append(float(pct))
        return enabled

    def _line(self, name: str, default: str) -> QtWidgets.QLineEdit:
        edit = QtWidgets.QLineEdit(default)
        edit.setObjectName(name)
        return edit

    def _set_cell(self, row: int, col: int, text: str) -> None:
        item = self.tableWidget_StaticPower.item(row, col)
        if item is None:
            item = QtWidgets.QTableWidgetItem()
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            self.tableWidget_StaticPower.setItem(row, col, item)
        item.setText(text)

    def _float(self, text: str, default: float) -> float:
        try:
            return float(str(text).strip())
        except (TypeError, ValueError):
            return default

    def _emit(self) -> None:
        if self._loading:
            return
        self._refresh()
        self.profile_changed.emit()

    def _selected_percent(self) -> float:
        row = self.tableWidget_StaticPower.currentRow()
        if row < 0 or row >= len(POWER_PERCENTS):
            return 100.0
        return float(POWER_PERCENTS[row])

    def _refresh(self) -> None:
        pmpp = self.pmpp_w()
        minutes = self.measure_minutes()
        for row, pct in enumerate(POWER_PERCENTS):
            self._set_cell(row, 2, "%.0f" % (pmpp * pct / 100.0))
            self._set_cell(row, 3, "%g" % minutes)
            self._set_cell(row, 4, "%.0f" % (minutes * 60.0))
        n = len(self.enabled_percents())
        total_min = n * 3 * minutes
        self.label_total_duration.setText(
            "预计总时长 ≈ %.0f min（%.2f h）= %d 个功率段 × Vmin/Vnom/Vmax × %.0f min"
            % (total_min, total_min / 60.0, n, minutes)
        )
        ff = self.fill_factor()
        self.label_eta.setText(
            "ηMPPT = 实取能量 / (Pmpp × 时间)    FF %s = %.2f    Pmpp = %.0f W"
            % (self.comboBox_Static_ff.currentText(), ff, pmpp)
        )
        self._refresh_plot()

    def _refresh_plot(self) -> None:
        pmpp_kw = self.pmpp_w() / 1000.0
        vnom = self._float(self.textEdit_Static_vnom.text(), 650.0)
        try:
            ends = endpoints_from_pmpp(vnom, pmpp_kw, self.fill_factor())
        except ValueError:
            return
        self.ivPlot.set_curve(
            ends["vmp"], ends["imp"], ends["voc"], ends["isc"], self._selected_percent()
        )
