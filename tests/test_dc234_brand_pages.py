# -*- coding: utf-8 -*-
"""直流 2/3/4 应有和直流 1 一样的蓝电 IP 页。"""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_broadcast_copies_curve_and_skips_unconnected():
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication, QComboBox, QDoubleSpinBox, QWidget

    from components import dc_brand_pages as pages

    app = QApplication.instance() or QApplication([])
    assert app is not None

    def _panel(pmpp, umpp, ff):
        combo = QComboBox()
        combo.addItems(["原始负载", "SAS", "电池模拟器"])
        combo.setCurrentIndex(1)
        spins = []
        for value in (pmpp, umpp, ff):
            spin = QDoubleSpinBox()
            spin.setRange(0, 2000)
            spin.setValue(value)
            spins.append(spin)
        return {"combo_mode": combo, "sp_pmpp": spins[0], "sp_umpp": spins[1], "sp_ff": spins[2]}

    host = QWidget()
    host._dc_brand_refs = {
        1: {"bs": _panel(8.0, 650.0, 0.8)},
        2: {"bs": _panel(1.0, 100.0, 0.7)},
        3: {"bs": _panel(1.0, 100.0, 0.7)},
    }
    sent = []

    class _Ctrl:
        def __init__(self, client):
            self.client = client

    def _controller(ch):
        return _Ctrl(object()) if ch == 2 else _Ctrl(None)

    def _writer(client, pmpp, umpp, ff):
        sent.append((pmpp, umpp, ff))
        return True, "ok"

    saved = []
    pages.QtWidgets.QMessageBox.information = lambda *_a, **_k: None
    lines = pages.broadcast_bluesight_curve(
        host,
        1,
        {"controller": _controller, "save_stc": lambda ch, payload: saved.append((ch, payload))},
        writer=_writer,
    )
    assert host._dc_brand_refs[2]["bs"]["sp_pmpp"].value() == 8.0
    assert host._dc_brand_refs[2]["bs"]["sp_umpp"].value() == 650.0
    assert sent == [(8.0, 650.0, 0.8)]
    assert saved == [(2, {"pmpp": 8.0, "umpp": 650.0, "ff": 0.8})]
    assert any("DC3 未连接" in line for line in lines)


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
    bs = host._dc_brand_refs[2]["bs"]
    assert abs(bs["sp_ff"].value() - 0.85) < 1e-9
    assert bs.get("btn_save_limits") is not None
    assert "ovp" in (bs.get("limit_edits") or {})
    assert bs.get("slot") == "dc2"
    labels = [w.text() for w in page.findChildren(QLabel)]
    assert "输出过压保护(V)" in labels
    assert host._dc_brand_refs[2]["crumb"] is not None
    host._dc_brand_refs[2]["crumb"].setIndex(1)
    assert calls and calls[0][0] == "set_type"
    assert calls[0][1][1] == "bluesight"
    assert ip is not None or edits is not None


def test_dc2_limit_save_stays_on_dc2(tmp_path, monkeypatch):
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication, QVBoxLayout, QWidget, QStackedWidget

    from components import dc_brand_pages as pages
    from utils import dc_software_limits as limits

    app = QApplication.instance() or QApplication([])
    assert app is not None
    path = tmp_path / "dc_software_limits.json"
    monkeypatch.setattr(limits, "default_limits_path", lambda: path)
    pages.QtWidgets.QMessageBox.information = lambda *_a, **_k: None
    pages.QtWidgets.QMessageBox.warning = lambda *_a, **_k: None

    host = QWidget()
    host.stackedWidget = QStackedWidget()
    for _ in range(4):
        host.stackedWidget.addWidget(QWidget())
    page = host.stackedWidget.widget(3)
    layout = QVBoxLayout(page)
    grid = QWidget()
    layout.addWidget(grid)
    page._grid_comboBox_DC2 = grid
    ok = pages.install_dc_brand_page(
        host,
        2,
        {
            "set_type": lambda *_a: None,
            "controller": lambda _ch: None,
            "connect": lambda *_a: None,
            "disconnect": lambda *_a: None,
            "open_output": lambda *_a: None,
            "close_output": lambda *_a: None,
            "set_address": lambda *_a: None,
            "log": lambda *_a: None,
            "save_stc": lambda *_a: None,
            "set_factor": lambda *_a: None,
        },
    )
    assert ok
    panel = host._dc_brand_refs[2]["bs"]
    panel["limit_edits"]["ovp"].setText("880")
    pages._save_bluesight_limits(panel, 2, {"log": lambda *_a: None})
    data = limits.load_all(path)
    assert data["dc2"]["ovp"] == 880.0
    assert data["dc1"]["ovp"] is None
    assert data["dc3"]["ovp"] is None
