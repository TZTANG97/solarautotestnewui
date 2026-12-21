# -*- coding: utf-8 -*-
# 谐波电流项目配置 - 竖式步骤条布局（手写，非 pyuic5 生成）

from PyQt5 import QtCore, QtGui, QtWidgets
from components.timeline import TimelineWidget
from components.wt_config_content import build_wt3000_content, build_wt1800_content, build_wt1806e_content, build_wt5000_content
from components.dewetron_autotest_panel import DEFAULT_RATE_OPTIONS, HARMONIC_RATE_OPTION
from dialogs.Dialog_thaiguodianyashanbian import parse_power_group_tree

# 12 个谐波步骤的 widget objectName 规格（保持原有命名不变）
_HARMONIC_SPECS = [
    {"title": "谐波 1次",  "step_cb": "checkBox_S3",    "step_text": "step3",  "dc1_cb": "checkBox_S1_DC1_2",  "dc2_cb": "checkBox_S1_DC2_2",  "dc3_cb": "checkBox_S1_DC3_2",  "dc4_cb": "checkBox_S1_DC4_2",  "pf_te": "textEdit_S1_DC1_PF_2",  "pwr_lbl": "label_76", "pct_lbl": "label_47"},
    {"title": "谐波 2次",  "step_cb": "checkBox_S3_2",  "step_text": "step4",  "dc1_cb": "checkBox_S1_DC1_3",  "dc2_cb": "checkBox_S1_DC2_3",  "dc3_cb": "checkBox_S1_DC3_3",  "dc4_cb": "checkBox_S1_DC4_3",  "pf_te": "textEdit_S1_DC1_PF_3",  "pwr_lbl": "label_77", "pct_lbl": "label_49"},
    {"title": "谐波 3次",  "step_cb": "checkBox_S3_3",  "step_text": "step5",  "dc1_cb": "checkBox_S1_DC1_4",  "dc2_cb": "checkBox_S1_DC2_4",  "dc3_cb": "checkBox_S1_DC3_4",  "dc4_cb": "checkBox_S1_DC4_4",  "pf_te": "textEdit_S1_DC1_PF_4",  "pwr_lbl": "label_78", "pct_lbl": "label_50"},
    {"title": "谐波 4次",  "step_cb": "checkBox_S3_4",  "step_text": "step6",  "dc1_cb": "checkBox_S1_DC1_5",  "dc2_cb": "checkBox_S1_DC2_5",  "dc3_cb": "checkBox_S1_DC3_5",  "dc4_cb": "checkBox_S1_DC4_5",  "pf_te": "textEdit_S1_DC1_PF_5",  "pwr_lbl": "label_79", "pct_lbl": "label_51"},
    {"title": "谐波 5次",  "step_cb": "checkBox_S3_5",  "step_text": "step7",  "dc1_cb": "checkBox_S1_DC1_6",  "dc2_cb": "checkBox_S1_DC2_6",  "dc3_cb": "checkBox_S1_DC3_6",  "dc4_cb": "checkBox_S1_DC4_6",  "pf_te": "textEdit_S1_DC1_PF_6",  "pwr_lbl": "label_80", "pct_lbl": "label_52"},
    {"title": "谐波 6次",  "step_cb": "checkBox_S3_10", "step_text": "step8",  "dc1_cb": "checkBox_S1_DC1_10", "dc2_cb": "checkBox_S1_DC2_11", "dc3_cb": "checkBox_S1_DC3_10", "dc4_cb": "checkBox_S1_DC4_7",  "pf_te": "textEdit_S1_DC1_PF_10", "pwr_lbl": "label_82", "pct_lbl": "label_61"},
    {"title": "谐波 7次",  "step_cb": "checkBox_S3_6",  "step_text": "step9",  "dc1_cb": "checkBox_S1_DC1_11", "dc2_cb": "checkBox_S1_DC2_8",  "dc3_cb": "checkBox_S1_DC3_11", "dc4_cb": "checkBox_S1_DC3_15", "pf_te": "textEdit_S1_DC1_PF_9",  "pwr_lbl": "label_81", "pct_lbl": "label_55"},
    {"title": "谐波 8次",  "step_cb": "checkBox_S3_7",  "step_text": "step10", "dc1_cb": "checkBox_S1_DC1_7",  "dc2_cb": "checkBox_S1_DC2_9",  "dc3_cb": "checkBox_S1_DC3_8",  "dc4_cb": "checkBox_S1_DC3_14", "pf_te": "textEdit_S1_DC1_PF_7",  "pwr_lbl": "label_83", "pct_lbl": "label_53"},
    {"title": "谐波 9次",  "step_cb": "checkBox_S3_9",  "step_text": "step11", "dc1_cb": "checkBox_S1_DC1_9",  "dc2_cb": "checkBox_S1_DC2_10", "dc3_cb": "checkBox_S1_DC3_9",  "dc4_cb": "checkBox_S1_DC3_16", "pf_te": "textEdit_S1_DC1_PF_11", "pwr_lbl": "label_84", "pct_lbl": "label_56"},
    {"title": "谐波 10次", "step_cb": "checkBox_S3_8",  "step_text": "step12", "dc1_cb": "checkBox_S1_DC1_8",  "dc2_cb": "checkBox_S1_DC2_7",  "dc3_cb": "checkBox_S1_DC3_7",  "dc4_cb": "checkBox_S1_DC3_17", "pf_te": "textEdit_S1_DC1_PF_8",  "pwr_lbl": "label_85", "pct_lbl": "label_60"},
    {"title": "谐波 11次", "step_cb": "checkBox_S3_11", "step_text": "step13", "dc1_cb": "checkBox_S1_DC1_12", "dc2_cb": "checkBox_S1_DC2_12", "dc3_cb": "checkBox_S1_DC3_12", "dc4_cb": "checkBox_S1_DC3_13", "pf_te": "textEdit_S1_DC1_PF_12", "pwr_lbl": "label_86", "pct_lbl": "label_62"},
]


