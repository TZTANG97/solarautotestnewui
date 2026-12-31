"""主程序试验设定装配模块。

这个模块负责把 `SCPITestWave.py` 中与“试验设定初始化”相关的
窗口创建、上下文同步、默认状态整理等逻辑集中起来。

注意：
- 这里只做模块化抽象，不改变原有业务逻辑。
- 代码仍然按照主程序原有顺序初始化，便于平滑迁移。
"""

from typing import Any, Dict

from PyQt5.QtWidgets import (QDialog, QWidget, QVBoxLayout, QHBoxLayout,
                              QLabel, QScrollArea, QComboBox)
from components.buttons import ButtonStyle, apply_button_style
from components.timeline import build_timeline

from setup.base_setup import BaseSetup

from dialogs.Dialog_AC_Setting import Ui_Dialog_AC_Setting
from dialogs.Dialog_DC1_Setting import Ui_Dialog_DC1_Setting
from dialogs.Dialog_DC2_Setting import Ui_Dialog_DC2_Setting
from dialogs.Dialog_DC3_Setting import Ui_Dialog_DC3_Setting
from dialogs.Dialog_DC4_Setting import Ui_Dialog_DC4_Setting
from dialogs.Dialog_DL850_Setting import Ui_Dialog_DL850_Setting
from dialogs.Dialog_DEWETRON_Setting import Ui_Dialog_DEWETRON_Setting
from dialogs.Dialog_thaichonglian import Ui_Dialog_thaichonglian
from dialogs.Dialog_thaiguodianyashanbian import Ui_Dialog_thaiguodianyashanbian
from dialogs.Dialog_thaixiebodianliu import Ui_Dialog_thaixiebodianliu
from dialogs.Dialog_thaizhiliufenliang import Ui_Dialog_thaizhiliufenliang
from dialogs.Dialog_thaivoltprotect10min import Ui_Dialog_thaivoltprotect10min
from dialogs.Dialog_thaiguopinjiangzai import Ui_Dialog_thaiguopinjiangzai
from dialogs.Dialog_thaiqianpinshengzai import Ui_Dialog_thaiqianpinshengzai
from dialogs.Dialog_thaiguoqianya_pin import Ui_Dialog_thaiguoqianya_pin
from dialogs.Dialog_thaifixedPF import Ui_Dialog_thaifixedPF
from dialogs.Dialog_thaioverloads import Ui_Dialog_thaioverloads
from dialogs.Dialog_thaicosPhi_Brazil import Ui_Dialog_thaicosPhi_Brazil
from dialogs.Dialog_thaiguoqianpin_immun import Ui_Dialog_thaiguoqianpin_immun
from dialogs.Dialog_thaistaticQU import Ui_Dialog_thaiStaticQU
from dialogs.Dialog_thaidynamicQU import Ui_Dialog_thaidynamicQU
from dialogs.Dialog_thaireactiveQcap import Ui_Dialog_thaireactiveQcap
from dialogs.Dialog_thaifixedQ import Ui_Dialog_thaifixedQ
from dialogs.Dialog_thaireactiveQin import Ui_Dialog_thaireactiveQin
from dialogs.Dialog_thaireactiveQacc import Ui_Dialog_thaireactiveQacc
from dialogs.Dialog_thaiactiveP import Ui_Dialog_thaiactiveP
from dialogs.Dialog_thaantibackflow import Ui_Dialog_thaantibackflow
from dialogs.Dialog_thaistaticcosPhi import Ui_Dialog_thaistaticcosPhi
from dialogs.Dialog_thaidynamiccosPhi import Ui_Dialog_thaidynamiccosPhi
from dialogs.Dialog_thaistaticmppttest import Ui_Dialog_thaistaticmppttest
from dialogs.Dialog_thaiconversioneff import Ui_Dialog_thaiconversioneff
from dialogs.Dialog_thaitestPU import Ui_Dialog_thaitestPU
from dialogs.Dialog_thaifrequencyadaptability import Ui_Dialog_thaifrequencyadaptability
from dialogs.Dialog_thaivoltageadaptability import Ui_Dialog_thaivoltageadaptability
from dialogs.Dialog_thairocof import Ui_Dialog_thairocof
from dialogs.Dialog_thairapidvolt import Ui_Dialog_thairapidvolt
from dialogs.Dialog_thailvrt import Ui_Dialog_thailvrt
from dialogs.Dialog_thaiphasejump import Ui_Dialog_thaiphasejump
from dialogs.Dialog_thaidynamicmppt import Ui_Dialog_thaidynamicmppt
from dialogs.Dialog_thaiWT3000E import Ui_Dialog_thai_WT3000E
from dialogs.Dialog_thaiWT1806E import Ui_Dialog_thai_WT1806E
from dialogs.Dialog_thaiWT1800 import Ui_Dialog_thai_WT1800
from dialogs.Dialog_thaiWT5000 import Ui_Dialog_thai_WT5000


