# -*- coding: utf-8 -*-
"""电压 Un% + 功率 Pn% 同行一张表（替代左右两张阶梯表）。"""

from __future__ import annotations

import re
from typing import Optional

from PyQt5 import QtCore, QtGui, QtWidgets

_ROW_H = 30
_TOOLBAR_H = 36
_HDR_H = 28


def _split_segments(raw: str) -> list:
    return [part.strip() for part in re.split(r"[,，\s]+", str(raw or "")) if part.strip()]


class _CsvColumnProxy(QtWidgets.QWidget):
    """兼容 QTextEdit / CommaSegmentEdit：toPlainText / setText / setObjectName。

    做成隐藏 QWidget，便于 iot_widget_export / handoff 按控件采集。
    """

    textChanged = QtCore.pyqtSignal()

    def __init__(self, owner: "VoltagePowerLadderEdit", kind: str):
        super().__init__(owner)
        self._owner = owner
        self._kind = kind  # "voltage" | "power" | "dwell"
        self.setMaximumSize(0, 0)
        self.hide()

    def toPlainText(self) -> str:
        return self._owner.csv_for(self._kind)

    def setText(self, text: str) -> None:
        self.setPlainText(text)

    def setPlainText(self, text: str) -> None:
        self._owner.set_csv(self._kind, text)

    def setPlaceholderText(self, text: str) -> None:
        self._owner.set_placeholder(self._kind, text)


