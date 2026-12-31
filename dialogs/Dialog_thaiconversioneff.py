# -*- coding: utf-8 -*-
"""转换效率。只走直流源 IP：五个电压档 × 5% 到 100%，每点默认 3 分钟。

只填最小和最大 Umpp。中间三档是最小 + 0.7ΔU、0.5ΔU、0.3ΔU。填充因子默认 0.85。
"""
import re

from PyQt5 import QtCore, QtWidgets

from dialogs.Dialog_thaistaticmppttest import Ui_Dialog_thaistaticmppttest


class Ui_Dialog_thaiconversioneff(Ui_Dialog_thaistaticmppttest):
    def setupUi(self, dialog):
        super().setupUi(dialog)
        dialog.setObjectName("Dialog_thaiconversioneff")
        dialog.setWindowTitle("转换效率测试")
        if self._step_labels:
            self._step_labels[2].setText("③ 直流电压和功率")
            # 每点测多久已经在第③步的表里，这一页是静态 MPPT 留下的总时长，不再单开。
            self._step_labels[3].hide()
            self._step_labels[4].setText("④ 关机")
        self.groupBox_6.setTitle("每个功率点测量时长")
        self.label_26.setText("试验总时长")
        self.textEdit_S3_TOTAL_H.setText("2")
        self.textEdit_S3_TOTAL_M.setText("0")
        self.textEdit_S3_PER_H.setText("0")
        self.textEdit_S3_PER_M.setText("3")
        panel = getattr(self, "staticMpptPanel", None)
        if panel is not None:
            panel.present_for_conversion()
            panel.set_measure_minutes("3")
        self._bind_step_minutes_to_panel()
        self._switch_step(0)
        self._keep_conversion_timing()
        self._use_ip_sources_only(dialog)
        self._mount_pair_meters(dialog)
        self._fit_source_choices()
        self._retitle_inherited_tips(dialog)
        for box in dialog.findChildren(QtWidgets.QCheckBox, "checkBox_SetEta1"):
            box.setChecked(False)
        from utils.conversion_efficiency import ensure_conversion_band_widgets

        ensure_conversion_band_widgets(self)

    def _bind_step_minutes_to_panel(self):
        """第④步的单次时长就是表上的每点测量时间，改哪边命令都跟着变。"""
        panel = getattr(self, "staticMpptPanel", None)
        if panel is None:
            return
        self._minutes_sync = False

        def from_step(*_args):
            if self._minutes_sync:
                return
            try:
                hours = float(self.textEdit_S3_PER_H.toPlainText() or 0)
                minutes = float(self.textEdit_S3_PER_M.toPlainText() or 0)
            except ValueError:
                return
            total = hours * 60.0 + minutes
            if total <= 0:
                return
            self._minutes_sync = True
            panel.set_measure_minutes("%g" % total)
            self._minutes_sync = False

        def from_panel(*_args):
            if self._minutes_sync:
                return
            try:
                total = float(panel.textEdit_Static_measure_min.text() or 0)
            except ValueError:
                return
            if total < 0:
                return
            hours = int(total // 60)
            minutes = total - hours * 60
            self._minutes_sync = True
            self.textEdit_S3_PER_H.setPlainText("%g" % hours)
            self.textEdit_S3_PER_M.setPlainText("%g" % minutes)
            self._minutes_sync = False

        self.textEdit_S3_PER_H.textChanged.connect(from_step)
        self.textEdit_S3_PER_M.textChanged.connect(from_step)
        panel.textEdit_Static_measure_min.textChanged.connect(from_panel)

    def _keep_conversion_timing(self):
        """国家标准下拉是静态 MPPT 的档，一切换就会把启机时间写成几十分钟。"""
        combo = getattr(self, "comboBox_SolarStandard", None)
        if combo is None:
            return
        try:
            combo.currentIndexChanged.disconnect(self._on_solar_standard_changed)
        except TypeError:
            pass
        combo.hide()

    def _use_ip_sources_only(self, dialog):
        """转换效率走直流源 IP 曲线：蓝点 STC，致茂 IV 表，爱科 SOL:USER，是德 SAS 表。不走 Soft Panel。"""
        self.radio_Mode_Bluesight.setChecked(True)
        self.radio_Mode_Bluesight.setText("直流源 IP")
        self.radio_Mode_SoftPanel.hide()
        self._apply_dc_mode_ui()
        for name in ("label_49", "comboBox_S1_Vdc_Count", "label_25"):
            widget = getattr(self, name, None)
            if widget is not None:
                widget.hide()
        for widget in dialog.findChildren(QtWidgets.QWidget):
            name = widget.objectName() or ""
            if re.search(r"_Vdc\d", name) or name.endswith("_PATH"):
                if isinstance(widget, QtWidgets.QCheckBox):
                    widget.setChecked(False)
                widget.hide()
        for label_name in (
            "label_31", "label_34", "label_35", "label_44", "label_45", "label_43",
        ):
            label = getattr(self, label_name, None)
            if label is not None:
                label.hide()

    def _retitle_inherited_tips(self, dialog):
        for label in dialog.findChildren(QtWidgets.QLabel):
            text = label.text()
            if text.startswith("按 EN 50530"):
                label.setText(
                    "功率从 5% 走到 100%。每个点默认 3 分钟。"
                    "上面的总时长只作参考，不截断试验。"
                )
            elif text.startswith("蓝电 IP 模式"):
                label.hide()
            elif "不选接口下拉" in text:
                label.setText(
                    "在设备管理连接直流源。蓝点发 STC，致茂发 IV 曲线表，爱科发 SOL:USER，是德发 SAS 表。"
                    "命令发到已勾选的 DC1、DC2…，不读接口下拉。"
                    "电压只填最小和最大，中间三档自动计算。"
                )

    def sync_dc_source_panels(self):
        super().sync_dc_source_panels()
        host = getattr(self, "stackedWidget", None)
        window = host.window() if host is not None else None
        if window is not None:
            self._hide_softpanel_vdc(window)

    def _hide_softpanel_vdc(self, dialog):
        for widget in dialog.findChildren(QtWidgets.QWidget):
            name = widget.objectName() or ""
            if re.search(r"_Vdc\d", name) or name.endswith("_PATH"):
                if isinstance(widget, QtWidgets.QCheckBox):
                    widget.setChecked(False)
                widget.hide()

    def _mount_pair_meters(self, dialog):
        """型号从已连接仪器读取。测量项目在对应型号页上勾选，两台各一份。"""
        from components.wt_config_content import (
            build_wt1800_content,
            build_wt1806e_content,
            build_wt3000_content,
            build_wt5000_content,
        )
        from utils.wt_pair_efficiency import MODELS

        self._record_power_analyzer = True
        self.checkBox_Analyzer.setChecked(True)
        self.checkBox_Analyzer.hide()
        if self._step_labels:
            self._step_labels[1].setText("② 功率计")
            self._step_labels[1].show()

        box = QtWidgets.QGroupBox("功率计")
        box.setObjectName("groupBox_WtPair")
        grid = QtWidgets.QGridLayout(box)
        from components.wt_config_content import _default_save_path_text

        def _park(widget):
            """旧设定档还认这些名字。不放进页面，避免盖住和别的试验一样的功率计页。"""
            widget.setParent(dialog)
            widget.hide()

        save_path = QtWidgets.QTextEdit(dialog)
        save_path.setObjectName("textEdit_ConvSavePath")
        save_path.setPlainText(_default_save_path_text())
        self.textEdit_ConvSavePath = save_path
        browse = QtWidgets.QPushButton("新建或选取…", dialog)
        browse.setObjectName("pushButton_ConvBrowseSave")

        def _browse_save():
            start = save_path.toPlainText().strip()
            picker = QtWidgets.QFileDialog(dialog, "新建或选取保存目录", start or "")
            picker.setFileMode(QtWidgets.QFileDialog.Directory)
            picker.setOption(QtWidgets.QFileDialog.ShowDirsOnly, True)
            picker.setOption(QtWidgets.QFileDialog.DontUseNativeDialog, True)
            picker.setLabelText(QtWidgets.QFileDialog.Accept, "选取")
            picker.setLabelText(QtWidgets.QFileDialog.Reject, "取消")
            if picker.exec_() != QtWidgets.QDialog.Accepted:
                return
            chosen = (picker.selectedFiles() or [""])[0].strip()
            if not chosen:
                return
            try:
                from utils.wt_save_path import ensure_wt_save_dir

                chosen = ensure_wt_save_dir(chosen)
            except Exception:
                pass
            save_path.setPlainText(chosen)

        browse.clicked.connect(_browse_save)
        file_name = QtWidgets.QTextEdit(dialog)
        file_name.setObjectName("textEdit_ConvFileName")
        file_name.setPlainText("ConvEff")
        self.textEdit_ConvFileName = file_name
        read_btn = QtWidgets.QPushButton("读取已连接型号", dialog)
        read_btn.setObjectName("pushButton_ConvReadModels")
        read_btn.clicked.connect(self._read_connected_meters)
        self.label_ConvAcModel = QtWidgets.QLabel("功率计 1：未读取", dialog)
        self.label_ConvAcModel.setObjectName("label_ConvAcModel")
        self.label_ConvDcModel = QtWidgets.QLabel("功率计 2：未读取", dialog)
        self.label_ConvDcModel.setObjectName("label_ConvDcModel")
        auto_range = QtWidgets.QCheckBox("开测前把已勾选通道的电压、电流量程设为自动", dialog)
        auto_range.setObjectName("checkBox_ConvAutoRange")
        auto_range.setChecked(False)
        self.checkBox_ConvAutoRange = auto_range
        for parked in (
            read_btn, self.label_ConvAcModel, self.label_ConvDcModel, auto_range,
        ):
            _park(parked)
        # 路径常很长，36px 一行看不全；加高并允许横向滚动。
        save_path.setMinimumHeight(56)
        save_path.setMaximumHeight(72)
        save_path.setMinimumWidth(420)
        save_path.setLineWrapMode(QtWidgets.QTextEdit.WidgetWidth)
        save_path.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        save_path.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        file_name.setMinimumHeight(40)
        file_name.setMaximumHeight(48)
        file_name.setMinimumWidth(360)
        file_name.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        file_name.setLineWrapMode(QtWidgets.QTextEdit.NoWrap)
        file_name.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        file_name.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.radioButton_ConvTwoMeters = QtWidgets.QRadioButton("两台功率计", dialog)
        self.radioButton_ConvTwoMeters.setObjectName("radioButton_ConvTwoMeters")
        self.radioButton_ConvTwoMeters.setChecked(True)
        self.radioButton_ConvOneMeter = QtWidgets.QRadioButton("只用功率计 1", dialog)
        self.radioButton_ConvOneMeter.setObjectName("radioButton_ConvOneMeter")
        count_group = QtWidgets.QButtonGroup(box)
        count_group.addButton(self.radioButton_ConvTwoMeters)
        count_group.addButton(self.radioButton_ConvOneMeter)
        count_row = QtWidgets.QHBoxLayout()
        count_row.addWidget(self.radioButton_ConvTwoMeters)
        count_row.addWidget(self.radioButton_ConvOneMeter)
        count_row.addStretch()
        grid.addLayout(count_row, 0, 0, 1, 3)
        note = QtWidgets.QLabel("", dialog)
        note.setObjectName("label_ConvMeterNote")
        note.setWordWrap(True)
        note.setMinimumHeight(40)
        self.label_ConvMeterNote = note
        grid.addWidget(note, 1, 0, 1, 3)
        grid.addWidget(QtWidgets.QLabel("保存目录"), 2, 0)
        path_row = QtWidgets.QHBoxLayout()
        path_row.addWidget(save_path, 1)
        path_row.addWidget(browse, 0)
        grid.addLayout(path_row, 2, 1, 1, 2)
        grid.addWidget(QtWidgets.QLabel("文件名前缀"), 3, 0)
        grid.addWidget(file_name, 3, 1, 1, 2)

        self.comboBox_ConvAcModel = QtWidgets.QComboBox()
        self.comboBox_ConvAcModel.setObjectName("comboBox_ConvAcModel")
        self.comboBox_ConvDcModel = QtWidgets.QComboBox()
        self.comboBox_ConvDcModel.setObjectName("comboBox_ConvDcModel")
        for combo in (self.comboBox_ConvAcModel, self.comboBox_ConvDcModel):
            combo.addItems(list(MODELS))
            combo.setCurrentIndex(-1)
            combo.hide()
        self.spinBox_ConvAcElements = QtWidgets.QSpinBox()
        self.spinBox_ConvAcElements.setObjectName("spinBox_ConvAcElements")
        self.spinBox_ConvDcElements = QtWidgets.QSpinBox()
        self.spinBox_ConvDcElements.setObjectName("spinBox_ConvDcElements")
        self.spinBox_ConvAcElements.hide()
        self.spinBox_ConvDcElements.hide()

        self.label_ConvAcWait = QtWidgets.QLabel("")
        self.label_ConvAcWait.setObjectName("label_ConvAcWait")
        self.label_ConvAcWait.hide()
        self.label_ConvDcWait = QtWidgets.QLabel("")
        self.label_ConvDcWait.setObjectName("label_ConvDcWait")
        self.label_ConvDcWait.hide()

        grp = dialog.findChild(QtWidgets.QGroupBox, "groupBox_AnalyzerWT")
        if self._wtStacked is not None:
            self._wtStacked.setCurrentIndex(0)
            self._wtStacked.show()
        ac_page = QtWidgets.QWidget()
        ac_layout = QtWidgets.QVBoxLayout(ac_page)
        ac_layout.setContentsMargins(0, 0, 0, 0)
        if grp is not None:
            grp.setMinimumHeight(720)
            grp.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            grid_layout = grp.layout()
            if isinstance(grid_layout, QtWidgets.QGridLayout):
                grid_layout.setRowStretch(1, 1)
            ac_layout.addWidget(grp, 1)
            # 放进尚未显示的页面时 Qt 会把整块设成隐藏，之后不会自己再显示。
            grp.setVisible(True)
        self._convM1Checks = self._channel_checks("ConvM1")
        self._convM1Checks.setParent(dialog)
        self._convM1Checks.hide()
        self._give_meter_pages_room(self._wtStacked)
        if self._wtStacked is not None:
            self._wtStacked.setVisible(True)
        self._wt_radio_group.buttonToggled.connect(self._remember_meter1_model)
        self._show_channel_count("ConvM1", "WT3000")

        host = type("ConvDcMeter", (), {})()
        self._convDcHost = host
        self._convDcStack = QtWidgets.QStackedWidget()
        self._convDcStack.setObjectName("convDcMeterStack")
        for builder in (
            build_wt3000_content,
            build_wt1800_content,
            build_wt1806e_content,
            build_wt5000_content,
        ):
            self._convDcStack.addWidget(builder(host))
        self._convDcStack.setCurrentIndex(0)
        self._convDcStack.show()
        dc_page = QtWidgets.QWidget()
        dc_layout = QtWidgets.QVBoxLayout(dc_page)
        dc_layout.setContentsMargins(0, 0, 0, 0)
        self._convDcRadioGroup = QtWidgets.QButtonGroup(dc_page)
        radio_row = QtWidgets.QHBoxLayout()
        radio_row.setSpacing(24)
        for index, name in enumerate(MODELS):
            radio = QtWidgets.QRadioButton(name)
            radio.setObjectName("radioButton_ConvMeter2_%s" % name)
            radio.setChecked(index == 0)
            setattr(self, radio.objectName(), radio)
            self._convDcRadioGroup.addButton(radio, index)
            radio_row.addWidget(radio)
        radio_row.addStretch()
        self._convM2Checks = self._channel_checks("ConvM2")
        self._convM2Checks.setParent(dialog)
        self._convM2Checks.hide()
        dc_layout.addLayout(radio_row)
        self._convDcStack.setMinimumHeight(720)
        self._give_meter_pages_room(self._convDcStack)
        dc_layout.addWidget(self._convDcStack, 1)
        self._convDcStack.setVisible(True)
        self._convDcRadioGroup.buttonToggled.connect(self._remember_meter2_model)
        self._show_channel_count("ConvM2", "WT3000")

        tabs = QtWidgets.QTabWidget()
        tabs.setObjectName("tabWidget_ConvMeters")
        tabs.setMinimumHeight(720)
        tabs.addTab(ac_page, "功率计 1")
        tabs.addTab(dc_page, "功率计 2")
        self.tabWidget_ConvMeters = tabs
        self._meter2_page = dc_page
        grid.addWidget(tabs, 4, 0, 1, 3)
        grid.setRowStretch(4, 1)
        self.radioButton_ConvOneMeter.toggled.connect(lambda _checked: self._apply_meter_count())
        self._apply_meter_count()
        from utils.wt_recording_mode import apply_filename_list_to_wt_pages

        apply_filename_list_to_wt_pages(self._wtStacked, ["ConvEff_BR"])
        apply_filename_list_to_wt_pages(self._convDcStack, ["ConvEff_BR"])
        self._fit_meter_choices(self._wtStacked)
        self._fit_meter_choices(self._convDcStack)
        self._hide_single_file_fields(self._wtStacked)
        self._hide_single_file_fields(self._convDcStack)
        self._attach_side_choices(self._wtStacked, "ConvM1")
        self._attach_side_choices(self._convDcStack, "ConvM2")
        grid.setColumnStretch(1, 1)

        section = getattr(self, "analyzerModeSection", None)
        if section is not None:
            section.hide()

        page = self.stackedWidget.widget(1)
        layout = page.layout() if page is not None else None
        if layout is not None:
            layout.insertWidget(0, box)

    def _apply_meter_count(self) -> None:
        """只用一台时藏起功率计 2。交流和直流都在功率计 1 的元件上选。"""
        tabs = getattr(self, "tabWidget_ConvMeters", None)
        one = bool(self.radioButton_ConvOneMeter.isChecked())
        page = getattr(self, "_meter2_page", None)
        if tabs is not None and page is not None:
            present = tabs.indexOf(page) >= 0
            if one and present:
                tabs.removeTab(tabs.indexOf(page))
            elif not one and not present:
                tabs.addTab(page, "功率计 2")
            tabs.setTabText(0, "功率计" if one else "功率计 1")
            tabs.setCurrentIndex(0)
        note = getattr(self, "label_ConvMeterNote", None)
        if note is not None:
            if one:
                note.setText(
                    "交流和直流接在功率计 1 的不同元件上，不用连接功率计 2。"
                    "每个功率段单独存一个文件，前缀后面加电压和功率，不用写 .csv。"
                    "这一段的效率按积分计算。停机时间按这一段的测量时长自动算。"
                )
            else:
                note.setText(
                    "每个功率段单独存一个文件，这一段里两台读数写在一起。"
                    "前缀后面加电压和功率，不用写 .csv。效率按积分计算。"
                    "两台的更新率必须相同，不一致时不能追加。"
                    "停机时间按这一段的测量时长自动算，不用填。"
                )

    def _fit_meter_choices(self, stack) -> None:
        """接线方式、更新率、项目数按文字撑开，避免只看见省略号。"""
        if stack is None:
            return
        tokens = ("Sigm", "ReplaceRate", "ProjectNum", "UnitSet", "WiringCom")
        for index in range(stack.count()):
            page = stack.widget(index)
            for combo in page.findChildren(QtWidgets.QComboBox):
                name = combo.objectName() or ""
                if not any(token in name for token in tokens):
                    continue
                sample = "Element1"
                for row in range(combo.count()):
                    text = combo.itemText(row)
                    if combo.fontMetrics().horizontalAdvance(text) > combo.fontMetrics().horizontalAdvance(sample):
                        sample = text
                width = combo.fontMetrics().horizontalAdvance(sample) + 56
                combo.setFixedWidth(max(160, width))

    def _fit_source_choices(self) -> None:
        """开启、三相、分钟被固定宽度挤掉。按文字把下拉撑开。"""
        for name in (
            "comboBox_S1_AC",
            "comboBox_S1_AC_2",
            "comboBox_S1_DC_START",
            "comboBox_S1_ACWaitTIME",
            "comboBox_S1_TIME",
        ):
            combo = getattr(self, name, None)
            if combo is None:
                continue
            combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToContents)
            combo.setMinimumContentsLength(4)
            width = max(140, combo.fontMetrics().horizontalAdvance("毫秒") + 48)
            combo.setMinimumWidth(width)
            combo.setMaximumWidth(max(width, 220))
            combo.setMinimumHeight(max(36, combo.fontMetrics().height() + 12))

    def _give_meter_pages_room(self, stack) -> None:
        if stack is None:
            return
        stack.setMinimumHeight(680)
        stack.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        for index in range(stack.count()):
            page = stack.widget(index)
            page.setMinimumHeight(640)
            page.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

    def _hide_single_file_fields(self, stack) -> None:
        """每台页面里的保存路径、文件名、停机时间是单台录波用的。这里两台合成一个文件，藏掉。"""
        if stack is None:
            return
        for index in range(stack.count()):
            page = stack.widget(index)
            for group in page.findChildren(QtWidgets.QGroupBox):
                if group.title() == "保存设置":
                    group.hide()

    def _attach_side_choices(self, stack, key: str) -> None:
        """交流还是直流写在测量项目的元件下面，不再另写一行 1、2、3、4。"""
        if stack is None:
            return
        for index in range(stack.count()):
            page = stack.widget(index)
            for number in range(1, 8):
                element = page.findChild(QtWidgets.QCheckBox, "checkBox_SetElement%d" % number)
                if element is None:
                    continue
                layout = element.parentWidget().layout() if element.parentWidget() is not None else None
                if not isinstance(layout, QtWidgets.QGridLayout):
                    continue
                at = layout.indexOf(element)
                if at < 0:
                    continue
                row, col, row_span, col_span = layout.getItemPosition(at)
                layout.removeWidget(element)
                host = QtWidgets.QWidget()
                host.setSizePolicy(
                    QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Maximum
                )
                column = QtWidgets.QVBoxLayout(host)
                column.setContentsMargins(0, 0, 0, 0)
                column.setSpacing(2)
                column.addWidget(element, 0, QtCore.Qt.AlignLeft)
                combo = QtWidgets.QComboBox()
                combo.addItems(["—", "交流", "直流"])
                combo.setObjectName("comboBox_%s_Side%d" % (key, number))
                combo.setFixedSize(72, 28)
                combo.currentTextChanged.connect(
                    lambda text, meter=key, element_no=number: self._on_side_chosen(
                        meter, element_no, text
                    )
                )
                column.addWidget(combo, 0, QtCore.Qt.AlignLeft)
                layout.addWidget(
                    host, row, col, row_span, col_span, QtCore.Qt.AlignTop
                )

    def _on_side_chosen(self, key: str, number: int, text: str) -> None:
        ac_box = getattr(self, "checkBox_%s_Ac%d" % (key, number), None)
        dc_box = getattr(self, "checkBox_%s_Dc%d" % (key, number), None)
        if ac_box is not None and ac_box.isChecked() != (text == "交流"):
            ac_box.setChecked(text == "交流")
        if dc_box is not None and dc_box.isChecked() != (text == "直流"):
            dc_box.setChecked(text == "直流")
        page = self._meter_measure_page(key)
        element = (
            page.findChild(QtWidgets.QCheckBox, "checkBox_SetElement%d" % number)
            if page is not None
            else None
        )
        if element is not None:
            element.setChecked(text in ("交流", "直流"))

    def _put_channel_checks_on_radios(self, group, key: str) -> None:
        """交流、直流勾在型号那一行，不再在功率计页上面另起一块。"""
        layout = group.layout() if group is not None else None
        if not isinstance(layout, QtWidgets.QGridLayout):
            return
        item = layout.itemAtPosition(0, 1)
        radio_row = item.layout() if item is not None else None
        if radio_row is None:
            return
        radio_row.addSpacing(18)
        radio_row.addWidget(self._channel_checks(key))

    def _channel_checks(self, key: str) -> QtWidgets.QWidget:
        wrap = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(wrap)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(8)
        for side, title in (("Ac", "交流"), ("Dc", "直流")):
            layout.addWidget(QtWidgets.QLabel(title))
            for number in range(1, 8):
                box = QtWidgets.QCheckBox(str(number))
                box.setObjectName("checkBox_%s_%s%d" % (key, side, number))
                setattr(self, box.objectName(), box)
                box.toggled.connect(
                    lambda checked, meter=key, which=side, element=number: self._on_channel_checked(
                        meter, which, element, checked
                    )
                )
                layout.addWidget(box)
            layout.addSpacing(18)
        layout.addStretch()
        return wrap

    def _show_channel_count(self, key: str, model: str) -> None:
        from utils.wt_pair_efficiency import MAX_ELEMENTS

        count = MAX_ELEMENTS.get(model, 4)
        page = self._meter_measure_page(key)
        for number in range(1, 8):
            visible = number <= count
            for side in ("Ac", "Dc"):
                box = getattr(self, "checkBox_%s_%s%d" % (key, side, number), None)
                if box is not None:
                    box.setVisible(False)
            if page is not None:
                combo = page.findChild(QtWidgets.QComboBox, "comboBox_%s_Side%d" % (key, number))
                if combo is not None:
                    combo.setVisible(visible)
                    host = combo.parentWidget()
                    if host is not None:
                        host.setVisible(visible)
        self._sync_channels_to_page(key)

    def _meter_measure_page(self, key: str):
        stack = self._wtStacked if key == "ConvM1" else self._convDcStack
        if stack is None:
            return None
        return stack.currentWidget()

    def _on_channel_checked(self, key: str, side: str, number: int, checked: bool) -> None:
        other = "Dc" if side == "Ac" else "Ac"
        if checked:
            other_box = getattr(self, "checkBox_%s_%s%d" % (key, other, number), None)
            if other_box is not None and other_box.isChecked():
                other_box.blockSignals(True)
                other_box.setChecked(False)
                other_box.blockSignals(False)
        self._sync_channels_to_page(key)

    def _sync_channels_to_page(self, key: str) -> None:
        page = self._meter_measure_page(key)
        if page is None:
            return
        power = page.findChild(QtWidgets.QCheckBox, "checkBox_SetP")
        any_checked = False
        for number in range(1, 8):
            ac_box = getattr(self, "checkBox_%s_Ac%d" % (key, number), None)
            dc_box = getattr(self, "checkBox_%s_Dc%d" % (key, number), None)
            used = bool(
                (ac_box is not None and ac_box.isChecked())
                or (dc_box is not None and dc_box.isChecked())
            )
            any_checked = any_checked or used
            element = page.findChild(QtWidgets.QCheckBox, "checkBox_SetElement%d" % number)
            # 只补勾，不清掉。1806 这类页面没有交流/直流下拉，操作员直接勾的元件不能被刷掉。
            if used and element is not None and not element.isChecked():
                element.setChecked(True)
            combo = page.findChild(QtWidgets.QComboBox, "comboBox_%s_Side%d" % (key, number))
            if combo is not None:
                text = "交流" if ac_box is not None and ac_box.isChecked() else (
                    "直流" if dc_box is not None and dc_box.isChecked() else "—"
                )
                if combo.currentText() != text:
                    combo.blockSignals(True)
                    combo.setCurrentText(text)
                    combo.blockSignals(False)
        if power is not None and any_checked and not power.isChecked():
            power.setChecked(True)

    def _apply_meter_idn(self, role, idn):
        from utils.wt_pair_efficiency import MODEL_PAGE, model_name_from_idn

        name = model_name_from_idn(idn)
        if role == "ac":
            label = self.label_ConvAcModel
            combo = self.comboBox_ConvAcModel
            stack = self._wtStacked
            title = "功率计 1"
        else:
            label = self.label_ConvDcModel
            combo = self.comboBox_ConvDcModel
            stack = self._convDcStack
            title = "功率计 2"
        text = str(idn or "").strip()
        if not name:
            label.setText("%s：%s" % (title, "未连接" if not text else "未识别 " + text))
            return ""
        label.setText("%s：%s    %s" % (title, name, text))
        if role == "ac":
            radios = {
                "WT3000": "radioButton_S2_WT3000",
                "WT1800": "radioButton_S2_WT1800",
                "WT1806E": "radioButton_S2_WT1806E",
                "WT5000": "radioButton_S2_WT5000",
            }
            radio = getattr(self, radios[name], None)
            if radio is not None:
                radio.setChecked(True)
        combo.setCurrentText(name)
        if stack is not None:
            stack.setCurrentIndex(MODEL_PAGE[name])
            stack.show()
        if role == "dc":
            radio = getattr(self, "radioButton_ConvMeter2_%s" % name, None)
            if radio is not None:
                radio.setChecked(True)
        self._show_channel_count("ConvM1" if role == "ac" else "ConvM2", name)
        return name

    def _remember_meter1_model(self, button, checked):
        if not checked:
            return
        index = self._wt_radio_group.id(button)
        if 0 <= index < self.comboBox_ConvAcModel.count():
            self.comboBox_ConvAcModel.setCurrentIndex(index)
            self._show_channel_count("ConvM1", self.comboBox_ConvAcModel.currentText())

    def _remember_meter2_model(self, button, checked):
        if not checked:
            return
        index = self._convDcRadioGroup.id(button)
        self._convDcStack.setCurrentIndex(index)
        if 0 <= index < self.comboBox_ConvDcModel.count():
            self.comboBox_ConvDcModel.setCurrentIndex(index)
            self._show_channel_count("ConvM2", self.comboBox_ConvDcModel.currentText())

    def _read_connected_meters(self):
        from app.context import get_app_context
        from utils.wt_pair_efficiency import live_idn

        ctx = get_app_context()
        self._apply_meter_idn("ac", live_idn(getattr(ctx, "wt3000_controller", None)))
        self._apply_meter_idn("dc", live_idn(getattr(ctx, "wt2_controller", None)))

    def _sync_meter_pages_from_combos(self):
        ac = self.comboBox_ConvAcModel.currentText()
        dc = self.comboBox_ConvDcModel.currentText()
        if ac:
            self._apply_meter_idn("ac", ac)
        if dc:
            self._apply_meter_idn("dc", dc)