class LazyDialog:
    """延迟加载对话框 —— 第一次访问时才真正创建。

    可通过 on_create() 注册回调：仅在首次实体化后执行（用于信号绑定等），
    避免启动阶段访问控件属性时把全部试验页提前创建出来。
    """

    def __init__(self, ui_cls, name=""):
        self._ui_cls = ui_cls
        self._name = name
        self._real_dialog = None
        self._real_ui = None
        self._on_create_hooks = []
        self._hooks_ran = False

    @property
    def is_created(self) -> bool:
        return self._real_dialog is not None

    def on_create(self, callback):
        """注册首次创建后的回调；若已创建则立即执行。"""
        self._on_create_hooks.append(callback)
        if self._hooks_ran:
            callback()
        return self

    def ensure(self):
        """显式创建真实对话框（并执行 on_create 钩子）。"""
        return self._ensure_created()

    def _run_create_hooks(self):
        if self._hooks_ran:
            return
        self._hooks_ran = True
        for fn in list(self._on_create_hooks):
            try:
                fn()
            except Exception as exc:
                print(
                    f"[WARN] LazyDialog({self._name}) on_create failed: {exc}",
                    flush=True,
                )

    def _ensure_created(self):
        if self._real_dialog is None:
            from PyQt5.QtWidgets import QDialog

            print(f"[DEBUG_SETUP] lazy-create {self._name}...", flush=True)
            self._real_dialog = QDialog()
            self._real_ui = self._ui_cls()
            self._real_ui.setupUi(self._real_dialog)
            try:
                from components.dc_channel_rows import bind_dialog_show, ensure_dc_channels

                ensure_dc_channels(self._real_ui)
                bind_dialog_show(self._real_dialog, self._real_ui)
            except Exception as exc:
                print(f"[WARN] dc_channels({self._name}): {exc}", flush=True)
            try:
                from components.pause_after_test import install_pause_after_checkbox

                install_pause_after_checkbox(self._real_ui)
            except Exception as exc:
                print(f"[WARN] pause_after_checkbox({self._name}): {exc}", flush=True)
            try:
                from utils.ui_field_helpers import polish_input_widgets

                polish_input_widgets(self._real_dialog)
            except Exception as exc:
                print(f"[WARN] polish_input_widgets({self._name}): {exc}", flush=True)
            try:
                from components.sandia_iv_panel import apply_remembered_dc_iv

                apply_remembered_dc_iv(self._real_ui)
            except Exception as exc:
                print(f"[WARN] sandia dc iv ({self._name}): {exc}", flush=True)
            self._run_create_hooks()
        elif not self._hooks_ran:
            self._run_create_hooks()
        return self._real_dialog, self._real_ui

    @property
    def dialog(self):
        self._ensure_created()
        return self._real_dialog

    @property
    def ui(self):
        self._ensure_created()
        return self._real_ui

    def __getattr__(self, name):
        dialog, ui = self._ensure_created()
        # 先查 dialog，再查 ui（uithaichonglian.pushButton_TestAppend 等场景）
        try:
            return getattr(dialog, name)
        except AttributeError:
            return getattr(ui, name)