class VoltagePowerLadderEdit(QtWidgets.QWidget):
    """
    一表：# | 电压 Un% | 功率 Pn% | 可选等待。
    对外仍暴露 .voltage / .power / .dwell（逗号串 API），供 Send / 存盘沿用。
    """

    changed = QtCore.pyqtSignal()

    def __init__(
        self,
        parent=None,
        *,
        default_power: str = "100",
        default_dwell: str = "1",
        with_dwell: bool = False,
        visible_rows: int = 14,
        voltage_header: str = "电压 Un%",
        power_header: str = "功率 Pn%",
        dwell_header: str = "等待",
    ):
        super().__init__(parent)
        self._default_power = str(default_power or "100").strip() or "100"
        self._default_dwell = str(default_dwell or "1").strip() or "1"
        self._with_dwell = bool(with_dwell)
        self._visible_rows = max(6, int(visible_rows))
        self._block = False
        self._ph_voltage = "Un%"
        self._ph_power = "开测功率%"
        self._ph_dwell = "留空用默认等待"
        self.setMinimumWidth(520 if self._with_dwell else 420)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        cols = 4 if self._with_dwell else 3
        headers = ["#", f"{voltage_header} (%)", f"{power_header} (%)"]
        if self._with_dwell:
            headers.append(dwell_header)
        self._table = QtWidgets.QTableWidget(0, cols)
        self._table.setObjectName("voltagePowerLadderTable")
        self._table.setHorizontalHeaderLabels(headers)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self._table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(True)
        self._table.setWordWrap(False)
        hdr = self._table.horizontalHeader()
        hdr.setStretchLastSection(True)
        hdr.setSectionResizeMode(0, QtWidgets.QHeaderView.Fixed)
        for col in range(1, cols):
            hdr.setSectionResizeMode(col, QtWidgets.QHeaderView.Stretch)
        self._table.setColumnWidth(0, 44)
        self._table.verticalHeader().setDefaultSectionSize(_ROW_H)
        self._table.setStyleSheet(
            "QTableWidget { border: 1px solid #cbd5e1; border-radius: 4px; "
            "background: #ffffff; gridline-color: #e2e8f0; font-size: 13px; }"
            "QHeaderView::section { background: #f8fafc; color: #334155; "
            "border: none; border-bottom: 1px solid #e2e8f0; border-right: 1px solid #e2e8f0; "
            "padding: 5px 8px; font-weight: 600; font-size: 12px; }"
            "QTableWidget::item:selected { background: #e0e7ff; color: #1e293b; }"
        )
        self._table.itemChanged.connect(self._on_item_changed)
        root.addWidget(self._table, 1)

        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(6)
        self._btn_add = QtWidgets.QPushButton("添加")
        self._btn_add.setCursor(QtCore.Qt.PointingHandCursor)
        self._btn_add.clicked.connect(self._add_row)
        self._btn_del = QtWidgets.QPushButton("删除选中")
        self._btn_del.setCursor(QtCore.Qt.PointingHandCursor)
        self._btn_del.clicked.connect(self._remove_selected)
        self._btn_fill = QtWidgets.QPushButton("功率填默认")
        self._btn_fill.setToolTip(f"把空功率或全部功率填成开测默认 {self._default_power}%")
        self._btn_fill.setCursor(QtCore.Qt.PointingHandCursor)
        self._btn_fill.clicked.connect(self._fill_default_power)
        self._btn_paste = QtWidgets.QPushButton("粘贴电压")
        self._btn_paste.setToolTip("粘贴逗号分隔电压 list；功率自动填开测默认值")
        self._btn_paste.setCursor(QtCore.Qt.PointingHandCursor)
        self._btn_paste.clicked.connect(self._paste_voltage)
        buttons = [self._btn_add, self._btn_del, self._btn_fill, self._btn_paste]
        self._btn_fill_dwell = None
        if self._with_dwell:
            self._btn_fill_dwell = QtWidgets.QPushButton("等待填默认")
            self._btn_fill_dwell.setToolTip("把每一行等待填成上方的默认等待")
            self._btn_fill_dwell.setCursor(QtCore.Qt.PointingHandCursor)
            self._btn_fill_dwell.clicked.connect(self._fill_default_dwell)
            buttons.append(self._btn_fill_dwell)
        for btn in buttons:
            btn.setFixedHeight(28)
            btn.setStyleSheet(
                "QPushButton { background: #fff; color: #0f172a; border: 1px solid #cbd5e1; "
                "border-radius: 4px; font-size: 12px; padding: 0 10px; }"
                "QPushButton:hover { background: #f1f5f9; }"
            )
        self._count = QtWidgets.QLabel("0 点")
        self._count.setStyleSheet("color: #64748b; font-size: 12px;")
        for btn in buttons:
            bar.addWidget(btn)
        bar.addStretch(1)
        bar.addWidget(self._count)
        root.addLayout(bar)

        if self._with_dwell:
            tip_text = (
                f"同一行：电压 + 对应功率 + 该段等待。功率默认 {self._default_power}%（开测功率），可按行改；"
                "等待留空则用上方默认等待，单位跟上方单位。"
            )
        else:
            tip_text = (
                f"同一行：电压 + 对应功率。功率默认 {self._default_power}%（开测功率），可按行改；"
                "留空也按开测功率。"
            )
        tip = QtWidgets.QLabel(tip_text)
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#64748b;font-size:11px;")
        root.addWidget(tip)

        self.voltage = _CsvColumnProxy(self, "voltage")
        self.power = _CsvColumnProxy(self, "power")
        self.dwell = _CsvColumnProxy(self, "dwell")
        first = ("100", self._default_power, self._default_dwell) if self._with_dwell else ("100", self._default_power)
        self.set_pairs([first])

    def _power_col(self) -> int:
        return 2

    def _dwell_col(self) -> int:
        return 3

    def set_default_power(self, pct: str) -> None:
        self._default_power = str(pct or "100").strip() or "100"
        self._btn_fill.setToolTip(f"把空功率或全部功率填成开测默认 {self._default_power}%")

    def set_default_dwell(self, value: str, *, refill_matching: Optional[str] = None) -> None:
        """更新默认等待。refill_matching 有值时，把仍等于旧默认的行改成新默认。"""
        new_default = str(value or "").strip() or "1"
        old = str(refill_matching).strip() if refill_matching is not None else ""
        self._default_dwell = new_default
        if not self._with_dwell or refill_matching is None:
            return
        self._block = True
        try:
            for row in range(self._table.rowCount()):
                item = self._table.item(row, self._dwell_col())
                text = (item.text() if item else "").strip()
                if text == "" or text == old:
                    if item is None:
                        item = QtWidgets.QTableWidgetItem(new_default)
                        self._table.setItem(row, self._dwell_col(), item)
                    else:
                        item.setText(new_default)
            self._refresh_meta()
        finally:
            self._block = False
        self.dwell.textChanged.emit()
        self.changed.emit()

    def set_placeholder(self, kind: str, text: str) -> None:
        if kind == "voltage":
            self._ph_voltage = str(text or "")
        elif kind == "dwell":
            self._ph_dwell = str(text or "")
        else:
            self._ph_power = str(text or "")

    def _cell(self, row: int, col: int) -> str:
        item = self._table.item(row, col)
        return (item.text() if item else "").strip()

    def csv_for(self, kind: str) -> str:
        parts = []
        for row in range(self._table.rowCount()):
            v_text = self._cell(row, 1)
            if kind == "voltage":
                if v_text:
                    parts.append(v_text)
                continue
            if not v_text:
                continue
            if kind == "power":
                text = self._cell(row, self._power_col())
                parts.append(text if text else self._default_power)
            elif kind == "dwell" and self._with_dwell:
                text = self._cell(row, self._dwell_col())
                parts.append(text if text else self._default_dwell)
        return ",".join(parts)

    def _current_dwells(self) -> list:
        if not self._with_dwell:
            return []
        return _split_segments(self.csv_for("dwell"))

    def set_csv(self, kind: str, text: str) -> None:
        parts = _split_segments(text)
        if kind == "voltage":
            powers = _split_segments(self.csv_for("power"))
            dwells = self._current_dwells()
            if len(powers) == 1 and len(parts) > 1:
                powers = [powers[0]] * len(parts)
            while len(powers) < len(parts):
                powers.append(self._default_power)
            if self._with_dwell:
                if len(dwells) == 1 and len(parts) > 1:
                    dwells = [dwells[0]] * len(parts)
                while len(dwells) < len(parts):
                    dwells.append(self._default_dwell)
            rows = []
            for i in range(len(parts)):
                if self._with_dwell:
                    rows.append((parts[i], powers[i], dwells[i] if i < len(dwells) else self._default_dwell))
                else:
                    rows.append((parts[i], powers[i] if i < len(powers) else self._default_power))
            self.set_pairs(rows or [self._blank_row()])
            return
        if kind == "dwell":
            if not self._with_dwell:
                return
            voltages = _split_segments(self.csv_for("voltage"))
            powers = _split_segments(self.csv_for("power"))
            if not voltages and not parts:
                self.set_pairs([self._blank_row()])
                return
            if not voltages:
                voltages = [""] * max(1, len(parts))
            if len(parts) == 1 and len(voltages) > 1:
                parts = [parts[0]] * len(voltages)
            while len(parts) < len(voltages):
                parts.append(self._default_dwell)
            while len(powers) < len(voltages):
                powers.append(self._default_power)
            rows = [
                (
                    voltages[i],
                    powers[i] if i < len(powers) else self._default_power,
                    parts[i] if i < len(parts) else self._default_dwell,
                )
                for i in range(len(voltages))
            ]
            self.set_pairs(rows)
            return
        # power only
        voltages = _split_segments(self.csv_for("voltage"))
        dwells = self._current_dwells()
        if not voltages and not parts:
            self.set_pairs([self._blank_row()])
            return
        if not voltages:
            voltages = [""] * max(1, len(parts))
        if len(parts) == 1 and len(voltages) > 1:
            parts = [parts[0]] * len(voltages)
        while len(parts) < len(voltages):
            parts.append(self._default_power)
        rows = []
        for i in range(len(voltages)):
            power = parts[i] if i < len(parts) else self._default_power
            if self._with_dwell:
                dwell = dwells[i] if i < len(dwells) else self._default_dwell
                rows.append((voltages[i], power, dwell))
            else:
                rows.append((voltages[i], power))
        self.set_pairs(rows)

    def _blank_row(self):
        if self._with_dwell:
            return ("", self._default_power, self._default_dwell)
        return ("", self._default_power)

    def set_pairs(self, pairs) -> None:
        self._block = True
        try:
            self._table.setRowCount(0)
            if not pairs:
                pairs = [self._blank_row()]
            for item in pairs:
                volt = item[0] if len(item) > 0 else ""
                pwr = item[1] if len(item) > 1 else self._default_power
                dwell = item[2] if len(item) > 2 else self._default_dwell
                self._append_row(str(volt or ""), str(pwr or self._default_power), str(dwell or self._default_dwell))
            self._refresh_meta()
        finally:
            self._block = False
        self.voltage.textChanged.emit()
        self.power.textChanged.emit()
        self.dwell.textChanged.emit()
        self.changed.emit()

    def _append_row(self, voltage: str = "", power: str = "", dwell: str = "") -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        index = QtWidgets.QTableWidgetItem(str(row + 1))
        index.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
        index.setTextAlignment(QtCore.Qt.AlignCenter)
        index.setForeground(QtGui.QBrush(QtGui.QColor("#64748b")))
        self._table.setItem(row, 0, index)
        cells = [
            (1, voltage, self._ph_voltage),
            (2, power if str(power).strip() else self._default_power, self._ph_power),
        ]
        if self._with_dwell:
            cells.append((3, dwell if str(dwell).strip() else self._default_dwell, self._ph_dwell))
        for col, value, ph in cells:
            cell = QtWidgets.QTableWidgetItem(str(value))
            cell.setFlags(
                QtCore.Qt.ItemIsEnabled
                | QtCore.Qt.ItemIsSelectable
                | QtCore.Qt.ItemIsEditable
            )
            if ph:
                cell.setToolTip(ph)
            self._table.setItem(row, col, cell)

    def _renumber(self) -> None:
        for row in range(self._table.rowCount()):
            item = self._table.item(row, 0)
            if item is None:
                item = QtWidgets.QTableWidgetItem()
                item.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
                item.setTextAlignment(QtCore.Qt.AlignCenter)
                item.setForeground(QtGui.QBrush(QtGui.QColor("#64748b")))
                self._table.setItem(row, 0, item)
            item.setText(str(row + 1))

    def _refresh_meta(self) -> None:
        filled = len(_split_segments(self.csv_for("voltage")))
        total = self._table.rowCount()
        self._count.setText(f"{filled} 点" if filled == total else f"{filled}/{total} 点")
        rows = max(4, min(8, max(total, 1)))
        height = _HDR_H + rows * _ROW_H + 6
        self._table.setMinimumHeight(height)
        self._table.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding
        )
        self.setMinimumHeight(height + _TOOLBAR_H + 28)

    def _emit_changed(self) -> None:
        self.voltage.textChanged.emit()
        self.power.textChanged.emit()
        self.dwell.textChanged.emit()
        self.changed.emit()

    def _on_item_changed(self, _item) -> None:
        if self._block:
            return
        self._refresh_meta()
        self._emit_changed()

    def _add_row(self) -> None:
        self._block = True
        try:
            self._append_row("", self._default_power, self._default_dwell)
            self._renumber()
            self._refresh_meta()
        finally:
            self._block = False
        last = self._table.rowCount() - 1
        self._table.setCurrentCell(last, 1)
        self._table.editItem(self._table.item(last, 1))
        self._emit_changed()

    def _remove_selected(self) -> None:
        rows = sorted({index.row() for index in self._table.selectedIndexes()}, reverse=True)
        if not rows:
            current = self._table.currentRow()
            if current >= 0:
                rows = [current]
        if not rows:
            return
        self._block = True
        try:
            for row in rows:
                self._table.removeRow(row)
            if self._table.rowCount() == 0:
                self._append_row("", self._default_power, self._default_dwell)
            self._renumber()
            self._refresh_meta()
        finally:
            self._block = False
        self._emit_changed()

    def _fill_default_power(self) -> None:
        self._block = True
        try:
            for row in range(self._table.rowCount()):
                item = self._table.item(row, 2)
                if item is None:
                    item = QtWidgets.QTableWidgetItem(self._default_power)
                    self._table.setItem(row, 2, item)
                else:
                    item.setText(self._default_power)
            self._refresh_meta()
        finally:
            self._block = False
        self.power.textChanged.emit()
        self.changed.emit()

    def _fill_default_dwell(self) -> None:
        if not self._with_dwell:
            return
        self._block = True
        try:
            for row in range(self._table.rowCount()):
                item = self._table.item(row, 3)
                if item is None:
                    item = QtWidgets.QTableWidgetItem(self._default_dwell)
                    self._table.setItem(row, 3, item)
                else:
                    item.setText(self._default_dwell)
            self._refresh_meta()
        finally:
            self._block = False
        self.dwell.textChanged.emit()
        self.changed.emit()

    def _paste_voltage(self) -> None:
        text = QtWidgets.QApplication.clipboard().text()
        parts = _split_segments(text)
        if not parts:
            return
        self.set_csv("voltage", ",".join(parts))
