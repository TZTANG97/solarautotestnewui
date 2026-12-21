# -*- coding: utf-8 -*-
# 防逆流测试项目配置（UNE 217001） - 竖式步骤条布局（手写，非 pyuic5 生成）

from PyQt5 import QtCore, QtGui, QtWidgets
from components.dewetron_autotest_panel import AnalyzerModeSection
from components.wt_config_content import (
    build_wt3000_content, build_wt1800_content,
    build_wt1806e_content, build_wt5000_content
)


class Ui_Dialog_thaantibackflow(object):
    def setupUi(self, Dialog_thaantibackflow):
        Dialog_thaantibackflow.setObjectName("Dialog_thaantibackflow")
        Dialog_thaantibackflow.resize(1597, 828)
        Dialog_thaantibackflow.setMinimumSize(QtCore.QSize(1400, 750))
        icon = QtGui.QIcon()
        icon.addPixmap(QtGui.QPixmap(".\\ui_files\\logo.jpg"), QtGui.QIcon.Normal, QtGui.QIcon.On)
        Dialog_thaantibackflow.setWindowIcon(icon)

        # ── 主布局（上下结构） ──
        mainLayout = QtWidgets.QVBoxLayout(Dialog_thaantibackflow)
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
            QPushButton { background-color: #2563eb; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; font-weight: bold; }
            QPushButton:hover { background-color: #1d4ed8; }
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

        self.pushButton_ExportIotTemplate = QtWidgets.QPushButton("导出IOT模板")
        self.pushButton_ExportIotTemplate.setObjectName("pushButton_ExportIotTemplate")
        self.pushButton_ExportIotTemplate.setToolTip("把当前防逆流页控件导出为 iot_templates/antibackflow_default.json，供云端任务模板使用")
        self.pushButton_ExportIotTemplate.setStyleSheet("""
            QPushButton { background-color: #0ea5e9; color: white; border: none; border-radius: 4px;
                          padding: 6px 14px; font-size: 12px; }
            QPushButton:hover { background-color: #0284c7; }
        """)
        topLayout.addWidget(self.pushButton_ExportIotTemplate)

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.VLine)
        sep.setStyleSheet("color: #cbd5e1; border: none; max-width: 1px;")
        topLayout.addWidget(sep)

        settingsTitle = QtWidgets.QLabel("项目设置")
        settingsTitle.setStyleSheet("font-size: 13px; font-weight: bold; color: #1e293b; background: transparent; border: none;")
        topLayout.addWidget(settingsTitle)
        self.label_append_count = QtWidgets.QLabel("0")
        self.label_append_count.setStyleSheet(
            "font-size: 12px; font-weight: bold; color: #2563eb; background-color: #ede9fe; "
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
            from utils.iot_antibackflow_standard import list_antibackflow_standard_options

            for opt in list_antibackflow_standard_options():
                self.comboBox_SolarStandard.addItem(str(opt["label"]), str(opt["id"]))
        except Exception:
            self.comboBox_SolarStandard.addItem("泰国 PEA/MEA（现行）", "thai")
        self.comboBox_SolarStandard.setCurrentIndex(0)
        self._solar_standard = str(self.comboBox_SolarStandard.currentData() or "thai")
        self.comboBox_SolarStandard.currentIndexChanged.connect(self._on_solar_standard_changed)
        topLayout.addWidget(self.comboBox_SolarStandard)

        topLayout.addStretch()

        self._step_labels = []
        step_titles = ["① AC/DC 电源", "② 功率分析仪", "③ 防逆流工况", "④ 关机设置"]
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
        self._build_step1()    # AC/DC 电源
        self._build_step2()    # 功率分析仪
        self._build_pdisp_step()  # Step 3 P dispatch ladder
        self._build_step_last()  # 关机设置

        # 默认显示第一页
        self._switch_step(0)

        # DC 联动
        self._connect_dc_linkage()
        self._wire_recording_mode()

        # ── 隐藏提交按钮（保留 objectName 供兼容） ──
        self.pushButton_Send = QtWidgets.QPushButton()
        self.pushButton_Send.setObjectName("pushButton_Send")
        self.pushButton_Send.setVisible(False)

        self.retranslateUi(Dialog_thaantibackflow)
        QtCore.QMetaObject.connectSlotsByName(Dialog_thaantibackflow)

    def set_solar_standard(self, standard_id, *, apply_defaults=False):
        try:
            from utils.iot_antibackflow_standard import apply_antibackflow_standard_to_ui

            apply_antibackflow_standard_to_ui(
                self,
                standard_id,
                force=True,
                apply_defaults=bool(apply_defaults),
            )
        except Exception:
            self._solar_standard = str(standard_id or "thai").strip() or "thai"

    def _on_solar_standard_changed(self, index):
        sid = self.comboBox_SolarStandard.itemData(index)
        if sid is None:
            sid = "thai"
        self.set_solar_standard(str(sid), apply_defaults=True)

    def _switch_step(self, index):
        self.stackedWidget.setCurrentIndex(index)
        for i, lbl in enumerate(self._step_labels):
            if i == index:
                lbl.setStyleSheet("""
                    QLabel {
                        padding: 6px 8px; font-size: 11px; font-weight: bold; color: #1d4ed8;
                        border-bottom: 3px solid #2563eb; border-radius: 0;
                        background-color: #dbeafe;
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

    def _make_radio(self, name, text, parent=None, checked=False):
        """创建 QRadioButton 并存储到 self。"""
        rb = QtWidgets.QRadioButton(text)
        rb.setObjectName(name)
        if parent is not None:
            setattr(self, name, rb)
        if checked:
            rb.setChecked(True)
        return rb

    def _integrate_analyzer_mode(self, layout, wt_group):
        """Wrap the existing WT controls with the shared WT/DEWETRON selector."""
        self.analyzerModeSection = AnalyzerModeSection(wt_group, self.checkBox_S2)
        self.dewetronPanel = self.analyzerModeSection.dewetron_panel
        self.radio_wt3000 = self.analyzerModeSection.radio_wt
        self.radio_dewetron = self.analyzerModeSection.radio_dewetron
        self._mode = self.analyzerModeSection.current_mode()
        self.analyzerModeSection.mode_changed.connect(
            lambda mode: setattr(self, "_mode", mode)
        )
        for name in (
            "pushButton_DEW_TestApply", "pushButton_DEW_RefreshFields",
            "pushButton_DEW_DataViewer", "comboBox_DEW_MaxRefreshRate",
            "spinBox_DEW_DecimalPlaces", "checkBox_DEW_RealtimeWaveform",
            "treeWidget_DEW_ExportFields",
        ):
            setattr(self, name, getattr(self.dewetronPanel, name))
        self.get_checked_export_fields = self.dewetronPanel.get_checked_export_fields
        self.refresh_export_field_tree = self.dewetronPanel.refresh_export_field_tree
        self.set_checked_export_fields = self.dewetronPanel.set_checked_export_fields
        self.get_checked_fields = self.get_checked_export_fields
        self.refresh_checked_fields = self.refresh_export_field_tree
        self.set_checked_fields = self.set_checked_export_fields
        layout.addWidget(self.analyzerModeSection)


    # ══════════════════════════════════════════════
    # Step 1: AC/DC 电源设置
    # ══════════════════════════════════════════════
    def _build_step1(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── AC 电源组 ──
        grpAC = QtWidgets.QGroupBox()
        grpAC.setObjectName("groupBox_ac")
        grpAC.setTitle("交流电源设置")
        grpAC.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        acLayout = QtWidgets.QGridLayout(grpAC)
        acLayout.setSpacing(8)
        acLayout.setContentsMargins(12, 20, 12, 12)

        self.checkBox_S1 = QtWidgets.QCheckBox("step1")
        self.checkBox_S1.setChecked(True)
        self.checkBox_S1.setObjectName("checkBox_S1")
        acLayout.addWidget(self.checkBox_S1, 0, 0, 1, 2)

        # Row 0: 交流电源开关 + 交流电压1
        lbl = QtWidgets.QLabel("交流电源:")
        lbl.setObjectName("label_3")
        acLayout.addWidget(lbl, 0, 2)
        self.comboBox_S1_AC = QtWidgets.QComboBox()
        self.comboBox_S1_AC.setObjectName("comboBox_S1_AC")
        self.comboBox_S1_AC.addItems(["开启", "关闭"])
        self.comboBox_S1_AC.setFixedWidth(100)
        acLayout.addWidget(self.comboBox_S1_AC, 0, 3)

        lbl = QtWidgets.QLabel("交流电压1:")
        lbl.setObjectName("label_4")
        acLayout.addWidget(lbl, 0, 4)
        self.textEdit_S1_AC_VOLT = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_VOLT.setObjectName("textEdit_S1_AC_VOLT")
        self.textEdit_S1_AC_VOLT.setFixedSize(80, 28)
        acLayout.addWidget(self.textEdit_S1_AC_VOLT, 0, 5)
        lbl = QtWidgets.QLabel("V")
        lbl.setObjectName("label_5")
        acLayout.addWidget(lbl, 0, 6)

        lbl = QtWidgets.QLabel("交流电压2:")
        lbl.setObjectName("label_69")
        acLayout.addWidget(lbl, 0, 7)
        self.textEdit_S1_AC_VOLT_2 = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_VOLT_2.setObjectName("textEdit_S1_AC_VOLT_2")
        self.textEdit_S1_AC_VOLT_2.setFixedSize(80, 28)
        acLayout.addWidget(self.textEdit_S1_AC_VOLT_2, 0, 8)
        lbl = QtWidgets.QLabel("V")
        lbl.setObjectName("label_67")
        acLayout.addWidget(lbl, 0, 9)

        lbl = QtWidgets.QLabel("交流电压3:")
        lbl.setObjectName("label_68")
        acLayout.addWidget(lbl, 0, 10)
        self.textEdit_S1_AC_VOLT_3 = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_VOLT_3.setObjectName("textEdit_S1_AC_VOLT_3")
        self.textEdit_S1_AC_VOLT_3.setFixedSize(80, 28)
        acLayout.addWidget(self.textEdit_S1_AC_VOLT_3, 0, 11)
        lbl = QtWidgets.QLabel("V")
        lbl.setObjectName("label_71")
        acLayout.addWidget(lbl, 0, 12)

        # Row 1: 相模式 + 频率
        lbl = QtWidgets.QLabel("相模式:")
        acLayout.addWidget(lbl, 1, 2)
        self.comboBox_S1_AC_2 = QtWidgets.QComboBox()
        self.comboBox_S1_AC_2.setObjectName("comboBox_S1_AC_2")
        self.comboBox_S1_AC_2.addItems(["单相", "三相"])
        self.comboBox_S1_AC_2.setFixedWidth(100)
        acLayout.addWidget(self.comboBox_S1_AC_2, 1, 3)

        lbl = QtWidgets.QLabel("频率:")
        lbl.setObjectName("label_17")
        acLayout.addWidget(lbl, 1, 4)
        self.textEdit_S1_AC_FR = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_FR.setObjectName("textEdit_S1_AC_FR")
        self.textEdit_S1_AC_FR.setFixedSize(80, 28)
        acLayout.addWidget(self.textEdit_S1_AC_FR, 1, 5)
        lbl = QtWidgets.QLabel("Hz")
        lbl.setObjectName("label_18")
        acLayout.addWidget(lbl, 1, 6)

        layout.addWidget(grpAC)

        # ── DC 电源组 (4 channels) ──
        grpDC = QtWidgets.QGroupBox()
        grpDC.setObjectName("groupBox_dc")
        grpDC.setTitle("直流电源设置")
        grpDC.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        dcLayout = QtWidgets.QGridLayout(grpDC)
        dcLayout.setSpacing(6)
        dcLayout.setContentsMargins(12, 20, 12, 12)

        # Header
        dcHeaders = ["通道", "开关", "Vmp", "Imp", "Voc", "Isc", "功率"]
        for c, h in enumerate(dcHeaders):
            hdrLbl = QtWidgets.QLabel(h)
            hdrLbl.setStyleSheet("font-weight: bold; color: #475569;")
            hdrLbl.setAlignment(QtCore.Qt.AlignCenter)
            dcLayout.addWidget(hdrLbl, 0, c)

        # DC channels data
        dc_channels = [
            ("checkBox_S1_DC1", "直流电源1", "comboBox_S1_DC1",
             ["textEdit_S1_DC1_VOLT", "textEdit_S1_DC1_CURR", "textEdit_S1_DC1_Voc", "textEdit_S1_DC1_Isc", "textEdit_S1_DC1_PF"]),
            ("checkBox_S1_DC2", "直流电源2", "comboBox_S1_DC2",
             ["textEdit_S1_DC2_VOLT", "textEdit_S1_DC2_CURR", "textEdit_S1_DC2_Voc", "textEdit_S1_DC2_Isc", "textEdit_S1_DC2_PF"]),
            ("checkBox_S1_DC3", "直流电源3", "comboBox_S1_DC3",
             ["textEdit_S1_DC3_VOLT", "textEdit_S1_DC3_CURR", "textEdit_S1_DC3_Voc", "textEdit_S1_DC3_Isc", "textEdit_S1_DC3_PF"]),
            ("checkBox_S1_DC4", "直流电源4", "comboBox_S1_DC4",
             ["textEdit_S1_DC4_VOLT", "textEdit_S1_DC4_CURR", "textEdit_S1_DC4_Voc", "textEdit_S1_DC4_Isc", "textEdit_S1_DC4_PF"]),
        ]
        for r, (cb_name, cb_text, combo_name, te_names) in enumerate(dc_channels, start=1):
            cb = QtWidgets.QCheckBox(cb_text)
            cb.setChecked(True)
            cb.setObjectName(cb_name)
            dcLayout.addWidget(cb, r, 0)
            setattr(self, cb_name, cb)

            combo = QtWidgets.QComboBox()
            combo.setObjectName(combo_name)
            combo.addItems(["开启", "关闭"])
            combo.setFixedWidth(100)
            dcLayout.addWidget(combo, r, 1)
            setattr(self, combo_name, combo)

            for c, te_name in enumerate(te_names, start=2):
                te = QtWidgets.QTextEdit()
                te.setObjectName(te_name)
                te.setFixedSize(80, 28)
                if hasattr(te, "setTabChangesFocus"):
                    te.setTabChangesFocus(True)
                dcLayout.addWidget(te, r, c)
                setattr(self, te_name, te)

        layout.addWidget(grpDC)

        # ── 时序组 ──
        grpTime = QtWidgets.QGroupBox()
        grpTime.setObjectName("groupBox_time")
        grpTime.setTitle("时序设置")
        grpTime.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        timeLayout = QtWidgets.QGridLayout(grpTime)
        timeLayout.setSpacing(8)
        timeLayout.setContentsMargins(12, 20, 12, 12)

        lbl = QtWidgets.QLabel("等待时间:")
        lbl.setObjectName("label_65")
        timeLayout.addWidget(lbl, 0, 0)
        self.textEdit_S1_ACWaitTIME = QtWidgets.QTextEdit()
        self.textEdit_S1_ACWaitTIME.setObjectName("textEdit_S1_ACWaitTIME")
        self.textEdit_S1_ACWaitTIME.setFixedSize(80, 28)
        self.textEdit_S1_ACWaitTIME.setText("5")
        timeLayout.addWidget(self.textEdit_S1_ACWaitTIME, 0, 1)
        self.comboBox_S1_ACWaitTIME = QtWidgets.QComboBox()
        self.comboBox_S1_ACWaitTIME.setObjectName("comboBox_S1_ACWaitTIME")
        self.comboBox_S1_ACWaitTIME.addItems(["秒", "分钟", "毫秒"])
        self.comboBox_S1_ACWaitTIME.setFixedWidth(100)
        timeLayout.addWidget(self.comboBox_S1_ACWaitTIME, 0, 2)

        lbl = QtWidgets.QLabel("启机时间:")
        lbl.setObjectName("label_19")
        timeLayout.addWidget(lbl, 0, 3)
        self.textEdit_S1_TIME = QtWidgets.QTextEdit()
        self.textEdit_S1_TIME.setObjectName("textEdit_S1_TIME")
        self.textEdit_S1_TIME.setFixedSize(80, 28)
        self.textEdit_S1_TIME.setText("5")
        timeLayout.addWidget(self.textEdit_S1_TIME, 0, 4)
        self.comboBox_S1_TIME = QtWidgets.QComboBox()
        self.comboBox_S1_TIME.setObjectName("comboBox_S1_TIME")
        self.comboBox_S1_TIME.addItems(["分钟", "秒", "毫秒"])
        self.comboBox_S1_TIME.setFixedWidth(100)
        timeLayout.addWidget(self.comboBox_S1_TIME, 0, 5)

        layout.addWidget(grpTime)
        layout.addStretch()

        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 2: 功率分析仪设置
    # ══════════════════════════════════════════════
    def _build_step2(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        grpWT = QtWidgets.QGroupBox()
        grpWT.setObjectName("groupBox_wt")
        grpWT.setTitle("功率分析仪配置")
        grpWT.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        wtLayout = QtWidgets.QGridLayout(grpWT)
        wtLayout.setSpacing(10)
        wtLayout.setContentsMargins(16, 24, 16, 12)

        # 步骤启用复选框
        self.checkBox_S2 = QtWidgets.QCheckBox("step2")
        self.checkBox_S2.setChecked(True)
        self.checkBox_S2.setObjectName("checkBox_S2")
        wtLayout.addWidget(self.checkBox_S2, 0, 0)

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
        wtLayout.addLayout(radio_layout, 0, 1, 1, 3)

        # QStackedWidget 承载 4 个 WT 配置页面
        self._wtStacked = QtWidgets.QStackedWidget()
        self._wtStacked.addWidget(build_wt3000_content(self))   # index 0
        self._wtStacked.addWidget(build_wt1800_content(self))   # index 1
        self._wtStacked.addWidget(build_wt1806e_content(self))  # index 2
        self._wtStacked.addWidget(build_wt5000_content(self))   # index 3
        wtLayout.addWidget(self._wtStacked, 1, 0, 1, 4)

        # Radio 切换联动
        def _on_wt_radio_toggled(btn, checked):
            if checked:
                btn_id = self._wt_radio_group.id(btn)
                self._wtStacked.setCurrentIndex(btn_id)

        self._wt_radio_group.buttonToggled.connect(_on_wt_radio_toggled)

        self._integrate_analyzer_mode(layout, grpWT)
        layout.addStretch()
        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 3: 功率阶梯 × 极限 cosφ（逐点存盘）
    # ══════════════════════════════════════════════



    def _build_pdisp_step(self):
        """UNE 217001 防逆流工况：稳态 / 切负荷 / 一次能源阶跃 / 通讯丢失。"""
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.checkBox_S3 = QtWidgets.QCheckBox("启用防逆流工况（UNE 217001）")
        self.checkBox_S3.setChecked(True)
        self.checkBox_S3.setObjectName("checkBox_S3")
        self.checkBox_S3.setStyleSheet("font-size: 13px; font-weight: bold; padding: 4px;")
        layout.addWidget(self.checkBox_S3)

        scen_grp = QtWidgets.QGroupBox("UNE 217001 试验段（上位机：AC/DC + 录波；负荷由试验员切换）")
        scen_grp.setStyleSheet(
            "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding-top: 8px; font-weight: bold; }"
        )
        scen_layout = QtWidgets.QVBoxLayout(scen_grp)
        scen_layout.setSpacing(6)
        scen_layout.setContentsMargins(12, 20, 12, 12)

        self.checkBox_S5_1 = QtWidgets.QCheckBox(
            "5.1 稳态耐受：DC 按功率档，每档驻留（默认 2 min）"
        )
        self.checkBox_S5_1.setObjectName("checkBox_S5_1")
        self.checkBox_S5_1.setChecked(True)
        scen_layout.addWidget(self.checkBox_S5_1)

        # 与 IOT 开测页同步：5.1 稳态 DC 档可编辑（随国家标准模板切换）
        from components.comma_segment_edit import CommaSegmentEdit
        ladder_lab = QtWidgets.QLabel("5.1 稳态 DC 档(%)")
        ladder_lab.setStyleSheet("font-weight: normal; color: #334155;")
        scen_layout.addWidget(ladder_lab)
        self.textEdit_PowerLadder = CommaSegmentEdit(value_header="功率", unit="%")
        self.textEdit_PowerLadder.setObjectName("textEdit_PowerLadder")
        self.textEdit_PowerLadder.setText("100,70,20,0")
        scen_layout.addWidget(self.textEdit_PowerLadder)

        self.checkBox_S5_2 = QtWidgets.QCheckBox(
            "5.2 切负荷响应：6 档（90→60/30/0，60→30/0，30→0）；前后各驻留 + 人工切负荷等待"
        )
        self.checkBox_S5_2.setObjectName("checkBox_S5_2")
        self.checkBox_S5_2.setChecked(True)
        scen_layout.addWidget(self.checkBox_S5_2)

        self.checkBox_S5_3 = QtWidgets.QCheckBox(
            "5.3 一次能源突增：DC 45%→90%（负荷保持约 60–70%Pn，由试验员设定）"
        )
        self.checkBox_S5_3.setObjectName("checkBox_S5_3")
        self.checkBox_S5_3.setChecked(True)
        scen_layout.addWidget(self.checkBox_S5_3)

        self.checkBox_S5_4 = QtWidgets.QCheckBox(
            "5.4 通讯丢失：人工断开防逆流通讯窗口 + 短测（限时停发）"
        )
        self.checkBox_S5_4.setObjectName("checkBox_S5_4")
        self.checkBox_S5_4.setChecked(True)
        scen_layout.addWidget(self.checkBox_S5_4)

        tip = QtWidgets.QLabel(
            "西班牙零馈网（anti-vertido / UNE 217001）：PCC 馈网功率应在限值内；"
            "修正超时通常 ≤2 s。台架无可编程负荷柜时，切负荷/通讯断开在「人工等待」期间由试验员操作，"
            "软件只控 DC 源与功率分析仪连续录波。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #64748b; font-weight: normal; font-size: 11px;")
        scen_layout.addWidget(tip)
        layout.addWidget(scen_grp)

        time_grp = QtWidgets.QGroupBox("时间与录波")
        time_grp.setStyleSheet(
            "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding-top: 8px; font-weight: bold; }"
        )
        time_layout = QtWidgets.QGridLayout(time_grp)
        time_layout.setSpacing(8)
        time_layout.setContentsMargins(12, 20, 12, 12)

        time_layout.addWidget(QtWidgets.QLabel("稳态/半窗驻留："), 0, 0)
        self.textEdit_S3_TIME_2 = QtWidgets.QTextEdit()
        self.textEdit_S3_TIME_2.setObjectName("textEdit_S3_TIME_2")
        self.textEdit_S3_TIME_2.setFixedSize(80, 28)
        self.textEdit_S3_TIME_2.setText("2")
        time_layout.addWidget(self.textEdit_S3_TIME_2, 0, 1)
        self.comboBox_S3_TIME_2 = QtWidgets.QComboBox()
        self.comboBox_S3_TIME_2.setObjectName("comboBox_S3_TIME_2")
        self.comboBox_S3_TIME_2.addItems(["分钟", "秒", "毫秒"])
        self.comboBox_S3_TIME_2.setCurrentText("分钟")
        self.comboBox_S3_TIME_2.setFixedWidth(80)
        time_layout.addWidget(self.comboBox_S3_TIME_2, 0, 2)
        tip_d = QtWidgets.QLabel("（5.1 每档；5.2/5.3 阶跃前后各一半，标准要求窗约 2 min）")
        tip_d.setStyleSheet("color: #64748b; font-weight: normal; font-size: 11px;")
        time_layout.addWidget(tip_d, 0, 3)

        time_layout.addWidget(QtWidgets.QLabel("人工操作等待："), 1, 0)
        self.textEdit_OpWait = QtWidgets.QTextEdit()
        self.textEdit_OpWait.setObjectName("textEdit_OpWait")
        self.textEdit_OpWait.setFixedSize(80, 28)
        self.textEdit_OpWait.setText("30")
        time_layout.addWidget(self.textEdit_OpWait, 1, 1)
        self.comboBox_OpWait = QtWidgets.QComboBox()
        self.comboBox_OpWait.setObjectName("comboBox_OpWait")
        self.comboBox_OpWait.addItems(["秒", "分钟", "毫秒"])
        self.comboBox_OpWait.setCurrentText("秒")
        self.comboBox_OpWait.setFixedWidth(80)
        time_layout.addWidget(self.comboBox_OpWait, 1, 2)
        tip_op = QtWidgets.QLabel("（切负荷 / 断开通讯时的人工窗口）")
        tip_op.setStyleSheet("color: #64748b; font-weight: normal; font-size: 11px;")
        time_layout.addWidget(tip_op, 1, 3)

        # 兼容字段：5.2 时 DC 保持高头寸
        self.textEdit_DcPowerPct = QtWidgets.QTextEdit()
        self.textEdit_DcPowerPct.setObjectName("textEdit_DcPowerPct")
        self.textEdit_DcPowerPct.setVisible(False)
        self.textEdit_DcPowerPct.setText("100")
        time_layout.addWidget(self.textEdit_DcPowerPct, 2, 0)

        from components.matrix_recording_ui import add_record_mode_row

        add_record_mode_row(time_layout, 3, self)
        layout.addWidget(time_grp)

        dc_grp = QtWidgets.QGroupBox("工况时更新的直流通道（需同时勾选 step1）")
        dc_grp.setStyleSheet(
            "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding-top: 8px; font-weight: bold; }"
        )
        dc_layout = QtWidgets.QHBoxLayout(dc_grp)
        for i in range(1, 5):
            cb = QtWidgets.QCheckBox("直流电源%d" % i)
            cb.setChecked(True)
            cb.setObjectName("checkBox_S3_DC%d" % i)
            setattr(self, "checkBox_S3_DC%d" % i, cb)
            dc_layout.addWidget(cb)
        dc_layout.addStretch()
        layout.addWidget(dc_grp)
        layout.addStretch()
        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 12: 关机设置
    # ══════════════════════════════════════════════
    def _build_step_last(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        grp = QtWidgets.QGroupBox()
        grp.setObjectName("groupBox_end")
        grp.setTitle("关机设置")
        grp.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        gLayout = QtWidgets.QGridLayout(grp)
        gLayout.setSpacing(10)
        gLayout.setContentsMargins(16, 24, 16, 12)

        self.checkBox_S_END = QtWidgets.QCheckBox("step_last")
        self.checkBox_S_END.setChecked(True)
        self.checkBox_S_END.setObjectName("checkBox_S_END")
        gLayout.addWidget(self.checkBox_S_END, 0, 0)

        # AC shutdown
        lbl = QtWidgets.QLabel("交流电源")
        lbl.setObjectName("label_8")
        gLayout.addWidget(lbl, 0, 1)
        self.comboBox_S_END_AC = QtWidgets.QComboBox()
        self.comboBox_S_END_AC.setObjectName("comboBox_S_END_AC")
        self.comboBox_S_END_AC.addItems(["关闭", "开启"])
        self.comboBox_S_END_AC.setFixedWidth(120)
        gLayout.addWidget(self.comboBox_S_END_AC, 0, 2)

        # DC shutdown - checkboxes + combos
        dc_end_cfg = [
            ("checkBox_S_END_DC1", "直流电源1", "comboBox_S_END_DC1"),
            ("checkBox_S_END_DC2", "直流电源2", "comboBox_S_END_DC2"),
            ("checkBox_S_END_DC3", "直流电源3", "comboBox_S_END_DC3"),
            ("checkBox_S_END_DC4", "直流电源4", "comboBox_S_END_DC4"),
        ]
        for c, (cb_name, cb_text, combo_name) in enumerate(dc_end_cfg):
            col = 1 + c * 2
            cb = QtWidgets.QCheckBox(cb_text)
            cb.setChecked(True)
            cb.setObjectName(cb_name)
            gLayout.addWidget(cb, 1, col)
            setattr(self, cb_name, cb)

            combo = QtWidgets.QComboBox()
            combo.setObjectName(combo_name)
            combo.addItems(["关闭", "开启"])
            combo.setFixedWidth(120)
            gLayout.addWidget(combo, 1, col + 1)
            setattr(self, combo_name, combo)

        layout.addWidget(grp)
        layout.addStretch()
        self.stackedWidget.addWidget(page)

    def _connect_dc_linkage(self):
        """step1 DC 与 step3/关机 DC 联动。"""
        step1_dcs = [self.checkBox_S1_DC1, self.checkBox_S1_DC2,
                     self.checkBox_S1_DC3, self.checkBox_S1_DC4]
        step3_dcs = [self.checkBox_S3_DC1, self.checkBox_S3_DC2,
                     self.checkBox_S3_DC3, self.checkBox_S3_DC4]

        def _update_s3(_checked=None):
            step_on = self.checkBox_S3.isChecked()
            for i in range(4):
                should_enable = step_on and step1_dcs[i].isChecked()
                step3_dcs[i].setEnabled(should_enable)
                step3_dcs[i].setChecked(should_enable)

        self.checkBox_S3.toggled.connect(_update_s3)
        for s1dc in step1_dcs:
            s1dc.toggled.connect(_update_s3)
        _update_s3()

        end_dcs = [self.checkBox_S_END_DC1, self.checkBox_S_END_DC2,
                   self.checkBox_S_END_DC3, self.checkBox_S_END_DC4]
        end_combos = [self.comboBox_S_END_DC1, self.comboBox_S_END_DC2,
                      self.comboBox_S_END_DC3, self.comboBox_S_END_DC4]

        def _update_end_dc(_checked=None):
            step_on = self.checkBox_S_END.isChecked()
            for i in range(4):
                should_enable = step_on and step1_dcs[i].isChecked()
                end_dcs[i].setEnabled(should_enable)
                end_dcs[i].setChecked(should_enable)
                end_combos[i].setEnabled(should_enable)

        self.checkBox_S_END.toggled.connect(_update_end_dc)
        for s1dc in step1_dcs:
            s1dc.toggled.connect(_update_end_dc)
        _update_end_dc()

    def _wire_recording_mode(self):
        from utils.antibackflow_commands import antibackflow_recommended_filenames
        from components.matrix_recording_ui import make_recommended_fn, wire_matrix_recording

        def _builder(mode):
            return antibackflow_recommended_filenames(self, mode)

        wire_matrix_recording(self, make_recommended_fn(self, _builder))

    def retranslateUi(self, Dialog_thaantibackflow):
        _translate = QtCore.QCoreApplication.translate
        Dialog_thaantibackflow.setWindowTitle(_translate("Dialog_thaantibackflow", "防逆流测试项目配置（UNE 217001）"))
        self.pushButton_TestAppend.setText(_translate("Dialog_thaantibackflow", "测试追加"))
        self.pushButton_SaveSettingFile.setText(_translate("Dialog_thaantibackflow", "保存设定"))
        self.pushButton_ReadSettingFile.setText(_translate("Dialog_thaantibackflow", "读取设定"))
        self.pushButton_Send.setText(_translate("Dialog_thaantibackflow", "提交"))