class MainSetup(BaseSetup):
    """主程序试验设定装配实现。"""

    def initialize(self, app_ctx: Any) -> Dict[str, Any]:
        return self.initialize_windows(app_ctx)

    @staticmethod
    def _build_dialog(ui_cls: Any, container=None) -> tuple:
        if container is None:
            container = QDialog()
        ui = ui_cls()
        ui.setupUi(container)
        try:
            from components.dc_channel_rows import bind_dialog_show, ensure_dc_channels

            ensure_dc_channels(ui)
            bind_dialog_show(container, ui)
        except Exception as exc:
            print(f"[WARN] dc_channels: {exc}", flush=True)
        return container, ui

    @staticmethod
    def embed_dialog_content(dialog, page_widget, settings_attr_name, layout_rows=None):
        """将 dialog 的内容嵌入到 page_widget 中。

        支持两种模式：
        1. Grid 模式：page 有 _grid_{name} 属性时，layout_rows 为 dict 列表，
           每个 dict 含 "title" 和 "widgets"，填充 QGridLayout。
        2. Scroll 模式：page 有 _settings_{name} 属性时，layout_rows 为 list 列表，
           每行是 objectName 列表，填充 QScrollArea。
        3. Auto 模式：layout_rows 为 None，按控件类型自动分组。
        """
        from PyQt5.QtWidgets import (QScrollArea, QFormLayout,
                                      QHBoxLayout, QVBoxLayout, QLabel,
                                      QTextEdit, QComboBox)
        from PyQt5 import QtCore

        # 样式常量
        _BTN_QSS = """
            QPushButton { color: #1e293b; background-color: #d1d5db; border: 1px solid #9ca3af;
                border-radius: 4px; padding: 6px 14px; font-size: 13px; }
            QPushButton:hover { background-color: #bcc3ce; }
        """
        _INPUT_QSS = """
            QTextEdit { color: #1e293b; background-color: #ffffff;
                border: 1px solid #d1d5db; border-radius: 4px; padding: 4px; font-size: 13px; }
            QComboBox { color: #1e293b; background-color: #ffffff;
                border: 1px solid #9ca3af; border-radius: 4px; padding: 4px 24px 4px 8px;
                font-size: 13px; }
            QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right;
                width: 24px; border: none; }
            QComboBox::down-arrow { image: none; border-left: 5px solid transparent;
                border-right: 5px solid transparent; border-top: 6px solid #374151; }
            QComboBox QAbstractItemView { background-color: #ffffff; color: #111827;
                border: 2px solid #3b82f6; selection-background-color: #3b82f6;
                selection-color: #ffffff; outline: none; }
            QComboBox QAbstractItemView::item { padding: 6px 12px; min-height: 28px;
                border-bottom: 1px solid #e5e7eb; }
        """
        _CONNECT_BTN_QSS = """
            QPushButton { color: #1e293b; background-color: #d1d5db; border: 1px solid #9ca3af;
                border-radius: 4px; padding: 6px 14px; font-size: 13px; }
            QPushButton:hover { background-color: #bcc3ce; }
        """
        _LABEL_QSS = "color: #1e293b; font-size: 13px; background: transparent;"
        _TITLE_QSS = "color: #1e293b; font-size: 13px; font-weight: bold; background: transparent;"

        def _style_widget(w):
            cls = type(w).__name__
            if cls == 'QPushButton':
                if str(w.objectName() or "") == "pushButton_wt_scale_apply":
                    w.setCursor(QtCore.Qt.PointingHandCursor)
                    return
                w.setStyleSheet(_BTN_QSS)
                w.setCursor(QtCore.Qt.PointingHandCursor)
            elif cls in ('QTextEdit', 'QComboBox', 'QLineEdit'):
                w.setStyleSheet(_INPUT_QSS)
            elif cls == 'QLabel':
                w.setStyleSheet(_LABEL_QSS)

        # 构建 objectName -> widget 索引（查找所有嵌套的widget）
        all_widgets = {}
        for child in dialog.findChildren(QWidget):
            obj_name = child.objectName()
            if obj_name and obj_name not in all_widgets:
                all_widgets[obj_name] = child

        # 合并页面上预置的额外控件（如 WT3000 波特率下拉框）
        extra = getattr(page_widget, f"_extra_widgets_{settings_attr_name}", None)
        if extra:
            all_widgets.update(extra)

        # ── Grid 模式：时间线布局 ──
        grid_container = getattr(page_widget, f"_grid_{settings_attr_name}", None)
        if grid_container is not None and layout_rows is not None:
            grid_layout = grid_container.layout()
            connect_widgets = getattr(page_widget, f"_connect_widgets_{settings_attr_name}", None)

            # 日志控件：优先 textEdit_AC（AC），其次 textEdit_ReturnMessage（DC/DL850）
            log_edit = all_widgets.get("textEdit_AC")
            log_widget_name = None
            if log_edit is not None:
                log_edit.setReadOnly(True)
                log_edit.setStyleSheet(
                    "QTextEdit { background-color: #1e293b; color: #a0aec0; "
                    "border: 1px solid #4a5568; border-radius: 4px; "
                    "font-family: Consolas; font-size: 12px; padding: 4px; }"
                )
                setattr(page_widget, f"_log_{settings_attr_name}", log_edit)
                # 添加 UILogHandler 将日志输出到 UI
                from infra.logging_setup import UILogHandler, cap_log_widget
                import logging
                cap_log_widget(log_edit)
                _logger = logging.getLogger('auto_test')
                _handler = UILogHandler(log_edit)
                _handler.setFormatter(logging.Formatter('%(asctime)s %(message)s', datefmt='%H:%M:%S'))
                _logger.addHandler(_handler)
            elif "textEdit_ReturnMessage" in all_widgets:
                log_widget_name = "textEdit_ReturnMessage"
                _ret_msg = all_widgets["textEdit_ReturnMessage"]
                setattr(page_widget, f"_log_{settings_attr_name}", _ret_msg)
                # 添加 UILogHandler 将日志输出到 UI
                from infra.logging_setup import UILogHandler, cap_log_widget
                import logging
                cap_log_widget(_ret_msg)
                _logger = logging.getLogger('auto_test')
                _handler = UILogHandler(_ret_msg)
                _handler.setFormatter(logging.Formatter('%(asctime)s %(message)s', datefmt='%H:%M:%S'))
                _logger.addHandler(_handler)

            # 通用按钮样式：ON=SUCCESS, OFF=DANGER, 命令=PRIMARY
            _btn_styles = {}
            for obj_name, w in all_widgets.items():
                if type(w).__name__ != 'QPushButton':
                    continue
                if "ON" in obj_name.upper() and "OFF" not in obj_name.upper():
                    _btn_styles[obj_name] = ButtonStyle.SUCCESS
                elif "OFF" in obj_name.upper():
                    _btn_styles[obj_name] = ButtonStyle.DANGER
                elif "SendMessage" in obj_name or "SendQuery" in obj_name:
                    _btn_styles[obj_name] = ButtonStyle.PRIMARY

            timeline = build_timeline(
                layout_rows, all_widgets,
                connect_widgets=connect_widgets,
                log_widget=log_edit,
                log_widget_name=log_widget_name,
                btn_styles=_btn_styles,
            )
            scroll = QScrollArea()
            scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
            scroll.setWidgetResizable(True)
            from PyQt5.QtWidgets import QSizePolicy
            timeline.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
            scroll.setWidget(timeline)
            grid_layout.addWidget(scroll, 0, 0)
            grid_layout.setColumnStretch(0, 1)
            grid_layout.setRowStretch(0, 1)

            # 始终让网格占满页面剩余高度，避免右侧大片空白
            parent_layout = grid_container.parent().layout()
            if parent_layout is not None:
                for i in range(parent_layout.count()):
                    item = parent_layout.itemAt(i)
                    if item and item.widget() is grid_container:
                        parent_layout.setStretchFactor(grid_container, 1)
                        break
            return

        # ── Scroll 模式 ──
        settings_area = getattr(page_widget, f"_settings_{settings_attr_name}", None)
        if settings_area is None:
            return
        target_layout = settings_area.layout()

        # 给页面上的接口下拉框应用统一样式（AC/DC/DEWETRON 共用）
        _combo_qss = (
            "QComboBox { color: #1e293b; background-color: #ffffff; "
            "border: 1px solid #9ca3af; border-radius: 4px; padding: 4px 24px 4px 8px; "
            "font-size: 13px; }"
            "QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; "
            "width: 24px; border: none; }"
            "QComboBox::down-arrow { image: none; border-left: 5px solid transparent; "
            "border-right: 5px solid transparent; border-top: 6px solid #374151; }"
            "QComboBox QAbstractItemView { background-color: #ffffff; color: #111827; "
            "border: 2px solid #3b82f6; selection-background-color: #3b82f6; "
            "selection-color: #ffffff; outline: none; }"
        )
        for _ch in page_widget.findChildren(QComboBox):
            if _ch.objectName() == settings_attr_name:
                _ch.setStyleSheet(_combo_qss)
                break

        # 布局型对话框（如 DEWETRON）：直接提取布局中的控件
        dlg_layout = dialog.layout()
        if dlg_layout is not None and layout_rows is None:
            # 移除页面底部的"操作日志"区域（对话框自带日志）
            page_layout = page_widget.layout()
            if page_layout is not None:
                for i in range(page_layout.count() - 1, -1, -1):
                    item = page_layout.itemAt(i)
                    w = item.widget() if item else None
                    if w is not None:
                        obj_name = w.objectName()
                        if (type(w).__name__ == 'QLabel' and w.text() == "操作日志:") or \
                           (type(w).__name__ == 'QTextEdit' and obj_name.startswith("log_")):
                            page_layout.removeWidget(w)
                            w.deleteLater()
            # 给页面上的接口下拉框应用统一样式
            _combo_qss = (
                "QComboBox { color: #1e293b; background-color: #ffffff; "
                "border: 1px solid #9ca3af; border-radius: 4px; padding: 4px 24px 4px 8px; "
                "font-size: 13px; }"
                "QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; "
                "width: 24px; border: none; }"
                "QComboBox::down-arrow { image: none; border-left: 5px solid transparent; "
                "border-right: 5px solid transparent; border-top: 6px solid #374151; }"
                "QComboBox QAbstractItemView { background-color: #ffffff; color: #111827; "
                "border: 2px solid #3b82f6; selection-background-color: #3b82f6; "
                "selection-color: #ffffff; outline: none; }"
                "QComboBox QAbstractItemView::item { padding: 6px 12px; min-height: 28px; "
                "border-bottom: 1px solid #e5e7eb; }"
            )
            for _ch in page_widget.findChildren(QComboBox):
                if _ch.objectName() == settings_attr_name:
                    _ch.setStyleSheet(_combo_qss)
                    break
            # 在 timeline 上方添加使用说明
            _tips_qss = (
                "QLabel { color: #1e40af; background-color: #eff6ff; border: 1px solid #bfdbfe; "
                "border-radius: 6px; padding: 8px 12px; font-size: 12px; }"
            )
            _dewetron_tips = QLabel("提示: 在设置对话框中配置IP地址和参数后，点击\"应用配置\"发送到设备; 点击\"构造测试页面\"进入测量界面")
            _dewetron_tips.setWordWrap(True)
            _dewetron_tips.setStyleSheet(_tips_qss)
            target_layout.insertWidget(0, _dewetron_tips)

            def _extract_all_widgets(layout):
                """递归提取布局中的所有widget和嵌套layout中的widget。"""
                widgets = []
                while layout.count():
                    item = layout.takeAt(0)
                    w = item.widget()
                    if w is not None:
                        widgets.append(w)
                    else:
                        # 嵌套layout，递归提取
                        sub_layout = item.layout()
                        if sub_layout is not None:
                            widgets.extend(_extract_all_widgets(sub_layout))
                return widgets

            all_widgets = _extract_all_widgets(dlg_layout)
            from PyQt5.QtWidgets import QSizePolicy
            for w in all_widgets:
                try:
                    w.setMinimumSize(0, 0)
                    w.setMaximumSize(16777215, 16777215)
                    w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                except Exception:
                    pass
                target_layout.addWidget(w, 1)
            try:
                dialog.setMinimumSize(0, 0)
                dialog.setMaximumSize(16777215, 16777215)
            except Exception:
                pass
            return

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(16, 8, 16, 8)
        container_layout.setSpacing(12)

        if layout_rows is not None:
            # 设备专用布局：按指定行顺序放置控件
            for row in layout_rows:
                row_widgets = []
                for name in row:
                    w = all_widgets.get(name)
                    if w is not None:
                        row_widgets.append(w)
                if not row_widgets:
                    continue
                if len(row_widgets) == 1:
                    w = row_widgets[0]
                    _style_widget(w)
                    container_layout.addWidget(w)
                else:
                    h = QHBoxLayout()
                    h.setSpacing(10)
                    for w in row_widgets:
                        _style_widget(w)
                        h.addWidget(w)
                    h.addStretch(1)
                    container_layout.addLayout(h)
        else:
            # 通用布局：按控件类型自动分组
            buttons = []
            form_pairs = []
            text_edits = []
            combos = []
            for w in all_widgets.values():
                cls = type(w).__name__
                if cls == 'QPushButton':
                    buttons.append(w)
                elif cls == 'QComboBox':
                    combos.append(w)
                elif cls == 'QTextEdit':
                    text_edits.append(w)

            seen_labels = set()
            for child in dialog.findChildren(QLabel):
                if child.parent() is not dialog:
                    continue
                lbl_name = child.objectName()
                if lbl_name in seen_labels:
                    continue
                lbl_geo = child.geometry()
                best_widget = None
                best_dist = 999999
                for inp in text_edits + combos:
                    if inp.parent() is not dialog:
                        continue
                    inp_geo = inp.geometry()
                    dy = abs(inp_geo.y() - lbl_geo.y())
                    dx = inp_geo.x() - lbl_geo.x()
                    if dy < 40 and 0 < dx < 200:
                        if dx < best_dist:
                            best_dist = dx
                            best_widget = inp
                if best_widget is not None:
                    form_pairs.append((child, best_widget))
                    seen_labels.add(lbl_name)

            if buttons:
                btn_row = QHBoxLayout()
                btn_row.setSpacing(10)
                for btn in buttons:
                    _style_widget(btn)
                    btn_row.addWidget(btn)
                btn_row.addStretch(1)
                container_layout.addLayout(btn_row)

            if form_pairs:
                form = QFormLayout()
                form.setSpacing(10)
                for lbl, inp in form_pairs:
                    _style_widget(lbl)
                    _style_widget(inp)
                    inp.setMinimumWidth(100)
                    form.addRow(lbl, inp)
                container_layout.addLayout(form)

            combo_set = {id(c) for _, c in form_pairs}
            orphan_combos = [c for c in combos if id(c) not in combo_set]
            if orphan_combos:
                combo_row = QHBoxLayout()
                combo_row.setSpacing(10)
                for c in orphan_combos:
                    _style_widget(c)
                    combo_row.addWidget(c)
                combo_row.addStretch(1)
                container_layout.addLayout(combo_row)

            text_edit_set = {id(t) for _, t in form_pairs}
            for te in text_edits:
                if id(te) not in text_edit_set:
                    _style_widget(te)
                    te.setMinimumHeight(100)
                    container_layout.addWidget(te, 1)

        container_layout.addStretch(1)
        scroll.setWidget(container)
        target_layout.addWidget(scroll)

    @staticmethod
    def _register_window(created: Dict[str, Any], app_ctx: Any, dialog_key: str, ui_key: str, dialog: QDialog, ui: Any, sync_dialog_attr: str | None = None, sync_ui_attr: str | None = None) -> None:
        """统一登记窗口对象。

        这里只做“登记 + 可选同步到上下文”，不改变原有业务逻辑。
        """
        created[dialog_key] = dialog
        created[ui_key] = ui
        if sync_dialog_attr is not None:
            setattr(app_ctx, sync_dialog_attr, dialog)
        if sync_ui_attr is not None:
            setattr(app_ctx, sync_ui_attr, ui)

    @staticmethod
    def initialize_windows(app_ctx: Any) -> Dict[str, Any]:
        """创建主程序的试验设定窗口，并同步到应用上下文。

        设备设置对话框立即创建；测试项目对话框延迟加载（首次访问时创建）。
        """
        created: Dict[str, Any] = {}
        _seq = 0

        # ══════════════════════════════════════
        # 立即创建：设备设置对话框（启动时需要）
        # ══════════════════════════════════════
        _immediate = [
            ("WT3000E", Ui_Dialog_thai_WT3000E, "dialog_WT3000E", "uiThiaWT3000E", "WT3000_setting_window", None),
            ("WT1806E", Ui_Dialog_thai_WT1806E, "dialog_WT1806E", "uiThiaWT1806E", None, None),
            ("WT1800", Ui_Dialog_thai_WT1800, "dialog_WT1800", "uiThiaWT1800", None, None),
            ("WT5000", Ui_Dialog_thai_WT5000, "dialog_WT5000", "uiThiaWT5000", None, None),
            ("DL850", Ui_Dialog_DL850_Setting, "dialog_windowDLSetting", "uiDL850Setting", "dialog_windowDLSetting", None),
            ("DEWETRON", Ui_Dialog_DEWETRON_Setting, "dialog_windowDewetronSetting", "uiDewetronSetting", "dialog_windowDewetronSetting", "uiDewetronSetting"),
            ("AC_Setting", Ui_Dialog_AC_Setting, "dialog_windowACSetting", "uiACSetting", "dialog_windowACSetting", "uiACSetting"),
            ("DC1_Setting", Ui_Dialog_DC1_Setting, "dialog_windowDC1Setting", "uiDC1Setting", None, None),
            ("DC2_Setting", Ui_Dialog_DC2_Setting, "dialog_windowDC2Setting", "uiDC2Setting", None, None),
            ("DC3_Setting", Ui_Dialog_DC3_Setting, "dialog_windowDC3Setting", "uiDC3Setting", None, None),
            ("DC4_Setting", Ui_Dialog_DC4_Setting, "dialog_windowDC4Setting", "uiDC4Setting", None, None),
        ]
        # ══════════════════════════════════════
        # 延迟加载：测试项目对话框（首次访问时创建）
        # ══════════════════════════════════════
        _lazy = [
            ("thaichonglian", Ui_Dialog_thaichonglian, "dialog_window", "uithaichonglian"),
            ("xiebodianliu", Ui_Dialog_thaixiebodianliu, "dialog_windowxiebodianliu", "uiThaiXieBoDianLiu"),
            ("zhiliufenliang", Ui_Dialog_thaizhiliufenliang, "dialog_windowzhiliufenliang", "uiThaiZhiLiuFenLiang"),
            ("staticQU", Ui_Dialog_thaiStaticQU, "dialog_windowstaticQU", "uiThaiStaticQU"),
            ("dynamicQU", Ui_Dialog_thaidynamicQU, "dialog_windowdynamicQU", "uiThaiDynamicQU"),
            ("staticcosPhi", Ui_Dialog_thaistaticcosPhi, "dialog_windowstaticcosPhi", "uiThaiStaticCosPhi"),
            ("dynamiccosPhi", Ui_Dialog_thaidynamiccosPhi, "dialog_windowdynamiccosPhi", "uiThaiDynamicCosPhi"),
            ("voltprotect10min", Ui_Dialog_thaivoltprotect10min, "dialog_windowvoltprotect10min", "uiThaiVoltProtect10min"),
            ("guopinjiangzai", Ui_Dialog_thaiguopinjiangzai, "dialog_windowguopinjiangzai", "uiThaiGuoPinJiangZai"),
            ("qianpinshengzai", Ui_Dialog_thaiqianpinshengzai, "dialog_windowqianpinshengzai", "uiThaiQianPinShengZai"),
            ("testPU", Ui_Dialog_thaitestPU, "dialog_windowtestPU", "uiThaiTestPU"),
            ("guoqianya_pin", Ui_Dialog_thaiguoqianya_pin, "dialog_windowguoqianya_pin", "uiThaiGuoQianYa_Pin"),
            ("dianyashanbian", Ui_Dialog_thaiguodianyashanbian, "dialog_windowTdianyashanbian", "uiThaiDianYaShanBian"),
            ("fixedPF", Ui_Dialog_thaifixedPF, "dialog_windowfixedpf", "uiThaiFixedPF"),
            ("reactiveQcap", Ui_Dialog_thaireactiveQcap, "dialog_windowreactiveQcap", "uiThaiReactiveQCap"),
            ("fixedQ", Ui_Dialog_thaifixedQ, "dialog_windowfixedQ", "uiThaiFixedQ"),
            ("reactiveQin", Ui_Dialog_thaireactiveQin, "dialog_windowreactiveQin", "uiThaiReactiveQin"),
            ("reactiveQacc", Ui_Dialog_thaireactiveQacc, "dialog_windowreactiveQacc", "uiThaiReactiveQacc"),
            ("activeP", Ui_Dialog_thaiactiveP, "dialog_windowactiveP", "uiThaiActiveP"),
            ("antibackflow", Ui_Dialog_thaantibackflow, "dialog_windowantibackflow", "uiThaiAntiBackflow"),
            ("overloads", Ui_Dialog_thaioverloads, "dialog_windowoverloads", "uiThaiOverLoads"),
            ("cosPhiBrazil", Ui_Dialog_thaicosPhi_Brazil, "dialog_windowcosPhiBrazil", "uiThaiCosPhiBrazil"),
            ("guoqianpin_immun", Ui_Dialog_thaiguoqianpin_immun, "dialog_windowguoqianpin_immun", "uiThaiGuoQianPin_Immun"),
            ("staticmppttest", Ui_Dialog_thaistaticmppttest, "dialog_windowstaticmppttest", "uiThaiStaticMPPTTest"),
            ("conversioneff", Ui_Dialog_thaiconversioneff, "dialog_windowconversioneff", "uiThaiConversionEff"),
            ("frequencyadaptability", Ui_Dialog_thaifrequencyadaptability, "dialog_windowfrequencyadaptability", "uiThaiFrequencyAdaptability"),
            ("voltageadaptability", Ui_Dialog_thaivoltageadaptability, "dialog_windowvoltageadaptability", "uiThaiVoltageAdaptability"),
            ("rocof", Ui_Dialog_thairocof, "dialog_windowrocof", "uiThaiROCOF"),
            ("rapidvolt", Ui_Dialog_thairapidvolt, "dialog_windowrapidvolt", "uiThaiRapidVolt"),
            ("lvrt", Ui_Dialog_thailvrt, "dialog_windowlvrt", "uiThaiLVRT"),
            ("phasejump", Ui_Dialog_thaiphasejump, "dialog_windowphasejump", "uiThaiPhaseJump"),
            ("dynamicmppt", Ui_Dialog_thaidynamicmppt, "dialog_windowdynamicmppt", "uiThaiDynamicMPPT"),
        ]
        _n_immediate = len(_immediate)
        _n_lazy = len(_lazy)
        _total = _n_immediate + _n_lazy

        for name, ui_cls, d_key, u_key, sync_d, sync_u in _immediate:
            _seq += 1
            print(f"[DEBUG_SETUP] {_seq}/{_total} {name}...", flush=True)
            dialog, ui = MainSetup._build_dialog(ui_cls)
            MainSetup._register_window(created, app_ctx, d_key, u_key, dialog, ui, sync_dialog_attr=sync_d, sync_ui_attr=sync_u)

        for name, ui_cls, d_key, u_key in _lazy:
            _seq += 1
            print(f"[DEBUG_SETUP] {_seq}/{_total} {name} (lazy)...", flush=True)
            lazy = LazyDialog(ui_cls, name)
            created[d_key] = lazy
            created[u_key] = lazy

        print(
            f"[DEBUG_SETUP] 全部 {_seq} 个对话框就绪"
            f"（{_n_immediate} 立即 + {_n_lazy} 延迟）",
            flush=True,
        )
        return created


initialize_setup_windows = MainSetup.initialize_windows
