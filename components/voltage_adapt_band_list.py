# -*- coding: utf-8 -*-
"""电压适应性：过/欠压压带分列表。跟过频/重连 list 同一套操作。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from PyQt5 import QtCore, QtWidgets

from utils.voltage_adapt_band_list import join_voltage_adapt_bands, parse_voltage_adapt_bands

_UNITS = ("秒", "毫秒", "分钟")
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


class VoltageAdaptBandList(QtWidgets.QWidget):
    rows_changed = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        tip = QtWidgets.QLabel(
            "每行一段压带：起点、终点、驻留分开填，可添加、删除、改顺序。"
            "下发按这张表。扫压更新率在「功率分析仪」页设置。"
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

        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["起点 (V)", "终点 (V)", "驻留", "单位"])
        self.table.setMinimumHeight(280)
        self.table.setStyleSheet(_TABLE_STYLE)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(3, QtWidgets.QHeaderView.Fixed)
        self.table.setColumnWidth(3, 108)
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
        return join_voltage_adapt_bands(
            [(r["start"], r["end"], self._dwell_seconds(r["dwell"], r["unit"])) for r in self.rows()]
        )

    def setPlainText(self, text: str) -> None:
        parsed = parse_voltage_adapt_bands(text)
        rows = [{"start": a, "end": b, "dwell": c, "unit": "秒"} for a, b, c in parsed]
        self.set_rows(rows)

    def setText(self, text: str) -> None:
        self.setPlainText(text)

    def rows(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for r in range(self.table.rowCount()):
            unit_host = self.table.cellWidget(r, 3)
            unit = "秒"
            combo = getattr(unit_host, "_unit", None) if unit_host is not None else None
            if isinstance(combo, QtWidgets.QComboBox):
                unit = combo.currentText() or "秒"
            start = self._text(r, 0)
            if not start:
                continue
            out.append(
                {
                    "start": start,
                    "end": self._text(r, 1) or start,
                    "dwell": self._text(r, 2) or "30",
                    "unit": unit,
                }
            )
        return out

    def set_rows(self, rows: Optional[Sequence[Dict[str, Any]]]) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for row in rows or []:
            self._append(row, emit=False)
        if self.table.rowCount() == 0:
            self._append({"start": "", "end": "", "dwell": "30", "unit": "秒"}, emit=False)
        self.table.blockSignals(False)
        self.rows_changed.emit()

    def _text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text().strip() if item is not None else ""

    @staticmethod
    def _dwell_seconds(amount: str, unit: str) -> str:
        text = str(amount or "").strip() or "30"
        try:
            value = float(text)
        except ValueError:
            return text
        kind = str(unit or "秒").strip()
        seconds = value
        if kind in ("分钟", "min", "m"):
            seconds = value * 60.0
        elif kind in ("毫秒", "ms"):
            seconds = value / 1000.0
        if seconds == int(seconds):
            return str(int(seconds))
        return ("%.6f" % seconds).rstrip("0").rstrip(".")

    def _append(self, data: Optional[Dict[str, Any]] = None, *, emit: bool = True) -> None:
        d = data or {}
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QtWidgets.QTableWidgetItem(str(d.get("start", "230"))))
        self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(str(d.get("end", "253"))))
        self.table.setItem(r, 2, QtWidgets.QTableWidgetItem(str(d.get("dwell", "30"))))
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
        self.table.setCellWidget(r, 3, wrap)
        if emit:
            self.rows_changed.emit()

    def _on_add(self) -> None:
        prev = self.rows()[-1] if self.rows() else {}
        start = str(prev.get("end") or prev.get("start") or "230")
        end = str(prev.get("start") or "230")
        self._append(
            {
                "start": start,
                "end": end,
                "dwell": prev.get("dwell") or "30",
                "unit": prev.get("unit") or "秒",
            }
        )
        self.table.setCurrentCell(self.table.rowCount() - 1, 0)

    def _on_del(self) -> None:
        row = self.table.currentRow()
        if row < 0 and self.table.rowCount():
            row = self.table.rowCount() - 1
        if row < 0:
            return
        self.table.removeRow(row)
        if self.table.rowCount() == 0:
            self._append({"start": "", "end": "", "dwell": "30", "unit": "秒"}, emit=False)
        self.rows_changed.emit()

    def _move(self, delta: int) -> None:
        row = self.table.currentRow()
        dest = row + delta
        if row < 0 or dest < 0 or dest >= self.table.rowCount():
            return
        data = self.rows()
        # 空行占位时 rows() 可能短一截，按整表交换。
        full: List[Dict[str, Any]] = []
        for r in range(self.table.rowCount()):
            unit_host = self.table.cellWidget(r, 3)
            unit = "秒"
            combo = getattr(unit_host, "_unit", None) if unit_host is not None else None
            if isinstance(combo, QtWidgets.QComboBox):
                unit = combo.currentText() or "秒"
            full.append(
                {
                    "start": self._text(r, 0),
                    "end": self._text(r, 1),
                    "dwell": self._text(r, 2) or "30",
                    "unit": unit,
                }
            )
        full[row], full[dest] = full[dest], full[row]
        self.set_rows(full)
        self.table.setCurrentCell(dest, 0)


def install_voltage_adapt_band_list(
    ui,
    layout,
    *,
    side: str,
    title: str,
    default_text: str,
    default_rows: Sequence[Tuple[str, str, str]] = (),
) -> VoltageAdaptBandList:
    """主界面放表格。旧 textEdit_VoltageLadder_* 隐藏，只作下发串。"""
    text = QtWidgets.QTextEdit()
    text.setObjectName("textEdit_VoltageLadder_%s" % side)
    text.setPlainText(default_text)
    text.hide()
    setattr(ui, "textEdit_VoltageLadder_%s" % side, text)

    grp = QtWidgets.QGroupBox(title)
    grp.setStyleSheet(
        "QGroupBox { border: 1px solid #e2e8f0; border-radius: 6px; "
        "padding-top: 8px; font-weight: bold; }"
    )
    box = QtWidgets.QVBoxLayout(grp)
    box.setContentsMargins(12, 20, 12, 12)
    table = VoltageAdaptBandList()
    if default_text.strip():
        table.setPlainText(default_text)
    elif default_rows:
        table.set_rows(
            [{"start": a, "end": b, "dwell": c, "unit": "秒"} for a, b, c in default_rows]
        )
    else:
        table.set_rows([])

    syncing = {"on": False}

    def _sync_text() -> None:
        if syncing["on"]:
            return
        syncing["on"] = True
        text.setPlainText(table.toPlainText())
        syncing["on"] = False

    def _load_text() -> None:
        if syncing["on"]:
            return
        syncing["on"] = True
        table.setPlainText(text.toPlainText())
        syncing["on"] = False

    table.rows_changed.connect(_sync_text)
    text.textChanged.connect(_load_text)
    _sync_text()
    box.addWidget(table)
    layout.addWidget(grp, 1)
    setattr(ui, "voltageAdaptBandList_%s" % side, table)
    return table
