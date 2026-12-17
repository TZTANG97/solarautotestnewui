# -*- coding: utf-8 -*-
"""电压适应性对话框：过/欠压只露分列表格，旧卡片隐藏。"""
from PyQt5 import QtWidgets

from dialogs.Dialog_thaivoltageadaptability import Ui_Dialog_thaivoltageadaptability
from utils.voltage_adapt_band_list import parse_voltage_adapt_bands


def test_guoya_page_shows_band_table_not_cards(qtbot=None):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaivoltageadaptability()
    ui.setupUi(dialog)

    assert ui.textEdit_VoltageLadder_guoya.isHidden()
    rows = parse_voltage_adapt_bands(ui.textEdit_VoltageLadder_guoya.toPlainText())
    assert rows == [("230", "253", "30"), ("253", "230", "30")]

    card = getattr(ui, "checkBox_S3", None)
    assert card is not None
    # 卡片本体在父级 QWidget 里，整卡应隐藏
    parent = card.parent()
    while parent is not None and parent is not dialog:
        if isinstance(parent, QtWidgets.QWidget) and parent.isHidden():
            break
        parent = parent.parent()
    assert parent is not None and parent.isHidden()

    table = dialog.findChild(QtWidgets.QTableWidget, "textEdit_VoltageLadder_guoya_table")
    assert table is not None
    assert table.columnCount() == 3
    assert table.horizontalHeaderItem(0).text().startswith("起点")
    assert table.rowCount() >= 2

    # 改表格应写回压带串
    table.item(0, 2).setText("15")
    assert "230-253@15" in ui.textEdit_VoltageLadder_guoya.toPlainText().replace("\n", ",")

    _ = app
