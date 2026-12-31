# -*- coding: utf-8 -*-
"""设备管理里的实时测量页：勾选通道，看数字和曲线。不写文件。"""
from __future__ import annotations

import threading
import time
from typing import Dict, List, Tuple

from PyQt5 import QtCore, QtGui, QtWidgets

from components import ui_theme as theme
from utils.live_measure_chart import (
    format_clock,
    format_tick,
    group_series,
    indices_between,
    range_stats,
    series_color,
    short_label,
    y_range,
)
from utils.live_measure_read import (
    DEW_LIVE_GROUPS,
    append_history,
    filter_wt_sample,
    read_dewetron_item_names,
    read_snapshot,
    read_wt_checks,
)

PAGE_INDEX = 13

# 和功率分析仪 WT3000 测量勾选同一套。量程、F01–F20 不是实时数值，不放进来。
_WT_GROUPS = (
    (
        "元素",
        (
            ("checkBox_SetElement1", "Element1", True),
            ("checkBox_SetElement2", "Element2", False),
            ("checkBox_SetElement3", "Element3", False),
            ("checkBox_SetElement4", "Element4", False),
            ("checkBox_SetElement5", "Element5（1800/1806）", False),
            ("checkBox_SetElement6", "Element6（1800/1806）", False),
            ("checkBox_SetSigma", "Σ", True),
        ),
    ),
    (
        "基本量",
        (
            ("checkBox_SetU", "U", True),
            ("checkBox_SetI", "I", True),
            ("checkBox_SetCfU", "CfU", False),
            ("checkBox_SetCfI", "CfI", False),
            ("checkBox_SetUppeak", "Uppeak", False),
            ("checkBox_SetUmpeak", "Umpeak", False),
            ("checkBox_SetIppeak", "Ippeak", False),
            ("checkBox_SetImpeak", "Impeak", False),
            ("checkBox_SetP", "P", True),
            ("checkBox_SetS", "S", False),
            ("checkBox_SetQ", "Q", False),
            ("checkBox_SetLambda", "λ", True),
            ("checkBox_SetPhi", "φ", False),
            ("checkBox_SetPc", "Pc", False),
            ("checkBox_SetFreqU", "FreqU", True),
            ("checkBox_SetFreqI", "FreqI", False),
        ),
    ),
    (
        "功率 / 电能",
        (
            ("checkBox_SetTime", "Time", False),
            ("checkBox_SetWP", "WP", False),
            ("checkBox_SetWPPlus", "WP+", False),
            ("checkBox_SetWPMinus", "WP-", False),
            ("checkBox_Setq", "q", False),
            ("checkBox_SetqPlus", "q+", False),
            ("checkBox_SetqMinus", "q-", False),
            ("checkBox_SetWS", "WS", False),
            ("checkBox_SetWQ", "WQ", False),
            ("checkBox_SetEta1", "η1", False),
            ("checkBox_SetEta2", "η2", False),
            ("checkBox_SetEta3", "η3", False),
            ("checkBox_SetEta4", "η4", False),
        ),
    ),
    (
        "谐波",
        (
            ("checkBox_SetUk", "Uk", False),
            ("checkBox_SetIk", "Ik", False),
            ("checkBox_SetPk", "Pk", False),
            ("checkBox_SetSk", "Sk", False),
            ("checkBox_SetQk", "Qk", False),
            ("checkBox_SetPFk", "PFk", False),
        ),
    ),
    (
        "THD / 相位差",
        (
            ("checkBox_SetUthd", "Uthd", False),
            ("checkBox_SetIthd", "Ithd", False),
            ("checkBox_SetPthd", "Pthd", False),
            ("checkBox_SetUthf", "Uthf", False),
            ("checkBox_SetIthf", "Ithf", False),
            ("checkBox_SetUtif", "Utif", False),
            ("checkBox_SetItif", "Itif", False),
            ("checkBox_Sethvf", "HVF", False),
            ("checkBox_Sethcf", "HCF", False),
            ("checkBox_SetPhiUi_Uj", "φUi-Uj", False),
            ("checkBox_SetPhiUi_Uk", "φUi-Uk", False),
            ("checkBox_SetPhiUi_Ii", "φUi-Ii", False),
        ),
    ),
    (
        "基波（WT5000）",
        (
            ("checkBox_SetUfnd", "Ufnd", False),
            ("checkBox_SetIfnd", "Ifnd", False),
            ("checkBox_SetPfnd", "Pfnd", False),
            ("checkBox_SetLambdafnd", "λfnd", False),
        ),
    ),
)


