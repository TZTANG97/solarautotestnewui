# -*- coding: utf-8 -*-
"""IOT Agent 日志与通信信息页（诊断用）。"""
from __future__ import annotations

from typing import Callable, Optional

from PyQt5 import QtCore, QtWidgets

from components import ui_theme as theme


def _info_label(text: str = "—") -> QtWidgets.QLabel:
    lab = QtWidgets.QLabel(text)
    lab.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
    lab.setWordWrap(True)
    lab.setStyleSheet(
        f"font-size: 13px; color: {theme.INK}; background: transparent; font-weight: 600;"
    )
    return lab


def _muted_label(text: str) -> QtWidgets.QLabel:
    lab = QtWidgets.QLabel(text)
    lab.setStyleSheet(
        f"font-size: 11px; color: {theme.MUTED}; background: transparent;"
    )
    return lab


class IotAgentLogPage(QtWidgets.QWidget):
    """上方通信摘要 + 启停按钮 + 滚动日志。"""

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)
        self.setObjectName("iotAgentLogPage")
        self.setStyleSheet(theme.PAGE_STYLE)
        self._auto_scroll = True

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(12)

        title = QtWidgets.QLabel("IOT Agent 日志")
        title.setStyleSheet(
            f"font-size: 22px; font-weight: 700; color: {theme.INK}; background: transparent;"
        )
        root.addWidget(title)
        sub = QtWidgets.QLabel(
            "查看设备号 / 通信参数与 Agent 运行日志，便于判断上线与任务问题"
        )
        sub.setStyleSheet(
            f"font-size: 12px; color: {theme.MUTED}; background: transparent;"
        )
        root.addWidget(sub)

        info_card = QtWidgets.QWidget()
        info_card.setObjectName("card")
        info_card.setStyleSheet(theme.CARD_STYLE)
        info_lay = QtWidgets.QGridLayout(info_card)
        info_lay.setContentsMargins(16, 14, 16, 14)
        info_lay.setHorizontalSpacing(24)
        info_lay.setVerticalSpacing(8)

        self.label_agent_status = _info_label("—")
        self.label_pythonid = _info_label("—")
        self.label_machine_id = _info_label("—")
        self.label_iot_base = _info_label("—")
        self.label_token = _info_label("—")
        self.label_mode = _info_label("—")
        self.label_log_path = _info_label("—")
        self.label_log_path.setStyleSheet(
            f"font-size: 11px; color: {theme.MUTED}; background: transparent;"
        )

        rows = [
            ("运行状态", self.label_agent_status),
            ("设备号 (pythonid)", self.label_pythonid),
            ("本机 machine_id", self.label_machine_id),
            ("IOT 地址", self.label_iot_base),
            ("令牌", self.label_token),
            ("执行模式 / 版本", self.label_mode),
        ]
        for i, (caption, widget) in enumerate(rows):
            r, c = divmod(i, 2)
            box = QtWidgets.QVBoxLayout()
            box.setSpacing(2)
            box.addWidget(_muted_label(caption))
            box.addWidget(widget)
            info_lay.addLayout(box, r, c)
        path_box = QtWidgets.QVBoxLayout()
        path_box.setSpacing(2)
        path_box.addWidget(_muted_label("日志文件"))
        path_box.addWidget(self.label_log_path)
        info_lay.addLayout(path_box, 3, 0, 1, 2)
        root.addWidget(info_card)

        prefs_row = QtWidgets.QHBoxLayout()
        prefs_row.setSpacing(16)
        self.checkBox_UseSavedInstruments = QtWidgets.QCheckBox("使用上次保存的仪器配置")
        self.checkBox_UseSavedInstruments.setObjectName("checkBox_UseSavedInstruments")
        self.checkBox_UseSavedInstruments.setStyleSheet(
            f"color: {theme.INK}; background: transparent;"
        )
        self.checkBox_UseSavedTestParams = QtWidgets.QCheckBox("使用上次保存的试验参数")
        self.checkBox_UseSavedTestParams.setObjectName("checkBox_UseSavedTestParams")
        self.checkBox_UseSavedTestParams.setStyleSheet(
            f"color: {theme.INK}; background: transparent;"
        )
        prefs_row.addWidget(self.checkBox_UseSavedInstruments)
        prefs_row.addWidget(self.checkBox_UseSavedTestParams)
        prefs_row.addStretch(1)
        root.addLayout(prefs_row)
        self._bind_prefs_checkboxes()

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        self.pushButton_StartIotAgentPage = QtWidgets.QPushButton("启动 Agent")
        self.pushButton_StartIotAgentPage.setObjectName("pushButton_StartIotAgentPage")
        self.pushButton_StartIotAgentPage.setFixedHeight(34)
        self.pushButton_StartIotAgentPage.setStyleSheet(theme.CONNECT_BTN_QSS)
        row.addWidget(self.pushButton_StartIotAgentPage)

        self.pushButton_StopIotAgentPage = QtWidgets.QPushButton("停止 Agent")
        self.pushButton_StopIotAgentPage.setObjectName("pushButton_StopIotAgentPage")
        self.pushButton_StopIotAgentPage.setFixedHeight(34)
        self.pushButton_StopIotAgentPage.setStyleSheet(
            f"QPushButton {{ background:{theme.PANEL}; color:{theme.INK}; "
            f"border:1px solid {theme.LINE_STRONG}; border-radius:8px; padding:0 14px; "
            f"font-size:13px; font-weight:600; }}"
            f"QPushButton:hover {{ background:{theme.NEUTRAL}; }}"
        )
        row.addWidget(self.pushButton_StopIotAgentPage)

        self.pushButton_RefreshIotAgentLog = QtWidgets.QPushButton("刷新日志")
        self.pushButton_RefreshIotAgentLog.setObjectName("pushButton_RefreshIotAgentLog")
        self.pushButton_RefreshIotAgentLog.setFixedHeight(34)
        self.pushButton_RefreshIotAgentLog.setStyleSheet(
            f"QPushButton {{ background:{theme.PANEL}; color:{theme.INK}; "
            f"border:1px solid {theme.LINE_STRONG}; border-radius:8px; padding:0 14px; "
            f"font-size:13px; }}"
            f"QPushButton:hover {{ background:{theme.NEUTRAL}; }}"
        )
        row.addWidget(self.pushButton_RefreshIotAgentLog)

        self.checkBox_IotAgentAutoScroll = QtWidgets.QCheckBox("自动滚到底")
        self.checkBox_IotAgentAutoScroll.setChecked(True)
        self.checkBox_IotAgentAutoScroll.setStyleSheet(
            f"color: {theme.MUTED}; background: transparent;"
        )
        self.checkBox_IotAgentAutoScroll.toggled.connect(self._on_auto_scroll_toggled)
        row.addWidget(self.checkBox_IotAgentAutoScroll)
        row.addStretch(1)
        root.addLayout(row)

        self.textEdit_IotAgentLog = QtWidgets.QPlainTextEdit()
        self.textEdit_IotAgentLog.setObjectName("textEdit_IotAgentLog")
        self.textEdit_IotAgentLog.setReadOnly(True)
        self.textEdit_IotAgentLog.setMaximumBlockCount(2500)
        self.textEdit_IotAgentLog.setStyleSheet(theme.LOG_QSS)
        self.textEdit_IotAgentLog.setPlaceholderText("Agent 日志将显示在这里…")

        self.logTabs = QtWidgets.QTabWidget()
        self.logTabs.setObjectName("tabWidget_IotAgentLogs")
        self.logTabs.addTab(self.textEdit_IotAgentLog, "Agent")
        self.logTabs.addTab(self._build_ops_tab(), "运维")
        root.addWidget(self.logTabs, 1)

        self._last_log_text = ""
        self._last_ops_text = ""
        self._refreshing = False
        self._prefs_binding = False
        self._upload_thread = None

    def _build_ops_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(8)
        hint = QtWidgets.QLabel("更新和启动过程写在这里。可以打包下载，也可以上传到光伏台架报错，在线上打开。")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"font-size: 12px; color: {theme.MUTED}; background: transparent;")
        lay.addWidget(hint)
        ops_row = QtWidgets.QHBoxLayout()
        ops_row.setSpacing(8)
        self.pushButton_PackOpsLog = QtWidgets.QPushButton("打包下载")
        self.pushButton_PackOpsLog.setFixedHeight(34)
        self.pushButton_PackOpsLog.setStyleSheet(
            f"QPushButton {{ background:{theme.PANEL}; color:{theme.INK}; "
            f"border:1px solid {theme.LINE_STRONG}; border-radius:8px; padding:0 14px; font-size:13px; }}"
        )
        self.pushButton_PackOpsLog.clicked.connect(self._pack_ops_log)
        self.pushButton_UploadOpsLog = QtWidgets.QPushButton("上传到 IOT")
        self.pushButton_UploadOpsLog.setFixedHeight(34)
        self.pushButton_UploadOpsLog.setStyleSheet(theme.CONNECT_BTN_QSS)
        self.pushButton_UploadOpsLog.clicked.connect(self._upload_ops_log)
        ops_row.addWidget(self.pushButton_PackOpsLog)
        ops_row.addWidget(self.pushButton_UploadOpsLog)
        ops_row.addStretch(1)
        lay.addLayout(ops_row)
        self.textEdit_OpsLog = QtWidgets.QPlainTextEdit()
        self.textEdit_OpsLog.setObjectName("textEdit_OpsLog")
        self.textEdit_OpsLog.setReadOnly(True)
        self.textEdit_OpsLog.setMaximumBlockCount(2500)
        self.textEdit_OpsLog.setStyleSheet(theme.LOG_QSS)
        self.textEdit_OpsLog.setPlaceholderText("运维日志将显示在这里…")
        lay.addWidget(self.textEdit_OpsLog, 1)
        return page

    def _active_log_edit(self) -> QtWidgets.QPlainTextEdit:
        if self.logTabs.currentWidget() is self.textEdit_IotAgentLog:
            return self.textEdit_IotAgentLog
        return self.textEdit_OpsLog

    def _scroll_log(self, edit: QtWidgets.QPlainTextEdit) -> None:
        if not self._auto_scroll:
            return
        cursor = edit.textCursor()
        cursor.movePosition(cursor.End)
        edit.setTextCursor(cursor)
        edit.ensureCursorVisible()

    def _set_log_text(self, edit: QtWidgets.QPlainTextEdit, text: str, previous: str) -> str:
        from utils.ops_log_bundle import normalize_log_text

        text = normalize_log_text(text)
        previous = normalize_log_text(previous)
        if text == previous:
            return previous
        if previous and text.startswith(previous):
            delta = text[len(previous):].lstrip("\n")
            if delta:
                edit.appendPlainText(delta)
        else:
            edit.setPlainText(text)
        self._scroll_log(edit)
        return text

    def _pack_ops_log(self) -> None:
        from utils.ops_log_bundle import build_zip, default_zip_name

        dest, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "保存日志包", default_zip_name(), "Zip (*.zip)"
        )
        if not dest:
            return
        if not dest.lower().endswith(".zip"):
            dest += ".zip"
        try:
            path = build_zip(dest)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "打包失败", str(exc))
            return
        QtWidgets.QMessageBox.information(self, "日志包", f"已保存到\n{path}")

    def _upload_ops_log(self) -> None:
        if self._upload_thread is not None and self._upload_thread.isRunning():
            return
        self.pushButton_UploadOpsLog.setEnabled(False)
        thread = _OpsUploadThread(self)
        thread.done.connect(self._on_ops_uploaded)
        thread.failed.connect(self._on_ops_upload_failed)
        self._upload_thread = thread
        thread.start()

    def _on_ops_uploaded(self, url: str) -> None:
        self.pushButton_UploadOpsLog.setEnabled(True)
        QtWidgets.QMessageBox.information(self, "已上传", f"光伏台架报错里可以打开这份日志。\n{url}")

    def _on_ops_upload_failed(self, message: str) -> None:
        self.pushButton_UploadOpsLog.setEnabled(True)
        QtWidgets.QMessageBox.warning(self, "上传失败", message)

    def _bind_prefs_checkboxes(self) -> None:
        try:
            from utils.iot_bench_prefs import load_local

            prefs = load_local()
            self._prefs_binding = True
            self.checkBox_UseSavedInstruments.setChecked(bool(prefs.get("useSavedInstruments", True)))
            self.checkBox_UseSavedTestParams.setChecked(bool(prefs.get("useSavedTestParams", True)))
        except Exception:
            self.checkBox_UseSavedInstruments.setChecked(True)
            self.checkBox_UseSavedTestParams.setChecked(True)
        finally:
            self._prefs_binding = False
        self.checkBox_UseSavedInstruments.toggled.connect(self._on_use_saved_instruments)
        self.checkBox_UseSavedTestParams.toggled.connect(self._on_use_saved_test_params)

    def _on_use_saved_instruments(self, checked: bool) -> None:
        if getattr(self, "_prefs_binding", False):
            return
        try:
            from utils.iot_bench_prefs import update_and_push

            update_and_push({"useSavedInstruments": bool(checked), "source": "desktop"})
        except Exception:
            pass

    def _on_use_saved_test_params(self, checked: bool) -> None:
        if getattr(self, "_prefs_binding", False):
            return
        try:
            from utils.iot_bench_prefs import update_and_push

            update_and_push({"useSavedTestParams": bool(checked), "source": "desktop"})
        except Exception:
            pass

    def _on_auto_scroll_toggled(self, checked: bool) -> None:
        self._auto_scroll = bool(checked)
        if checked:
            self._scroll_log(self._active_log_edit())

    def refresh_from_agent(self) -> None:
        """从 process_control 拉取通信信息与日志尾部。"""
        if self._refreshing:
            return
        self._refreshing = True
        try:
            self._refresh_from_agent_impl()
        finally:
            self._refreshing = False

    def _refresh_from_agent_impl(self) -> None:
        try:
            from agent.process_control import read_agent_comm_info, tail_agent_log
        except Exception as exc:
            self.label_agent_status.setText(f"读取失败: {exc}")
            return

        info = read_agent_comm_info()
        try:
            from utils.iot_bench_prefs import load_local

            p = load_local()
            self._prefs_binding = True
            self.checkBox_UseSavedInstruments.setChecked(bool(p.get("useSavedInstruments", True)))
            self.checkBox_UseSavedTestParams.setChecked(bool(p.get("useSavedTestParams", True)))
        except Exception:
            pass
        finally:
            self._prefs_binding = False
        self.label_agent_status.setText(str(info.get("status") or "—"))
        self.label_pythonid.setText(str(info.get("pythonid") or "（未分配）"))
        self.label_machine_id.setText(str(info.get("machine_id") or "（无）"))
        self.label_iot_base.setText(str(info.get("iot_base") or "（未配置）"))
        self.label_token.setText(str(info.get("agent_token_masked") or "—"))
        mode = str(info.get("execution_mode") or "—")
        ver = str(info.get("agent_version") or "")
        poll = str(info.get("poll_interval_sec") or "")
        hb = str(info.get("heartbeat_interval_sec") or "")
        extras = []
        if ver:
            extras.append(f"v{ver}")
        if poll:
            extras.append(f"poll={poll}s")
        if hb:
            extras.append(f"hb={hb}s")
        self.label_mode.setText(mode + ((" · " + " ".join(extras)) if extras else ""))
        self.label_log_path.setText(str(info.get("log_path") or ""))

        # 日志页只取较短尾部，避免大段 setPlainText 卡死 UI
        text = tail_agent_log(max_bytes=80_000)
        self._last_log_text = self._set_log_text(self.textEdit_IotAgentLog, text, self._last_log_text)
        try:
            from utils.ops_log_bundle import tail_ops_log

            ops = tail_ops_log(max_bytes=80_000)
        except Exception as exc:
            ops = f"（读取运维日志失败: {exc}）"
        self._last_ops_text = self._set_log_text(self.textEdit_OpsLog, ops, self._last_ops_text)


