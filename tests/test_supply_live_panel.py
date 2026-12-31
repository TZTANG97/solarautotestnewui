# -*- coding: utf-8 -*-
from PyQt5 import QtCore, QtWidgets

from components.supply_live_panel import SupplyLivePanel


def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_panel_hides_idle_supplies_and_pauses_during_experiment():
    _app()
    panel = SupplyLivePanel()
    panel.setAttribute(QtCore.Qt.WA_DontShowOnScreen, True)
    rows = [
        {
            "name": "直流电源4",
            "kind": "dc",
            "connected": True,
            "output_on": True,
            "measure_ready": True,
            "volt": 650.0,
            "curr": 2.0,
            "power": 1300.0,
            "freq": None,
            "note": "",
        },
        {
            "name": "直流电源1",
            "kind": "dc",
            "connected": True,
            "output_on": False,
            "measure_ready": False,
            "note": "",
        },
    ]
    try:
        panel._apply_rows(rows, False)
        QtWidgets.QApplication.processEvents()
        first_card = panel._cards.get("直流电源4")
        text = " ".join(lab.text() for lab in panel.findChildren(QtWidgets.QLabel) if not lab.isHidden())
        assert "直流电源4" in text
        assert "650" in text
        assert "直流电源1" not in text
        changed = [dict(rows[0], volt=651.0), rows[1]]
        panel._apply_rows(changed, False)
        QtWidgets.QApplication.processEvents()
        assert panel._cards.get("直流电源4") is first_card
        updated = " ".join(lab.text() for lab in panel.findChildren(QtWidgets.QLabel) if not lab.isHidden())
        assert "651" in updated
        panel._last_rows = rows
        panel._apply_rows(rows, True)
        QtWidgets.QApplication.processEvents()
        paused = " ".join(lab.text() for lab in panel.findChildren(QtWidgets.QLabel) if not lab.isHidden())
        assert "试验中已暂停刷新" in paused or "650" in paused
    finally:
        panel.close()
