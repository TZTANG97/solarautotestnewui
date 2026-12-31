# -*- coding: utf-8 -*-
from PyQt5 import QtCore, QtWidgets

from utils.live_measure_read import wanted_wt_keys
from utils.wt_scpi_items import items_from_wt_config

_THREE_PHASE = {
    "Style": "Thai_WT3000E_Config",
    "checkBox_SetElement1": "1",
    "checkBox_SetElement2": "1",
    "checkBox_SetElement3": "1",
    "checkBox_SetSigma": "1",
    "checkBox_SetU": "1",
    "checkBox_SetI": "1",
    "checkBox_SetP": "1",
    "checkBox_SetS": "1",
    "checkBox_SetQ": "1",
    "checkBox_SetLambda": "1",
    "checkBox_SetFreqU": "1",
    "textEdit_SetStart": "1",
    "textEdit_SetStop": "1",
}


def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _page_in_window(width, height):
    _app()
    shell = QtWidgets.QWidget()
    shell.setAttribute(QtCore.Qt.WA_DontShowOnScreen, True)
    shell.setFixedSize(width, height)
    layout = QtWidgets.QVBoxLayout(shell)
    layout.setContentsMargins(0, 0, 0, 0)
    from components.live_measure_page import LiveMeasurePage

    page = LiveMeasurePage()
    layout.addWidget(page)
    shell.show()
    QtWidgets.QApplication.processEvents()
    return shell, page


def _label_heights(page):
    heights = []
    for tile in page._tiles.values():
        title = tile.findChildren(QtWidgets.QLabel)[0]
        heights.append((tile.height(), title.height(), tile.value.height()))
    return heights


def test_experiment_page_shows_only_checked_items_and_keeps_tile_text():
    shell, page = _page_in_window(1320, 820)
    try:
        page._polling = True
        sample = {}
        items = items_from_wt_config(_THREE_PHASE)
        config = dict(_THREE_PHASE)
        config["checkBox_SetUk"] = "1"
        config["checkBox_SetIk"] = "1"
        config["textEdit_SetStop"] = "13"
        items = items_from_wt_config(config)
        for index, name in enumerate(items):
            sample[f"{name}|功率计1"] = 230.0 + index
            sample[f"{name}|功率计2"] = 231.0 + index
        page._apply_sample(sample, "试验录波")
        QtWidgets.QApplication.processEvents()
        wanted = wanted_wt_keys(page._wt_config())
        assert len(sample) > 100
        assert len(page._tiles) == 2 * len(wanted)
        assert all(name.split("|", 1)[0] not in ("U,2,TOTAL", "S,1,TOTAL") for name in page._tiles)
        assert page.chart.height() >= 200
        assert page._values_scroll.maximumHeight() == 360
        for tile_h, title_h, value_h in _label_heights(page):
            assert tile_h >= 56
            assert title_h >= 12
            assert value_h >= 20
    finally:
        shell.close()


def test_many_checked_items_scroll_instead_of_crushing_tiles():
    shell, page = _page_in_window(1320, 820)
    try:
        for key, box in page._boxes.items():
            if key.startswith(("checkBox_SetElement", "checkBox_SetSigma")):
                continue
            box.setChecked(True)
        page._boxes["checkBox_SetElement2"].setChecked(True)
        page._boxes["checkBox_SetElement3"].setChecked(True)
        page._polling = True
        from utils.live_measure_read import items_for_wt_checks

        items = items_for_wt_checks(page._wt_config(), "3000")
        sample = {f"{name}|功率计1": 10.0 + index for index, name in enumerate(items)}
        page._apply_sample(sample, "试验录波")
        QtWidgets.QApplication.processEvents()
        assert len(page._tiles) == len(sample)
        assert len(page._tiles) > 40
        assert page._values_host.minimumHeight() > page._values_scroll.height()
        assert page._values_scroll.verticalScrollBar().maximum() > 0
        assert page.chart.height() >= 200
        for tile_h, title_h, value_h in _label_heights(page):
            assert tile_h >= 56
            assert title_h >= 12
            assert value_h >= 20
    finally:
        shell.close()