class _OpsUploadThread(QtCore.QThread):
    done = QtCore.pyqtSignal(str)
    failed = QtCore.pyqtSignal(str)

    def run(self) -> None:
        try:
            import tempfile
            from pathlib import Path

            from utils.ops_log_bundle import build_zip, default_zip_name, upload_ops_zip

            dest = Path(tempfile.gettempdir()) / default_zip_name()
            build_zip(dest)
            url = upload_ops_zip(dest)
            self.done.emit(url)
        except Exception as exc:
            self.failed.emit(str(exc))


def wire_iot_agent_log_page(
    page: IotAgentLogPage,
    *,
    on_start: Optional[Callable[[], None]] = None,
    on_stop: Optional[Callable[[], None]] = None,
    parent_for_timer: Optional[QtCore.QObject] = None,
) -> QtCore.QTimer:
    """绑定启停与定时刷新；返回 timer（调用方需持有引用）。"""
    if on_start is not None:
        page.pushButton_StartIotAgentPage.clicked.connect(on_start)
    if on_stop is not None:
        page.pushButton_StopIotAgentPage.clicked.connect(on_stop)
    page.pushButton_RefreshIotAgentLog.clicked.connect(page.refresh_from_agent)

    timer = QtCore.QTimer(parent_for_timer or page)
    timer.setInterval(2000)

    def _tick():
        try:
            if page.isVisible():
                page.refresh_from_agent()
        except KeyboardInterrupt:
            # Ctrl+C / 关进程时定时器回调会被打断；停表即可，勿刷 traceback
            try:
                timer.stop()
            except Exception:
                pass
        except Exception:
            pass

    timer.timeout.connect(_tick)
    timer.start()
    page.refresh_from_agent()
    return timer
