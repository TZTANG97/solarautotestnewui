"""蓝电静态 MPPT 的 IV / PV 预览。深色网格，两张图分开，标出最大功率点。"""

from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets

from utils.bluesight_static_curve import iv_samples, scale_for_percent

_BG = QtGui.QColor("#0b1220")
_PLOT = QtGui.QColor("#101a2e")
_GRID = QtGui.QColor("#243044")
_AXIS = QtGui.QColor("#7dd3fc")
_TEXT = QtGui.QColor("#e2e8f0")
_MUTED = QtGui.QColor("#94a3b8")
_IV = QtGui.QColor("#38bdf8")
_PV = QtGui.QColor("#fbbf24")
_MPP = QtGui.QColor("#fb7185")


class MpptEfficiencyChart(QtWidgets.QWidget):
    """蓝点右上角的 MPPT 效率图。没有回读时只留坐标，不画假曲线。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 300)
        self._note = "未开始"

    def set_note(self, text: str) -> None:
        self._note = text
        self.update()

    def paintEvent(self, _event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QtGui.QColor("#ffffff"))
        painter.setPen(QtGui.QColor("#0f172a"))
        font = painter.font()
        font.setBold(True)
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(QtCore.QRect(8, 4, self.width() - 16, 22), QtCore.Qt.AlignHCenter, "MPPT Efficiency")
        box = self.rect().adjusted(46, 32, -12, -28)
        painter.setPen(QtGui.QPen(QtGui.QColor("#cbd5e1"), 1))
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawRect(box)
        painter.setPen(QtGui.QPen(QtGui.QColor("#e2e8f0"), 1))
        for step in range(1, 4):
            y = box.top() + box.height() * step / 4.0
            painter.drawLine(QtCore.QLineF(box.left(), y, box.right(), y))
        font.setBold(False)
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(QtGui.QColor("#64748b"))
        painter.drawText(QtCore.QRect(0, box.top() - 2, 42, 16), QtCore.Qt.AlignRight, "100")
        painter.drawText(QtCore.QRect(0, box.bottom() - 14, 42, 16), QtCore.Qt.AlignRight, "0")
        painter.drawText(QtCore.QRect(box.left(), self.height() - 20, box.width(), 16), QtCore.Qt.AlignHCenter, "Time (s)")
        painter.drawText(box, QtCore.Qt.AlignCenter, self._note)
        painter.end()


class BluesightIvPlot(QtWidgets.QWidget):
    def __init__(self, parent=None, which: str = "both"):
        super().__init__(parent)
        self._which = which if which in ("both", "iv", "pv") else "both"
        self.setMinimumSize(640, 280) if self._which == "both" else self.setMinimumSize(280, 300)
        self._volts = []
        self._amps = []
        self._vmp = 0.0
        self._imp = 0.0
        self._caption = "填写 Umpp、Pmpp、填充因子后显示 IV / PV"

    def show_message(self, text: str) -> None:
        self._volts, self._amps = [], []
        self._vmp = 0.0
        self._imp = 0.0
        self._caption = text
        self.update()

    def set_curve(self, vmp, imp, voc, isc, percent=100.0):
        try:
            imp_s, isc_s = scale_for_percent(imp, isc, percent)
            self._vmp = float(vmp)
            self._imp = float(imp_s)
        except (TypeError, ValueError):
            self._volts, self._amps = [], []
            self._caption = "曲线参数无效"
            self.update()
            return
        self._volts, self._amps = iv_samples(vmp, self._imp, voc, isc_s)
        if self._volts:
            pmpp_w = self._vmp * self._imp
            self._caption = "MPP  %.1f V / %.2f A / %.2f kW    ηMPPT = 实取能量 / (Pmpp × 时间)" % (
                self._vmp,
                self._imp,
                pmpp_w / 1000.0,
            )
        else:
            self._caption = "Vmp 必须小于 Voc，Imp 必须小于 Isc"
        self.update()

    def paintEvent(self, _event):
        if self._which != "both":
            self._paint_single()
            return
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.fillRect(self.rect(), QtGui.QColor("#f8fafc"))
        card = self.rect().adjusted(2, 2, -2, -2)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(_BG)
        painter.drawRoundedRect(card, 8, 8)

        header = QtCore.QRect(card.left() + 16, card.top() + 8, card.width() - 32, 22)
        painter.setPen(_TEXT)
        font = painter.font()
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(header, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self._header_text())

        body = card.adjusted(12, 36, -12, -10)
        gap = 18
        width = (body.width() - gap) // 2
        left = QtCore.QRect(body.left(), body.top(), width, body.height())
        right = QtCore.QRect(body.left() + width + gap, body.top(), width, body.height())
        self._draw_chart(painter, left, self._amps, "电流 I  (A)", "I-V", _IV, self._imp)
        powers = [v * i for v, i in zip(self._volts, self._amps)]
        self._draw_chart(
            painter,
            right,
            powers,
            "功率 P  (W)",
            "P-V",
            _PV,
            self._vmp * self._imp,
        )
        painter.end()

    def _paint_single(self) -> None:
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QtGui.QColor("#ffffff"))
        painter.setPen(QtGui.QColor("#0f172a"))
        font = painter.font()
        font.setBold(True)
        font.setPixelSize(13)
        painter.setFont(font)
        title = "I-V Curve" if self._which == "iv" else "P-V Curve"
        painter.drawText(QtCore.QRect(8, 4, self.width() - 16, 22), QtCore.Qt.AlignHCenter, title)
        body = self.rect().adjusted(8, 28, -8, -6)
        if self._which == "iv":
            self._draw_chart(painter, body, self._amps, "电流 I  (A)", "", _IV, self._imp)
        else:
            powers = [v * i / 1000.0 for v, i in zip(self._volts, self._amps)]
            self._draw_chart(
                painter,
                body,
                powers,
                "功率 P  (kW)",
                "",
                _PV,
                self._vmp * self._imp / 1000.0,
            )
        painter.end()

    def _header_text(self) -> str:
        if not self._volts:
            return self._caption
        pmpp_w = self._vmp * self._imp
        return "Vmp  %.1f V     Imp  %.2f A     Pmpp  %.2f kW" % (
            self._vmp,
            self._imp,
            pmpp_w / 1000.0,
        )

    def _draw_chart(self, painter, area, values, y_name, name, color, mpp_y):
        painter.save()
        painter.setClipRect(area)
        painter.setBrush(QtCore.Qt.NoBrush)
        font = painter.font()
        font.setBold(True)
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(
            QtCore.QRect(area.left(), area.top(), area.width(), 16),
            QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
            name,
        )
        box = area.adjusted(46, 22, -8, -26)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(_PLOT)
        painter.drawRect(box)
        painter.setBrush(QtCore.Qt.NoBrush)
        if box.width() < 8 or box.height() < 8:
            painter.restore()
            return
        self._draw_grid(painter, box)
        if not self._volts or not values or len(values) != len(self._volts):
            painter.restore()
            return
        vmax = max(self._volts) or 1.0
        ymax = max(max(values), mpp_y, 1e-9)

        def point(index):
            x = box.left() + (self._volts[index] / vmax) * box.width()
            y = box.bottom() - (max(values[index], 0.0) / ymax) * box.height()
            return QtCore.QPointF(x, y)

        fill = QtGui.QPainterPath()
        fill.moveTo(point(0))
        for index in range(1, len(self._volts)):
            fill.lineTo(point(index))
        fill.lineTo(box.bottomRight())
        fill.lineTo(box.bottomLeft())
        fill.closeSubpath()
        wash = QtGui.QColor(color)
        wash.setAlpha(36)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(wash)
        painter.drawPath(fill)

        stroke = QtGui.QPainterPath()
        stroke.moveTo(point(0))
        for index in range(1, len(self._volts)):
            stroke.lineTo(point(index))
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(color, 2.2, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
        painter.drawPath(stroke)
        self._draw_mpp(painter, box, vmax, ymax, mpp_y)
        self._draw_axes(painter, area, box, vmax, ymax, y_name)
        painter.restore()

    def _draw_grid(self, painter, box):
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(_GRID, 1))
        for step in range(1, 4):
            y = box.top() + box.height() * step / 4.0
            painter.drawLine(QtCore.QLineF(box.left(), y, box.right(), y))
            x = box.left() + box.width() * step / 4.0
            painter.drawLine(QtCore.QLineF(x, box.top(), x, box.bottom()))
        painter.setPen(QtGui.QPen(QtGui.QColor("#38506e"), 1))
        painter.drawRect(box)

    def _draw_mpp(self, painter, box, vmax, ymax, mpp_y):
        x = box.left() + (self._vmp / vmax) * box.width()
        y = box.bottom() - (max(mpp_y, 0.0) / ymax) * box.height()
        pen = QtGui.QPen(_MPP, 1, QtCore.Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawLine(QtCore.QLineF(x, box.top(), x, box.bottom()))
        painter.drawLine(QtCore.QLineF(box.left(), y, box.right(), y))
        painter.setPen(QtGui.QPen(QtGui.QColor("#ffffff"), 2))
        painter.setBrush(_MPP)
        painter.drawEllipse(QtCore.QPointF(x, y), 5, 5)
        painter.setBrush(QtCore.Qt.NoBrush)

    def _draw_axes(self, painter, area, box, vmax, ymax, y_name):
        font = painter.font()
        font.setBold(False)
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(_MUTED)
        painter.setBrush(QtCore.Qt.NoBrush)
        y_top = self._tick(ymax)
        painter.drawText(
            QtCore.QRect(area.left(), box.top() - 2, 42, 16),
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
            y_top,
        )
        painter.drawText(
            QtCore.QRect(area.left(), box.bottom() - 14, 42, 16),
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
            "0",
        )
        painter.drawText(
            QtCore.QRect(box.left(), area.bottom() - 16, box.width(), 16),
            QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
            "0 V",
        )
        painter.drawText(
            QtCore.QRect(box.left(), area.bottom() - 16, box.width(), 16),
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
            "%.0f V" % vmax,
        )
        painter.setPen(_AXIS)
        painter.drawText(
            QtCore.QRect(area.left(), box.center().y() - 8, 42, 16),
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
            y_name.split()[0],
        )

    @staticmethod
    def _tick(value) -> str:
        if value >= 1000:
            return "%.1fk" % (value / 1000.0)
        if value >= 100:
            return "%.0f" % value
        if value >= 10:
            return "%.1f" % value
        return "%.2f" % value
