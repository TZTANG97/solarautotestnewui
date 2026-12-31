# -*- coding: utf-8 -*-
"""连接后从功率计读回当前 VT/CT，不改仪器系数。"""
from __future__ import annotations


class _FakeCtrl:
    def __init__(self, idn="YOKOGAWA,WT3000,0,0", vt=None, ct=None, state=None):
        self.connected = True
        self.writes = []
        self.queries = []
        self._idn = idn
        self._vt = vt or {1: "100.0000", 2: "1.0000", 3: "1.0000", 4: "1.0000"}
        self._ct = ct or {1: "20.0000", 2: "1.0000", 3: "1.0000", 4: "1.0000"}
        self._state = state or {1: "1", 2: "0", 3: "0", 4: "0"}

    def write(self, command):
        self.writes.append(command)

    def query(self, command):
        self.queries.append(command)
        text = command.upper().strip()
        if text == "*IDN?":
            return self._idn
        if text == ":INPUT:SCALING:VT?":
            return _group("VT", self._vt)
        if text == ":INPUT:SCALING:CT?":
            return _group("CT", self._ct)
        if text == ":INPUT:SCALING:STATE?":
            body = ";".join(f"ELEMENT{n} {v}" for n, v in self._state.items())
            return ":INPUT:SCALING:STATE:" + body
        if text.startswith(":INPUT:SCALING:VT:ELEMENT") and text.endswith("?"):
            element = int(text.split("ELEMENT", 1)[1].rstrip("?"))
            return f":INPUT:SCALING:VT:ELEMENT{element} {self._vt[element]}"
        if text.startswith(":INPUT:SCALING:CT:ELEMENT") and text.endswith("?"):
            element = int(text.split("ELEMENT", 1)[1].rstrip("?"))
            return f":INPUT:SCALING:CT:ELEMENT{element} {self._ct[element]}"
        return ""


def _group(kind, values):
    body = ";".join(f"ELEMENT{n} {v}" for n, v in values.items())
    return f":INPUT:SCALING:{kind}:" + body


def test_parse_manual_scaling_replies():
    from utils.wt_channel_scale import parse_scaling_state, parse_scaling_values

    vt = parse_scaling_values(
        ":INPUT:SCALING:VT:ELEMENT1 100.0000;ELEMENT2 1.0000;ELEMENT3 1.0000;ELEMENT4 1.0000"
    )
    assert vt[1] == "100"
    assert vt[2] == "1"
    state = parse_scaling_state(
        ":INPUT:SCALING:STATE:ELEMENT1 1;ELEMENT2 0;ELEMENT3 0;ELEMENT4 0"
    )
    assert state[1] is True
    assert state[2] is False


def test_read_scales_queries_without_writing():
    from utils.wt_scale_probe import read_scales

    ctrl = _FakeCtrl()
    ok, message, fields = read_scales(ctrl)
    assert ok, message
    assert fields["lineEdit_wt_vt_1"] == "100"
    assert fields["lineEdit_wt_ct_1"] == "20"
    assert "缩放" in message
    assert "E1开" in message
    assert "E2关" in message
    assert ctrl.writes == []
    assert ":INPUT:SCALING:VT?" in ctrl.queries
    assert all("ELEMENT5" not in item for item in ctrl.queries)


def test_connected_panel_shows_meter_values_and_offline_keeps_saved(tmp_path, monkeypatch):
    import sys

    monkeypatch.setenv("SOLARAUTOTEST_WT_SCALE", str(tmp_path / "wt_scale.ini"))
    from utils.wt_channel_scale import load_saved_scales, save_saved_scales

    save_saved_scales({"lineEdit_wt_vt_1": "1", "lineEdit_wt_ct_1": "1"})
    try:
        import pytest

        pytest.importorskip("PyQt5")
    except ModuleNotFoundError:
        pass
    from PyQt5.QtWidgets import QApplication, QWidget

    from components.wt_scale_group import build_connection_scale_panel, fill_connected_scales

    app = QApplication.instance() or QApplication([])
    assert app is not None
    host = QWidget()
    panel = build_connection_scale_panel(host)
    assert host.lineEdit_wt_vt_1.text() == "1"

    fake_main = type("Main", (), {"wt3000_controller": None, "wt2_controller": None})()
    monkeypatch.setitem(sys.modules, "SCPITestWave", fake_main)
    assert fill_connected_scales(host) == ""
    assert host.lineEdit_wt_vt_1.text() == "1"

    meter = _FakeCtrl()
    fake_main.wt3000_controller = meter
    note = fill_connected_scales(host)
    assert "功率计1" in note
    assert host.lineEdit_wt_vt_1.text() == "100"
    assert host.lineEdit_wt_ct_1.text() == "20"
    assert meter.writes == []
    assert load_saved_scales()["lineEdit_wt_vt_1"] == "100"

    host2 = QWidget()
    panel2 = build_connection_scale_panel(host2)
    fake_main.wt3000_controller = None
    assert host2.lineEdit_wt_vt_1.text() == "100"
    panel.deleteLater()
    panel2.deleteLater()
    host.deleteLater()
    host2.deleteLater()
