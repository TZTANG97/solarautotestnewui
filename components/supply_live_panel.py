# -*- coding: utf-8 -*-
"""全界面通用的电源实测小窗。试验开始后停止向电源查询。"""
from __future__ import annotations

import threading
from typing import Any, Callable, Dict, List, Optional

from PyQt5 import QtCore, QtGui, QtWidgets

from utils.supply_live_read import format_measure, visible_supplies

_PANEL = None


class SupplyLivePanel(QtWidgets.QWidget):
    refreshed = QtCore.pyqtSignal(list, bool)

    def __init__(self, parent=None):
        super().__init__(parent, QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
        self.setObjectName("supplyLivePanel")
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("电源实测")
        self._drag = None
        self._paused = False
        self._busy = False
        self._last_rows: List[Dict[str, Any]] = []
        self._cards: Dict[str, QtWidgets.QFrame] = {}
        self._empty: Optional[QtWidgets.QLabel] = None
        self._shown_key = None
        self._reader: Optional[Callable[[], List[Dict[str, Any]]]] = None
        self._running: Optional[Callable[[], bool]] = None
        self._build()
        self.refreshed.connect(self._apply_rows)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh_now)

    def _build(self) -> None:
        self.setFixedWidth(280)
        self.setStyleSheet(
            "QWidget#supplyLivePanel {"
            "background:#1f2933; color:#f8fafc; border:1px solid #334155; border-radius:8px;"
            "}"
            "QLabel { color:#f8fafc; }"
        )
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)
        head = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("电源实测")
        title.setStyleSheet("font-weight:600;")
        self._btn_close = QtWidgets.QToolButton()
        self._btn_close.setText("×")
        self._btn_close.setAutoRaise(True)
        self._btn_close.clicked.connect(self.hide)
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self._btn_close)
        root.addLayout(head)
        self._hint = QtWidgets.QLabel("已连接且输出开启的电源")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet("color:#cbd5e1;")
        root.addWidget(self._hint)
        self._body = QtWidgets.QVBoxLayout()
        self._body.setSpacing(6)
        root.addLayout(self._body)
        self._show_empty("暂无输出开启的电源")
        self.adjustSize()

    def bind(
        self,
        reader: Callable[[], List[Dict[str, Any]]],
        running: Callable[[], bool],
    ) -> None:
        self._reader = reader
        self._running = running
        if not self._timer.isActive():
            self._timer.start()
        self.show()
        self.raise_()
        self.refresh_now()

    def refresh_now(self) -> None:
        paused = bool(self._running and self._running())
        was_paused = self._paused
        self._paused = paused
        if paused:
            hint = "试验中已暂停刷新。实时数据请看数据测量。"
            if self._hint.text() != hint:
                self._hint.setText(hint)
            if not was_paused:
                self._apply_rows(self._last_rows, True)
            return
        hint = "已连接且输出开启的电源"
        if self._hint.text() != hint:
            self._hint.setText(hint)
        if self._busy or self._reader is None:
            return
        self._busy = True

        def _work():
            rows: List[Dict[str, Any]] = []
            try:
                rows = list(self._reader() or [])
            except Exception:
                rows = []
            self.refreshed.emit(rows, False)

        threading.Thread(target=_work, name="supply-live-read", daemon=True).start()

    def _apply_rows(self, rows: List[Dict[str, Any]], paused: bool) -> None:
        self._busy = False
        if not paused:
            self._last_rows = list(rows or [])
        shown = visible_supplies(self._last_rows if paused else rows)
        names = [str(row.get("name") or "电源") for row in shown]
        key = (tuple(names), bool(paused), bool(shown))
        structure_changed = key != self._shown_key
        if structure_changed:
            self.setUpdatesEnabled(False)
        try:
            if not shown:
                self._clear_cards()
                self._show_empty(
                    "试验中保留上次读数" if paused and self._last_rows else "暂无输出开启的电源"
                )
            else:
                self._hide_empty()
                for name in list(self._cards):
                    if name not in names:
                        self._drop_card(name)
                for row in shown:
                    name = str(row.get("name") or "电源")
                    card = self._cards.get(name)
                    if card is None:
                        card = self._card(row, paused)
                        self._cards[name] = card
                        self._body.addWidget(card)
                    else:
                        self._fill_card(card, row, paused)
            self._shown_key = key
        finally:
            if structure_changed:
                self.setUpdatesEnabled(True)
                self.adjustSize()

    def _show_empty(self, text: str) -> None:
        if self._empty is None:
            self._empty = QtWidgets.QLabel(text)
            self._empty.setStyleSheet("color:#94a3b8;")
            self._body.addWidget(self._empty)
        elif self._empty.text() != text:
            self._empty.setText(text)
        self._empty.show()

    def _hide_empty(self) -> None:
        if self._empty is not None:
            self._empty.hide()

    def _clear_cards(self) -> None:
        for name in list(self._cards):
            self._drop_card(name)

    def _drop_card(self, name: str) -> None:
        card = self._cards.pop(name, None)
        if card is None:
            return
        self._body.removeWidget(card)
        card.setParent(None)
        card.deleteLater()

    def _card(self, row: Dict[str, Any], paused: bool) -> QtWidgets.QFrame:
        card = QtWidgets.QFrame()
        card.setStyleSheet("QFrame { background:#111827; border-radius:6px; }")
        lay = QtWidgets.QVBoxLayout(card)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(2)
        name = QtWidgets.QLabel(str(row.get("name") or "电源"))
        name.setObjectName("supplyName")
        name.setStyleSheet("font-weight:600;")
        lay.addWidget(name)
        for key in ("volt", "curr", "power", "freq", "note"):
            lab = QtWidgets.QLabel("")
            lab.setObjectName("supply_" + key)
            lab.setWordWrap(True)
            lay.addWidget(lab)
        self._fill_card(card, row, paused)
        return card

    def _fill_card(self, card: QtWidgets.QFrame, row: Dict[str, Any], paused: bool) -> None:
        name = card.findChild(QtWidgets.QLabel, "supplyName")
        if name is not None:
            title = str(row.get("name") or "电源")
            if name.text() != title:
                name.setText(title)
        values = {
            "volt": "",
            "curr": "",
            "power": "",
            "freq": "",
            "note": "",
        }
        if row.get("measure_ready"):
            values["volt"] = "电压  " + format_measure(row.get("volt"), "V")
            values["curr"] = "电流  " + format_measure(row.get("curr"), "A")
            values["power"] = "功率  " + format_measure(row.get("power"), "W")
            if row.get("kind") == "ac":
                values["freq"] = "频率  " + format_measure(row.get("freq"), "Hz")
        else:
            note = str(row.get("note") or "暂无实测")
            if paused:
                note = "试验中已暂停刷新"
            values["note"] = note
        for key, text in values.items():
            lab = card.findChild(QtWidgets.QLabel, "supply_" + key)
            if lab is None:
                continue
            if lab.text() != text:
                lab.setText(text)
            lab.setVisible(bool(text))
            if key == "note":
                lab.setStyleSheet("color:#fbbf24;")

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.LeftButton:
            self._drag = event.globalPos() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._drag is not None and event.buttons() & QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        self._drag = None
        super().mouseReleaseEvent(event)


def attach_supply_live_panel(main_window, reader, running) -> SupplyLivePanel:
    global _PANEL
    if _PANEL is None:
        _PANEL = SupplyLivePanel(main_window)
    geo = main_window.frameGeometry()
    _PANEL.move(max(20, geo.right() - 300), geo.top() + 80)
    _PANEL.bind(reader, running)
    return _PANEL
