# -*- coding: utf-8 -*-
"""快速电压变化：阶跃分列表。跟过频/重连 list 同一套操作。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from PyQt5 import QtCore, QtWidgets

from utils.rapidvolt_band_list import (
    DEFAULT_RAPIDVOLT_BAND_ROWS,
    RAPIDVOLT_BAND_LIST_KEY,
    dump_rapidvolt_band_list,
    parse_rapidvolt_band_list,
    sync_rapidvolt_rows_to_ui,
)

_UNITS = ("秒", "分钟", "小时")
_BTN_STYLE = (
    "QPushButton { padding: 6px 12px; font-size: 13px; font-weight: bold; "
    "color: #0f172a; background: #e2e8f0; border: 1px solid #64748b; "
    "border-radius: 4px; min-height: 28px; }"
    "QPushButton:hover { background: #cbd5e1; }"
)
_TABLE_STYLE = (
    "QTableWidget { background: #ffffff; color: #0f172a; gridline-color: #cbd5e1; "
    "border: 1px solid #94a3b8; font-size: 13px; }"
    "QHeaderView::section { background: #e2e8f0; color: #0f172a; padding: 6px; "
    "border: 1px solid #94a3b8; font-weight: bold; }"
)


class RapidvoltBandList(QtWidgets.QWidget):
    rows_changed = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        tip = QtWidgets.QLabel(
            "每行一个阶跃：起点、起点保持、终点、终点保持、回起点分开填，可添加、删除、改顺序。"
            "最多 6 段。下发按这张表写回隐藏卡片。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #334155; font-size: 13px; font-weight: normal;")
        root.addWidget(tip)

        bar = QtWidgets.QHBoxLayout()
        self.btn_add = QtWidgets.QPushButton("添加行")
        self.btn_del = QtWidgets.QPushButton("删除行")
        self.btn_up = QtWidgets.QPushButton("上移")
        self.btn_down = QtWidgets.QPushButton("下移")
        for btn in (self.btn_add, self.btn_del, self.btn_up, self.btn_down):
            btn.setStyleSheet(_BTN_STYLE)
            bar.addWidget(btn)
        bar.addStretch()
        root.addLayout(bar)

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            [
                "启用",
                "起点 (V)",
                "起点保持",
                "单位",
                "终点 (V)",
                "终点保持",
                "单位",
                "回起点",
            ]
        )
        self.table.setMinimumHeight(280)
        self.table.setStyleSheet(_TABLE_STYLE)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(0, 52)
        header.setSectionResizeMode(3, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(3, 88)
        header.setSectionResizeMode(6, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(6, 88)
        header.setSectionResizeMode(7, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(7, 64)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.itemChanged.connect(lambda *_: self.rows_changed.emit())
        root.addWidget(self.table, 1)

        self.btn_add.clicked.connect(self._on_add)
        self.btn_del.clicked.connect(self._on_del)
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down.clicked.connect(lambda: self._move(1))

    def toPlainText(self) -> str:
        return dump_rapidvolt_band_list(self.rows())

    def setPlainText(self, text: str) -> None:
        self.set_rows(parse_rapidvolt_band_list(text))

    def setText(self, text: str) -> None:
        self.setPlainText(text)

    def rows(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for r in range(self.table.rowCount()):
            enabled = self._cb(r, 0)
            return_start = self._cb(r, 7)
            pre_unit = self._unit(r, 3)
            post_unit = self._unit(r, 6)
            start = self._text(r, 1)
            end = self._text(r, 4)
            if not start and not end:
                continue
            out.append(
                {
                    "enabled": enabled,
                    "start": start or "230",
                    "end": end or start or "230",
                    "pre": self._text(r, 2) or "1",
                    "pre_unit": pre_unit,
                    "post": self._text(r, 5) or "3",
                    "post_unit": post_unit,
                    "return_start": return_start,
                }
            )
        return out

    def set_rows(self, rows: Optional[Sequence[Dict[str, Any]]]) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for row in list(rows or [])[:6]:
            self._append(row, emit=False)
        if self.table.rowCount() == 0:
            self._append(
                {
                    "enabled": True,
                    "start": "",
                    "end": "",
                    "pre": "1",
                    "pre_unit": "秒",
                    "post": "3",
                    "post_unit": "秒",
                    "return_start": True,
                },
                emit=False,
            )
        self.table.blockSignals(False)
        self.rows_changed.emit()

    def _text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text().strip() if item is not None else ""

    def _cb(self, row: int, col: int) -> bool:
        host = self.table.cellWidget(row, col)
        cb = getattr(host, "_cb", None) if host is not None else None
        if isinstance(cb, QtWidgets.QCheckBox):
            return cb.isChecked()
        return True

    def _unit(self, row: int, col: int) -> str:
        host = self.table.cellWidget(row, col)
        combo = getattr(host, "_unit", None) if host is not None else None
        if isinstance(combo, QtWidgets.QComboBox):
            return combo.currentText() or "秒"
        return "秒"

    def _put_cb(self, row: int, col: int, checked: bool) -> None:
        cb = QtWidgets.QCheckBox()
        cb.setChecked(bool(checked))
        cb.stateChanged.connect(lambda *_: self.rows_changed.emit())
        wrap = QtWidgets.QWidget()
        box = QtWidgets.QHBoxLayout(wrap)
        box.setContentsMargins(8, 0, 0, 0)
        box.addWidget(cb)
        box.addStretch()
        wrap._cb = cb  # type: ignore[attr-defined]
        self.table.setCellWidget(row, col, wrap)

    def _put_unit(self, row: int, col: int, chosen: str) -> None:
        unit = QtWidgets.QComboBox()
        unit.addItems(list(_UNITS))
        text = chosen if chosen in _UNITS else "秒"
        unit.setCurrentText(text)
        unit.currentIndexChanged.connect(lambda *_: self.rows_changed.emit())
        wrap = QtWidgets.QWidget()
        box = QtWidgets.QHBoxLayout(wrap)
        box.setContentsMargins(4, 4, 4, 4)
        box.addWidget(unit)
        wrap._unit = unit  # type: ignore[attr-defined]
        self.table.setCellWidget(row, col, wrap)

    def _append(self, data: Optional[Dict[str, Any]] = None, *, emit: bool = True) -> None:
        d = data or {}
        r = self.table.rowCount()
        self.table.insertRow(r)
        self._put_cb(r, 0, bool(d.get("enabled", True)))
        self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(str(d.get("start", "230"))))
        self.table.setItem(r, 2, QtWidgets.QTableWidgetItem(str(d.get("pre", "1"))))
        self._put_unit(r, 3, str(d.get("pre_unit") or "秒"))
        self.table.setItem(r, 4, QtWidgets.QTableWidgetItem(str(d.get("end", "207"))))
        self.table.setItem(r, 5, QtWidgets.QTableWidgetItem(str(d.get("post", "3"))))
        self._put_unit(r, 6, str(d.get("post_unit") or "秒"))
        self._put_cb(r, 7, bool(d.get("return_start", True)))
        if emit:
            self.rows_changed.emit()

    def _on_add(self) -> None:
        real = self.rows()
        blank = {
            "enabled": True,
            "start": (real[-1].get("start") if real else None) or "230",
            "end": (real[-1].get("end") if real else None) or "230",
            "pre": (real[-1].get("pre") if real else None) or "1",
            "pre_unit": (real[-1].get("pre_unit") if real else None) or "秒",
            "post": (real[-1].get("post") if real else None) or "3",
            "post_unit": (real[-1].get("post_unit") if real else None) or "秒",
            "return_start": True,
        }
        # 空占位行先填实，避免 rowCount 顶满 6 却只能有 5 段有效数据。
        if self.table.rowCount() == 1 and not real:
            self.set_rows([blank])
            self.table.setCurrentCell(0, 1)
            return
        if len(real) >= 6 or self.table.rowCount() >= 6:
            return
        self._append(blank)
        self.table.setCurrentCell(self.table.rowCount() - 1, 1)

    def _on_del(self) -> None:
        row = self.table.currentRow()
        if row < 0 and self.table.rowCount():
            row = self.table.rowCount() - 1
        if row < 0:
            return
        self.table.removeRow(row)
        if self.table.rowCount() == 0:
            self._append(
                {
                    "enabled": True,
                    "start": "",
                    "end": "",
                    "pre": "1",
                    "pre_unit": "秒",
                    "post": "3",
                    "post_unit": "秒",
                    "return_start": True,
                },
                emit=False,
            )
        self.rows_changed.emit()

    def _move(self, delta: int) -> None:
        row = self.table.currentRow()
        dest = row + delta
        if row < 0 or dest < 0 or dest >= self.table.rowCount():
            return
        full = []
        for r in range(self.table.rowCount()):
            full.append(
                {
                    "enabled": self._cb(r, 0),
                    "start": self._text(r, 1),
                    "pre": self._text(r, 2) or "1",
                    "pre_unit": self._unit(r, 3),
                    "end": self._text(r, 4),
                    "post": self._text(r, 5) or "3",
                    "post_unit": self._unit(r, 6),
                    "return_start": self._cb(r, 7),
                }
            )
        full[row], full[dest] = full[dest], full[row]
        self.set_rows(full)
        self.table.setCurrentCell(dest, 1)


def install_rapidvolt_band_list(
    ui, layout, *, default_rows: Optional[Sequence[Dict[str, Any]]] = None
) -> RapidvoltBandList:
    text = QtWidgets.QTextEdit()
    text.setObjectName(RAPIDVOLT_BAND_LIST_KEY)
    text.hide()
    setattr(ui, RAPIDVOLT_BAND_LIST_KEY, text)

    grp = QtWidgets.QGroupBox("快速电压阶跃")
    grp.setStyleSheet(
        "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
        "padding-top: 8px; font-weight: bold; }"
    )
    box = QtWidgets.QVBoxLayout(grp)
    box.setContentsMargins(12, 20, 12, 12)
    table = RapidvoltBandList()
    rows = list(default_rows) if default_rows is not None else list(DEFAULT_RAPIDVOLT_BAND_ROWS)
    table.set_rows(rows)

    syncing = {"on": False}

    def _sync_slots() -> None:
        if syncing["on"]:
            return
        syncing["on"] = True
        sync_rapidvolt_rows_to_ui(ui, table.rows())
        text.setPlainText(table.toPlainText())
        syncing["on"] = False

    def _load_text() -> None:
        if syncing["on"]:
            return
        syncing["on"] = True
        table.setPlainText(text.toPlainText())
        sync_rapidvolt_rows_to_ui(ui, table.rows())
        syncing["on"] = False

    table.rows_changed.connect(_sync_slots)
    text.textChanged.connect(_load_text)
    _sync_slots()
    box.addWidget(table)
    layout.addWidget(grp, 1)
    setattr(ui, "rapidvoltBandList", table)
    return table
