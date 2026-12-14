# -*- coding: utf-8 -*-
"""重连：可增删的重联点列表。有启用行时按本表下发，不再受五个固定页限制。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt5 import QtCore, QtWidgets

from utils.reconnect_point_list import dump_reconnect_list, parse_reconnect_list

_UNITS = ("秒", "毫秒", "分钟")


class ReconnectPointList(QtWidgets.QWidget):
    rows_changed = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("RECONNECT_POINT_LIST_JSON")
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        tip = QtWidgets.QLabel(
            "每行一个重联点，可添加、删除、改顺序。"
            "本表有启用行时按表逐行下发；清空后仍用下面五个固定重联页。"
            "说明列只给试验员看，不发给电源。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #334155; font-size: 13px;")
        root.addWidget(tip)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["启用", "说明", "电压(V)", "频率(Hz)", "采集", "单位"])
        self.table.setMinimumHeight(280)
        self.table.setStyleSheet(
            "QTableWidget { background: #ffffff; color: #0f172a; gridline-color: #cbd5e1; "
            "border: 1px solid #94a3b8; font-size: 13px; }"
            "QHeaderView::section { background: #e2e8f0; color: #0f172a; padding: 6px; "
            "border: 1px solid #94a3b8; font-weight: bold; }"
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(0, 56)
        header.setSectionResizeMode(5, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(5, 108)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.itemChanged.connect(lambda *_: self.rows_changed.emit())
        root.addWidget(self.table, 1)

        bar = QtWidgets.QHBoxLayout()
        self.btn_add = QtWidgets.QPushButton("添加行")
        self.btn_del = QtWidgets.QPushButton("删除行")
        self.btn_up = QtWidgets.QPushButton("上移")
        self.btn_down = QtWidgets.QPushButton("下移")
        style = (
            "QPushButton { padding: 6px 12px; font-size: 13px; font-weight: bold; "
            "color: #0f172a; background: #e2e8f0; border: 1px solid #64748b; "
            "border-radius: 4px; min-height: 28px; }"
            "QPushButton:hover { background: #cbd5e1; }"
        )
        for btn in (self.btn_add, self.btn_del, self.btn_up, self.btn_down):
            btn.setStyleSheet(style)
            bar.addWidget(btn)
        bar.addStretch()
        root.addLayout(bar)
        self.btn_add.clicked.connect(self._on_add)
        self.btn_del.clicked.connect(self._on_del)
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down.clicked.connect(lambda: self._move(1))

    def toPlainText(self) -> str:
        return dump_reconnect_list(self.rows())

    def setPlainText(self, text: str) -> None:
        self.set_rows(parse_reconnect_list(text))

    def setText(self, text: str) -> None:
        self.setPlainText(text)

    def rows(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for r in range(self.table.rowCount()):
            enabled = True
            host = self.table.cellWidget(r, 0)
            cb = getattr(host, "_cb", None) if host is not None else None
            if isinstance(cb, QtWidgets.QCheckBox):
                enabled = cb.isChecked()
            unit_host = self.table.cellWidget(r, 5)
            unit = "秒"
            combo = getattr(unit_host, "_unit", None) if unit_host is not None else None
            if isinstance(combo, QtWidgets.QComboBox):
                unit = combo.currentText() or "秒"
            out.append(
                {
                    "enabled": enabled,
                    "note": self._text(r, 1),
                    "volt": self._text(r, 2) or "230",
                    "freq": self._text(r, 3) or "50",
                    "dwell": self._text(r, 4) or "2.5",
                    "unit": unit,
                }
            )
        return out

    def set_rows(self, rows: Optional[List[Dict[str, Any]]]) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for row in rows or []:
            self._append(row, emit=False)
        self.table.blockSignals(False)
        self.rows_changed.emit()

    def _text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text().strip() if item is not None else ""

    def _append(self, data: Optional[Dict[str, Any]] = None, *, emit: bool = True) -> None:
        d = data or {}
        r = self.table.rowCount()
        self.table.insertRow(r)
        host = QtWidgets.QWidget()
        lay = QtWidgets.QHBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setAlignment(QtCore.Qt.AlignCenter)
        cb = QtWidgets.QCheckBox()
        cb.setChecked(bool(d.get("enabled", True)))
        cb.stateChanged.connect(lambda *_: self.rows_changed.emit())
        lay.addWidget(cb)
        host._cb = cb  # type: ignore[attr-defined]
        self.table.setCellWidget(r, 0, host)
        self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(str(d.get("note", ""))))
        self.table.setItem(r, 2, QtWidgets.QTableWidgetItem(str(d.get("volt", "230"))))
        self.table.setItem(r, 3, QtWidgets.QTableWidgetItem(str(d.get("freq", "50"))))
        self.table.setItem(r, 4, QtWidgets.QTableWidgetItem(str(d.get("dwell", "2.5"))))
        unit = QtWidgets.QComboBox()
        unit.addItems(list(_UNITS))
        chosen = str(d.get("unit") or "秒")
        if chosen not in _UNITS:
            chosen = "秒"
        unit.setCurrentText(chosen)
        unit.currentIndexChanged.connect(lambda *_: self.rows_changed.emit())
        wrap = QtWidgets.QWidget()
        box = QtWidgets.QHBoxLayout(wrap)
        box.setContentsMargins(4, 4, 4, 4)
        box.addWidget(unit)
        wrap._unit = unit  # type: ignore[attr-defined]
        self.table.setCellWidget(r, 5, wrap)
        if emit:
            self.rows_changed.emit()

    def _on_add(self) -> None:
        self._append({"enabled": True, "note": "", "volt": "230", "freq": "50", "dwell": "120", "unit": "秒"})

    def _on_del(self) -> None:
        row = self.table.currentRow()
        if row < 0 and self.table.rowCount():
            row = self.table.rowCount() - 1
        if row >= 0:
            self.table.removeRow(row)
            self.rows_changed.emit()

    def _move(self, delta: int) -> None:
        row = self.table.currentRow()
        dest = row + delta
        if row < 0 or dest < 0 or dest >= self.table.rowCount():
            return
        data = self.rows()
        data[row], data[dest] = data[dest], data[row]
        self.set_rows(data)
        self.table.setCurrentCell(dest, 1)
