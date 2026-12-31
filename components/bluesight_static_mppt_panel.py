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
        self._filling = False
        self._row_power_w: dict = {}
        self._row_minutes: dict = {}
        self._enable_boxes: List[QtWidgets.QCheckBox] = []

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        setup = QtWidgets.QGroupBox("Test Setup（与动态 MPPT 左栏同一套；静态是三个电压点）")
        setup.setObjectName("groupBox_StaticMpptSetup")
        setup.setStyleSheet(_GROUP_STYLE)
        self._setup_box = setup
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
        self.label_ConvSegWait = QtWidgets.QLabel("每段之间等待 (s)")
        self.label_ConvSegWait.setObjectName("label_ConvSegWait")
        self.textEdit_ConvSegWait = self._line("textEdit_ConvSegWait", "0")
        self.label_ConvSegWait.hide()
        self.textEdit_ConvSegWait.hide()
        grid.addWidget(self.label_ConvSegWait, 0, 2)
        grid.addWidget(self.textEdit_ConvSegWait, 0, 3)
        self.textEdit_ConvSegWait.textChanged.connect(lambda _t=None: self._refresh())
        self.label_Static_vmin = QtWidgets.QLabel("Vmin (V)")
        self.label_Static_vnom = QtWidgets.QLabel("Vnom (V)")
        self.label_Static_vmax = QtWidgets.QLabel("Vmax (V)")
        grid.addWidget(self.label_Static_vmin, 1, 0)
        grid.addWidget(self.textEdit_Static_vmin, 1, 1)
        grid.addWidget(self.label_Static_vnom, 1, 2)
        grid.addWidget(self.textEdit_Static_vnom, 1, 3)
        grid.addWidget(self.label_Static_vmax, 1, 4)
        grid.addWidget(self.textEdit_Static_vmax, 1, 5)
        grid.addWidget(QtWidgets.QLabel("Pmpp (W)"), 2, 0)
        grid.addWidget(self.textEdit_Static_pmpp_w, 2, 1)
        self.label_Static_ff = QtWidgets.QLabel("FF")
        grid.addWidget(self.label_Static_ff, 2, 2)
        grid.addWidget(self.comboBox_Static_ff, 2, 3)
        self.textEdit_Conv_FF = self._line("textEdit_Conv_FF", "0.85")
        self.textEdit_Conv_FF.hide()
        grid.addWidget(self.textEdit_Conv_FF, 2, 3)
        self._conv_mid_edits = []
        for col, (name, title) in enumerate(
            (
                ("textEdit_Conv_V70", "最低+0.7ΔU"),
                ("textEdit_Conv_V50", "最低+0.5ΔU"),
                ("textEdit_Conv_V30", "最低+0.3ΔU"),
            )
        ):
            label = QtWidgets.QLabel(title)
            label.setObjectName("label_" + name)
            edit = self._line(name, "")
            edit.setReadOnly(True)
            edit.setMinimumWidth(88)
            setattr(self, name, edit)
            label.hide()
            edit.hide()
            grid.addWidget(label, 3, col * 2)
            grid.addWidget(edit, 3, col * 2 + 1)
            self._conv_mid_edits.append((label, edit))
        root.addWidget(setup)

        hint = QtWidgets.QLabel(
            "按 EN 50530 静态 MPPT：三个电压点共用这一个 Pmpp。"
            "功率段是 100%、75%、50%、30%、25%、20%、10%、5%，只改百分比，电流随电压变。"
            "IV/PV 红点是最大功率点。ηMPPT = 实取能量 / (Pmpp × 时间)，由蓝电按曲线计算，不用功率计。"
            "直流通道在① AC/DC 电源里勾选。"
        )
        hint.setObjectName("label_StaticMpptHint")
        self._hint = hint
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
        self.tableWidget_StaticPower.setEditTriggers(
            QtWidgets.QAbstractItemView.DoubleClicked
            | QtWidgets.QAbstractItemView.SelectedClicked
            | QtWidgets.QAbstractItemView.EditKeyPressed
            | QtWidgets.QAbstractItemView.AnyKeyPressed
        )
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
        self.tableWidget_StaticPower.itemChanged.connect(self._on_power_item_changed)
        self._body = body
        body.addWidget(self.tableWidget_StaticPower, 3)

        plot_box = QtWidgets.QWidget()
        plot_box.setObjectName("widget_StaticMpptPlot")
        self._plot_box = plot_box
        plot_layout = QtWidgets.QVBoxLayout(plot_box)
        plot_layout.setContentsMargins(0, 0, 0, 0)
        self.ivPlot = BluesightIvPlot()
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

        self.textEdit_Static_measure_min.textChanged.connect(self._on_master_minutes)
        self.textEdit_Static_pmpp_w.textChanged.connect(self._on_master_power)
        for edit in (
            self.textEdit_Static_vmin,
            self.textEdit_Static_vnom,
            self.textEdit_Static_vmax,
        ):
            edit.textChanged.connect(lambda _t=None: self._emit())
        self.comboBox_Static_ff.currentIndexChanged.connect(lambda _i: self._emit())
        self.textEdit_Conv_FF.textChanged.connect(lambda _t=None: self._refresh_conversion_voltages())
        self.textEdit_Static_vmin.textChanged.connect(lambda _t=None: self._refresh_conversion_voltages())
        self.textEdit_Static_vmax.textChanged.connect(lambda _t=None: self._refresh_conversion_voltages())
        self._conversion = False
        self._preview = None
        self._build_en50530(root)
        self._apply_page_mode()
        self._refresh()

    def set_measure_minutes(self, minutes: str) -> None:
        self.textEdit_Static_measure_min.setText(str(minutes))

    def en50530_active(self) -> bool:
        return not self._conversion

    def present_for_conversion(self) -> None:
        """转换效率只用电压和功率。ηMPPT 和曲线页属于静态 MPPT，不放在这里。"""
        self._conversion = True
        self._apply_page_mode()
        self._setup_box.setTitle("直流电压和功率")
        self.label_Static_vmin.setText("最小 Umpp (V)")
        self.label_Static_vmax.setText("最大 Umpp (V)")
        self.label_Static_vnom.hide()
        self.textEdit_Static_vnom.hide()
        self.comboBox_Static_ff.hide()
        self.textEdit_Conv_FF.show()
        for label, edit in self._conv_mid_edits:
            label.show()
            edit.show()
        self._refresh_conversion_voltages()
        self._hint.setText(
            "只填最小和最大 Umpp。中间三档按最小 + 0.7ΔU、0.5ΔU、0.3ΔU 自动填上，ΔU = 最大 − 最小。"
            "填充因子默认 0.85。功率从 5% 走到 100%。"
            "下面表格里的功率 P 和测量时间可以直接改，不改就跟上面的 Pmpp 和每点测量时间走。"
            "换到下一段功率后，先等「每段之间等待」，再开始录这一段。0 表示功率一到就录。"
            "这里只给直流源发曲线：蓝点写 STC，致茂写 IV 表，爱科写 SOL:USER，是德写 SAS 表。交流、直流有功由两台功率计测量。"
        )
        self.label_ConvSegWait.show()
        self.textEdit_ConvSegWait.show()
        self._plot_box.hide()
        self.label_eta.hide()
        self._emit()

    def _build_en50530(self, root: QtWidgets.QVBoxLayout) -> None:
        from utils.en50530_static_mppt import LEVELS, MEASURES, PERCENTS

        box = QtWidgets.QFrame()
        box.setObjectName("groupBox_MpptParams")
        box.setStyleSheet(
            "QFrame#groupBox_MpptParams { background: #f8fafc; border: 1px solid #dbe3ee; border-radius: 8px; }"
        )
        self._param_box = box
        param_lay = QtWidgets.QVBoxLayout(box)
        param_lay.setContentsMargins(12, 8, 12, 8)
        param_lay.setSpacing(6)
        param_title = QtWidgets.QLabel("测试参数设置")
        param_title.setObjectName("label_MpptParamTitle")
        param_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #0f172a; border: none;")
        param_lay.addWidget(param_title)
        form = QtWidgets.QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)
        self.textEdit_MpptUmax = self._line("textEdit_MpptUmax", "750")
        self.textEdit_MpptUmin = self._line("textEdit_MpptUmin", "500")
        self.textEdit_MpptPdc = self._line("textEdit_MpptPdc", "7.995")
        self.textEdit_MpptIrradiance = self._line("textEdit_MpptIrradiance", "1000")
        self.textEdit_MpptTemp = self._line("textEdit_MpptTemp", "25")
        self.textEdit_MpptWait = self._line("textEdit_MpptWait", "150")
        self.textEdit_MpptPoint = self._line("textEdit_MpptPoint", "180")
        self.textEdit_MpptSample = self._line("textEdit_MpptSample", "0.1")
        self.comboBox_MpptMaterial = QtWidgets.QComboBox()
        self.comboBox_MpptMaterial.setObjectName("comboBox_MpptMaterial")
        self.comboBox_MpptMaterial.addItems(list(FF_BY_MATERIAL))
        self.checkBox_MpptNbt = QtWidgets.QCheckBox("启用")
        self.checkBox_MpptNbt.setObjectName("checkBox_MpptNbt")
        self.checkBox_MpptNbt.setChecked(False)
        fields = (
            ("Umppmax (V)", self.textEdit_MpptUmax),
            ("Umppmin (V)", self.textEdit_MpptUmin),
            ("额定功率 (kW)", self.textEdit_MpptPdc),
            ("辐照度 (W/m²)", self.textEdit_MpptIrradiance),
            ("温度 (℃)", self.textEdit_MpptTemp),
            ("电池板类型", self.comboBox_MpptMaterial),
            ("等待 (s)", self.textEdit_MpptWait),
            ("单点时间 (s)", self.textEdit_MpptPoint),
            ("采样 (s)", self.textEdit_MpptSample),
        )
        for index, (title, widget) in enumerate(fields):
            row, col = divmod(index, 5)
            cell = QtWidgets.QVBoxLayout()
            cell.setSpacing(2)
            name = QtWidgets.QLabel(title)
            name.setStyleSheet("color: #334155; font-size: 12px; font-weight: 600; border: none; background: transparent;")
            widget.setMinimumWidth(88)
            widget.setMinimumHeight(28)
            cell.addWidget(name)
            cell.addWidget(widget)
            form.addLayout(cell, row, col)
        self.textEdit_MpptReport = self._line("textEdit_MpptReport", "")
        report_row = QtWidgets.QHBoxLayout()
        report_row.setSpacing(4)
        report_name = QtWidgets.QLabel("测试报告路径")
        report_name.setStyleSheet("color: #475569; border: none;")
        report_row.addWidget(report_name)
        report_row.addWidget(self.textEdit_MpptReport, 1)
        browse = QtWidgets.QPushButton("选取")
        browse.setObjectName("pushButton_MpptReportBrowse")
        browse.setFixedWidth(52)
        browse.clicked.connect(self._browse_report)
        report_row.addWidget(browse)
        form.addLayout(report_row, 2, 0, 1, 5)
        param_lay.addLayout(form)

        self._level_boxes = []
        self._cell_boxes = []
        self.tableWidget_MpptMatrix = QtWidgets.QTableWidget(len(LEVELS), 2 + len(PERCENTS) + 1)
        self.tableWidget_MpptMatrix.setObjectName("tableWidget_MpptMatrix")
        self.tableWidget_MpptMatrix.setHorizontalHeaderLabels(
            ["电压档", "Vmp (V)"] + ["%g%%" % pct for pct in PERCENTS] + ["Progress"]
        )
        self.tableWidget_MpptMatrix.verticalHeader().setVisible(False)
        self.tableWidget_MpptMatrix.horizontalHeader().setStretchLastSection(True)
        for row, (key, label, _ratio) in enumerate(LEVELS):
            level_box = QtWidgets.QCheckBox(label)
            level_box.setObjectName("checkBox_MpptLevel_%s" % key)
            level_box.setChecked(True)
            self._level_boxes.append(level_box)
            self.tableWidget_MpptMatrix.setCellWidget(row, 0, level_box)
            self._set_matrix_cell(row, 1, "")
            percent_boxes = []
            for col, pct in enumerate(PERCENTS):
                box = QtWidgets.QCheckBox()
                box.setObjectName("checkBox_Mppt_%s_%g" % (key, pct))
                box.setChecked(True)
                percent_boxes.append(box)
                self.tableWidget_MpptMatrix.setCellWidget(row, 2 + col, box)
                box.toggled.connect(
                    lambda _c=False, level_row=row, level_pct=pct: self._select_preview(level_row, level_pct)
                )
            self._cell_boxes.append(percent_boxes)
            self._set_matrix_cell(row, 2 + len(PERCENTS), "0%")
            level_box.toggled.connect(
                lambda _c=False, level_row=row: self._select_preview(level_row, None)
            )
        header = self.tableWidget_MpptMatrix.horizontalHeader()
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        for col in range(2, 2 + len(PERCENTS)):
            header.setSectionResizeMode(col, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2 + len(PERCENTS), QtWidgets.QHeaderView.Stretch)
        self.tableWidget_MpptMatrix.verticalHeader().setDefaultSectionSize(28)

        side = QtWidgets.QFrame()
        side.setObjectName("groupBox_MpptRun")
        side.setStyleSheet(
            "QFrame#groupBox_MpptRun { background: #f8fafc; border: 1px solid #dbe3ee; border-radius: 8px; }"
        )
        side.setMinimumWidth(320)
        side.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        side_form = QtWidgets.QVBoxLayout(side)
        side_form.setContentsMargins(14, 12, 14, 12)
        side_form.setSpacing(8)
        side_title = QtWidgets.QLabel("测试状态")
        side_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #0f172a; border: none;")
        side_form.addWidget(side_title)
        self.label_MpptTotalTime = QtWidgets.QLabel("00:00:00")
        self.label_MpptTotalTime.setObjectName("label_MpptTotalTime")
        self.label_MpptRunTime = QtWidgets.QLabel("00:00:00")
        self.label_MpptRunTime.setObjectName("label_MpptRunTime")
        self.label_MpptRunStatus = QtWidgets.QLabel("未开始")
        self.label_MpptRunStatus.setObjectName("label_MpptRunStatus")
        self.label_MpptRunStatus.setStyleSheet(
            "color: #2563eb; font-size: 22px; font-weight: bold; border: none;"
        )
        self.label_MpptProgress = QtWidgets.QLabel("0%")
        self.label_MpptProgress.setObjectName("label_MpptProgress")
        for caption, value in (
            ("总时间", self.label_MpptTotalTime),
            ("运行时间", self.label_MpptRunTime),
            ("测试状态", self.label_MpptRunStatus),
            ("测试进度", self.label_MpptProgress),
        ):
            line = QtWidgets.QHBoxLayout()
            line.setSpacing(12)
            name = QtWidgets.QLabel(caption)
            name.setStyleSheet("color: #475569; font-size: 15px; border: none;")
            name.setWordWrap(False)
            if "font-size" not in value.styleSheet():
                value.setStyleSheet(
                    "color: #0f172a; font-size: 20px; font-weight: 700; border: none;"
                )
            value.setWordWrap(False)
            value.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            value.setMinimumWidth(120)
            value.setMinimumHeight(32)
            line.addWidget(name)
            line.addStretch(1)
            line.addWidget(value)
            side_form.addLayout(line)
        self.checkBox_MpptRecord = QtWidgets.QCheckBox("记录到本地")
        self.checkBox_MpptRecord.setObjectName("checkBox_MpptRecord")
        self.checkBox_MpptRecord.setChecked(True)
        side_form.addWidget(self.checkBox_MpptRecord)
        self._measure_boxes = []
        meas_grid = QtWidgets.QGridLayout()
        meas_grid.setHorizontalSpacing(16)
        meas_grid.setVerticalSpacing(6)
        for index, (key, title) in enumerate(MEASURES):
            meas = QtWidgets.QCheckBox(title)
            meas.setObjectName("checkBox_MpptMeas_%s" % key)
            meas.setChecked(True)
            self._measure_boxes.append(meas)
            meas_grid.addWidget(meas, index // 2, index % 2)
        side_form.addLayout(meas_grid)
        side_form.addStretch(1)
        self._measure_holder = side

        self.tableWidget_MpptResult = QtWidgets.QTableWidget(0, 7)
        self.tableWidget_MpptResult.setObjectName("tableWidget_MpptResult")
        self.tableWidget_MpptResult.setHorizontalHeaderLabels(
            ["电压档", "功率%", "Umpp", "Impp", "Pmpp (kW)", "进度", "MPPT效率"]
        )
        self.tableWidget_MpptResult.verticalHeader().setVisible(False)
        self.tableWidget_MpptResult.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tableWidget_MpptResult.setMinimumHeight(120)

        from components.bluesight_iv_plot import BluesightIvPlot, MpptEfficiencyChart

        self._iv_chart = BluesightIvPlot(which="iv")
        self._pv_chart = BluesightIvPlot(which="pv")
        self._eta_chart = MpptEfficiencyChart()
        charts = QtWidgets.QHBoxLayout()
        charts.setSpacing(8)
        for chart in (self._iv_chart, self._pv_chart, self._eta_chart):
            chart.setMinimumHeight(300)
            chart.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            charts.addWidget(chart, 1)
        self.tableWidget_MpptMatrix.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.tableWidget_MpptMatrix.setFixedHeight(34 + 28 * len(LEVELS) + 6)
        self.tableWidget_MpptResult.horizontalHeader().setStretchLastSection(True)
        result_title = QtWidgets.QLabel("各功率点设定")
        result_title.setStyleSheet("color: #334155; font-weight: bold;")
        center = QtWidgets.QWidget()
        center_lay = QtWidgets.QVBoxLayout(center)
        center_lay.setContentsMargins(0, 0, 0, 0)
        center_lay.setSpacing(4)
        center_lay.addWidget(self.tableWidget_MpptMatrix, 0)
        center_lay.addWidget(result_title)
        center_lay.addWidget(self.tableWidget_MpptResult, 1)
        work = QtWidgets.QHBoxLayout()
        work.setSpacing(8)
        work.addWidget(center, 1)
        work.addWidget(side)
        page = QtWidgets.QWidget()
        page.setObjectName("widget_En50530Page")
        page_lay = QtWidgets.QVBoxLayout(page)
        page_lay.setContentsMargins(0, 0, 0, 0)
        page_lay.setSpacing(8)
        page_lay.addLayout(charts, 3)
        page_lay.addWidget(self._param_box, 0)
        page_lay.addLayout(work, 2)
        page.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self._en_page = page
        root.insertWidget(0, page, 1)

        for edit in (
            self.textEdit_MpptUmax,
            self.textEdit_MpptUmin,
            self.textEdit_MpptPdc,
            self.textEdit_MpptIrradiance,
            self.textEdit_MpptTemp,
            self.textEdit_MpptWait,
            self.textEdit_MpptPoint,
            self.textEdit_MpptSample,
            self.textEdit_MpptReport,
        ):
            edit.textChanged.connect(lambda _t=None: self._emit())
        self.comboBox_MpptMaterial.currentIndexChanged.connect(lambda _i: self._emit())
        self.checkBox_MpptNbt.toggled.connect(lambda _c=False: self._emit())

    def record_local(self) -> bool:
        box = getattr(self, "checkBox_MpptRecord", None)
        return box is None or box.isChecked()

    def _clock(self, seconds: float) -> str:
        whole = max(0, int(round(seconds)))
        hours, rem = divmod(whole, 3600)
        minutes, secs = divmod(rem, 60)
        return "%02d:%02d:%02d" % (hours, minutes, secs)

    def _apply_page_mode(self) -> None:
        show_en = self.en50530_active()
        page = getattr(self, "_en_page", None)
        if page is not None:
            page.setVisible(show_en)
        lay = self.layout()
        if isinstance(lay, QtWidgets.QVBoxLayout) and page is not None:
            page_index = lay.indexOf(page)
            if page_index >= 0:
                lay.setStretch(page_index, 1 if show_en else 0)
            body = getattr(self, "_body", None)
            for index in range(lay.count()):
                item = lay.itemAt(index)
                if item is not None and item.layout() is body:
                    lay.setStretch(index, 0 if show_en else 1)
        self._setup_box.setVisible(not show_en)
        self.tableWidget_StaticPower.setVisible(not show_en)
        self._hint.setVisible(not show_en)
        self._plot_box.setVisible(not show_en)
        self.label_eta.setVisible(not show_en)
        self.label_total_duration.setVisible(not show_en)

    def _browse_report(self) -> None:
        chosen, _selected = QtWidgets.QFileDialog.getSaveFileName(
            self, "测试报告路径", self.textEdit_MpptReport.text(), "CSV (*.csv)"
        )
        if chosen:
            self.textEdit_MpptReport.setText(chosen)

    def schedule_points(self) -> List[dict]:
        from utils.bluesight_static_curve import endpoints_from_pmpp
        from utils.en50530_static_mppt import LEVELS, PERCENTS, active_levels, level_vmp, point_power_w

        if not self.en50530_active():
            return []
        umin = self._float(self.textEdit_MpptUmin.text(), 500.0)
        umax = self._float(self.textEdit_MpptUmax.text(), 750.0)
        pdc_w = self._float(self.textEdit_MpptPdc.text(), 7.995) * 1000.0
        sun = self._float(self.textEdit_MpptIrradiance.text(), 1000.0)
        ff = FF_BY_MATERIAL.get(self.comboBox_MpptMaterial.currentText(), 0.8)
        allowed = {item[0] for item in active_levels(self.checkBox_MpptNbt.isChecked())}
        points = []
        for row, (key, label, ratio) in enumerate(LEVELS):
            self.tableWidget_MpptMatrix.setRowHidden(row, key not in allowed)
            if key not in allowed or not self._level_boxes[row].isChecked():
                continue
            vmp = level_vmp(umin, umax, ratio)
            self._set_matrix_cell(row, 1, "%.1f" % vmp)
            enabled_here = 0
            for pct, box in zip(PERCENTS, self._cell_boxes[row]):
                if box.isChecked():
                    enabled_here += 1
            self._set_matrix_cell(row, 2 + len(PERCENTS), "0%" if enabled_here else "")
            for pct, box in zip(PERCENTS, self._cell_boxes[row]):
                if not box.isChecked():
                    continue
                power_w = point_power_w(pdc_w, pct, sun)
                try:
                    ends = endpoints_from_pmpp(vmp, power_w / 1000.0, ff)
                except ValueError:
                    continue
                points.append({
                    "key": key,
                    "label": label,
                    "percent": float(pct),
                    "vmp": ends["vmp"],
                    "imp": ends["imp"],
                    "voc": ends["voc"],
                    "isc": ends["isc"],
                    "p_w": power_w,
                    "band": key,
                })
        return points

    def point_dwell_01s(self) -> int:
        return int(round(self._float(self.textEdit_MpptPoint.text(), 180.0) * 10.0))

    def wait_dwell_01s(self) -> int:
        return int(round(self._float(self.textEdit_MpptWait.text(), 0.0) * 10.0))

    def selected_measures(self) -> List[str]:
        keys = []
        for box in getattr(self, "_measure_boxes", []):
            if box.isChecked():
                name = box.objectName().replace("checkBox_MpptMeas_", "")
                keys.append(name)
        return keys

    def report_info(self) -> dict:
        return {
            "umax": self.textEdit_MpptUmax.text().strip(),
            "umin": self.textEdit_MpptUmin.text().strip(),
            "pdc_kw": self.textEdit_MpptPdc.text().strip(),
            "irradiance": self.textEdit_MpptIrradiance.text().strip(),
            "temperature": self.textEdit_MpptTemp.text().strip(),
            "material": self.comboBox_MpptMaterial.currentText(),
            "wait_s": self.textEdit_MpptWait.text().strip(),
            "point_s": self.textEdit_MpptPoint.text().strip(),
            "sample_s": self.textEdit_MpptSample.text().strip(),
            "nbt": "1" if self.checkBox_MpptNbt.isChecked() else "0",
            "path": self.textEdit_MpptReport.text().strip(),
        }

    def _refresh_conversion_voltages(self) -> None:
        if not self._conversion:
            return
        from utils.conversion_efficiency import conversion_voltage_points

        try:
            points = conversion_voltage_points(
                self._float(self.textEdit_Static_vmin.text(), 0.0),
                self._float(self.textEdit_Static_vmax.text(), 0.0),
            )
        except (TypeError, ValueError):
            points = []
        by_band = {item["band"]: item["vmp"] for item in points}
        for _label, edit in self._conv_mid_edits:
            band = edit.objectName().rsplit("_", 1)[-1]
            volts = by_band.get(band)
            edit.setText("" if volts is None else "%g" % volts)
        self._emit()

    def fill_factor(self) -> float:
        if self._conversion:
            return self._float(self.textEdit_Conv_FF.text(), 0.85)
        if self.en50530_active():
            return FF_BY_MATERIAL.get(self.comboBox_MpptMaterial.currentText(), 0.8)
        return FF_BY_MATERIAL.get(self.comboBox_Static_ff.currentText(), 0.8)

    def pmpp_w(self) -> float:
        if self.en50530_active():
            return self._float(self.textEdit_MpptPdc.text(), 7.995) * 1000.0
        return self._float(self.textEdit_Static_pmpp_w.text(), 7995.0)

    def measure_minutes(self) -> float:
        if self.en50530_active():
            return self._float(self.textEdit_MpptPoint.text(), 180.0) / 60.0
        return self._float(self.textEdit_Static_measure_min.text(), 15.0)

    def enabled_percents(self) -> List[float]:
        if self.en50530_active():
            from utils.en50530_static_mppt import PERCENTS

            found = []
            for boxes in self._cell_boxes:
                for pct, box in zip(PERCENTS, boxes):
                    if box.isChecked() and float(pct) not in found:
                        found.append(float(pct))
            return found
        enabled = []
        for pct, box in zip(POWER_PERCENTS, self._enable_boxes):
            if box.isChecked():
                enabled.append(float(pct))
        return enabled

    def _line(self, name: str, default: str) -> QtWidgets.QLineEdit:
        edit = QtWidgets.QLineEdit(default)
        edit.setObjectName(name)
        return edit

    def _set_matrix_cell(self, row: int, col: int, text: str) -> None:
        item = self.tableWidget_MpptMatrix.item(row, col)
        if item is None:
            item = QtWidgets.QTableWidgetItem()
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            self.tableWidget_MpptMatrix.setItem(row, col, item)
        item.setText(text)

    def point_minutes(self, percent: float) -> float:
        custom = self._row_minutes.get(float(percent))
        if custom is not None:
            return custom
        return self.measure_minutes()

    def point_power_w(self, percent: float) -> float:
        custom = self._row_power_w.get(float(percent))
        if custom is not None:
            return custom
        return self.pmpp_w() * float(percent) / 100.0

    def power_is_custom(self, percent: float) -> bool:
        return float(percent) in self._row_power_w

    def _on_master_minutes(self, _text: str = "") -> None:
        self._row_minutes.clear()
        self._emit()

    def _on_master_power(self, _text: str = "") -> None:
        self._row_power_w.clear()
        self._emit()

    def _on_power_item_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._filling or self._loading or item is None:
            return
        row = item.row()
        if row < 0 or row >= len(POWER_PERCENTS):
            return
        percent = float(POWER_PERCENTS[row])
        if item.column() == 2:
            try:
                self._row_power_w[percent] = float(item.text().strip())
            except (TypeError, ValueError):
                self._row_power_w.pop(percent, None)
        elif item.column() == 3:
            try:
                self._row_minutes[percent] = float(item.text().strip())
            except (TypeError, ValueError):
                self._row_minutes.pop(percent, None)
        else:
            return
        self._set_cell(row, 4, "%.0f" % (self.point_minutes(percent) * 60.0))
        self._write_duration_label()
        if not self._loading:
            self.profile_changed.emit()

    def _set_cell(self, row: int, col: int, text: str, editable: bool = False) -> None:
        self._filling = True
        try:
            item = self.tableWidget_StaticPower.item(row, col)
            if item is None:
                item = QtWidgets.QTableWidgetItem()
                self.tableWidget_StaticPower.setItem(row, col, item)
            flags = QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled
            if editable:
                flags |= QtCore.Qt.ItemIsEditable
            item.setFlags(flags)
            if item.text() != text:
                item.setText(text)
        finally:
            self._filling = False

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
        for row, pct in enumerate(POWER_PERCENTS):
            self._set_cell(row, 1, "%g" % pct)
            self._set_cell(row, 2, "%.0f" % self.point_power_w(pct), editable=True)
            minutes = self.point_minutes(pct)
            self._set_cell(row, 3, "%g" % minutes, editable=True)
            self._set_cell(row, 4, "%.0f" % (minutes * 60.0))
        self._write_duration_label()
        pmpp = self.pmpp_w()
        ff = self.fill_factor()
        material = (
            self.comboBox_MpptMaterial.currentText()
            if self.en50530_active()
            else self.comboBox_Static_ff.currentText()
        )
        self.label_eta.setText(
            "ηMPPT = 实取能量 / (Pmpp × 时间)    FF %s = %.2f    Pmpp = %.0f W"
            % (material, ff, pmpp)
        )
        if self.en50530_active():
            self._refresh_result_table()
        self._refresh_plot()

    def _write_duration_label(self) -> None:
        minutes = []
        for pct, box in zip(POWER_PERCENTS, self._enable_boxes):
            if box.isChecked():
                minutes.append(self.point_minutes(pct))
        if self._conversion:
            from utils.conversion_efficiency import (
                estimate_conversion_duration,
                format_conversion_duration,
            )

            try:
                wait_s = float(str(self.textEdit_ConvSegWait.text() or "0").strip() or "0")
            except (TypeError, ValueError):
                wait_s = 0.0
            estimate = estimate_conversion_duration(minutes, band_count=5, segment_wait_s=wait_s)
            self.label_total_duration.setText(format_conversion_duration(estimate, wait_s))
            return
        total_min = sum(minutes) * 3
        self.label_total_duration.setText(
            "预计总时长 ≈ %.0f min（%.2f h）= 勾选功率点 × Vmin/Vnom/Vmax。功率和测量时间可在表里改。"
            % (total_min, total_min / 60.0)
        )

    def _refresh_result_table(self) -> None:
        points = self.schedule_points()
        table = self.tableWidget_MpptResult
        table.setRowCount(len(points))
        for row, point in enumerate(points):
            values = (
                point["label"],
                "%g" % point["percent"],
                "%.1f" % point["vmp"],
                "%.4f" % point["imp"],
                "%.3f" % (point["p_w"] / 1000.0),
                "0%",
                "—",
            )
            for col, text in enumerate(values):
                item = table.item(row, col)
                if item is None:
                    item = QtWidgets.QTableWidgetItem()
                    item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
                    table.setItem(row, col, item)
                item.setText(text)
        wait_s = self._float(self.textEdit_MpptWait.text(), 0.0)
        point_s = self._float(self.textEdit_MpptPoint.text(), 0.0)
        if getattr(self, "label_MpptTotalTime", None) is not None:
            self.label_MpptTotalTime.setText(self._clock(len(points) * (wait_s + point_s)))
            self.label_MpptRunTime.setText("00:00:00")
            self.label_MpptRunStatus.setText("未开始")
            self.label_MpptProgress.setText("0%")

    def _select_preview(self, row: int, percent: Optional[float]) -> None:
        self._preview = (row, percent)
        self._emit()

    def _point_for_plot(self, points: List[dict]) -> Optional[dict]:
        if not points:
            return None
        preview = self._preview
        if not preview:
            return points[0]
        from utils.en50530_static_mppt import LEVELS

        row, percent = preview
        if row < 0 or row >= len(LEVELS):
            return points[0]
        key = LEVELS[row][0]
        if percent is not None:
            for point in points:
                if point["key"] == key and point["percent"] == float(percent):
                    return point
        for point in points:
            if point["key"] == key:
                return point
        return points[0]

    def _refresh_plot(self) -> None:
        if self.en50530_active():
            point = self._point_for_plot(self.schedule_points())
            if point is None:
                self.ivPlot.show_message("勾选电压档和功率点后，这里显示即将下发的曲线")
                for chart in (getattr(self, "_iv_chart", None), getattr(self, "_pv_chart", None)):
                    if chart is not None:
                        chart.show_message("未勾选功率点")
                return
            self.ivPlot.set_curve(
                point["vmp"], point["imp"], point["voc"], point["isc"], 100.0
            )
            for chart in (getattr(self, "_iv_chart", None), getattr(self, "_pv_chart", None)):
                if chart is not None:
                    chart.set_curve(point["vmp"], point["imp"], point["voc"], point["isc"], 100.0)
            return
        pmpp_kw = self.pmpp_w() / 1000.0
        vnom = self._float(self.textEdit_Static_vnom.text(), 650.0)
        try:
            ends = endpoints_from_pmpp(vnom, pmpp_kw, self.fill_factor())
        except ValueError:
            return
        self.ivPlot.set_curve(
            ends["vmp"], ends["imp"], ends["voc"], ends["isc"], self._selected_percent()
        )
