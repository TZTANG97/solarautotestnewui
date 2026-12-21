# -*- coding: utf-8 -*-
"""实验直流参数只用自动化对话框里填写的值。

蓝点页的 Pmpp、Umpp、填充因子只给设备下发曲线，不再换算成 Vmp/Imp/Voc/Isc
写回实验。
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def experiment_dc1_widgets(iv: Mapping[str, Any] | None) -> Dict[str, str]:
    """曲线换算结果不进入实验控件。"""
    _ = iv
    return {}


def overlay_experiment_dc1(widgets: Mapping[str, Any] | None, iv: Mapping[str, Any] | None) -> Dict[str, Any]:
    """上报实验时保持对话框原值，不用曲线结果覆盖。"""
    _ = iv
    return dict(widgets or {})


def apply_experiment_dc1_to_open_widgets(iv: Mapping[str, Any] | None) -> int:
    """把四点写进已经打开的实验对话框。返回写了多少个控件。"""
    fields = experiment_dc1_widgets(iv)
    if not fields:
        return 0
    try:
        from PyQt5.QtWidgets import QApplication
    except Exception:
        return 0
    app = QApplication.instance()
    if app is None:
        return 0
    written = 0
    for widget in app.allWidgets():
        name = str(widget.objectName() or "")
        val = fields.get(name)
        if not val:
            continue
        try:
            if hasattr(widget, "setPlainText"):
                widget.setPlainText(val)
            elif hasattr(widget, "setText"):
                widget.setText(val)
            else:
                continue
            written += 1
        except Exception:
            continue
    return written