class Ui_Dialog_thaixiebodianliu(object):
    def setupUi(self, Dialog_thaixiebodianliu):
        Dialog_thaixiebodianliu.setObjectName("Dialog_thaixiebodianliu")
        Dialog_thaixiebodianliu.resize(1300, 850)
        Dialog_thaixiebodianliu.setMinimumSize(QtCore.QSize(1200, 750))
        icon = QtGui.QIcon()
        icon.addPixmap(QtGui.QPixmap(".\\ui_files\\logo.jpg"), QtGui.QIcon.Normal, QtGui.QIcon.On)
        Dialog_thaixiebodianliu.setWindowIcon(icon)

        # ── 主布局（上下结构） ──
        mainLayout = QtWidgets.QVBoxLayout(Dialog_thaixiebodianliu)
        mainLayout.setContentsMargins(0, 0, 0, 0)
        mainLayout.setSpacing(0)

        # ══════════════════════════════════════
        # 顶部工具栏（按钮 + 横向步骤条）
        # ══════════════════════════════════════
        topBar = QtWidgets.QWidget()
        topBar.setFixedHeight(56)
        topBar.setStyleSheet("QWidget { background-color: #f8fafc; border-bottom: 1px solid #e2e8f0; }")
        topLayout = QtWidgets.QHBoxLayout(topBar)
        topLayout.setContentsMargins(12, 0, 12, 0)
        topLayout.setSpacing(8)

        self.pushButton_TestAppend = QtWidgets.QPushButton("测试追加")
        self.pushButton_TestAppend.setObjectName("pushButton_TestAppend")
        self.pushButton_TestAppend.setStyleSheet("""
            QPushButton { background-color: #8b5cf6; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; font-weight: bold; }
            QPushButton:hover { background-color: #7c3aed; }
        """)
        topLayout.addWidget(self.pushButton_TestAppend)

        self.pushButton_ReadSettingFile = QtWidgets.QPushButton("读取设定")
        self.pushButton_ReadSettingFile.setObjectName("pushButton_ReadSettingFile")
        self.pushButton_ReadSettingFile.setStyleSheet("""
            QPushButton { background-color: #3b82f6; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; }
            QPushButton:hover { background-color: #2563eb; }
        """)
        topLayout.addWidget(self.pushButton_ReadSettingFile)

        self.pushButton_SaveSettingFile = QtWidgets.QPushButton("保存设定")
        self.pushButton_SaveSettingFile.setObjectName("pushButton_SaveSettingFile")
        self.pushButton_SaveSettingFile.setStyleSheet("""
            QPushButton { background-color: #10b981; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; }
            QPushButton:hover { background-color: #059669; }
        """)
        topLayout.addWidget(self.pushButton_SaveSettingFile)

        # 数据查看按钮（德威创模式专用，默认隐藏）
        self.pushButton_DEW_DataViewer = QtWidgets.QPushButton("数据查看")
        self.pushButton_DEW_DataViewer.setObjectName("pushButton_DEW_DataViewer")
        self.pushButton_DEW_DataViewer.setStyleSheet("""
            QPushButton { background-color: #f59e0b; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; font-weight: bold; }
            QPushButton:hover { background-color: #d97706; }
        """)
        self.pushButton_DEW_DataViewer.hide()  # 默认隐藏，切换到德威创模式时显示
        topLayout.addWidget(self.pushButton_DEW_DataViewer)

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.VLine)
        sep.setStyleSheet("color: #cbd5e1; border: none; max-width: 1px;")
        topLayout.addWidget(sep)

        settingsTitle = QtWidgets.QLabel("项目设置")
        settingsTitle.setStyleSheet("font-size: 13px; font-weight: bold; color: #1e293b; background: transparent; border: none;")
        topLayout.addWidget(settingsTitle)
        self.label_append_count = QtWidgets.QLabel("0")
        self.label_append_count.setStyleSheet(
            "font-size: 12px; font-weight: bold; color: #8b5cf6; background-color: #ede9fe; "
            "border-radius: 10px; padding: 2px 8px; border: none;"
        )
        self.label_append_count.setAlignment(QtCore.Qt.AlignCenter)
        topLayout.addWidget(self.label_append_count)

        self.pushButton_ResetCount = QtWidgets.QPushButton("重置")
        self.pushButton_ResetCount.setObjectName("pushButton_ResetCount")
        self.pushButton_ResetCount.setStyleSheet("""
            QPushButton { background-color: #ef4444; color: white; border: none; border-radius: 4px;
                          padding: 4px 10px; font-size: 11px; }
            QPushButton:hover { background-color: #dc2626; }
        """)
        topLayout.addWidget(self.pushButton_ResetCount)

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.VLine)
        sep.setStyleSheet("color: #cbd5e1; border: none; max-width: 1px;")
        topLayout.addWidget(sep)

        # ── 模式切换（WT3000谐波 / 德威创模式） ──
        self._radio_group = QtWidgets.QButtonGroup(None)
        self._radio_group.setExclusive(True)

        self.radio_wt3000 = QtWidgets.QRadioButton("WT3000谐波")
        self.radio_wt3000.setChecked(True)
        self.radio_wt3000.setStyleSheet("font-size: 12px; font-weight: bold; color: #1e293b; background: transparent;")
        self._radio_group.addButton(self.radio_wt3000, 0)
        topLayout.addWidget(self.radio_wt3000)

        self.radio_dewetron = QtWidgets.QRadioButton("德威创模式")
        self.radio_dewetron.setStyleSheet("font-size: 12px; font-weight: bold; color: #1e293b; background: transparent;")
        self._radio_group.addButton(self.radio_dewetron, 1)
        topLayout.addWidget(self.radio_dewetron)

        # 国家标准（默认泰国=现行；切换才改功率点/频率，不碰 WT/德威创）
        stdLabel = QtWidgets.QLabel("国家标准")
        stdLabel.setStyleSheet(
            "font-size: 12px; color: #475569; background: transparent; border: none;"
        )
        topLayout.addWidget(stdLabel)
        self.comboBox_SolarStandard = QtWidgets.QComboBox()
        self.comboBox_SolarStandard.setObjectName("comboBox_SolarStandard")
        self.comboBox_SolarStandard.setFixedWidth(280)
        self.comboBox_SolarStandard.setStyleSheet(
            "QComboBox { font-size: 12px; padding: 2px 6px; background: white; }"
        )
        try:
            from utils.iot_harmonic_standard import list_harmonic_standard_options

            for opt in list_harmonic_standard_options():
                self.comboBox_SolarStandard.addItem(str(opt["label"]), str(opt["id"]))
        except Exception:
            self.comboBox_SolarStandard.addItem("泰国 PEA/MEA（现行）", "thai")
        self.comboBox_SolarStandard.setCurrentIndex(0)
        self._solar_standard = str(self.comboBox_SolarStandard.currentData() or "thai")
        self.comboBox_SolarStandard.currentIndexChanged.connect(self._on_solar_standard_changed)
        topLayout.addWidget(self.comboBox_SolarStandard)

        topLayout.addStretch()

        self._step_labels = []
        step_titles = ["① AC/DC 电源", "② 功率分析仪", "③ 谐波设置", "④ 关机设置"]
        for i, title in enumerate(step_titles):
            lbl = QtWidgets.QLabel(title)
            lbl.setObjectName(f"step_indicator_{i}")
            lbl.setCursor(QtCore.Qt.PointingHandCursor)
            lbl.setStyleSheet("""
                QLabel {
                    padding: 6px 12px; font-size: 12px; color: #64748b;
                    border-bottom: 3px solid transparent; border-radius: 0;
                    background: transparent;
                }
                QLabel:hover { background-color: #f1f5f9; }
            """)
            lbl.mousePressEvent = lambda event, idx=i: self._switch_step(idx)
            topLayout.addWidget(lbl)
            self._step_labels.append(lbl)

        mainLayout.addWidget(topBar)

        self.stackedWidget = QtWidgets.QStackedWidget()
        self.stackedWidget.setStyleSheet("background-color: white;")
        mainLayout.addWidget(self.stackedWidget, 1)

        # ── 构建各步骤页面 ──
        self._build_step1()           # AC/DC 电源
        self._build_step2()           # 功率分析仪
        self._build_step3_harmonics() # 谐波设置（timeline + card）
        self._build_step13()          # 关机设置

        self._mode = 'wt3000'
        self._apply_harmonic_order_defaults()
        self._wire_recording_mode()

        # 默认显示第一页
        self._switch_step(0)

        # ── 隐藏提交按钮（保留 objectName 供兼容） ──
        self.pushButton_Send = QtWidgets.QPushButton()
        self.pushButton_Send.setObjectName("pushButton_Send")
        self.pushButton_Send.setVisible(False)

        self.retranslateUi(Dialog_thaixiebodianliu)
        QtCore.QMetaObject.connectSlotsByName(Dialog_thaixiebodianliu)

    # ══════════════════════════════════════════════
    # 步骤切换
    # ══════════════════════════════════════════════
    def _switch_step(self, index):
        self.stackedWidget.setCurrentIndex(index)
        for i, lbl in enumerate(self._step_labels):
            if i == index:
                lbl.setStyleSheet("""
                    QLabel {
                        padding: 6px 8px; font-size: 11px; font-weight: bold; color: #7c3aed;
                        border-bottom: 3px solid #8b5cf6; border-radius: 0;
                        background-color: #f3e8ff;
                    }
                """)
            else:
                lbl.setStyleSheet("""
                    QLabel {
                        padding: 6px 8px; font-size: 11px; color: #64748b;
                        border-bottom: 3px solid transparent; border-radius: 0;
                        background: transparent;
                    }
                    QLabel:hover { background-color: #f1f5f9; }
                """)

    # ══════════════════════════════════════════════
    # 通用样式常量
    # ══════════════════════════════════════════════
    _GRP_STYLE = "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }"
    _INPUT_STYLE = (
        "QTextEdit { border: 1px solid #d1d5db; border-radius: 4px; padding: 2px 4px; "
        "font-size: 12px; background-color: #f9fafb; }"
    )
    _COMBO_STYLE = (
        "QComboBox { border: 1px solid #d1d5db; border-radius: 4px; padding: 4px 8px; "
        "font-size: 12px; background-color: #f9fafb; min-width: 90px; }"
    )
    _CB_STYLE = "QCheckBox { font-size: 12px; spacing: 6px; }"
    _LABEL_STYLE = "font-size: 12px; color: #475569;"
    _HEADER_STYLE = "font-weight: bold; color: #475569; font-size: 12px;"

    def _make_input(self, name, parent=None, default="", width=80, height=28):
        """创建统一样式的 QTextEdit 输入框。"""
        te = QtWidgets.QTextEdit()
        te.setObjectName(name)
        te.setFixedSize(width, height)
        te.setStyleSheet(self._INPUT_STYLE)
        if default:
            te.setText(default)
        if parent is not None:
            setattr(self, name, te)
        return te

    def _make_combo(self, name, items, parent=None, width=100):
        """创建统一样式的 QComboBox。"""
        cb = QtWidgets.QComboBox()
        cb.setObjectName(name)
        cb.addItems(items)
        cb.setFixedWidth(width)
        cb.setStyleSheet(self._COMBO_STYLE)
        if parent is not None:
            setattr(self, name, cb)
        return cb

    def _make_checkbox(self, name, text, checked=True, parent=None):
        """创建统一样式的 QCheckBox。"""
        cb = QtWidgets.QCheckBox(text)
        cb.setChecked(checked)
        cb.setObjectName(name)
        cb.setStyleSheet(self._CB_STYLE)
        if parent is not None:
            setattr(self, name, cb)
        return cb

    def _make_label(self, text, style=None):
        """创建统一标签。"""
        lbl = QtWidgets.QLabel(text)
        lbl.setStyleSheet(style or self._LABEL_STYLE)
        return lbl

    def _make_radio(self, name, text, parent=None, checked=False):
        """创建统一样式的 QRadioButton。"""
        rb = QtWidgets.QRadioButton(text)
        rb.setObjectName(name)
        rb.setStyleSheet(
            "QRadioButton { spacing: 8px; font-size: 13px; font-weight: bold; padding: 4px 8px; }"
            "QRadioButton::indicator { width: 16px; height: 16px; border: 2px solid #cbd5e1; border-radius: 10px; }"
            "QRadioButton::indicator:checked { background-color: #8b5cf6; border-color: #8b5cf6; }"
        )
        if parent is not None:
            setattr(self, name, rb)
        if checked:
            rb.setChecked(True)
        return rb

    # ══════════════════════════════════════════════
    # Step 1: AC/DC 电源 + 时序
    # ══════════════════════════════════════════════
    def _build_step1(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── AC 电源组 ──
        grp_ac = QtWidgets.QGroupBox()
        grp_ac.setObjectName("groupBox_2")
        grp_ac.setTitle("交流电源设置")
        grp_ac.setStyleSheet(self._GRP_STYLE)
        acGrid = QtWidgets.QGridLayout(grp_ac)
        acGrid.setSpacing(8)
        acGrid.setContentsMargins(12, 20, 12, 12)

        self.checkBox_S1 = self._make_checkbox("checkBox_S1", "step1")
        acGrid.addWidget(self.checkBox_S1, 0, 0)
        acGrid.addItem(
            QtWidgets.QSpacerItem(
                16, 0, QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Minimum
            ),
            0, 1,
        )

        # Row 0: 交流电源开关 + 相模式 + 频率
        lbl = self._make_label("交流电源", self._HEADER_STYLE)
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        acGrid.addWidget(lbl, 0, 2)
        self.comboBox_S1_AC = self._make_combo("comboBox_S1_AC", ["开启", "关闭"])
        acGrid.addWidget(self.comboBox_S1_AC, 0, 3)

        lbl = self._make_label("相模式:")
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        acGrid.addWidget(lbl, 0, 6)
        self.comboBox_S1_AC_2 = self._make_combo("comboBox_S1_AC_2", ["单相", "三相"])
        self.comboBox_S1_AC_2.setCurrentText("三相")
        acGrid.addWidget(self.comboBox_S1_AC_2, 0, 7)

        lbl = self._make_label("频率:")
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        acGrid.addWidget(lbl, 0, 10)
        self.textEdit_S1_AC_FR = self._make_input("textEdit_S1_AC_FR", default="50")
        acGrid.addWidget(self.textEdit_S1_AC_FR, 0, 11)
        acGrid.addWidget(self._make_label("Hz"), 0, 12)

        # Row 1: 三路交流电压（与上一行按列对齐）
        lbl = self._make_label("交流电压1:")
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        acGrid.addWidget(lbl, 1, 2)
        self.textEdit_S1_AC_VOLT = self._make_input("textEdit_S1_AC_VOLT", default="230")
        acGrid.addWidget(self.textEdit_S1_AC_VOLT, 1, 3)
        acGrid.addWidget(self._make_label("V"), 1, 4)

        lbl = self._make_label("交流电压2:")
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        acGrid.addWidget(lbl, 1, 6)
        self.textEdit_S1_AC_VOLT_2 = self._make_input("textEdit_S1_AC_VOLT_2", default="230")
        acGrid.addWidget(self.textEdit_S1_AC_VOLT_2, 1, 7)
        acGrid.addWidget(self._make_label("V"), 1, 8)

        lbl = self._make_label("交流电压3:")
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        acGrid.addWidget(lbl, 1, 10)
        self.textEdit_S1_AC_VOLT_3 = self._make_input("textEdit_S1_AC_VOLT_3", default="230")
        acGrid.addWidget(self.textEdit_S1_AC_VOLT_3, 1, 11)
        acGrid.addWidget(self._make_label("V"), 1, 12)

        # 组间空白列吸收多余宽度，保证三组横向分布、标签与控件紧贴
        for gap_col in (5, 9, 13):
            acGrid.addItem(
                QtWidgets.QSpacerItem(
                    0, 0, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum
                ),
                0, gap_col,
            )
            acGrid.setColumnStretch(gap_col, 1)

        layout.addWidget(grp_ac)

        # ── DC 电源组 (4 channels) ──
        grp_dc = QtWidgets.QGroupBox()
        grp_dc.setObjectName("groupBox_6")
        grp_dc.setTitle("直流电源设置")
        grp_dc.setStyleSheet(self._GRP_STYLE)
        dcGrid = QtWidgets.QGridLayout(grp_dc)
        dcGrid.setSpacing(6)
        dcGrid.setContentsMargins(12, 20, 12, 12)

        # 表头
        dc_headers = ["通道", "开关", "Vmp(V)", "Imp(A)", "Voc(V)", "Isc(A)", "功率(%)"]
        for c, h in enumerate(dc_headers):
            lbl = self._make_label(h, self._HEADER_STYLE)
            lbl.setAlignment(QtCore.Qt.AlignCenter)
            dcGrid.addWidget(lbl, 0, c)

        # DC1
        self.checkBox_S1_DC1 = self._make_checkbox("checkBox_S1_DC1", "直流电源1")
        dcGrid.addWidget(self.checkBox_S1_DC1, 1, 0)
        self.comboBox_S1_DC1 = self._make_combo("comboBox_S1_DC1", ["开启", "关闭"])
        dcGrid.addWidget(self.comboBox_S1_DC1, 1, 1)
        for c, n in enumerate(["textEdit_S1_DC1_VOLT", "textEdit_S1_DC1_CURR", "textEdit_S1_DC1_Voc",
                               "textEdit_S1_DC1_Isc", "textEdit_S1_DC1_PF"], start=2):
            te = self._make_input(n, parent=True, default="220" if c == 2 else ("10" if c in (3, 5) else ("220" if c == 4 else "100"))
            )
            dcGrid.addWidget(te, 1, c)

        # DC2
        self.checkBox_S1_DC2 = self._make_checkbox("checkBox_S1_DC2", "直流电源2")
        dcGrid.addWidget(self.checkBox_S1_DC2, 2, 0)
        self.comboBox_S1_DC2 = self._make_combo("comboBox_S1_DC2", ["开启", "关闭"])
        dcGrid.addWidget(self.comboBox_S1_DC2, 2, 1)
        for c, n in enumerate(["textEdit_S1_DC2_VOLT", "textEdit_S1_DC2_CURR", "textEdit_S1_DC2_Voc",
                               "textEdit_S1_DC2_Isc", "textEdit_S1_DC2_PF"], start=2):
            te = self._make_input(n, parent=True, default="220" if c == 2 else ("10" if c in (3, 5) else ("220" if c == 4 else "100"))
            )
            dcGrid.addWidget(te, 2, c)

        # DC3
        self.checkBox_S1_DC3 = self._make_checkbox("checkBox_S1_DC3", "直流电源3")
        dcGrid.addWidget(self.checkBox_S1_DC3, 3, 0)
        self.comboBox_S1_DC3 = self._make_combo("comboBox_S1_DC3", ["开启", "关闭"])
        dcGrid.addWidget(self.comboBox_S1_DC3, 3, 1)
        for c, n in enumerate(["textEdit_S1_DC3_VOLT", "textEdit_S1_DC3_CURR", "textEdit_S1_DC3_Voc",
                               "textEdit_S1_DC3_Isc", "textEdit_S1_DC3_PF"], start=2):
            te = self._make_input(n, parent=True, default="220" if c == 2 else ("10" if c in (3, 5) else ("220" if c == 4 else "100"))
            )
            dcGrid.addWidget(te, 3, c)

        # DC4
        self.checkBox_S1_DC4 = self._make_checkbox("checkBox_S1_DC4", "直流电源4")
        dcGrid.addWidget(self.checkBox_S1_DC4, 4, 0)
        self.comboBox_S1_DC4 = self._make_combo("comboBox_S1_DC4", ["开启", "关闭"])
        dcGrid.addWidget(self.comboBox_S1_DC4, 4, 1)
        for c, n in enumerate(["textEdit_S1_DC4_VOLT", "textEdit_S1_DC4_CURR", "textEdit_S1_DC4_Voc",
                               "textEdit_S1_DC4_Isc", "textEdit_S1_DC4_PF"], start=2):
            te = self._make_input(n, parent=True, default="220" if c == 2 else ("10" if c in (3, 5) else ("220" if c == 4 else "100"))
            )
            dcGrid.addWidget(te, 4, c)

        layout.addWidget(grp_dc)

        # ── 时序组 ──
        grp_time = QtWidgets.QGroupBox()
        grp_time.setObjectName("groupBox_5")
        grp_time.setTitle("时序设置")
        grp_time.setStyleSheet(self._GRP_STYLE)
        tLayout = QtWidgets.QVBoxLayout(grp_time)
        tLayout.setSpacing(8)
        tLayout.setContentsMargins(12, 20, 12, 12)

        timingRow = QtWidgets.QHBoxLayout()
        timingRow.setSpacing(8)

        timingRow.addWidget(self._make_label("等待时间:"))
        self.textEdit_S1_ACWaitTIME = self._make_input("textEdit_S1_ACWaitTIME", default="3")
        timingRow.addWidget(self.textEdit_S1_ACWaitTIME)
        self.comboBox_S1_ACWaitTIME = self._make_combo("comboBox_S1_ACWaitTIME", ["秒", "分钟", "毫秒"])
        timingRow.addWidget(self.comboBox_S1_ACWaitTIME)

        timingRow.addStretch(1)

        timingRow.addWidget(self._make_label("启机时间:"))
        self.textEdit_S1_TIME = self._make_input("textEdit_S1_TIME", default="5")
        timingRow.addWidget(self.textEdit_S1_TIME)
        self.comboBox_S1_TIME = self._make_combo("comboBox_S1_TIME", ["分钟", "秒", "毫秒"])
        timingRow.addWidget(self.comboBox_S1_TIME)

        timingRow.addStretch(1)
        tLayout.addLayout(timingRow)

        # 积分测试
        integralRow = QtWidgets.QHBoxLayout()
        integralRow.setSpacing(8)
        self.checkBox_S1_Integral = self._make_checkbox("checkBox_S1_Integral", "积分测试")
        integralRow.addWidget(self.checkBox_S1_Integral)
        self.comboBox_S1_Integral = self._make_combo("comboBox_S1_Integral", ["关闭", "开启"])
        integralRow.addWidget(self.comboBox_S1_Integral)
        integralRow.addStretch(1)
        tLayout.addLayout(integralRow)

        layout.addWidget(grp_time)
        layout.addStretch()

        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 2: 功率分析仪（WT3000 / DEWETRON 双模式）
    # ══════════════════════════════════════════════
    def _build_step2(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── 步骤2 启用复选框 ──
        self.checkBox_S2 = self._make_checkbox("checkBox_S2", "step2", parent=self)
        layout.addWidget(self.checkBox_S2)

        # ── QStackedWidget：页面0=WT，页面1=DEWETRON ──
        self._step2Stacked = QtWidgets.QStackedWidget()

        # ── 页面 0: WT3000/WT1800/WT1806E/WT5000 ──
        wt_page = QtWidgets.QWidget()
        wt_page.setStyleSheet("background-color: white;")
        wt_layout = QtWidgets.QVBoxLayout(wt_page)
        wt_layout.setContentsMargins(0, 0, 0, 0)

        wt_grp = QtWidgets.QGroupBox()
        wt_grp.setTitle("功率分析仪配置")
        wt_grp.setStyleSheet(self._GRP_STYLE)
        gLayout = QtWidgets.QGridLayout(wt_grp)
        gLayout.setSpacing(10)
        gLayout.setContentsMargins(16, 24, 16, 12)

        # Radio buttons（单选，默认 WT3000）
        self.radioButton_S2_WT3000 = self._make_radio("radio_S2_WT3000", "WT3000", parent=self, checked=True)
        self.radioButton_S2_WT1800 = self._make_radio("radio_S2_WT1800", "WT1800", parent=self)
        self.radioButton_S2_WT1806E = self._make_radio("radio_S2_WT1806E", "WT1806E", parent=self)
        self.radioButton_S2_WT5000 = self._make_radio("radio_S2_WT5000", "WT5000", parent=self)

        self._wt_radio_group = QtWidgets.QButtonGroup(None)
        self._wt_radio_group.addButton(self.radioButton_S2_WT3000, 0)
        self._wt_radio_group.addButton(self.radioButton_S2_WT1800, 1)
        self._wt_radio_group.addButton(self.radioButton_S2_WT1806E, 2)
        self._wt_radio_group.addButton(self.radioButton_S2_WT5000, 3)

        radio_layout = QtWidgets.QHBoxLayout()
        radio_layout.setSpacing(24)
        radio_layout.setContentsMargins(8, 0, 0, 0)
        for rb in [self.radioButton_S2_WT3000, self.radioButton_S2_WT1800,
                   self.radioButton_S2_WT1806E, self.radioButton_S2_WT5000]:
            radio_layout.addWidget(rb)
        radio_layout.addStretch()
        gLayout.addLayout(radio_layout, 0, 1, 1, 3)

        # QStackedWidget 承载 4 个 WT 配置页面
        self._wtStacked = QtWidgets.QStackedWidget()
        page0 = build_wt3000_content(self)
        self._wtStacked.addWidget(page0)   # index 0
        page1 = build_wt1800_content(self)
        self._wtStacked.addWidget(page1)   # index 1
        page2 = build_wt1806e_content(self)
        self._wtStacked.addWidget(page2)   # index 2
        page3 = build_wt5000_content(self)
        self._wtStacked.addWidget(page3)   # index 3

        gLayout.addWidget(self._wtStacked, 1, 0, 1, 4)

        # WT Radio 切换联动
        def _on_wt_radio_toggled(btn, checked):
            if checked:
                btn_id = self._wt_radio_group.id(btn)
                self._wtStacked.setCurrentIndex(btn_id)

        self._wt_radio_group.buttonToggled.connect(_on_wt_radio_toggled)

        wt_layout.addWidget(wt_grp)
        self._step2Stacked.addWidget(wt_page)   # index 0

        # ── 页面 1: DEWETRON 谐波配置 ──
        dew_page = QtWidgets.QWidget()
        dew_page.setStyleSheet("background-color: white;")
        dew_layout = QtWidgets.QVBoxLayout(dew_page)
        dew_layout.setContentsMargins(16, 16, 16, 16)
        dew_layout.setSpacing(12)

        # ── Group 1: DEWETRON 谐波测量配置 ──
        dew_group = QtWidgets.QGroupBox()
        dew_group.setTitle("DEWETRON 谐波测量配置")
        dew_group.setStyleSheet(self._GRP_STYLE)
        formLayout = QtWidgets.QFormLayout(dew_group)
        formLayout.setSpacing(10)
        formLayout.setContentsMargins(16, 24, 16, 12)

        # 谐波/简谐波 开关
        self.checkBox_DEW_HarmonicEnabled = QtWidgets.QCheckBox("谐波/简谐波")
        self.checkBox_DEW_HarmonicEnabled.setChecked(True)
        self.checkBox_DEW_HarmonicEnabled.setObjectName("checkBox_DEW_HarmonicEnabled")
        formLayout.addRow(self.checkBox_DEW_HarmonicEnabled)

        # 最大谐波次数
        self.spinBox_DEW_MaxHarmonicOrder = QtWidgets.QSpinBox()
        self.spinBox_DEW_MaxHarmonicOrder.setObjectName("spinBox_DEW_MaxHarmonicOrder")
        self.spinBox_DEW_MaxHarmonicOrder.setRange(1, 100)
        self.spinBox_DEW_MaxHarmonicOrder.setValue(50)
        self.spinBox_DEW_MaxHarmonicOrder.setFixedWidth(120)
        formLayout.addRow("最大谐波次数:", self.spinBox_DEW_MaxHarmonicOrder)

        # THD计算谐波次数
        self.spinBox_DEW_THDOrder = QtWidgets.QSpinBox()
        self.spinBox_DEW_THDOrder.setObjectName("spinBox_DEW_THDOrder")
        self.spinBox_DEW_THDOrder.setRange(1, 100)
        self.spinBox_DEW_THDOrder.setValue(40)
        self.spinBox_DEW_THDOrder.setFixedWidth(120)
        formLayout.addRow("THD计算谐波次数:", self.spinBox_DEW_THDOrder)

        # Grouping type
        self.comboBox_DEW_GroupingType = QtWidgets.QComboBox()
        self.comboBox_DEW_GroupingType.setObjectName("comboBox_DEW_GroupingType")
        self.comboBox_DEW_GroupingType.addItems(["无", "类型1-IEC61000-4-7-5.6(9)", "类型1-IEC61000-4-7-5.1(8)"])
        self.comboBox_DEW_GroupingType.setFixedWidth(250)
        formLayout.addRow("Grouping type:", self.comboBox_DEW_GroupingType)

        # 最大刷新率（与共用 Dewetron 面板一致，含 200/500/1000 + SYNC）
        self.comboBox_DEW_MaxRefreshRate = QtWidgets.QComboBox()
        self.comboBox_DEW_MaxRefreshRate.setObjectName("comboBox_DEW_MaxRefreshRate")
        _rate_opts = list(DEFAULT_RATE_OPTIONS)
        if HARMONIC_RATE_OPTION not in _rate_opts:
            _rate_opts.append(HARMONIC_RATE_OPTION)
        self.comboBox_DEW_MaxRefreshRate.addItems(_rate_opts)
        self.comboBox_DEW_MaxRefreshRate.setCurrentText(HARMONIC_RATE_OPTION)
        self.comboBox_DEW_MaxRefreshRate.setEditable(True)
        self.comboBox_DEW_MaxRefreshRate.setFixedWidth(200)
        formLayout.addRow("最大刷新率:", self.comboBox_DEW_MaxRefreshRate)

        dew_layout.addWidget(dew_group)

        # ── Group 2: 文件设置 ──
        file_group = QtWidgets.QGroupBox()
        file_group.setTitle("文件设置")
        file_group.setStyleSheet(self._GRP_STYLE)
        fileFormLayout = QtWidgets.QFormLayout(file_group)
        fileFormLayout.setSpacing(10)
        fileFormLayout.setContentsMargins(16, 24, 16, 12)

        # 启用多文件存储
        self.checkBox_DEW_MultiFileStorage = QtWidgets.QCheckBox("启用多文件存储")
        self.checkBox_DEW_MultiFileStorage.setChecked(True)
        self.checkBox_DEW_MultiFileStorage.setObjectName("checkBox_DEW_MultiFileStorage")
        fileFormLayout.addRow(self.checkBox_DEW_MultiFileStorage)

        # 按时间分割文件
        self.checkBox_DEW_SplitByTime = QtWidgets.QCheckBox("按时间分割文件")
        self.checkBox_DEW_SplitByTime.setChecked(True)
        self.checkBox_DEW_SplitByTime.setObjectName("checkBox_DEW_SplitByTime")
        fileFormLayout.addRow(self.checkBox_DEW_SplitByTime)

        self.spinBox_DEW_SplitTime = QtWidgets.QSpinBox()
        self.spinBox_DEW_SplitTime.setObjectName("spinBox_DEW_SplitTime")
        self.spinBox_DEW_SplitTime.setRange(1, 3600)
        self.spinBox_DEW_SplitTime.setValue(305)
        self.spinBox_DEW_SplitTime.setFixedWidth(120)
        _split_time_container = QtWidgets.QWidget()
        _st_h = QtWidgets.QHBoxLayout(_split_time_container)
        _st_h.setContentsMargins(0, 0, 0, 0)
        _st_h.setSpacing(4)
        _st_h.addWidget(self.spinBox_DEW_SplitTime)
        _st_h.addWidget(QtWidgets.QLabel("秒"))
        _st_h.addStretch()
        fileFormLayout.addRow("文件分割时间:", _split_time_container)

        # 创建子文件夹
        self.checkBox_DEW_CreateSubfolder = QtWidgets.QCheckBox("创建子文件夹")
        self.checkBox_DEW_CreateSubfolder.setChecked(False)
        self.checkBox_DEW_CreateSubfolder.setObjectName("checkBox_DEW_CreateSubfolder")
        fileFormLayout.addRow(self.checkBox_DEW_CreateSubfolder)

        # 多文件存储联动：关闭时禁用子项
        def _on_multi_file_toggled(checked):
            self.checkBox_DEW_SplitByTime.setEnabled(checked)
            self.spinBox_DEW_SplitTime.setEnabled(checked and self.checkBox_DEW_SplitByTime.isChecked())
            self.checkBox_DEW_CreateSubfolder.setEnabled(checked)
        self.checkBox_DEW_MultiFileStorage.toggled.connect(_on_multi_file_toggled)

        # 按时间分割联动：启用时才允许设置时间
        def _on_split_by_time_toggled(checked):
            self.spinBox_DEW_SplitTime.setEnabled(checked)
        self.checkBox_DEW_SplitByTime.toggled.connect(_on_split_by_time_toggled)

        _on_multi_file_toggled(self.checkBox_DEW_MultiFileStorage.isChecked())

        dew_layout.addWidget(file_group)

        # ── Group 3: DEWETRON 导出设置（采集字段） ──
        export_group = QtWidgets.QGroupBox()
        export_group.setTitle("DEWETRON 导出设置")
        export_group.setStyleSheet(self._GRP_STYLE)
        export_form = QtWidgets.QFormLayout(export_group)
        export_form.setSpacing(10)
        export_form.setContentsMargins(16, 24, 16, 12)

        self.spinBox_DEW_DecimalPlaces = QtWidgets.QSpinBox()
        self.spinBox_DEW_DecimalPlaces.setRange(0, 6)
        self.spinBox_DEW_DecimalPlaces.setValue(3)
        self.spinBox_DEW_DecimalPlaces.setFixedWidth(80)
        self.spinBox_DEW_DecimalPlaces.setObjectName("spinBox_DEW_DecimalPlaces")
        export_form.addRow("保留小数位数:", self.spinBox_DEW_DecimalPlaces)

        self.checkBox_DEW_RealtimeWaveform = QtWidgets.QCheckBox("启用实时波形显示")
        self.checkBox_DEW_RealtimeWaveform.setChecked(False)
        self.checkBox_DEW_RealtimeWaveform.setObjectName("checkBox_DEW_RealtimeWaveform")
        export_form.addRow("实时波形:", self.checkBox_DEW_RealtimeWaveform)

        self.checkBox_DEW_ExportAbsTime = QtWidgets.QCheckBox(
            "CSV 增加绝对时间戳列（设备 ABS-TIME）"
        )
        self.checkBox_DEW_ExportAbsTime.setChecked(False)
        self.checkBox_DEW_ExportAbsTime.setObjectName("checkBox_DEW_ExportAbsTime")
        self.checkBox_DEW_ExportAbsTime.setToolTip(
            "导出时在 Time [s] 前增加 Abs Time 列，来自 Oxygen NUMERIC 的 ABS-TIME。"
        )
        export_form.addRow("绝对时间:", self.checkBox_DEW_ExportAbsTime)

        self.checkBox_DEW_KeepOxygenDmd = QtWidgets.QCheckBox(
            "保留 Oxygen 原始 .dmd 录波到保存目录"
        )
        self.checkBox_DEW_KeepOxygenDmd.setChecked(False)
        self.checkBox_DEW_KeepOxygenDmd.setObjectName("checkBox_DEW_KeepOxygenDmd")
        self.checkBox_DEW_KeepOxygenDmd.setToolTip(
            "试验过程中启动 :STORE 录波；结束后把 .dmd 复制/保留到与 CSV 相同的保存目录。"
        )
        export_form.addRow("原始录波:", self.checkBox_DEW_KeepOxygenDmd)

        self.treeWidget_DEW_ExportFields = QtWidgets.QTreeWidget()
        self.treeWidget_DEW_ExportFields.setHeaderLabel("导出字段选择")
        self.treeWidget_DEW_ExportFields.setMinimumHeight(260)
        self.treeWidget_DEW_ExportFields.setObjectName("treeWidget_DEW_ExportFields")
        self.treeWidget_DEW_ExportFields.setStyleSheet("""
            QTreeWidget {
                background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px;
                padding: 4px; font-size: 12px; color: #1e293b; outline: none;
            }
            QTreeWidget::item { padding: 3px 0px; margin: 1px 0px; border-radius: 3px; }
            QTreeWidget::item:selected { background-color: #ede9fe; color: #5b21b6; }
            QTreeWidget::item:hover:!selected { background-color: #f8fafc; }
            QTreeWidget::item:has-children { font-weight: bold; color: #334155; }
        """)
        self.treeWidget_DEW_ExportFields.setHeaderHidden(True)
        self.treeWidget_DEW_ExportFields.setRootIsDecorated(True)
        self.treeWidget_DEW_ExportFields.setIndentation(20)
        self.treeWidget_DEW_ExportFields.setAlternatingRowColors(True)
        self._build_export_field_tree(tree_data=None)
        export_form.addRow("字段选择:", self.treeWidget_DEW_ExportFields)

        dew_layout.addWidget(export_group)

        # ── 应用按钮 ──
        self.pushButton_DEW_Apply = QtWidgets.QPushButton("应用")
        self.pushButton_DEW_Apply.setObjectName("pushButton_DEW_Apply")
        self.pushButton_DEW_Apply.setStyleSheet("""
            QPushButton { background-color: #8b5cf6; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; font-weight: bold; }
            QPushButton:hover { background-color: #7c3aed; }
        """)
        dew_layout.addWidget(self.pushButton_DEW_Apply)

        dew_layout.addStretch()
        self._step2Stacked.addWidget(dew_page)   # index 1

        layout.addWidget(self._step2Stacked)

        # ── 顶部模式切换联动 ──
        def _on_mode_changed(btn, checked):
            if checked:
                idx = self._radio_group.id(btn)
                self._step2Stacked.setCurrentIndex(idx)
                self._mode = 'dewetron' if idx == 1 else 'wt3000'
                # 根据模式显示/隐藏数据查看按钮
                if hasattr(self, 'pushButton_DEW_DataViewer'):
                    self.pushButton_DEW_DataViewer.setVisible(idx == 1)

        self._radio_group.buttonToggled.connect(_on_mode_changed)

        # ── 步骤启用复选框联动 ──
        s2_children = [self._step2Stacked]
        def _on_s2_toggled(checked):
            for w in s2_children:
                w.setEnabled(checked)
        self.checkBox_S2.toggled.connect(_on_s2_toggled)
        _on_s2_toggled(self.checkBox_S2.isChecked())

        layout.addStretch()
        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # 谐波卡片构建器
    # ══════════════════════════════════════════════
    def _build_harmonic_card(self, spec):
        """构建单个谐波卡片（QGroupBox），用于 timeline 布局。"""
        grp = QtWidgets.QGroupBox()
        grp.setTitle(spec["title"])
        grp.setStyleSheet(self._GRP_STYLE)
        gLayout = QtWidgets.QGridLayout(grp)
        gLayout.setSpacing(8)
        gLayout.setContentsMargins(12, 20, 12, 12)

        # 步骤启用复选框
        step_widget = self._make_checkbox(spec["step_cb"], spec["step_text"], parent=self)
        gLayout.addWidget(step_widget, 0, 0)

        # DC 通道行
        dc_cbs = []
        row_data = [
            (spec["dc1_cb"], "直流电源1"),
            (spec["dc2_cb"], "直流电源2"),
            (spec["dc3_cb"], "直流电源3"),
            (spec["dc4_cb"], "直流电源4"),
        ]
        for c, (name, text) in enumerate(row_data):
            cb = self._make_checkbox(name, text, parent=self)
            dc_cbs.append(cb)
            gLayout.addWidget(cb, 1, c * 2)
            lbl = self._make_label("功率")
            lbl.setObjectName(spec["pwr_lbl"] if c == 0 else f"_pwr_{name}")
            gLayout.addWidget(lbl, 1, c * 2 + 1)

        # PF 输入
        pf_widget = self._make_input(spec["pf_te"], parent=self, default="100")
        gLayout.addWidget(pf_widget, 2, 0)
        pct = self._make_label("%")
        pct.setObjectName(spec["pct_lbl"])
        gLayout.addWidget(pct, 2, 1)

        # 步骤启用 + step1 DC 联动：DC 复选框需同时满足步骤启用且 step1 DC 已勾选
        step1_dcs = [self.checkBox_S1_DC1, self.checkBox_S1_DC2,
                     self.checkBox_S1_DC3, self.checkBox_S1_DC4]

        def _update_dc_enabled():
            step_on = step_widget.isChecked()
            for i, dc_cb in enumerate(dc_cbs):
                should_enable = step_on and step1_dcs[i].isChecked()
                dc_cb.setEnabled(should_enable)
                dc_cb.setChecked(should_enable)

        def _on_step_toggled(checked):
            _update_dc_enabled()
            pf_widget.setEnabled(checked)
            pct.setEnabled(checked)

        step_widget.toggled.connect(_on_step_toggled)
        for dc_idx, s1dc in enumerate(step1_dcs):
            s1dc.toggled.connect(_update_dc_enabled)
        # 初始化状态
        _on_step_toggled(step_widget.isChecked())

        return grp

    def _build_timing_card(self):
        """构建数据采集设置卡片。"""
        grp = QtWidgets.QGroupBox()
        grp.setTitle("数据采集设置")
        grp.setStyleSheet(self._GRP_STYLE)
        tg = QtWidgets.QGridLayout(grp)
        tg.setSpacing(8)
        tg.setContentsMargins(12, 20, 12, 12)

        tg.addWidget(self._make_label("数据采集:"), 0, 0)
        self.textEdit_S3_TIME_2 = self._make_input("textEdit_S3_TIME_2", parent=self, default="10")
        tg.addWidget(self.textEdit_S3_TIME_2, 0, 1)
        self.comboBox_S3_TIME_2 = self._make_combo("comboBox_S3_TIME_2", ["分钟", "秒", "毫秒"], parent=self)
        tg.addWidget(self.comboBox_S3_TIME_2, 0, 2)

        tg.addWidget(self._make_label("等待时间:"), 0, 3)
        self.textEdit_S3_TIME_3 = self._make_input("textEdit_S3_TIME_3", parent=self, default="1")
        tg.addWidget(self.textEdit_S3_TIME_3, 0, 4)
        self.comboBox_S3_TIME_3 = self._make_combo("comboBox_S3_TIME_3", ["秒", "分钟", "毫秒"], parent=self)
        tg.addWidget(self.comboBox_S3_TIME_3, 0, 5)

        from utils.wt_recording_mode import MODE_LABELS, MODE_CONTINUOUS, MODE_SPLIT

        tg.addWidget(self._make_label("录波方式:"), 1, 0)
        self.comboBox_S3_record_mode = QtWidgets.QComboBox()
        self.comboBox_S3_record_mode.setObjectName("comboBox_S3_record_mode")
        self.comboBox_S3_record_mode.addItem(MODE_LABELS[MODE_CONTINUOUS], MODE_CONTINUOUS)
        self.comboBox_S3_record_mode.addItem(MODE_LABELS[MODE_SPLIT], MODE_SPLIT)
        self.comboBox_S3_record_mode.setCurrentIndex(1)
        self.comboBox_S3_record_mode.setMinimumWidth(220)
        tg.addWidget(self.comboBox_S3_record_mode, 1, 1, 1, 2)
        self.pushButton_S3_fill_filenames = QtWidgets.QPushButton("填充推荐文件名")
        self.pushButton_S3_fill_filenames.setObjectName("pushButton_S3_fill_filenames")
        tg.addWidget(self.pushButton_S3_fill_filenames, 1, 3, 1, 2)

        tip = QtWidgets.QLabel(
            "一条线连续录：多个功率点录成 Harmonic_BR；分开录：每个功率点单独存盘（Harmonic_P100 等）。"
            "每次「测试追加」会自动加时分秒后缀（如 Harmonic_P5_085812），避免第二轮盖掉上一轮文件。"
            "谐波阶次只能填 WT 支持的值：开始填 DC（不要填 0），结束填 50。"
            "启机时间（默认 5 分钟）内界面可能像没反应，其实在等逆变器启机；"
            "之后每个勾选功率点还要再等「数据采集」时长（默认 10 分钟）。"
            "例如勾 6 个点：约 5 + 6×10 = 65 分钟。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #64748b; font-weight: normal; font-size: 11px;")
        tg.addWidget(tip, 2, 0, 1, 6)

        return grp

    def set_solar_standard(self, standard_id, *, apply_defaults=False):
        """外部（IOT handoff）同步标准；默认不重写已填控件。"""
        try:
            from utils.iot_harmonic_standard import apply_harmonic_standard_to_ui

            apply_harmonic_standard_to_ui(
                self,
                standard_id,
                force=True,
                apply_defaults=bool(apply_defaults),
            )
        except Exception:
            self._solar_standard = str(standard_id or "thai").strip() or "thai"

    def _on_solar_standard_changed(self, index):
        """用户切换国家标准：回填功率点/频率等（不改 WT/德威创模式）。"""
        sid = self.comboBox_SolarStandard.itemData(index)
        if sid is None:
            sid = "thai"
        self.set_solar_standard(str(sid), apply_defaults=True)

    def _apply_harmonic_order_defaults(self):
        """谐波试验 WT 默认：阶次 DC～50；SigmaA 接线；勾选 U/I/P（有 A 无 W 常见因接线是 ---）。"""
        stacked = getattr(self, "_wtStacked", None)
        if stacked is None:
            return
        from PyQt5 import QtWidgets

        measure_on = (
            "checkBox_SetSigmaA",
            "checkBox_SetU",
            "checkBox_SetI",
            "checkBox_SetP",
            "checkBox_SetUk",
            "checkBox_SetIk",
            "checkBox_SetPk",
        )
        phase = "三相"
        phase_cb = getattr(self, "comboBox_S1_AC_2", None)
        if phase_cb is not None:
            phase = phase_cb.currentText().strip() or phase
        # comboBox_SigmA1: --- / 1P3W / 3P3W / 3P4W / 3V3A
        sigma_a_mode = 3 if phase == "三相" else 1  # 3P4W / 1P3W

        for page_idx in range(stacked.count()):
            page = stacked.widget(page_idx)
            if page is None:
                continue
            start = page.findChild(QtWidgets.QTextEdit, "textEdit_SetStart")
            stop = page.findChild(QtWidgets.QTextEdit, "textEdit_SetStop")
            if start is not None:
                cur = start.toPlainText().strip()
                if (not cur) or cur == "0":
                    start.setPlainText("DC")
            if stop is not None:
                cur = stop.toPlainText().strip()
                if (not cur) or cur in ("51",):
                    stop.setPlainText("50")
            sigm_a1 = page.findChild(QtWidgets.QComboBox, "comboBox_SigmA1")
            if sigm_a1 is not None and sigm_a1.currentIndex() == 0:
                # 仅在仍为「---」时写入，避免覆盖试验员已选手动接线
                sigm_a1.setCurrentIndex(sigma_a_mode)
            for name in measure_on:
                cb = page.findChild(QtWidgets.QCheckBox, name)
                if cb is not None and not cb.isChecked():
                    cb.setChecked(True)

        # 相数切换时同步 SigmaA 接线（仍只在原为 --- 或我们写入的默认值时更新）
        if phase_cb is not None and not getattr(self, "_harmonic_phase_wired", False):
            def _on_phase_changed(_idx=None):
                ph = phase_cb.currentText().strip()
                mode = 3 if ph == "三相" else 1
                for i in range(stacked.count()):
                    pg = stacked.widget(i)
                    if pg is None:
                        continue
                    cbx = pg.findChild(QtWidgets.QComboBox, "comboBox_SigmA1")
                    if cbx is None:
                        continue
                    # ---(0) 或仍是旧默认 1P3W/3P4W 时跟随相数
                    if cbx.currentIndex() in (0, 1, 3):
                        cbx.setCurrentIndex(mode)

            phase_cb.currentIndexChanged.connect(_on_phase_changed)
            self._harmonic_phase_wired = True

    def _wire_recording_mode(self):
        from utils.wt_recording_mode import (
            apply_filename_list_to_wt_pages,
            combo_index_to_mode,
            collect_harmonic_power_percents,
            harmonic_recommended_filenames,
        )
        from components.wt_recording_mode_row import install_on_wt_filename_group

        def _recommended_names():
            mode = combo_index_to_mode(self.comboBox_S3_record_mode.currentIndex())
            return harmonic_recommended_filenames(collect_harmonic_power_percents(self), mode)

        def _fill_wt_names(names=None):
            if names is None:
                names = _recommended_names()
            apply_filename_list_to_wt_pages(self._wtStacked, names)

        self.pushButton_S3_fill_filenames.clicked.connect(lambda: _fill_wt_names())
        self.comboBox_S3_record_mode.currentIndexChanged.connect(lambda _i: _fill_wt_names())
        for spec in _HARMONIC_SPECS:
            getattr(self, spec["step_cb"]).toggled.connect(lambda _c: _fill_wt_names())
            getattr(self, spec["pf_te"]).textChanged.connect(lambda: _fill_wt_names())

        for page_idx in range(self._wtStacked.count()):
            page = self._wtStacked.widget(page_idx)
            row = install_on_wt_filename_group(page, _recommended_names)
            if row is not None:
                row.names_filled.connect(_fill_wt_names)

        _fill_wt_names()

    # ══════════════════════════════════════════════
    # 谐波设置合并页（timeline + card 布局）
    # ══════════════════════════════════════════════
    def _build_step3_harmonics(self):
        """将 12 个谐波步骤合并为单页，用 timeline + card 展示。"""
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        outer_layout = QtWidgets.QVBoxLayout(page)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: white; }")

        timeline = TimelineWidget()

        # 数据采集设置卡片
        timing_card = self._build_timing_card()
        timeline.addStep("数据采集设置", timing_card)

        # 12 个谐波卡片
        for spec in _HARMONIC_SPECS:
            card = self._build_harmonic_card(spec)
            timeline.addStep(spec["title"], card)

        timeline.finalize()
        scroll.setWidget(timeline)
        outer_layout.addWidget(scroll)

        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 4: 关机设置
    # ══════════════════════════════════════════════
    def _build_step13(self):
        """关机设置页面（谐波 12次已移入 timeline 合并页）。"""
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        grp_s = QtWidgets.QGroupBox()
        grp_s.setObjectName("groupBox_shutdown")
        grp_s.setTitle("关机设置")
        grp_s.setStyleSheet(self._GRP_STYLE)
        sg = QtWidgets.QGridLayout(grp_s)
        sg.setSpacing(10)
        sg.setContentsMargins(16, 24, 16, 12)

        self.checkBox_S5 = self._make_checkbox("checkBox_S5", "step14")
        sg.addWidget(self.checkBox_S5, 0, 0)

        # 交流电源关机
        sg.addWidget(self._make_label("交流电源"), 0, 1)
        self.comboBox_S5_AC = self._make_combo("comboBox_S5_AC", ["关闭", "开启"])
        sg.addWidget(self.comboBox_S5_AC, 0, 2)

        # DC 电源关机
        shutdown_widgets = [self.comboBox_S5_AC]
        s5_dc = []
        dc_shutdown = [
            ("checkBox_S5_DC1", "直流电源1", "comboBox_S5_DC1"),
            ("checkBox_S5_DC2", "直流电源2", "comboBox_S5_DC2"),
            ("checkBox_S5_DC3", "直流电源3", "comboBox_S5_DC3"),
            ("checkBox_S5_DC4", "直流电源4", "comboBox_S5_DC4"),
        ]
        for c, (cb_name, cb_text, combo_name) in enumerate(dc_shutdown):
            col = 1 + c * 2
            cb = self._make_checkbox(cb_name, cb_text, parent=self)
            s5_dc.append(cb)
            shutdown_widgets.append(cb)
            sg.addWidget(cb, 1, col)
            combo = self._make_combo(combo_name, ["关闭", "开启"], parent=self)
            shutdown_widgets.append(combo)
            sg.addWidget(combo, 1, col + 1)

        # 步骤启用 + step1 DC 联动
        step1_dcs = [self.checkBox_S1_DC1, self.checkBox_S1_DC2,
                     self.checkBox_S1_DC3, self.checkBox_S1_DC4]

        def _update_s5_dc():
            step_on = self.checkBox_S5.isChecked()
            for i in range(4):
                should_enable = step_on and step1_dcs[i].isChecked()
                s5_dc[i].setEnabled(should_enable)
                s5_dc[i].setChecked(should_enable)

        def _on_step_toggled(checked):
            _update_s5_dc()
            for w in [self.comboBox_S5_AC]:
                w.setEnabled(checked)

        self.checkBox_S5.toggled.connect(_on_step_toggled)
        for s1dc in step1_dcs:
            s1dc.toggled.connect(_update_s5_dc)
        _on_step_toggled(self.checkBox_S5.isChecked())

        layout.addWidget(grp_s)
        layout.addStretch()

        self.stackedWidget.addWidget(page)

    def _build_export_field_tree(self, tree_data=None, checked_fields=None):
        """构建 DEWETRON 导出字段选择树。"""
        tree = self.treeWidget_DEW_ExportFields
        tree.clear()

        if not tree_data:
            item = QtWidgets.QTreeWidgetItem(tree, ["请先连接 DEWETRON 设备并切换到德威创模式"])
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsSelectable)
            item.setForeground(0, QtGui.QColor("#94a3b8"))
            return

        try:
            tree.itemChanged.disconnect(self._on_export_field_item_changed)
        except (TypeError, RuntimeError):
            pass

        check_set = set(checked_fields) if checked_fields is not None else None
        cat_icons = {
            'Voltage (U)': 'U', 'Current (I)': 'I', 'Active Power (P)': 'P',
            'Reactive Power (Q)': 'Q', 'Apparent Power (S)': 'S',
            'Power Factor (PF)': 'PF', 'Energy (W)': 'W', 'Frequency (F)': 'Hz',
        }

        for category, sub_cats in tree_data.items():
            cat_item = QtWidgets.QTreeWidgetItem(tree, [f"  {category}"])
            cat_item.setFlags(cat_item.flags() | QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsTristate)
            cat_item.setCheckState(0, QtCore.Qt.Checked)
            cat_item.setForeground(0, QtGui.QColor("#5b21b6"))
            cat_item.setBackground(0, QtGui.QColor("#f5f3ff"))
            font = cat_item.font(0)
            font.setBold(True)
            cat_item.setFont(0, font)

            for sub_name, channels in sub_cats.items():
                sub_item = QtWidgets.QTreeWidgetItem(cat_item, [f"    {sub_name}"])
                sub_item.setFlags(sub_item.flags() | QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsTristate)
                sub_item.setCheckState(0, QtCore.Qt.Checked)
                sub_item.setForeground(0, QtGui.QColor("#1d4ed8"))
                font = sub_item.font(0)
                font.setBold(True)
                sub_item.setFont(0, font)

                for ch_name in channels:
                    ch_item = QtWidgets.QTreeWidgetItem(sub_item, [f"      {ch_name}"])
                    ch_item.setFlags(ch_item.flags() | QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsTristate)
                    if check_set is not None:
                        ch_item.setCheckState(0, QtCore.Qt.Checked if ch_name in check_set else QtCore.Qt.Unchecked)
                    else:
                        ch_item.setCheckState(0, QtCore.Qt.Checked)
                    ch_item.setForeground(0, QtGui.QColor("#475569"))

        tree.expandToDepth(1)
        tree.itemChanged.connect(self._on_export_field_item_changed)

    def refresh_export_field_tree(self, xml_string, checked_fields=None):
        """从设备 XML 动态刷新导出字段树。"""
        tree_data = parse_power_group_tree(xml_string)
        self._build_export_field_tree(tree_data, checked_fields)

    def get_checked_export_fields(self):
        """获取当前勾选的导出字段列表。"""
        tree = self.treeWidget_DEW_ExportFields
        checked_fields = []

        def _collect_checked(item):
            if item.childCount() == 0:
                if item.checkState(0) == QtCore.Qt.Checked:
                    checked_fields.append(item.text(0).strip())
            else:
                for i in range(item.childCount()):
                    _collect_checked(item.child(i))

        for i in range(tree.topLevelItemCount()):
            _collect_checked(tree.topLevelItem(i))
        return checked_fields

    def set_checked_export_fields(self, fields_list):
        """根据字段名列表勾选树节点。"""
        tree = self.treeWidget_DEW_ExportFields
        field_set = set(fields_list)

        def _walk(item):
            if item.childCount() == 0:
                item.setCheckState(0, QtCore.Qt.Checked if item.text(0).strip() in field_set else QtCore.Qt.Unchecked)
            else:
                for i in range(item.childCount()):
                    _walk(item.child(i))

        for i in range(tree.topLevelItemCount()):
            _walk(tree.topLevelItem(i))

    def _on_export_field_item_changed(self, item, column):
        """字段树复选框变化回调（不做联动）。"""
        pass

    def retranslateUi(self, Dialog_thaixiebodianliu):
        _translate = QtCore.QCoreApplication.translate
        Dialog_thaixiebodianliu.setWindowTitle(_translate("Dialog_thaixiebodianliu", "谐波电流项目配置"))
        self.pushButton_TestAppend.setText(_translate("Dialog_thaixiebodianliu", "测试追加"))
        self.pushButton_SaveSettingFile.setText(_translate("Dialog_thaixiebodianliu", "保存设定"))
        self.pushButton_ReadSettingFile.setText(_translate("Dialog_thaixiebodianliu", "读取设定"))
        self.pushButton_Send.setText(_translate("Dialog_thaixiebodianliu", "提交"))
