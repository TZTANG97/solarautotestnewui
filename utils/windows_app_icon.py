# -*- coding: utf-8 -*-
"""Windows 任务栏图标。pythonw 启动时系统默认显示 Python 图标，要在创建 QApplication 之前声明应用 ID。"""
from __future__ import annotations

import os
import sys

APP_USER_MODEL_ID = "Wisecom.SolarAutoTest"


def app_icon_path() -> str:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("logo.ico", "logo.jpg"):
        path = os.path.join(root, "ui_files", name)
        if os.path.isfile(path):
            return path
    return ""


def pin_taskbar_app_id() -> None:
    """必须在 QApplication 之前调用，任务栏才会用 logo.ico，而不是 pythonw 的图标。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        return


def apply_taskbar_icon(app, window=None) -> bool:
    path = app_icon_path()
    if not path:
        return False
    try:
        from PyQt5.QtGui import QIcon
    except Exception:
        return False
    icon = QIcon(path)
    if icon.isNull():
        return False
    app.setWindowIcon(icon)
    if window is not None:
        window.setWindowIcon(icon)
    return True
