# -*- coding: utf-8 -*-
# 静态MPPT项目配置 - 竖式步骤条布局（手写，非 pyuic5 生成）

from PyQt5 import QtCore, QtGui, QtWidgets
from components.dewetron_autotest_panel import AnalyzerModeSection
from components.wt_config_content import (
    build_wt3000_content,
    build_wt1800_content,
    build_wt1806e_content,
    build_wt5000_content,
)


class Ui_Dialog_thaistaticmppttest(object):
    def setupUi(self, Dialog_thaistaticmppttest):
        Dialog_thaistaticmppttest.setObjectName("Dialog_thaistaticmppttest")
        Dialog_thaistaticmppttest.resize(1400, 900)
        Dialog_thaistaticmppttest.setMinimumSize(QtCore.QSize(1200, 750))
        icon = QtGui.QIcon()
        icon.addPixmap(QtGui.QPixmap(".\\ui_files\\logo.jpg"), QtGui.QIcon.Normal, QtGui.QIcon.On)
        Dialog_thaistaticmppttest.setWindowIcon(icon)

        # ── 主布局（上下结构） ──
        mainLayout = QtWidgets.QVBoxLayout(Dialog_thaistaticmppttest)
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

        # 按钮组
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

        # 分隔线
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.VLine)
        sep.setStyleSheet("color: #cbd5e1; border: none; max-width: 1px;")
        topLayout.addWidget(sep)

        # 项目设置标题 + 计数器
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
            from utils.iot_staticmppt_standard import list_staticmppt_standard_options

            for opt in list_staticmppt_standard_options():
                self.comboBox_SolarStandard.addItem(str(opt["label"]), str(opt["id"]))
        except Exception:
            self.comboBox_SolarStandard.addItem("泰国 PEA/MEA（现行）", "thai")
        self.comboBox_SolarStandard.setCurrentIndex(0)
        self._solar_standard = str(self.comboBox_SolarStandard.currentData() or "thai")
        self.comboBox_SolarStandard.currentIndexChanged.connect(self._on_solar_standard_changed)
        topLayout.addWidget(self.comboBox_SolarStandard)

        topLayout.addStretch()

        # 横向步骤指示器
        self._step_labels = []
        step_titles = [
            "① AC/DC 电源",
            "② 功率分析仪",
            "③ GF035 静态 MPPT",
            "④ MPPT测试",
            "⑤ 关机设置",
        ]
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

        # ══════════════════════════════════════
        # QStackedWidget（内容区）
        # ══════════════════════════════════════
        self.stackedWidget = QtWidgets.QStackedWidget()
        self.stackedWidget.setStyleSheet("background-color: white;")
        mainLayout.addWidget(self.stackedWidget, 1)

        # ── 构建各步骤页面 ──
        self._build_step1()
        self._build_analyzer_step()
        self._build_step2()
        self._build_step3()
        self._build_step4()

        # ── DC 联动（step1 → 关机步骤） ──
        self._connect_dc_linkage()
        self._wire_dc_mode_toggle()
        self._apply_dc_mode_ui()

        # 打开就停在静态 MPPT 参数页，和动态 MPPT 的第三步同一类操作
        self._switch_step(2)

        # ── 隐藏提交按钮（保留 objectName 供兼容） ──
        self.pushButton_Send = QtWidgets.QPushButton()
        self.pushButton_Send.setObjectName("pushButton_Send")
        self.pushButton_Send.setVisible(False)

        self.retranslateUi(Dialog_thaistaticmppttest)
        QtCore.QMetaObject.connectSlotsByName(Dialog_thaistaticmppttest)
        self._record_power_analyzer = False
        self.checkBox_Analyzer.setChecked(False)
        if self._step_labels:
            self._step_labels[1].hide()
            # 等待时间和单点 3 分钟已在 GF035 参数页。这一步是旧的 9 小时时长表，不再单开。
            self._step_labels[3].hide()
        self._push_static_mppt_panel()
        self._switch_step(2)

    def _push_static_mppt_panel(self, *_args):
        """参数页写回原来的电压、Pmpp、填充因子和功率段勾选，命令仍走这套字段。"""

        panel = getattr(self, "staticMpptPanel", None)
        if panel is None:
            return
        pmpp = getattr(self, "textEdit_BS_Pmpp", None)
        if pmpp is not None:
            pmpp.setPlainText("%.3f" % (panel.pmpp_w() / 1000.0))
        ff = getattr(self, "textEdit_BS_FF", None)
        if ff is not None:
            ff.setPlainText("%.2f" % panel.fill_factor())
        for band, edit_name in (
            ("Vmin", "textEdit_Static_vmin"),
            ("Vnom", "textEdit_Static_vnom"),
            ("Vmax", "textEdit_Static_vmax"),
        ):
            target = getattr(self, "textEdit_BS_%s_Vmp" % band, None)
            source = getattr(panel, edit_name, None)
            if target is not None and source is not None:
                target.setPlainText(source.text().strip())
        per_m = getattr(self, "textEdit_S3_PER_M", None)
        per_h = getattr(self, "textEdit_S3_PER_H", None)
        if per_m is not None:
            per_m.setPlainText("%g" % panel.measure_minutes())
        if per_h is not None:
            per_h.setPlainText("0")
        enabled = set(panel.enabled_percents())
        for pct in (100, 75, 50, 30, 25, 20, 10, 5):
            box = getattr(self, "checkBox_S2_Pn_%s" % pct, None)
            if box is not None:
                box.setChecked(float(pct) in enabled)


    def set_solar_standard(self, standard_id, *, apply_defaults=False):
        try:
            from utils.iot_staticmppt_standard import apply_staticmppt_standard_to_ui

            apply_staticmppt_standard_to_ui(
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
                        padding: 6px 12px; font-size: 12px; font-weight: bold; color: #7c3aed;
                        border-bottom: 3px solid #8b5cf6; border-radius: 0;
                        background-color: #f3e8ff;
                    }
                """)
            else:
                lbl.setStyleSheet("""
                    QLabel {
                        padding: 6px 12px; font-size: 12px; color: #64748b;
                        border-bottom: 3px solid transparent; border-radius: 0;
                        background: transparent;
                    }
                    QLabel:hover { background-color: #f1f5f9; }
                """)

    def _make_radio(self, name, text, parent=None, checked=False):
        rb = QtWidgets.QRadioButton(text)
        rb.setObjectName(name)
        if parent is not None:
            setattr(self, name, rb)
        if checked:
            rb.setChecked(True)
        return rb

    def _integrate_analyzer_mode(self, layout, wt_widget):
        """接入共享 WT/DEWETRON 选择器并暴露兼容控件别名。"""
        self.analyzerModeSection = AnalyzerModeSection(
            wt_widget, self.checkBox_Analyzer
        )
        self.dewetronPanel = self.analyzerModeSection.dewetron_panel
        self.radio_wt3000 = self.analyzerModeSection.radio_wt
        self.radio_dewetron = self.analyzerModeSection.radio_dewetron
        self._mode = self.analyzerModeSection.current_mode()
        self.analyzerModeSection.mode_changed.connect(
            lambda mode: setattr(self, "_mode", mode)
        )
        for name in (
            "pushButton_DEW_TestApply",
            "pushButton_DEW_RefreshFields",
            "pushButton_DEW_DataViewer",
            "comboBox_DEW_MaxRefreshRate",
            "spinBox_DEW_DecimalPlaces",
            "checkBox_DEW_RealtimeWaveform",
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

    def _build_analyzer_step(self):
        """蓝电分支用完整 WT 内嵌页；不占用测试功率段的 checkBox_S2。"""
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.checkBox_Analyzer = QtWidgets.QCheckBox("启用分析仪步骤")
        self.checkBox_Analyzer.setChecked(True)
        self.checkBox_Analyzer.setObjectName("checkBox_Analyzer")

        grpWT = QtWidgets.QGroupBox("WT 功率分析仪")
        grpWT.setObjectName("groupBox_AnalyzerWT")
        grpWT.setStyleSheet(
            "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding-top: 8px; font-weight: bold; }"
        )
        wtLayout = QtWidgets.QGridLayout(grpWT)
        wtLayout.setSpacing(10)
        wtLayout.setContentsMargins(16, 24, 16, 12)
        wtLayout.addWidget(self.checkBox_Analyzer, 0, 0)

        self.radioButton_S2_WT3000 = self._make_radio(
            "radio_S2_WT3000", "WT3000", parent=self, checked=True
        )
        self.radioButton_S2_WT1800 = self._make_radio(
            "radio_S2_WT1800", "WT1800", parent=self
        )
        self.radioButton_S2_WT1806E = self._make_radio(
            "radio_S2_WT1806E", "WT1806E", parent=self
        )
        self.radioButton_S2_WT5000 = self._make_radio(
            "radio_S2_WT5000", "WT5000", parent=self
        )
        self._wt_radio_group = QtWidgets.QButtonGroup(None)
        self._wt_radio_group.addButton(self.radioButton_S2_WT3000, 0)
        self._wt_radio_group.addButton(self.radioButton_S2_WT1800, 1)
        self._wt_radio_group.addButton(self.radioButton_S2_WT1806E, 2)
        self._wt_radio_group.addButton(self.radioButton_S2_WT5000, 3)
        radio_layout = QtWidgets.QHBoxLayout()
        radio_layout.setSpacing(24)
        for rb in (
            self.radioButton_S2_WT3000,
            self.radioButton_S2_WT1800,
            self.radioButton_S2_WT1806E,
            self.radioButton_S2_WT5000,
        ):
            radio_layout.addWidget(rb)
        radio_layout.addStretch()
        wtLayout.addLayout(radio_layout, 0, 1, 1, 3)

        self._wtStacked = QtWidgets.QStackedWidget()
        self._wtStacked.addWidget(build_wt3000_content(self))
        self._wtStacked.addWidget(build_wt1800_content(self))
        self._wtStacked.addWidget(build_wt1806e_content(self))
        self._wtStacked.addWidget(build_wt5000_content(self))
        wtLayout.addWidget(self._wtStacked, 1, 0, 1, 4)

        def _on_wt_radio_toggled(btn, checked):
            if checked:
                self._wtStacked.setCurrentIndex(self._wt_radio_group.id(btn))

        self._wt_radio_group.buttonToggled.connect(_on_wt_radio_toggled)

        tip = QtWidgets.QLabel(
            "蓝电 IP 模式：一条线连续录默认文件 StaticMPPT_BR；"
            "致茂 Soft Panel 模式可仍用 Soft Panel 存盘路径。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #64748b; font-weight: normal;")
        wtLayout.addWidget(tip, 2, 0, 1, 4)

        self._integrate_analyzer_mode(layout, grpWT)
        layout.addStretch()
        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 1: AC/DC电源设置 + 直流源 + 时序
    # ══════════════════════════════════════════════
    def _build_step1(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        pageLayout = QtWidgets.QVBoxLayout(page)
        pageLayout.setContentsMargins(16, 16, 16, 16)
        pageLayout.setSpacing(12)

        # ── 执行模式：致茂 Soft Panel / 蓝电 IP ──
        mode_row = QtWidgets.QHBoxLayout()
        mode_lbl = QtWidgets.QLabel("直流执行模式：")
        mode_lbl.setStyleSheet("font-weight: bold; color: #1e293b;")
        mode_row.addWidget(mode_lbl)
        self._dc_mode_group = QtWidgets.QButtonGroup(page)
        self.radio_Mode_Bluesight = QtWidgets.QRadioButton("蓝电 IP（国产）")
        self.radio_Mode_Bluesight.setObjectName("radio_Mode_Bluesight")
        self.radio_Mode_Bluesight.setChecked(True)
        self.radio_Mode_SoftPanel = QtWidgets.QRadioButton("致茂 Soft Panel")
        self.radio_Mode_SoftPanel.setObjectName("radio_Mode_SoftPanel")
        self._dc_mode_group.addButton(self.radio_Mode_Bluesight)
        self._dc_mode_group.addButton(self.radio_Mode_SoftPanel)
        mode_row.addWidget(self.radio_Mode_Bluesight)
        mode_row.addWidget(self.radio_Mode_SoftPanel)
        mode_tip = QtWidgets.QLabel(
            "蓝电：设备管理先连 IP，下方填 Vnom 等 IV，不选接口下拉；"
            "致茂：沿用 Soft Panel 配置文档名。"
        )
        mode_tip.setStyleSheet("color: #64748b; font-size: 11px;")
        mode_tip.setWordWrap(True)
        mode_row.addWidget(mode_tip, 1)
        pageLayout.addLayout(mode_row)

        # ── AC 电源组 ──
        self.groupBox = QtWidgets.QGroupBox()
        self.groupBox.setObjectName("groupBox")
        self.groupBox.setTitle("交流电源设置")
        self.groupBox.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        gLayout = QtWidgets.QGridLayout(self.groupBox)
        gLayout.setSpacing(8)
        gLayout.setContentsMargins(12, 20, 12, 12)

        self.checkBox_S1 = QtWidgets.QCheckBox("step1")
        self.checkBox_S1.setChecked(True)
        self.checkBox_S1.setObjectName("checkBox_S1")
        gLayout.addWidget(self.checkBox_S1, 0, 0)
        gLayout.addItem(
            QtWidgets.QSpacerItem(
                16, 0, QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Minimum
            ),
            0, 1,
        )

        # Row 0: 交流电源开关 + 相模式 + 频率
        self.label_3 = QtWidgets.QLabel("交流电源")
        self.label_3.setObjectName("label_3")
        self.label_3.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        gLayout.addWidget(self.label_3, 0, 2)

        self.comboBox_S1_AC = QtWidgets.QComboBox()
        self.comboBox_S1_AC.setObjectName("comboBox_S1_AC")
        self.comboBox_S1_AC.addItems(["开启", "关闭"])
        self.comboBox_S1_AC.setFixedWidth(100)
        gLayout.addWidget(self.comboBox_S1_AC, 0, 3)

        lbl = QtWidgets.QLabel("相模式:")
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        gLayout.addWidget(lbl, 0, 6)

        # 相位选择（单相/三相）
        self.comboBox_S1_AC_2 = QtWidgets.QComboBox()
        self.comboBox_S1_AC_2.setObjectName("comboBox_S1_AC_2")
        self.comboBox_S1_AC_2.addItems(["单相", "三相"])
        self.comboBox_S1_AC_2.setFixedWidth(100)
        gLayout.addWidget(self.comboBox_S1_AC_2, 0, 7)

        self.label_19 = QtWidgets.QLabel("频率")
        self.label_19.setObjectName("label_19")
        self.label_19.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        gLayout.addWidget(self.label_19, 0, 10)

        self.textEdit_S1_AC_FR = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_FR.setObjectName("textEdit_S1_AC_FR")
        self.textEdit_S1_AC_FR.setFixedSize(80, 31)
        self.textEdit_S1_AC_FR.setText("50")
        gLayout.addWidget(self.textEdit_S1_AC_FR, 0, 11)

        self.label_18 = QtWidgets.QLabel("Hz")
        self.label_18.setObjectName("label_18")
        gLayout.addWidget(self.label_18, 0, 12)

        # Row 1: 三路交流电压（与上一行按列对齐）
        self.label_4 = QtWidgets.QLabel("交流电压1")
        self.label_4.setObjectName("label_4")
        self.label_4.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        gLayout.addWidget(self.label_4, 1, 2)

        self.textEdit_S1_AC_VOLT = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_VOLT.setObjectName("textEdit_S1_AC_VOLT")
        self.textEdit_S1_AC_VOLT.setFixedSize(80, 31)
        self.textEdit_S1_AC_VOLT.setText("230")
        gLayout.addWidget(self.textEdit_S1_AC_VOLT, 1, 3)

        self.label_5 = QtWidgets.QLabel("V")
        self.label_5.setObjectName("label_5")
        gLayout.addWidget(self.label_5, 1, 4)

        self.label_113 = QtWidgets.QLabel("交流电压2")
        self.label_113.setObjectName("label_113")
        self.label_113.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        gLayout.addWidget(self.label_113, 1, 6)

        self.textEdit_S1_AC_VOLT_2 = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_VOLT_2.setObjectName("textEdit_S1_AC_VOLT_2")
        self.textEdit_S1_AC_VOLT_2.setFixedSize(80, 31)
        self.textEdit_S1_AC_VOLT_2.setText("230")
        gLayout.addWidget(self.textEdit_S1_AC_VOLT_2, 1, 7)

        self.label_107 = QtWidgets.QLabel("V")
        self.label_107.setObjectName("label_107")
        gLayout.addWidget(self.label_107, 1, 8)

        self.label_123 = QtWidgets.QLabel("交流电压3")
        self.label_123.setObjectName("label_123")
        self.label_123.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        gLayout.addWidget(self.label_123, 1, 10)

        self.textEdit_S1_AC_VOLT_3 = QtWidgets.QTextEdit()
        self.textEdit_S1_AC_VOLT_3.setObjectName("textEdit_S1_AC_VOLT_3")
        self.textEdit_S1_AC_VOLT_3.setFixedSize(80, 31)
        self.textEdit_S1_AC_VOLT_3.setText("230")
        gLayout.addWidget(self.textEdit_S1_AC_VOLT_3, 1, 11)

        self.label_102 = QtWidgets.QLabel("V")
        self.label_102.setObjectName("label_102")
        gLayout.addWidget(self.label_102, 1, 12)

        # Row 2: 直流源电压段数 / 直流源开关 / 等待时间 / 启机时间
        extraRow = QtWidgets.QHBoxLayout()
        extraRow.setSpacing(8)

        self.label_49 = QtWidgets.QLabel("直流源测试电压段")
        self.label_49.setObjectName("label_49")
        extraRow.addWidget(self.label_49)

        self.comboBox_S1_Vdc_Count = QtWidgets.QComboBox()
        self.comboBox_S1_Vdc_Count.setObjectName("comboBox_S1_Vdc_Count")
        self.comboBox_S1_Vdc_Count.addItems(["3", "1", "2", "4", "5", "6"])
        self.comboBox_S1_Vdc_Count.setCurrentText("3")
        self.comboBox_S1_Vdc_Count.setFixedWidth(80)
        extraRow.addWidget(self.comboBox_S1_Vdc_Count)
        extraRow.addStretch(1)

        self.label_6 = QtWidgets.QLabel("直流源")
        self.label_6.setObjectName("label_6")
        extraRow.addWidget(self.label_6)

        self.comboBox_S1_DC_START = QtWidgets.QComboBox()
        self.comboBox_S1_DC_START.setObjectName("comboBox_S1_DC_START")
        self.comboBox_S1_DC_START.addItems(["开启", "关闭"])
        self.comboBox_S1_DC_START.setFixedWidth(80)
        extraRow.addWidget(self.comboBox_S1_DC_START)
        extraRow.addStretch(1)

        self.label_131 = QtWidgets.QLabel("等待时间:")
        self.label_131.setObjectName("label_131")
        extraRow.addWidget(self.label_131)

        self.textEdit_S1_ACWaitTIME = QtWidgets.QTextEdit()
        self.textEdit_S1_ACWaitTIME.setObjectName("textEdit_S1_ACWaitTIME")
        self.textEdit_S1_ACWaitTIME.setFixedSize(80, 31)
        self.textEdit_S1_ACWaitTIME.setText("3")
        extraRow.addWidget(self.textEdit_S1_ACWaitTIME)

        self.comboBox_S1_ACWaitTIME = QtWidgets.QComboBox()
        self.comboBox_S1_ACWaitTIME.setObjectName("comboBox_S1_ACWaitTIME")
        self.comboBox_S1_ACWaitTIME.addItems(["秒", "分钟", "毫秒"])
        self.comboBox_S1_ACWaitTIME.setFixedWidth(80)
        extraRow.addWidget(self.comboBox_S1_ACWaitTIME)
        extraRow.addStretch(1)

        self.label_132 = QtWidgets.QLabel("启机时间:")
        self.label_132.setObjectName("label_132")
        extraRow.addWidget(self.label_132)

        self.textEdit_S1_TIME = QtWidgets.QTextEdit()
        self.textEdit_S1_TIME.setObjectName("textEdit_S1_TIME")
        self.textEdit_S1_TIME.setFixedSize(80, 31)
        self.textEdit_S1_TIME.setText("5")
        extraRow.addWidget(self.textEdit_S1_TIME)

        self.comboBox_S1_TIME = QtWidgets.QComboBox()
        self.comboBox_S1_TIME.setObjectName("comboBox_S1_TIME")
        self.comboBox_S1_TIME.addItems(["分钟", "秒", "毫秒"])
        self.comboBox_S1_TIME.setFixedWidth(80)
        extraRow.addWidget(self.comboBox_S1_TIME)
        extraRow.addStretch(1)
        gLayout.addLayout(extraRow, 2, 2, 1, 11)

        # 组间空白列吸收多余宽度，保证三组横向分布、标签与控件紧贴
        for gap_col in (5, 9, 13):
            gLayout.addItem(
                QtWidgets.QSpacerItem(
                    0, 0, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum
                ),
                0, gap_col,
            )
            gLayout.setColumnStretch(gap_col, 1)

        pageLayout.addWidget(self.groupBox)

        # ── 多路蓝电参数相同：一次勾上，曲线仍用③里的那一套 ──
        batch_row = QtWidgets.QHBoxLayout()
        self.pushButton_EnableAllDc = QtWidgets.QPushButton("批量启用全部直流源")
        self.pushButton_EnableAllDc.setObjectName("pushButton_EnableAllDc")
        self.pushButton_EnableAllDc.setStyleSheet(
            "QPushButton { background-color: #0f766e; color: white; border: none; "
            "border-radius: 4px; padding: 6px 12px; font-weight: bold; }"
        )
        self.pushButton_EnableAllDc.clicked.connect(self._enable_all_dc_sources)
        batch_tip = QtWidgets.QLabel(
            "各路蓝电电压、Pmpp、填充因子相同。在③里填一次，点这里把已配置的每一路和 Vmin/Vnom/Vmax 都勾上，下发同一条曲线。"
        )
        batch_tip.setWordWrap(True)
        batch_tip.setStyleSheet("color: #64748b; font-weight: normal;")
        batch_row.addWidget(self.pushButton_EnableAllDc)
        batch_row.addWidget(batch_tip, 1)
        pageLayout.addLayout(batch_row)

        # ── 直流电源面板：路数跟首页「直流源数量」走，默认 1～4 ──
        self._static_dc_grid = QtWidgets.QGridLayout()
        self._static_dc_grid.setSpacing(10)
        self._static_dc_groups = {}
        pageLayout.addLayout(self._static_dc_grid)
        self.sync_dc_source_panels()

        # ── 蓝电 IV：Vmin/Vnom/Vmax 各一套 Vmp/Imp/Voc/Isc ──
        self.groupBox_BluesightIV = QtWidgets.QGroupBox("蓝电静态 MPPT（Pmpp / Umpp / 填充因子）")
        self.groupBox_BluesightIV.setObjectName("groupBox_BluesightIV")
        self.groupBox_BluesightIV.setStyleSheet(
            "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding-top: 8px; font-weight: bold; }"
        )
        bsLayout = QtWidgets.QGridLayout(self.groupBox_BluesightIV)
        bsLayout.setSpacing(8)
        bsLayout.setContentsMargins(12, 20, 12, 12)
        for c, h in enumerate(("电压点", "Vmp(V)", "Imp(A)", "Voc(V)", "Isc(A)")):
            hdr = QtWidgets.QLabel(h)
            hdr.setStyleSheet("font-weight: bold; color: #475569;")
            bsLayout.addWidget(hdr, 0, c)
        # 默认与台架常见满功率接近（可改）
        band_defaults = {
            "Vnom": ("650", "12.3", "800", "13.5"),
            "Vmin": ("500", "12.3", "650", "13.5"),
            "Vmax": ("750", "12.3", "900", "13.5"),
        }
        for r, band in enumerate(("Vnom", "Vmin", "Vmax"), start=1):
            bsLayout.addWidget(QtWidgets.QLabel(band), r, 0)
            defaults = band_defaults[band]
            for c, (suffix, default) in enumerate(
                (("Vmp", defaults[0]), ("Imp", defaults[1]), ("Voc", defaults[2]), ("Isc", defaults[3])),
                start=1,
            ):
                te = QtWidgets.QTextEdit()
                te.setObjectName("textEdit_BS_%s_%s" % (band, suffix))
                te.setFixedSize(80, 28)
                te.setText(default)
                if hasattr(te, "setTabChangesFocus"):
                    te.setTabChangesFocus(True)
                bsLayout.addWidget(te, r, c)
                setattr(self, te.objectName(), te)
        self._mount_bluesight_static_curve(bsLayout)
        pageLayout.addWidget(self.groupBox_BluesightIV)

        pageLayout.addStretch()

        self.stackedWidget.addWidget(page)

    def _mount_bluesight_static_curve(self, bsLayout):
        """Pmpp、填充因子写回现有 Vmp/Imp/Voc/Isc，曲线上标出 MPP。"""

        from components.bluesight_iv_plot import BluesightIvPlot
        from utils.bluesight_static_curve import endpoints_from_pmpp

        ff_label = QtWidgets.QLabel("填充因子")
        self.textEdit_BS_FF = QtWidgets.QTextEdit()
        self.textEdit_BS_FF.setObjectName("textEdit_BS_FF")
        self.textEdit_BS_FF.setFixedSize(72, 28)
        self.textEdit_BS_FF.setText("0.80")
        if hasattr(self.textEdit_BS_FF, "setTabChangesFocus"):
            self.textEdit_BS_FF.setTabChangesFocus(True)
        self.comboBox_BS_PreviewBand = QtWidgets.QComboBox()
        self.comboBox_BS_PreviewBand.setObjectName("comboBox_BS_PreviewBand")
        self.comboBox_BS_PreviewBand.addItems(["Vnom", "Vmin", "Vmax"])
        self.comboBox_BS_PreviewPercent = QtWidgets.QComboBox()
        self.comboBox_BS_PreviewPercent.setObjectName("comboBox_BS_PreviewPercent")
        self.comboBox_BS_PreviewPercent.addItems(["100", "75", "50", "30", "25", "20", "10", "5"])
        preview_row = QtWidgets.QHBoxLayout()
        preview_row.addWidget(ff_label)
        preview_row.addWidget(self.textEdit_BS_FF)
        preview_row.addSpacing(12)
        preview_row.addWidget(QtWidgets.QLabel("预览电压点"))
        preview_row.addWidget(self.comboBox_BS_PreviewBand)
        preview_row.addWidget(QtWidgets.QLabel("功率%"))
        preview_row.addWidget(self.comboBox_BS_PreviewPercent)
        preview_row.addStretch()
        bsLayout.addLayout(preview_row, 4, 0, 1, 5)

        pmpp_row = QtWidgets.QHBoxLayout()
        pmpp_row.addWidget(QtWidgets.QLabel("Pmpp(kW)"))
        self.textEdit_BS_Pmpp = QtWidgets.QTextEdit()
        self.textEdit_BS_Pmpp.setObjectName("textEdit_BS_Pmpp")
        self.textEdit_BS_Pmpp.setFixedSize(80, 28)
        if hasattr(self.textEdit_BS_Pmpp, "setTabChangesFocus"):
            self.textEdit_BS_Pmpp.setTabChangesFocus(True)
        pmpp_row.addWidget(self.textEdit_BS_Pmpp)
        pmpp_row.addWidget(QtWidgets.QLabel("三个电压点同一功率，5%～100% 都按这个功率缩放"))
        pmpp_row.addStretch()
        bsLayout.addLayout(pmpp_row, 5, 0, 1, 5)
        bsLayout.setColumnStretch(4, 1)

        self._bluesight_iv_plot = BluesightIvPlot(self.groupBox_BluesightIV)
        bsLayout.addWidget(self._bluesight_iv_plot, 6, 0, 1, 5)
        bs_tip = QtWidgets.QLabel(
            "蓝电按这条曲线做静态 MPPT：Vmin、Vnom、Vmax 共用一个 Pmpp，功率段只改百分比。"
            "画面上的红点是最大功率点。ηMPPT = 逆变器实取的直流能量 / (Pmpp × 时间)，由蓝电计算，不用功率计。"
        )
        bs_tip.setWordWrap(True)
        bs_tip.setStyleSheet("color: #64748b; font-weight: normal; font-size: 11px;")
        bsLayout.addWidget(bs_tip, 7, 0, 1, 5)

        def _read(name):
            widget = getattr(self, name, None)
            if widget is None:
                return ""
            return widget.toPlainText().strip()

        def _write(name, text):
            widget = getattr(self, name, None)
            if widget is None:
                return
            widget.blockSignals(True)
            widget.setPlainText(text)
            widget.blockSignals(False)

        self._bs_lock = False

        def _apply_band(band, pmpp_kw, ff, keep_imp=False):
            try:
                umpp = float(_read("textEdit_BS_%s_Vmp" % band))
                ends = endpoints_from_pmpp(umpp, pmpp_kw, ff)
            except (TypeError, ValueError):
                return
            if not keep_imp:
                # 8 位有效数字会把 10000W/900V 截成 11.111111，10% 下发变成 0.99999999kW。
                _write("textEdit_BS_%s_Imp" % band, "%.16g" % ends["imp"])
            _write("textEdit_BS_%s_Voc" % band, "%.16g" % ends["voc"])
            _write("textEdit_BS_%s_Isc" % band, "%.16g" % ends["isc"])

        def _apply_shared_pmpp():
            if self._bs_lock:
                return
            try:
                pmpp_kw = float(_read("textEdit_BS_Pmpp"))
                ff = float(_read("textEdit_BS_FF") or "0.8")
            except (TypeError, ValueError):
                return
            self._bs_lock = True
            try:
                for band in ("Vnom", "Vmin", "Vmax"):
                    _apply_band(band, pmpp_kw, ff)
                _refresh_plot()
            finally:
                self._bs_lock = False

        def _sync_pmpp_from_imp(band):
            if self._bs_lock:
                return
            try:
                umpp = float(_read("textEdit_BS_%s_Vmp" % band))
                imp = float(_read("textEdit_BS_%s_Imp" % band))
                ff = float(_read("textEdit_BS_FF") or "0.8")
                pmpp_kw = umpp * imp / 1000.0
            except (TypeError, ValueError):
                _refresh_plot()
                return
            self._bs_lock = True
            try:
                _write("textEdit_BS_Pmpp", "%.3f" % pmpp_kw)
                _apply_band(band, pmpp_kw, ff, keep_imp=True)
                for other in ("Vnom", "Vmin", "Vmax"):
                    if other != band:
                        _apply_band(other, pmpp_kw, ff)
                _refresh_plot()
            finally:
                self._bs_lock = False

        def _refresh_plot():
            band = self.comboBox_BS_PreviewBand.currentText() or "Vnom"
            try:
                percent = float(self.comboBox_BS_PreviewPercent.currentText() or "100")
            except ValueError:
                percent = 100.0
            self._bluesight_iv_plot.set_curve(
                _read("textEdit_BS_%s_Vmp" % band),
                _read("textEdit_BS_%s_Imp" % band),
                _read("textEdit_BS_%s_Voc" % band),
                _read("textEdit_BS_%s_Isc" % band),
                percent,
            )

        try:
            nom_pmpp = float(_read("textEdit_BS_Vnom_Vmp")) * float(_read("textEdit_BS_Vnom_Imp")) / 1000.0
            _write("textEdit_BS_Pmpp", "%.3f" % nom_pmpp)
        except (TypeError, ValueError):
            _write("textEdit_BS_Pmpp", "8.000")
        for band in ("Vnom", "Vmin", "Vmax"):
            getattr(self, "textEdit_BS_%s_Vmp" % band).textChanged.connect(
                lambda _t=None, b=band: _apply_shared_pmpp() if not self._bs_lock else None
            )
            getattr(self, "textEdit_BS_%s_Imp" % band).textChanged.connect(
                lambda _t=None, b=band: _sync_pmpp_from_imp(b)
            )
            for suffix in ("Voc", "Isc"):
                getattr(self, "textEdit_BS_%s_%s" % (band, suffix)).textChanged.connect(
                    lambda _t=None: _refresh_plot()
                )
        self.textEdit_BS_Pmpp.textChanged.connect(lambda _t=None: _apply_shared_pmpp())
        self.textEdit_BS_FF.textChanged.connect(lambda _t=None: _apply_shared_pmpp())
        self.comboBox_BS_PreviewBand.currentIndexChanged.connect(lambda _i: _refresh_plot())
        self.comboBox_BS_PreviewPercent.currentIndexChanged.connect(lambda _i: _refresh_plot())
        _apply_shared_pmpp()

    # ══════════════════════════════════════════════
    # Step 2: 测试功率段
    # ══════════════════════════════════════════════
    def _build_step2(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        from components.bluesight_static_mppt_panel import BluesightStaticMpptPanel

        self.staticMpptPanel = BluesightStaticMpptPanel()
        self.staticMpptPanel.profile_changed.connect(self._push_static_mppt_panel)
        layout.addWidget(self.staticMpptPanel, 1)

        # ── 测试保存路径（Soft Panel 仍用；蓝电时隐藏）──
        self.groupBox_5 = QtWidgets.QGroupBox()
        self.groupBox_5.setObjectName("groupBox_5")
        self.groupBox_5.setTitle("测试功率段设置")
        self.groupBox_5.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        g5Layout = QtWidgets.QGridLayout(self.groupBox_5)
        g5Layout.setSpacing(8)
        g5Layout.setContentsMargins(12, 20, 12, 12)

        self.checkBox_S2 = QtWidgets.QCheckBox("step2")
        self.checkBox_S2.setChecked(True)
        self.checkBox_S2.setObjectName("checkBox_S2")
        g5Layout.addWidget(self.checkBox_S2, 0, 0)

        # 保存路径
        self.label_25 = QtWidgets.QLabel("测试保存路径")
        self.label_25.setObjectName("label_25")
        self.label_25.setStyleSheet("font-weight: bold; color: #475569;")
        g5Layout.addWidget(self.label_25, 1, 0, 1, 2)

        path_rows = [
            (2, "label_31", "Vmin", "textEdit_S2_Vmin_PATH"),
            (3, "label_34", "Vnom", "textEdit_S2_Vnom_PATH"),
            (4, "label_35", "Vmax", "textEdit_S2_Vmax_PATH"),
        ]
        path_rows_right = [
            (2, "label_44", "Vdc1", "textEdit_S2_Vdc1_PATH"),
            (3, "label_45", "Vdc2", "textEdit_S2_Vdc2_PATH"),
            (4, "label_43", "Vdc3", "textEdit_S2_Vdc3_PATH"),
        ]

        for r, lblName, lblText, teName in path_rows:
            lbl = QtWidgets.QLabel(lblText)
            lbl.setObjectName(lblName)
            g5Layout.addWidget(lbl, r, 0)
            te = QtWidgets.QTextEdit()
            te.setObjectName(teName)
            te.setFixedSize(120, 31)
            if hasattr(te, "setTabChangesFocus"):
                te.setTabChangesFocus(True)
            g5Layout.addWidget(te, r, 1)
            setattr(self, lblName, lbl)
            setattr(self, teName, te)

        for r, lblName, lblText, teName in path_rows_right:
            lbl = QtWidgets.QLabel(lblText)
            lbl.setObjectName(lblName)
            g5Layout.addWidget(lbl, r, 2)
            te = QtWidgets.QTextEdit()
            te.setObjectName(teName)
            te.setFixedSize(120, 31)
            if hasattr(te, "setTabChangesFocus"):
                te.setTabChangesFocus(True)
            g5Layout.addWidget(te, r, 3)
            setattr(self, lblName, lbl)
            setattr(self, teName, te)

        # 测试功率段
        self.label_24 = QtWidgets.QLabel("测试功率段")
        self.label_24.setObjectName("label_24")
        self.label_24.setStyleSheet("font-weight: bold; color: #475569;")
        g5Layout.addWidget(self.label_24, 5, 0, 1, 2)

        # EN 50530 静态功率点：5/10/20/25/30/50/75/100 %，排成一行，避免叠在同一格
        pn_row = QtWidgets.QHBoxLayout()
        pn_row.setSpacing(16)
        for cbName, cbText in (
            ("checkBox_S2_Pn_100", "100%"),
            ("checkBox_S2_Pn_75", "75%"),
            ("checkBox_S2_Pn_50", "50%"),
            ("checkBox_S2_Pn_30", "30%"),
            ("checkBox_S2_Pn_25", "25%"),
            ("checkBox_S2_Pn_20", "20%"),
            ("checkBox_S2_Pn_10", "10%"),
            ("checkBox_S2_Pn_5", "5%"),
        ):
            cb = QtWidgets.QCheckBox(cbText)
            cb.setChecked(True)
            cb.setObjectName(cbName)
            pn_row.addWidget(cb)
            setattr(self, cbName, cb)
        pn_row.addStretch()
        g5Layout.addLayout(pn_row, 6, 0, 1, 4)

        layout.addWidget(self.groupBox_5)
        self.stackedWidget.addWidget(page)
        self._push_static_mppt_panel()

    # ══════════════════════════════════════════════
    # Step 3: MPPT测试时长
    # ══════════════════════════════════════════════
    def _build_step3(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.groupBox_6 = QtWidgets.QGroupBox()
        self.groupBox_6.setObjectName("groupBox_6")
        self.groupBox_6.setTitle("MPPT测试时长设置")
        self.groupBox_6.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        g6Layout = QtWidgets.QGridLayout(self.groupBox_6)
        g6Layout.setSpacing(10)
        g6Layout.setContentsMargins(16, 24, 16, 12)

        self.checkBox_S3 = QtWidgets.QCheckBox("step3")
        self.checkBox_S3.setChecked(True)
        self.checkBox_S3.setObjectName("checkBox_S3")
        g6Layout.addWidget(self.checkBox_S3, 0, 0)

        # MPPT测试总时长
        self.label_26 = QtWidgets.QLabel("MPPT测试总时长")
        self.label_26.setObjectName("label_26")
        g6Layout.addWidget(self.label_26, 0, 1)

        self.textEdit_S3_TOTAL_H = QtWidgets.QTextEdit()
        self.textEdit_S3_TOTAL_H.setObjectName("textEdit_S3_TOTAL_H")
        self.textEdit_S3_TOTAL_H.setFixedSize(80, 31)
        self.textEdit_S3_TOTAL_H.setText("9")
        g6Layout.addWidget(self.textEdit_S3_TOTAL_H, 0, 2)

        self.label_27 = QtWidgets.QLabel("H")
        self.label_27.setObjectName("label_27")
        g6Layout.addWidget(self.label_27, 0, 3)

        self.textEdit_S3_TOTAL_M = QtWidgets.QTextEdit()
        self.textEdit_S3_TOTAL_M.setObjectName("textEdit_S3_TOTAL_M")
        self.textEdit_S3_TOTAL_M.setFixedSize(80, 31)
        self.textEdit_S3_TOTAL_M.setText("0")
        g6Layout.addWidget(self.textEdit_S3_TOTAL_M, 0, 4)

        self.label_32 = QtWidgets.QLabel("M")
        self.label_32.setObjectName("label_32")
        g6Layout.addWidget(self.label_32, 0, 5)

        # 单次测试时长
        self.label_28 = QtWidgets.QLabel("单次测试时长")
        self.label_28.setObjectName("label_28")
        g6Layout.addWidget(self.label_28, 1, 1)

        self.textEdit_S3_PER_H = QtWidgets.QTextEdit()
        self.textEdit_S3_PER_H.setObjectName("textEdit_S3_PER_H")
        self.textEdit_S3_PER_H.setFixedSize(80, 31)
        self.textEdit_S3_PER_H.setText("0")
        g6Layout.addWidget(self.textEdit_S3_PER_H, 1, 2)

        self.label_30 = QtWidgets.QLabel("H")
        self.label_30.setObjectName("label_30")
        g6Layout.addWidget(self.label_30, 1, 3)

        self.textEdit_S3_PER_M = QtWidgets.QTextEdit()
        self.textEdit_S3_PER_M.setObjectName("textEdit_S3_PER_M")
        self.textEdit_S3_PER_M.setFixedSize(80, 31)
        self.textEdit_S3_PER_M.setText("15")
        g6Layout.addWidget(self.textEdit_S3_PER_M, 1, 4)

        self.label_33 = QtWidgets.QLabel("M")
        self.label_33.setObjectName("label_33")
        g6Layout.addWidget(self.label_33, 1, 5)

        tip_time = QtWidgets.QLabel(
            "按 EN 50530 静态 MPPT：Vmin、Vnom、Vmax 三个电压，功率 5%、10%、20%、25%、30%、50%、75%、100%。"
            "每个点 15 分钟。总时长 9 小时是整项上限；实际按勾选点数 × 单次时长执行。"
            "第一步按 Pmpp、Umpp、填充因子生成 IV/PV，红点是最大功率点。"
            "ηMPPT 由蓝电按曲线计算，不用功率计。动态 MPPT 的第三步是辐照斜坡表。"
        )
        tip_time.setWordWrap(True)
        tip_time.setStyleSheet("color: #64748b; font-weight: normal; font-size: 11px;")
        g6Layout.addWidget(tip_time, 2, 0, 1, 6)

        from components.matrix_recording_ui import add_record_mode_row

        add_record_mode_row(g6Layout, 3, self)

        layout.addWidget(self.groupBox_6)
        layout.addStretch()
        self.stackedWidget.addWidget(page)

    # ══════════════════════════════════════════════
    # Step 4: 关机设置
    # ══════════════════════════════════════════════
    def _build_step4(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: white;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.groupBox_11 = QtWidgets.QGroupBox()
        self.groupBox_11.setObjectName("groupBox_11")
        self.groupBox_11.setTitle("关机设置")
        self.groupBox_11.setStyleSheet("QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; padding-top: 8px; font-weight: bold; }")
        gLayout = QtWidgets.QGridLayout(self.groupBox_11)
        gLayout.setSpacing(10)
        gLayout.setContentsMargins(16, 24, 16, 12)

        self.checkBox_S_End = QtWidgets.QCheckBox("step_last")
        self.checkBox_S_End.setChecked(True)
        self.checkBox_S_End.setObjectName("checkBox_S_End")
        gLayout.addWidget(self.checkBox_S_End, 0, 0)

        self.label_8 = QtWidgets.QLabel("交流电源")
        self.label_8.setObjectName("label_8")
        gLayout.addWidget(self.label_8, 0, 1)

        self.comboBox_S_End_AC = QtWidgets.QComboBox()
        self.comboBox_S_End_AC.setObjectName("comboBox_S_End_AC")
        self.comboBox_S_End_AC.addItems(["关闭", "开启"])
        self.comboBox_S_End_AC.setFixedWidth(120)
        gLayout.addWidget(self.comboBox_S_End_AC, 0, 2)

        self.checkBox_S_End_DC = QtWidgets.QCheckBox("直流电源")
        self.checkBox_S_End_DC.setChecked(True)
        self.checkBox_S_End_DC.setObjectName("checkBox_S_End_DC")
        gLayout.addWidget(self.checkBox_S_End_DC, 0, 3)

        self.comboBox_S_End_DC = QtWidgets.QComboBox()
        self.comboBox_S_End_DC.setObjectName("comboBox_S_End_DC")
        self.comboBox_S_End_DC.addItems(["关闭", "开启"])
        self.comboBox_S_End_DC.setFixedWidth(120)
        gLayout.addWidget(self.comboBox_S_End_DC, 0, 4)

        layout.addWidget(self.groupBox_11)
        layout.addStretch()
        self.stackedWidget.addWidget(page)

    def _enable_all_dc_sources(self):
        from utils.dc_channels import channel_numbers

        for n in channel_numbers():
            box = getattr(self, "checkBox_S1_DC%d" % n, None)
            if box is not None:
                box.setChecked(True)
            for band in ("Vmin", "Vnom", "Vmax"):
                band_box = getattr(self, "checkBox_S1_DC%d_%s" % (n, band), None)
                if band_box is not None:
                    band_box.setChecked(True)

    def sync_dc_source_panels(self):
        """按已配置的直流路数补面板。新加的路默认不勾，避免没连上的台子被写进试验。"""
        from utils.dc_channels import channel_numbers

        grid = getattr(self, "_static_dc_grid", None)
        if grid is None:
            return
        groups = getattr(self, "_static_dc_groups", None)
        if groups is None:
            groups = {}
            self._static_dc_groups = groups
        for n in channel_numbers():
            grp = groups.get(n)
            if grp is None:
                grp = self._add_static_dc_panel(n)
                row, col = divmod(n - 1, 2)
                grid.addWidget(grp, row, col)
                groups[n] = grp
            else:
                grp.show()
        wanted = set(channel_numbers())
        for n, grp in list(groups.items()):
            if n in wanted:
                continue
            box = getattr(self, "checkBox_S1_DC%d" % n, None)
            if box is not None:
                box.setChecked(False)
            grp.hide()
        self._drop_foreign_dc_rows()
        if hasattr(self, "_rewatch_dc_boxes"):
            self._rewatch_dc_boxes()
        if hasattr(self, "radio_Mode_Bluesight"):
            self._apply_dc_mode_ui()

    def _drop_foreign_dc_rows(self):
        """直流电源1 里不留第 5 路及以后的勾选和空下拉。每路只留自己那一块卡片。"""
        import re

        groups = getattr(self, "_static_dc_groups", None) or {}
        for n, grp in list(groups.items()):
            grid = grp.layout() if grp is not None else None
            if not isinstance(grid, QtWidgets.QGridLayout):
                continue
            foreign = []
            for i in range(grid.count()):
                item = grid.itemAt(i)
                widget = item.widget() if item is not None else None
                if widget is None:
                    continue
                matched = re.search(r"DC(\d+)", str(widget.objectName() or ""))
                if matched and int(matched.group(1)) != int(n):
                    foreign.append(widget)
            for widget in foreign:
                grid.removeWidget(widget)
                name = str(widget.objectName() or "")
                if name and getattr(self, name, None) is widget:
                    setattr(self, name, None)
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _add_static_dc_panel(self, n: int):
        meta = {
            1: ("groupBox_7", "label_29", "label_36"),
            2: ("groupBox_8", "label_38", "label_37"),
            3: ("groupBox_10", "label_42", "label_41"),
            4: ("groupBox_9", "label_40", "label_39"),
        }
        grp_name, port_label_name, doc_label_name = meta.get(
            n, ("groupBox_DC%d" % n, "label_port_DC%d" % n, "label_doc_DC%d" % n)
        )
        prefix = "DC%d" % n
        title = "直流电源%d" % n
        grp = QtWidgets.QGroupBox()
        grp.setObjectName(grp_name)
        grp.setTitle(title)
        grp.setStyleSheet(
            "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding-top: 8px; font-weight: bold; }"
        )
        grp_grid = QtWidgets.QGridLayout(grp)
        grp_grid.setSpacing(6)
        grp_grid.setContentsMargins(10, 18, 10, 10)

        cb_name = "checkBox_S1_%s" % prefix
        cb = QtWidgets.QCheckBox(title)
        cb.setChecked(n == 1)
        cb.setObjectName(cb_name)
        grp_grid.addWidget(cb, 0, 0)
        setattr(self, cb_name, cb)

        port_lbl = QtWidgets.QLabel("直流源%d接口" % n)
        port_lbl.setObjectName(port_label_name)
        grp_grid.addWidget(port_lbl, 0, 1)
        setattr(self, "_port_label_%s" % prefix, port_lbl)

        port_combo = QtWidgets.QComboBox()
        port_combo.setObjectName("comboBox_S1_%s_PORT" % prefix)
        port_combo.setFixedWidth(100)
        grp_grid.addWidget(port_combo, 0, 2)
        setattr(self, port_combo.objectName(), port_combo)

        doc_lbl = QtWidgets.QLabel("直流源%d配置文档" % n)
        doc_lbl.setObjectName(doc_label_name)
        grp_grid.addWidget(doc_lbl, 1, 0, 1, 3)
        setattr(self, "_doc_label_%s" % prefix, doc_lbl)

        left = [
            ("Vmin", True),
            ("Vnom", True),
            ("Vmax", True),
        ]
        right = [
            ("Vdc1", False),
            ("Vdc2", False),
            ("Vdc3", False),
        ]
        if not hasattr(self, "_softpanel_file_edits"):
            self._softpanel_file_edits = []
        for i, (band, checked) in enumerate(left):
            self._add_band_cell(grp_grid, prefix, band, checked, 2 + i, 0)
        for i, (band, checked) in enumerate(right):
            self._add_band_cell(grp_grid, prefix, band, checked, 2 + i, 2)
        return grp

    def _add_band_cell(self, grid, prefix, band, checked, row, col):
        cb_name = "checkBox_S1_%s_%s" % (prefix, band)
        te_name = "textEdit_S1_%s_%s" % (prefix, band)
        cb = QtWidgets.QCheckBox(band)
        cb.setChecked(checked)
        cb.setObjectName(cb_name)
        grid.addWidget(cb, row, col)
        setattr(self, cb_name, cb)
        te = QtWidgets.QTextEdit()
        te.setObjectName(te_name)
        te.setFixedSize(80, 28)
        if hasattr(te, "setTabChangesFocus"):
            te.setTabChangesFocus(True)
        grid.addWidget(te, row, col + 1)
        setattr(self, te_name, te)
        self._softpanel_file_edits.append(te)

    def _rewatch_dc_boxes(self):
        update = getattr(self, "_update_end_dc", None)
        if not callable(update):
            return
        from utils.dc_channels import channel_numbers

        boxes = list(getattr(self, "_step1_dc_boxes", []) or [])
        for n in channel_numbers():
            box = getattr(self, "checkBox_S1_DC%d" % n, None)
            if box is None or box in boxes:
                continue
            box.toggled.connect(update)
            boxes.append(box)
        self._step1_dc_boxes = boxes
        update()

    def _wire_dc_mode_toggle(self):
        self.radio_Mode_Bluesight.toggled.connect(self._apply_dc_mode_ui)
        self.radio_Mode_SoftPanel.toggled.connect(self._apply_dc_mode_ui)

    def _apply_dc_mode_ui(self, *_args):
        bluesight = self.radio_Mode_Bluesight.isChecked()
        if hasattr(self, "groupBox_BluesightIV"):
            self.groupBox_BluesightIV.setVisible(False)
        if hasattr(self, "staticMpptPanel"):
            self.staticMpptPanel.setVisible(bluesight)
        if hasattr(self, "groupBox_5"):
            self.groupBox_5.setVisible(not bluesight)
        from utils.dc_channels import channel_numbers

        for n in channel_numbers():
            prefix = "DC%d" % n
            port = getattr(self, "comboBox_S1_%s_PORT" % prefix, None)
            if port is not None:
                port.setVisible(not bluesight)
            pl = getattr(self, "_port_label_%s" % prefix, None)
            if pl is not None:
                pl.setVisible(not bluesight)
            dl = getattr(self, "_doc_label_%s" % prefix, None)
            if dl is not None:
                dl.setVisible(not bluesight)
            for band in ("Vdc1", "Vdc2", "Vdc3"):
                band_box = getattr(self, "checkBox_S1_%s_%s" % (prefix, band), None)
                if band_box is not None:
                    band_box.setVisible(not bluesight)
        count_label = getattr(self, "label_49", None)
        if count_label is not None:
            count_label.setVisible(not bluesight)
        count_box = getattr(self, "comboBox_S1_Vdc_Count", None)
        if count_box is not None:
            count_box.setVisible(not bluesight)
            if bluesight:
                count_box.setCurrentText("3")
        for te in getattr(self, "_softpanel_file_edits", []) or []:
            try:
                te.setVisible(not bluesight)
                te.setEnabled(not bluesight)
            except Exception:
                pass
        # Soft Panel 保存路径在 step2：蓝电下可留空
        for name in (
            "textEdit_S2_Vmin_PATH",
            "textEdit_S2_Vnom_PATH",
            "textEdit_S2_Vmax_PATH",
            "textEdit_S2_Vdc1_PATH",
            "textEdit_S2_Vdc2_PATH",
            "textEdit_S2_Vdc3_PATH",
        ):
            w = getattr(self, name, None)
            if w is not None:
                w.setEnabled(not bluesight)

    def _connect_dc_linkage(self):
        """连接 step1 DC 复选框与关机步骤 DC 复选框的联动。"""
        def _update_end_dc(_checked=None):
            step_end_on = self.checkBox_S_End.isChecked()
            boxes = list(getattr(self, "_step1_dc_boxes", []) or [])
            any_dc_on = any(dc.isChecked() for dc in boxes)
            should_enable = step_end_on and any_dc_on
            self.checkBox_S_End_DC.setEnabled(should_enable)
            self.checkBox_S_End_DC.setChecked(should_enable)

        self._update_end_dc = _update_end_dc
        self._step1_dc_boxes = []
        self.checkBox_S_End.toggled.connect(_update_end_dc)
        self._rewatch_dc_boxes()
        _update_end_dc()

    def retranslateUi(self, Dialog_thaistaticmppttest):
        _translate = QtCore.QCoreApplication.translate
        Dialog_thaistaticmppttest.setWindowTitle(_translate("Dialog_thaistaticmppttest", "静态MPPT项目配置"))
        self.pushButton_TestAppend.setText(_translate("Dialog_thaistaticmppttest", "测试追加"))
        self.pushButton_SaveSettingFile.setText(_translate("Dialog_thaistaticmppttest", "保存设定"))
        self.pushButton_ReadSettingFile.setText(_translate("Dialog_thaistaticmppttest", "读取设定"))
        self.pushButton_Send.setText(_translate("Dialog_thaistaticmppttest", "提交"))
