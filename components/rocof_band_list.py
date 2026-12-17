# -*- coding: utf-8 -*-
"""ROCOF：扫频段分列表。跟过频/重连 list 同一套操作。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from PyQt5 import QtCore, QtWidgets

from utils.rocof_band_list import (
    DEFAULT_ROCOF_BAND_ROWS,
    ROCOF_BAND_LIST_KEY,
    dump_rocof_band_list,
    parse_rocof_band_list,
    sync_rocof_rows_to_ui,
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


class RocofBandList(QtWidgets.QWidget):
    rows_changed = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        tip = QtWidgets.QLabel(
            "每行一段 ROCOF：起点、终点、变化率 Hz/s、终点保持分开填，可添加、删除、改顺序。"
            "最多 6 段。下发按这张表写回隐藏卡片。扫频步间隔在「功率分析仪」页设置（不是仪器更新率）。"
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

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["启用", "起点 (Hz)", "终点 (Hz)", "变化率 (Hz/s)", "终点保持", "单位"]
        )
        self.table.setMinimumHeight(280)
        self.table.setStyleSheet(_TABLE_STYLE)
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

        self.btn_add.clicked.connect(self._on_add)
        self.btn_del.clicked.connect(self._on_del)
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down.clicked.connect(lambda: self._move(1))

    def toPlainText(self) -> str:
        return dump_rocof_band_list(self.rows())

    def setPlainText(self, text: str) -> None:
        self.set_rows(parse_rocof_band_list(text))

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
            start = self._text(r, 1)
            if not start and not self._text(r, 2) and not self._text(r, 3):
                continue
            out.append(
                {
                    "enabled": enabled,
                    "start": start or "50",
                    "end": self._text(r, 2) or start or "50",
                    "rate": self._text(r, 3) or "1",
                    "dwell": self._text(r, 4) or "2",
                    "unit": unit,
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
                {"enabled": True, "start": "", "end": "", "rate": "", "dwell": "2", "unit": "秒"},
                emit=False,
            )
        self.table.blockSignals(False)
        self.rows_changed.emit()

    def _text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text().strip() if item is not None else ""

    def _append(self, data: Optional[Dict[str, Any]] = None, *, emit: bool = True) -> None:
        d = data or {}
        r = self.table.rowCount()
        self.table.insertRow(r)

        cb = QtWidgets.QCheckBox()
        cb.setChecked(bool(d.get("enabled", True)))
        cb.stateChanged.connect(lambda *_: self.rows_changed.emit())
        wrap_cb = QtWidgets.QWidget()
        box_cb = QtWidgets.QHBoxLayout(wrap_cb)
        box_cb.setContentsMargins(8, 0, 0, 0)
        box_cb.addWidget(cb)
        box_cb.addStretch()
        wrap_cb._cb = cb  # type: ignore[attr-defined]
        self.table.setCellWidget(r, 0, wrap_cb)

        self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(str(d.get("start", "50"))))
        self.table.setItem(r, 2, QtWidgets.QTableWidgetItem(str(d.get("end", "52"))))
        self.table.setItem(r, 3, QtWidgets.QTableWidgetItem(str(d.get("rate", "2"))))
        self.table.setItem(r, 4, QtWidgets.QTableWidgetItem(str(d.get("dwell", "2"))))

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
        if self.table.rowCount() >= 6:
            return
        prev = self.rows()[-1] if self.rows() else {}
        self._append(
            {
                "enabled": True,
                "start": prev.get("start") or "50",
                "end": prev.get("end") or "52",
                "rate": prev.get("rate") or "1",
                "dwell": prev.get("dwell") or "2",
                "unit": prev.get("unit") or "秒",
            }
        )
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
                {"enabled": True, "start": "", "end": "", "rate": "", "dwell": "2", "unit": "秒"},
                emit=False,
            )
        self.rows_changed.emit()

    def _move(self, delta: int) -> None:
        row = self.table.currentRow()
        dest = row + delta
        if row < 0 or dest < 0 or dest >= self.table.rowCount():
            return
        full: List[Dict[str, Any]] = []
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
            full.append(
                {
                    "enabled": enabled,
                    "start": self._text(r, 1),
                    "end": self._text(r, 2),
                    "rate": self._text(r, 3),
                    "dwell": self._text(r, 4) or "2",
                    "unit": unit,
                }
            )
        full[row], full[dest] = full[dest], full[row]
        self.set_rows(full)
        self.table.setCurrentCell(dest, 1)


def install_rocof_band_list(ui, layout, *, default_rows: Optional[Sequence[Dict[str, Any]]] = None) -> RocofBandList:
    """主界面放表格。S3–S8 卡片隐藏，列表改动写回卡片与 JSON。"""
    text = QtWidgets.QTextEdit()
    text.setObjectName(ROCOF_BAND_LIST_KEY)
    text.hide()
    setattr(ui, ROCOF_BAND_LIST_KEY, text)

    grp = QtWidgets.QGroupBox("ROCOF 扫频段")
    grp.setStyleSheet(
        "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
        "padding-top: 8px; font-weight: bold; }"
    )
    box = QtWidgets.QVBoxLayout(grp)
    box.setContentsMargins(12, 20, 12, 12)
    table = RocofBandList()
    rows = list(default_rows) if default_rows is not None else list(DEFAULT_ROCOF_BAND_ROWS)
    table.set_rows(rows)

    syncing = {"on": False}

    def _sync_slots() -> None:
        if syncing["on"]:
            return
        syncing["on"] = True
        sync_rocof_rows_to_ui(ui, table.rows())
        text.setPlainText(table.toPlainText())
        syncing["on"] = False

    def _load_text() -> None:
        if syncing["on"]:
            return
        syncing["on"] = True
        table.setPlainText(text.toPlainText())
        # 交接/外部写 JSON（含 []）也必须清/写隐藏卡片，不能只改表。
        sync_rocof_rows_to_ui(ui, table.rows())
        syncing["on"] = False

    table.rows_changed.connect(_sync_slots)
    text.textChanged.connect(_load_text)
    _sync_slots()
    box.addWidget(table)
    layout.addWidget(grp, 1)
    setattr(ui, "rocofBandList", table)
    return table
