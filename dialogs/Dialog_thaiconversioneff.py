# -*- coding: utf-8 -*-
"""转换效率。只走直流源 IP：Vmin/Vnom/Vmax × 5% 到 100%，每点默认 3 分钟。"""
import re

from PyQt5 import QtWidgets

from dialogs.Dialog_thaistaticmppttest import Ui_Dialog_thaistaticmppttest


class Ui_Dialog_thaiconversioneff(Ui_Dialog_thaistaticmppttest):
    def setupUi(self, dialog):
        super().setupUi(dialog)
        dialog.setObjectName("Dialog_thaiconversioneff")
        dialog.setWindowTitle("转换效率测试")
        if self._step_labels:
            self._step_labels[3].setText("④ 测量时长")
        self.groupBox_6.setTitle("每个功率点测量时长")
        self.textEdit_S3_TOTAL_H.setText("2")
        self.textEdit_S3_TOTAL_M.setText("0")
        self.textEdit_S3_PER_H.setText("0")
        self.textEdit_S3_PER_M.setText("3")
        panel = getattr(self, "staticMpptPanel", None)
        if panel is not None:
            panel.set_measure_minutes("3")
        self._switch_step(0)
        self._keep_conversion_timing()
        self._use_ip_sources_only(dialog)
        self._mount_pair_meters(dialog)
        self._retitle_inherited_tips(dialog)
        for box in dialog.findChildren(QtWidgets.QCheckBox, "checkBox_SetEta1"):
            box.setChecked(False)
        for combo in dialog.findChildren(QtWidgets.QComboBox, "comboBox_ReplaceRate"):
            if combo.findText("200ms") < 0:
                combo.insertItem(0, "200ms")
            index = combo.findText("200ms")
            if index >= 0:
                combo.setCurrentIndex(index)
        banner = QtWidgets.QLabel(
            "转换效率：交流源输出后，按电压点从 5%、10%、20%、25%、30%、50%、75% 走到 100%。"
            "两台功率计先在设备管理按 IP 连上。第②步读取仪器型号，再在对应页面勾选测量项目。"
            "有功用来算效率，其它勾选项一起写入 CSV。静态 MPPT 不使用功率计。"
        )
        banner.setWordWrap(True)
        banner.setStyleSheet(
            "color: #475569; background: #f8fafc; padding: 8px 12px; font-size: 12px;"
        )
        layout = dialog.layout()
        if layout is not None:
            layout.insertWidget(1, banner)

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
        """转换效率不走 Soft Panel，也不跑 Vdc1/Vdc2/Vdc3 曲线文件。"""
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
                label.setText("连续录默认一个文件 ConvEff_BR，时间轴从 5% 到 100%。")
            elif "不选接口下拉" in text:
                label.setText(
                    "在设备管理连接直流源。命令发到已勾选的 DC1、DC2…，不读接口下拉。"
                    "电压点只用 Vmin、Vnom、Vmax。"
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
            self._step_labels[1].setText("② 两台测量项目")
            self._step_labels[1].show()
        for name in (
            "radioButton_S2_WT3000",
            "radioButton_S2_WT1800",
            "radioButton_S2_WT1806E",
            "radioButton_S2_WT5000",
            "radio_S2_WT3000",
            "radio_S2_WT1800",
            "radio_S2_WT1806E",
            "radio_S2_WT5000",
        ):
            radio = getattr(self, name, None)
            if radio is not None:
                radio.hide()

        box = QtWidgets.QGroupBox("两台功率计")
        box.setObjectName("groupBox_WtPair")
        grid = QtWidgets.QGridLayout(box)
        note = QtWidgets.QLabel(
            "连线只在设备管理：功率分析仪页上面第一台填 IP，接逆变器三相交流；"
            "下面第二台填 IP，接各路直流。同步线在仪器上。"
            "回到这里点「读取已连接型号」。软件用连接时的 *IDN? 认出 WT3000 / WT1800 / WT1806E / WT5000，"
            "再打开这一型号的测量项目页。两台各自勾选元件和测量项，不预选型号，也不预选路数。"
            "元件就是指导书里的通道；要总数再勾 Sigma。"
            "开测命令顺序：交流设电压并输出（爱科会先运行再吸合），直流按 5% 到 100% 发曲线并输出，"
            "然后两台功率计把用到的通道改成自动量程、更新率 200 ms，先开始积分，再开始读数。"
            "效率不写进单台公式。两台有功各自加总、取平均后再相除，写在同一个 CSV 的 Eta 列。"
            "转换效率做完后，静态 MPPT 另开那个试验，不在这一条命令里。"
        )
        note.setWordWrap(True)
        grid.addWidget(note, 0, 0, 1, 3)
        read_btn = QtWidgets.QPushButton("读取已连接型号")
        read_btn.setObjectName("pushButton_ConvReadModels")
        read_btn.clicked.connect(self._read_connected_meters)
        grid.addWidget(read_btn, 1, 0)
        self.label_ConvAcModel = QtWidgets.QLabel("交流（第一台）：未读取")
        self.label_ConvAcModel.setObjectName("label_ConvAcModel")
        self.label_ConvDcModel = QtWidgets.QLabel("直流（第二台）：未读取")
        self.label_ConvDcModel.setObjectName("label_ConvDcModel")
        grid.addWidget(self.label_ConvAcModel, 1, 1)
        grid.addWidget(self.label_ConvDcModel, 1, 2)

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

        ac_wait = QtWidgets.QLabel("读取到交流这台的型号后，在下面勾选它的元件和测量项目。")
        ac_wait.setWordWrap(True)
        ac_wait.setObjectName("label_ConvAcWait")
        self.label_ConvAcWait = ac_wait
        dc_wait = QtWidgets.QLabel("读取到直流这台的型号后，在下面勾选它的元件和测量项目。")
        dc_wait.setWordWrap(True)
        dc_wait.setObjectName("label_ConvDcWait")
        self.label_ConvDcWait = dc_wait

        grp = dialog.findChild(QtWidgets.QGroupBox, "groupBox_AnalyzerWT")
        if self._wtStacked is not None:
            self._wtStacked.hide()
        ac_page = QtWidgets.QWidget()
        ac_layout = QtWidgets.QVBoxLayout(ac_page)
        ac_layout.setContentsMargins(0, 0, 0, 0)
        ac_layout.addWidget(ac_wait)
        if grp is not None:
            ac_layout.addWidget(grp)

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
        self._convDcStack.hide()
        dc_page = QtWidgets.QWidget()
        dc_layout = QtWidgets.QVBoxLayout(dc_page)
        dc_layout.setContentsMargins(0, 0, 0, 0)
        dc_layout.addWidget(dc_wait)
        dc_layout.addWidget(self._convDcStack)

        tabs = QtWidgets.QTabWidget()
        tabs.setObjectName("tabWidget_ConvMeters")
        tabs.addTab(ac_page, "交流测量项目")
        tabs.addTab(dc_page, "直流测量项目")
        grid.addWidget(tabs, 2, 0, 1, 3)

        section = getattr(self, "analyzerModeSection", None)
        if section is not None:
            section.hide()

        page = self.stackedWidget.widget(1)
        layout = page.layout() if page is not None else None
        if layout is not None:
            layout.insertWidget(0, box)

    def _apply_meter_idn(self, role, idn):
        from utils.wt_pair_efficiency import MODEL_PAGE, model_name_from_idn

        name = model_name_from_idn(idn)
        if role == "ac":
            label = self.label_ConvAcModel
            combo = self.comboBox_ConvAcModel
            stack = self._wtStacked
            wait = self.label_ConvAcWait
            title = "交流（第一台）"
        else:
            label = self.label_ConvDcModel
            combo = self.comboBox_ConvDcModel
            stack = self._convDcStack
            wait = self.label_ConvDcWait
            title = "直流（第二台）"
        text = str(idn or "").strip()
        if not name:
            label.setText("%s：%s" % (title, "未连接" if not text else "未识别 " + text))
            combo.setCurrentIndex(-1)
            if stack is not None:
                stack.hide()
            wait.show()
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
        wait.hide()
        return name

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