_CHIP_QSS = f"""
QCheckBox {{
    color: {theme.INK};
    background: {theme.BG};
    border: 1px solid {theme.LINE};
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 12px;
    spacing: 0;
}}
QCheckBox:hover {{
    border-color: {theme.ACCENT};
    background: {theme.PANEL};
}}
QCheckBox:checked {{
    color: {theme.ACCENT_PRESSED};
    background: {theme.ACCENT_SOFT};
    border: 1px solid {theme.ACCENT};
    font-weight: 700;
}}
QCheckBox::indicator {{
    width: 0px;
    height: 0px;
    border: none;
}}
"""


class _ValueTile(QtWidgets.QFrame):
    """数字块：左侧色条 + 短名 + 大数字。"""

    def __init__(self, name: str, color: str, parent=None):
        super().__init__(parent)
        self.setObjectName("liveValueTile")
        self.setMinimumHeight(theme.px(56))
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        self.setStyleSheet(
            f"""
            QFrame#liveValueTile {{
                background: {theme.PANEL};
                border: 1px solid {theme.LINE};
                border-radius: {theme.px(10)}px;
            }}
            """
        )
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 10, 0)
        layout.setSpacing(10)
        bar = QtWidgets.QFrame()
        bar.setFixedWidth(4)
        bar.setStyleSheet(
            f"background: {color}; border-top-left-radius: 10px; border-bottom-left-radius: 10px;"
        )
        layout.addWidget(bar)
        text = QtWidgets.QVBoxLayout()
        text.setContentsMargins(0, 8, 0, 8)
        text.setSpacing(0)
        title = QtWidgets.QLabel(short_label(name))
        title.setMinimumHeight(theme.px(14))
        title.setStyleSheet(
            f"font-size: 11px; color: {theme.MUTED}; background: transparent;"
        )
        text.addWidget(title)
        self.value = QtWidgets.QLabel("--")
        self.value.setMinimumHeight(theme.px(24))
        self.value.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {theme.INK}; background: transparent;"
        )
        text.addWidget(self.value)
        layout.addLayout(text, 1)


