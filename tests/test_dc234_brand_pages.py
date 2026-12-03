# -*- coding: utf-8 -*-
"""直流 2/3/4 应有和直流 1 一样的蓝电 IP 页。"""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_dc2_page_gets_bluesight_ip_panel():
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget, QStackedWidget

    from components.dc_brand_pages import install_dc_brand_page

    app = QApplication.instance() or QApplication([])
    assert app is not None
    host = QWidget()
    host.stackedWidget = QStackedWidget()
    for _ in range(4):
        host.stackedWidget.addWidget(QWidget())
    page = host.stackedWidget.widget(3)
    layout = QVBoxLayout(page)
    grid = QWidget()
    layout.addWidget(grid)
    page._grid_comboBox_DC2 = grid
    calls = []

    def _hook(name):
        def _fn(*args):
            calls.append((name, args))

        return _fn

    ok = install_dc_brand_page(
        host,
        2,
        {
            "set_type": _hook("set_type"),
            "controller": lambda _ch: None,
            "connect": _hook("connect"),
            "disconnect": _hook("disconnect"),
            "open_output": _hook("open"),
            "close_output": _hook("close"),
            "set_address": _hook("addr"),
            "log": _hook("log"),
            "save_stc": _hook("stc"),
            "set_factor": _hook("factor"),
        },
    )
    assert ok
    ip = host.findChild(QLabel)  # page still has a title-less tree
    edits = [w for w in page.findChildren(type(grid)) ]
    from PyQt5.QtWidgets import QLineEdit

    ip_edit = page.findChild(QLineEdit, "lineEdit_bluesight_DC2_IP")
    assert ip_edit is not None
    assert host._dc_brand_refs[2]["crumb"] is not None
    host._dc_brand_refs[2]["crumb"].setIndex(1)
    assert calls and calls[0][0] == "set_type"
    assert calls[0][1][1] == "bluesight"
    assert ip is not None or edits is not None