class _TrendChart(QtWidgets.QWidget):
    """按量纲分栏画曲线。按住拖动可选一段时间，交给页面算平均。"""

    rangeChanged = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._series: Dict[str, List[float]] = {}
        self._color_of: Dict[str, str] = {}
        self._times: List[float] = []
        self._select: Tuple[float, float] | None = None
        self._drag_from: int | None = None
        self._drag_to: int | None = None
        self._axis = (0.0, 1.0, 0)
        self.setMinimumHeight(theme.px(280))
        self.setMouseTracking(False)
        self.setStyleSheet(
            f"background: #ffffff; border: 1px solid {theme.LINE}; border-radius: 8px;"
        )

    def series_names(self) -> List[str]:
        return [name for name, values in self._series.items() if values]

    def selection(self) -> Tuple[float, float] | None:
        return self._select

    def clear_selection(self) -> None:
        self._select = None
        self._drag_from = None
        self._drag_to = None
        self.update()

    def set_series(
        self,
        series: Dict[str, List[float]],
        colors: Dict[str, str] | None = None,
        times: List[float] | None = None,
    ) -> None:
        self._series = dict(series or {})
        self._color_of = dict(colors or {})
        self._times = list(times or [])
        if not self._series:
            self._select = None
        self.update()

    def _time_at(self, x: float) -> float | None:
        left, width, count = self._axis
        times = self._times
        if count <= 0 or not times or width <= 0:
            return None
        if count == 1:
            return float(times[0])
        frac = min(1.0, max(0.0, (float(x) - left) / width))
        pos = frac * (count - 1)
        index = min(int(pos), count - 2)
        blend = pos - index
        return float(times[index]) * (1.0 - blend) + float(times[index + 1]) * blend

    def _x_at_time(self, stamp: float) -> float:
        left, width, count = self._axis
        times = self._times
        if count <= 1 or not times:
            return left
        if stamp <= times[0]:
            return left
        if stamp >= times[-1]:
            return left + width
        low = 0
        high = len(times) - 1
        while low + 1 < high:
            mid = (low + high) // 2
            if times[mid] <= stamp:
                low = mid
            else:
                high = mid
        span = float(times[high] - times[low]) or 1.0
        frac = low + (float(stamp) - float(times[low])) / span
        return left + (frac / (count - 1)) * width

    def paintEvent(self, event):  # noqa: N802
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.fillRect(self.rect(), QtGui.QColor("#ffffff"))
        names = [name for name, values in self._series.items() if values]
        if not names:
            painter.setPen(QtGui.QColor(theme.MUTED))
            painter.drawText(self.rect(), QtCore.Qt.AlignCenter, "开始查看后，曲线显示在这里")
            painter.end()
            return

        groups = group_series(names)
        margin = 10
        font = painter.font()
        font.setPointSize(8)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        legend_x = margin
        legend_rows = 1
        for name in names:
            text_w = metrics.horizontalAdvance(short_label(name)) + 18
            if legend_x + text_w > self.width() - margin and legend_x > margin:
                legend_rows += 1
                legend_x = margin
            legend_x += text_w + 10
        legend_h = 16 * min(legend_rows, 3)
        time_h = 16
        gap = 8
        plot_top = margin
        plot_bottom = self.height() - margin - legend_h - time_h
        usable = max(plot_bottom - plot_top - gap * (len(groups) - 1), 40)
        pane_h = usable / max(len(groups), 1)
        left = margin + 52
        right = self.width() - margin - 8
        width = max(right - left, 20)
        count = max(len(self._series.get(name, [])) for name in names)
        self._axis = (left, width, count)

        band = None
        if self._drag_from is not None and self._drag_to is not None:
            band = (min(self._drag_from, self._drag_to), max(self._drag_from, self._drag_to))
        elif self._select is not None and self._times:
            band = (self._x_at_time(self._select[0]), self._x_at_time(self._select[1]))

        for pane_index, (title, group_names) in enumerate(groups):
            top = plot_top + pane_index * (pane_h + gap)
            title_h = 14
            pane = QtCore.QRectF(left, top + title_h, width, max(pane_h - title_h - 2, 16))
            painter.fillRect(
                QtCore.QRectF(margin, top, self.width() - 2 * margin, pane_h),
                QtGui.QColor("#f8fafc" if pane_index % 2 else "#ffffff"),
            )
            if band is not None:
                painter.fillRect(
                    QtCore.QRectF(
                        band[0],
                        pane.top(),
                        max(band[1] - band[0], 1),
                        pane.height(),
                    ),
                    QtGui.QColor(37, 99, 235, 48),
                )
            painter.setPen(QtGui.QColor(theme.MUTED))
            font = painter.font()
            font.setPointSize(8)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(
                QtCore.QRectF(left, top, width, title_h),
                QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
                title,
            )

            count = max(len(self._series.get(name, [])) for name in group_names)
            # 同组量程接近用共用轴；P/Q 差太多时各曲线自缩放（看趋势）
            ranges = {name: y_range(self._series.get(name) or []) for name in group_names}
            spans = [max(high - low, 1e-12) for low, high in ranges.values()]
            mags = [max(abs(low), abs(high), 1e-12) for low, high in ranges.values()]
            # 量级差大（如 P≈5k 与 Q≈100）也各自缩放，不只看波动幅度
            shared = (max(spans) / min(spans) < 8.0) and (max(mags) / min(mags) < 8.0)
            if shared:
                all_vals = [
                    value
                    for name in group_names
                    for value in self._series.get(name, [])
                    if value == value
                ]
                shared_low, shared_high = y_range(all_vals)
            else:
                shared_low = shared_high = 0.0

            painter.setPen(QtGui.QPen(QtGui.QColor("#e2e8f0"), 1))
            for frac in (0.0, 0.5, 1.0):
                y = pane.bottom() - frac * pane.height()
                painter.drawLine(QtCore.QPointF(pane.left(), y), QtCore.QPointF(pane.right(), y))
            font.setBold(False)
            painter.setFont(font)
            painter.setPen(QtGui.QColor(theme.MUTED))
            if shared:
                painter.drawText(
                    QtCore.QRectF(margin, pane.top(), 48, 14),
                    QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
                    format_tick(shared_high),
                )
                painter.drawText(
                    QtCore.QRectF(margin, pane.bottom() - 14, 48, 14),
                    QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
                    format_tick(shared_low),
                )
            else:
                painter.drawText(
                    QtCore.QRectF(margin, pane.top() + pane.height() / 2 - 7, 42, 14),
                    QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
                    "自缩",
                )

            for name in group_names:
                values = self._series.get(name) or []
                low, high = (shared_low, shared_high) if shared else ranges[name]
                span = high - low if high != low else 1.0
                path = QtGui.QPainterPath()
                started = False
                for step, value in enumerate(values):
                    if value != value:
                        started = False
                        continue
                    x = pane.left() + (step / max(count - 1, 1)) * pane.width()
                    y = pane.bottom() - ((value - low) / span) * pane.height()
                    if not started:
                        path.moveTo(x, y)
                        started = True
                    else:
                        path.lineTo(x, y)
                color = self._color_of.get(name) or series_color(names.index(name))
                pen = QtGui.QPen(QtGui.QColor(color))
                pen.setWidth(2)
                painter.setPen(pen)
                painter.drawPath(path)

        if self._times:
            painter.setPen(QtGui.QColor(theme.MUTED))
            font = painter.font()
            font.setPointSize(8)
            font.setBold(False)
            painter.setFont(font)
            clock_y = plot_bottom + 1
            painter.drawText(
                QtCore.QRectF(left, clock_y, 88, 14),
                QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
                format_clock(self._times[0]),
            )
            painter.drawText(
                QtCore.QRectF(left + width / 2 - 44, clock_y, 88, 14),
                QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter,
                format_clock(self._times[len(self._times) // 2]),
            )
            painter.drawText(
                QtCore.QRectF(left + width - 88, clock_y, 88, 14),
                QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
                format_clock(self._times[-1]),
            )

        # 底部图例：色块 + 短名，放不下就换行，最多三行
        font = painter.font()
        font.setPointSize(8)
        font.setBold(False)
        painter.setFont(font)
        x = margin
        row = 0
        legend_top = self.height() - legend_h
        for name in names:
            if row >= 3:
                break
            label = short_label(name)
            color = self._color_of.get(name) or series_color(names.index(name))
            text_w = painter.fontMetrics().horizontalAdvance(label) + 18
            if x + text_w > self.width() - margin and x > margin:
                row += 1
                x = margin
                if row >= 3:
                    break
            legend_y = legend_top + row * 16
            painter.fillRect(QtCore.QRectF(x, legend_y + 4, 8, 8), QtGui.QColor(color))
            painter.setPen(QtGui.QColor(theme.INK))
            painter.drawText(x + 11, legend_y + 12, label)
            x += text_w + 10
        painter.end()

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == QtCore.Qt.LeftButton and self.series_names():
            self._drag_from = int(event.x())
            self._drag_to = int(event.x())
            self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag_from is not None:
            self._drag_to = int(event.x())
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._drag_from is not None and event.button() == QtCore.Qt.LeftButton:
            start = self._time_at(self._drag_from)
            end = self._time_at(float(event.x()))
            if start is None or end is None or abs(int(event.x()) - self._drag_from) < 6:
                self._select = None
            else:
                self._select = (min(start, end), max(start, end))
            self._drag_from = None
            self._drag_to = None
            self.update()
            self.rangeChanged.emit()
        super().mouseReleaseEvent(event)


class LiveMeasurePage(QtWidgets.QWidget):
    """勾选测量项，看实时数字和曲线。"""

    _sample_ready = QtCore.pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("liveMeasurePage")
        self.setStyleSheet(theme.PAGE_STYLE)
        self._boxes: Dict[str, QtWidgets.QCheckBox] = {}
        self._tiles: Dict[str, _ValueTile] = {}
        self._history: Dict[str, List[float]] = {}
        self._times: List[float] = []
        self._color_of: Dict[str, str] = {}
        self._polling = False
        self._worker: threading.Thread | None = None
        self._kind = "wt"
        self._sample_ready.connect(self._apply_sample)

        self._chip_grids: List[QtWidgets.QGridLayout] = []
        self._group_cards: List[QtWidgets.QFrame] = []
        self._current_grid: QtWidgets.QGridLayout | None = None
        self._chip_row = 0
        self._chip_col = 0

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 12)
        root.setSpacing(10)

        header = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("数据测量")
        title.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {theme.INK}; background: transparent;"
        )
        header.addWidget(title)
        header.addStretch(1)
        seg = QtWidgets.QFrame()
        seg.setObjectName("liveSeg")
        seg.setStyleSheet(
            f"""
            QFrame#liveSeg {{
                background: {theme.NEUTRAL};
                border-radius: 10px;
            }}
            QRadioButton {{
                color: {theme.MUTED};
                background: transparent;
                border: none;
                border-radius: 8px;
                padding: 6px 16px;
                font-weight: 600;
            }}
            QRadioButton::indicator {{ width: 0px; height: 0px; }}
            QRadioButton:checked {{
                color: {theme.INK};
                background: {theme.PANEL};
            }}
            """
        )
        seg_layout = QtWidgets.QHBoxLayout(seg)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(2)
        self.radio_wt = QtWidgets.QRadioButton("WT")
        self.radio_dew = QtWidgets.QRadioButton("德威创")
        self.radio_wt.setChecked(True)
        self.radio_wt.toggled.connect(self._on_kind_changed)
        seg_layout.addWidget(self.radio_wt)
        seg_layout.addWidget(self.radio_dew)
        header.addWidget(seg)
        header.addSpacing(8)
        self.btn_fields = QtWidgets.QPushButton("读取字段")
        self.btn_fields.setVisible(False)
        self.btn_fields.setStyleSheet(theme.BTN_QSS)
        self.btn_fields.clicked.connect(self._load_dew_fields)
        self.chk_sim = QtWidgets.QCheckBox("模拟数据源")
        self.chk_sim.setToolTip("不连功率计和德威创，按当前勾选的测量项出一串数")
        self.chk_sim.setStyleSheet(
            f"QCheckBox {{ color: {theme.INK}; background: transparent; font-weight: 600; padding: 0 8px; }}"
        )
        self._sim_step = 0
        self.btn_start = QtWidgets.QPushButton("开始查看")
        self.btn_start.setStyleSheet(theme.CONNECT_BTN_QSS)
        self.btn_start.clicked.connect(self._toggle)
        header.addWidget(self.btn_fields)
        header.addWidget(self.chk_sim)
        header.addWidget(self.btn_start)
        root.addLayout(header)

        hint = QtWidgets.QLabel(
            "开始查看只读实时数，不保存 CSV。功率计 1 和功率计 2 都连上时一起显示。"
            "试验正在跑时，只看试验已经采到的数，不改测量项。"
            "在曲线上按住拖动，查看这一段的时间和平均、最小、最大。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"font-size: 12px; color: {theme.MUTED}; background: transparent;")
        root.addWidget(hint)

        body = QtWidgets.QHBoxLayout()
        body.setSpacing(12)
        side = QtWidgets.QFrame()
        side.setObjectName("liveSide")
        side.setFixedWidth(theme.px(300))
        side.setStyleSheet(
            f"""
            QFrame#liveSide {{
                background: {theme.PANEL};
                border: 1px solid {theme.LINE};
                border-radius: 12px;
            }}
            """
        )
        side_layout = QtWidgets.QVBoxLayout(side)
        side_layout.setContentsMargins(10, 10, 10, 10)
        side_layout.setSpacing(8)
        self._search = QtWidgets.QLineEdit()
        self._search.setPlaceholderText("搜索测量项")
        self._search.setStyleSheet(theme.INPUT_QSS)
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_chip_filter)
        side_layout.addWidget(self._search)
        self._picked = QtWidgets.QLabel("已选 0")
        self._picked.setStyleSheet(
            f"font-size: 12px; color: {theme.MUTED}; background: transparent;"
        )
        side_layout.addWidget(self._picked)
        self._checks = QtWidgets.QWidget()
        self._checks.setStyleSheet("background: transparent;")
        self._check_layout = QtWidgets.QVBoxLayout(self._checks)
        self._check_layout.setContentsMargins(0, 0, 0, 0)
        self._check_layout.setSpacing(8)
        self._check_layout.addStretch(1)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidget(self._checks)
        scroll.setStyleSheet(
            f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{ background: transparent; width: 8px; }}
            QScrollBar::handle:vertical {{
                background: {theme.LINE_STRONG}; border-radius: 4px; min-height: 24px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            """
        )
        side_layout.addWidget(scroll, 1)
        body.addWidget(side)

        right = QtWidgets.QVBoxLayout()
        self._values_host = QtWidgets.QWidget()
        self._values_host.setSizePolicy(
            QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Minimum
        )
        self._values = QtWidgets.QGridLayout(self._values_host)
        self._values.setContentsMargins(0, 0, 0, 0)
        self._values.setHorizontalSpacing(8)
        self._values.setVerticalSpacing(8)
        self._values_scroll = QtWidgets.QScrollArea()
        self._values_scroll.setWidgetResizable(True)
        self._values_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self._values_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self._values_scroll.setWidget(self._values_host)
        self._values_scroll.setMaximumHeight(theme.px(360))
        self._values_scroll.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred
        )
        self._values_scroll.setStyleSheet(
            f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{ background: transparent; width: 8px; }}
            QScrollBar::handle:vertical {{
                background: {theme.LINE_STRONG}; border-radius: 4px; min-height: 24px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            """
        )
        right.addWidget(self._values_scroll)
        self.chart = _TrendChart()
        self.chart.rangeChanged.connect(self._show_range_stats)
        self.chart.setMinimumHeight(theme.px(220))
        stats = QtWidgets.QFrame()
        stats.setObjectName("liveStats")
        stats.setStyleSheet(
            f"""
            QFrame#liveStats {{
                background: {theme.PANEL};
                border: 1px solid {theme.LINE};
                border-radius: 12px;
            }}
            """
        )
        stats_layout = QtWidgets.QVBoxLayout(stats)
        stats_layout.setContentsMargins(12, 8, 12, 8)
        stats_layout.setSpacing(4)
        stats_title = QtWidgets.QLabel("区间统计")
        stats_title.setStyleSheet(
            f"font-size: 12px; font-weight: 700; color: {theme.INK}; background: transparent;"
        )
        stats_layout.addWidget(stats_title)
        self.range_box = QtWidgets.QTextEdit()
        self.range_box.setReadOnly(True)
        self.range_box.setMinimumHeight(theme.px(36))
        self.range_box.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.range_box.setStyleSheet(
            f"QTextEdit {{ background: transparent; color: {theme.INK}; font-size: 12px; border: none; }}"
        )
        self.range_box.setPlainText("在曲线上按住拖动，查看这一段的时间和平均、最小、最大")
        stats_layout.addWidget(self.range_box, 1)
        stats.setMinimumHeight(theme.px(72))
        splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)
        splitter.setStyleSheet(
            f"""
            QSplitter::handle {{
                background: {theme.LINE};
                border-radius: 2px;
                margin: 2px 40px;
            }}
            QSplitter::handle:hover {{ background: {theme.ACCENT}; }}
            """
        )
        splitter.addWidget(self.chart)
        splitter.addWidget(stats)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 1)
        right.addWidget(splitter, 1)
        body.addLayout(right, 1)
        root.addLayout(body, 1)

        self.status = QtWidgets.QLabel("未开始")
        self.status.setStyleSheet(f"font-size: 12px; color: {theme.MUTED}; background: transparent;")
        root.addWidget(self.status)

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._kick)
        self._fill_wt_checks()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._pick_default_kind()

    def hideEvent(self, event):  # noqa: N802
        self._stop()
        super().hideEvent(event)

    def _pick_default_kind(self) -> None:
        try:
            from app.context import get_app_context

            ctx = get_app_context()
        except Exception:
            return
        wt_on = str(getattr(ctx, "strConnectWT3000", "0")) == "1"
        dew_on = str(getattr(ctx, "strConnectDEWETRON", "0")) == "1"
        if dew_on and not wt_on:
            self.radio_dew.setChecked(True)
        elif wt_on:
            self.radio_wt.setChecked(True)

    def _on_kind_changed(self) -> None:
        was_running = self._polling
        self._stop()
        self._kind = "wt" if self.radio_wt.isChecked() else "dew"
        self.btn_fields.setVisible(self._kind == "dew")
        self._history.clear()
        self._times.clear()
        self._color_of.clear()
        self.chart.clear_selection()
        self.chart.set_series({})
        if self._kind == "wt":
            self._fill_wt_checks()
        else:
            self._fill_dew_checks()
        if was_running and self._selected():
            self._polling = True
            self.btn_start.setText("停止查看")
            self.btn_start.setStyleSheet(theme.DIALOG_DANGER_BTN_QSS)
            self._timer.start()
            self._kick()

    def _clear_checks(self) -> None:
        while self._check_layout.count():
            item = self._check_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._boxes.clear()
        self._chip_grids.clear()
        self._group_cards.clear()
        self._current_grid = None
        self._chip_row = 0
        self._chip_col = 0
        self._clear_values()
        self._check_layout.addStretch(1)
        self._refresh_picked()

    def _refresh_picked(self) -> None:
        chosen = sum(1 for box in self._boxes.values() if box.isChecked())
        self._picked.setText(f"已选 {chosen} / {len(self._boxes)}")

    def _apply_chip_filter(self) -> None:
        query = self._search.text().strip().lower()
        for card, grid in zip(self._group_cards, self._chip_grids):
            visible = 0
            for index in range(grid.count()):
                widget = grid.itemAt(index).widget()
                if widget is None:
                    continue
                show = (not query) or query in widget.text().lower()
                widget.setVisible(show)
                visible += int(show)
            card.setVisible(visible > 0)

    def _clear_values(self) -> None:
        while self._values.count():
            item = self._values.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._tiles.clear()
        self._fit_values_host()

    def _fit_values_host(self) -> None:
        count = len(self._tiles)
        if count <= 0:
            self._values_host.setMinimumHeight(0)
            self._values_scroll.setMinimumHeight(0)
            return
        cols = 4
        rows = (count + cols - 1) // cols
        tile_h = theme.px(56)
        gap = self._values.verticalSpacing()
        height = rows * tile_h + max(0, rows - 1) * gap
        self._values_host.setMinimumHeight(height)
        cap = self._values_scroll.maximumHeight()
        self._values_scroll.setMinimumHeight(min(height, cap))

    def _add_section(self, text: str) -> None:
        card = QtWidgets.QFrame()
        card.setObjectName("liveGroup")
        card.setStyleSheet(
            f"""
            QFrame#liveGroup {{
                background: {theme.BG};
                border: none;
                border-radius: 10px;
            }}
            """
        )
        layout = QtWidgets.QVBoxLayout(card)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        label = QtWidgets.QLabel(text)
        label.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {theme.MUTED}; background: transparent; letter-spacing: 0.4px;"
        )
        layout.addWidget(label)
        host = QtWidgets.QWidget()
        host.setStyleSheet("background: transparent;")
        grid = QtWidgets.QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        layout.addWidget(host)
        card.setProperty("chipGrid", grid)
        stretch = self._check_layout.takeAt(self._check_layout.count() - 1)
        self._check_layout.addWidget(card)
        if stretch is not None:
            self._check_layout.addItem(stretch)
        self._group_cards.append(card)
        self._chip_grids.append(grid)
        self._current_grid = grid
        self._chip_row = 0
        self._chip_col = 0

    def _wt_config(self) -> Dict[str, str]:
        """只交勾选。型号在读数时按 *IDN? 填，3000 与 1800 的命令不一样。"""
        config = {"textEdit_SetStart": "1", "textEdit_SetStop": "1"}
        for key, box in self._boxes.items():
            config[key] = "1" if box.isChecked() else "0"
        return config

    def _add_check(self, token: str, text: str, checked: bool) -> None:
        if self._current_grid is None:
            self._add_section("测量项")
        box = QtWidgets.QCheckBox(text)
        box.setChecked(checked)
        box.setProperty("token", token)
        box.setToolTip(text)
        box.setStyleSheet(_CHIP_QSS)
        box.setCursor(QtCore.Qt.PointingHandCursor)
        box.stateChanged.connect(lambda _state: self._refresh_picked())
        self._boxes[token] = box
        span = 2 if len(text) > 14 else 1
        if span == 2 and self._chip_col != 0:
            self._chip_col = 0
            self._chip_row += 1
        self._current_grid.addWidget(box, self._chip_row, self._chip_col, 1, span)
        self._chip_col += span
        if self._chip_col >= 2:
            self._chip_col = 0
            self._chip_row += 1
        self._refresh_picked()

    def _fill_wt_checks(self) -> None:
        self._clear_checks()
        for title, rows in _WT_GROUPS:
            self._add_section(title)
            for key, text, checked in rows:
                self._add_check(key, text, checked)
        self.status.setText("未开始。先选元素，再选要看的量")
        self._apply_chip_filter()

    def _selected(self) -> List[str]:
        if self._kind != "wt":
            return [token for token, box in self._boxes.items() if box.isChecked()]
        config = self._wt_config()
        picked = any(
            box.isChecked() and not key.startswith(("checkBox_SetElement", "checkBox_SetSigma"))
            for key, box in self._boxes.items()
        )
        if not picked:
            return []
        from utils.live_measure_read import items_for_wt_checks

        return items_for_wt_checks(config, "3000")

    def _fill_dew_checks(self) -> None:
        self._clear_checks()
        for title, rows in DEW_LIVE_GROUPS:
            self._add_section(title)
            for name, checked in rows:
                self._add_check(name, name, checked)
        self.status.setText("已列出常用电力测量项。接上德威创后可点读取字段，换成设备上的项")
        self._apply_chip_filter()

    def _load_dew_fields(self) -> None:
        names, message = read_dewetron_item_names()
        if not names:
            if not self._boxes:
                self._fill_dew_checks()
            self.status.setText(message + "。下面仍是常用电力测量项")
            return
        self._clear_checks()
        self._add_section("设备上的项")
        for name in names:
            self._add_check(name, name, True)
        self._apply_chip_filter()
        self.status.setText(message)

    def _set_range_text(self, text: str) -> None:
        if self.range_box.toPlainText() == text:
            return
        bar = self.range_box.verticalScrollBar()
        position = bar.value()
        self.range_box.setPlainText(text)
        QtCore.QTimer.singleShot(0, lambda: bar.setValue(min(position, bar.maximum())))

    def _show_range_stats(self) -> None:
        selected = self.chart.selection()
        if not selected:
            self._set_range_text("在曲线上按住拖动，查看这一段的时间和平均、最小、最大")
            return
        start, end = selected
        window = indices_between(self._times, start, end)
        lines = [f"{format_clock(start)} – {format_clock(end)}  共 {abs(end - start):.1f} 秒"]
        if window is None:
            lines.append("这一段没有数")
        else:
            shown = {name: self._history.get(name, []) for name in self.chart.series_names()}
            rows = range_stats(shown, window[0], window[1])
            for row in rows:
                lines.append(
                    f"{short_label(str(row['name']))}  平均 {format_tick(row['avg'])}"
                    f"  最小 {format_tick(row['min'])}  最大 {format_tick(row['max'])}"
                )
            if len(lines) == 1:
                lines.append("这一段没有数")
        self._set_range_text("\n".join(lines))

    def _toggle(self) -> None:
        if self._polling:
            self._stop()
            return
        if not self._selected():
            self.status.setText("先勾选测量项")
            return
        self._polling = True
        self._sim_step = 0
        self._history.clear()
        self._times.clear()
        self._color_of.clear()
        self.chart.clear_selection()
        self.btn_start.setText("停止查看")
        self.btn_start.setStyleSheet(theme.DIALOG_DANGER_BTN_QSS)
        self._timer.start()
        self._kick()

    def _stop(self) -> None:
        self._polling = False
        self._timer.stop()
        self.btn_start.setText("开始查看")
        self.btn_start.setStyleSheet(theme.CONNECT_BTN_QSS)

    def _kick(self) -> None:
        if not self._polling:
            return
        if self._worker is not None and self._worker.is_alive():
            return
        kind = self._kind
        items = [] if kind == "wt" else self._selected()
        wt_config = self._wt_config() if kind == "wt" else None
        if self.chk_sim.isChecked():
            self._sim_step += 1
            if kind == "wt":
                from utils.live_measure_read import items_for_wt_checks

                names = items_for_wt_checks(wt_config or {}, "3000")
            else:
                names = list(items)
            from utils.live_measure_sim import simulated_frame

            sample, message = simulated_frame(names, self._sim_step, kind=kind)
            if kind == "wt":
                sample = filter_wt_sample(sample, wt_config or {})
            self._sample_ready.emit(sample, message)
            return

        def _run() -> None:
            try:
                if kind == "wt":
                    sample, message = read_wt_checks(wt_config or {})
                    filtered = filter_wt_sample(sample, wt_config or {})
                    if sample and not filtered:
                        message = (message + " · " if message else "") + "试验正在采的项里没有当前勾选的量"
                    sample = filtered
                else:
                    sample, message = read_snapshot(kind, items)
            except Exception as exc:
                sample, message = {}, str(exc)
            self._sample_ready.emit(sample, message)

        self._worker = threading.Thread(target=_run, name="LiveMeasure", daemon=True)
        self._worker.start()

    def _ensure_colors(self, names: List[str]) -> None:
        for name in names:
            if name not in self._color_of:
                self._color_of[name] = series_color(len(self._color_of))

    def _apply_sample(self, sample: object, message: str) -> None:
        if not self._polling:
            return
        raw = dict(sample or {})
        data = raw
        if self._kind == "wt" and raw:
            data = filter_wt_sample(raw, self._wt_config())
            if not data:
                self._clear_values()
                self._history.clear()
                self._times.clear()
                self.chart.set_series({}, {}, [])
        if data:
            append_history(self._history, data)
            self._times.append(time.time())
            length = len(next(iter(self._history.values()))) if self._history else 0
            if len(self._times) > length:
                del self._times[: len(self._times) - length]
            self._ensure_colors(list(data.keys()))
            self._render_values(data)
            self.chart.set_series(
                {key: self._history.get(key, []) for key in data},
                self._color_of,
                self._times,
            )
        self.status.setText(message or "实时")
        if self.chart.selection():
            self._show_range_stats()

    def _render_values(self, sample: Dict[str, float]) -> None:
        if set(sample) != set(self._tiles):
            self._clear_values()
            cols = 4
            for index, name in enumerate(sample):
                color = self._color_of.get(name) or series_color(index)
                tile = _ValueTile(name, color)
                self._values.addWidget(tile, index // cols, index % cols)
                self._tiles[name] = tile
        self._fit_values_host()
        for name, value in sample.items():
            tile = self._tiles.get(name)
            if tile is not None:
                tile.value.setText(f"{value:.4g}")
