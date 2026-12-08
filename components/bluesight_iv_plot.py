"""蓝电静态 MPPT 的 IV / PV 预览：曲线上标出最大功率点。"""

from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets

from utils.bluesight_static_curve import iv_samples, scale_for_percent


class BluesightIvPlot(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._volts = []
        self._amps = []
        self._vmp = 0.0
        self._imp = 0.0
        self._caption = "填写 Umpp、Pmpp、填充因子后显示 IV / PV"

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
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        rect = self.rect().adjusted(8, 8, -8, -8)
        painter.fillRect(self.rect(), QtGui.QColor("#ffffff"))
        painter.setPen(QtGui.QColor("#94a3b8"))
        painter.drawRoundedRect(rect, 6, 6)
        title = QtCore.QRect(rect.left() + 8, rect.top() + 4, rect.width() - 16, 22)
        painter.setPen(QtGui.QColor("#334155"))
        painter.drawText(title, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self._caption)
        plot = rect.adjusted(12, 30, -12, -12)
        left = QtCore.QRect(plot.left(), plot.top(), plot.width() // 2 - 8, plot.height())
        right = QtCore.QRect(plot.center().x() + 8, plot.top(), plot.width() // 2 - 8, plot.height())
        self._draw_series(painter, left, self._amps, "I (A)", "IV")
        powers = [v * i for v, i in zip(self._volts, self._amps)]
        self._draw_series(painter, right, powers, "P (W)", "PV")
        painter.end()

    def _draw_series(self, painter, area, values, y_name, name):
        painter.setPen(QtGui.QColor("#64748b"))
        painter.drawText(
            QtCore.QRect(area.left(), area.top(), area.width(), 16),
            QtCore.Qt.AlignLeft,
            "%s    %s" % (name, y_name),
        )
        box = area.adjusted(36, 20, -8, -18)
        painter.setPen(QtGui.QPen(QtGui.QColor("#e2e8f0"), 1))
        painter.drawRect(box)
        if not self._volts or not values or len(values) != len(self._volts):
            return
        vmax = max(self._volts) or 1.0
        ymax = max(values) or 1.0

        def point(index):
            x = box.left() + (self._volts[index] / vmax) * box.width()
            y = box.bottom() - (values[index] / ymax) * box.height()
            return QtCore.QPointF(x, y)

        path = QtGui.QPainterPath()
        path.moveTo(point(0))
        for index in range(1, len(self._volts)):
            path.lineTo(point(index))
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(QtGui.QColor("#2563eb"), 2))
        painter.drawPath(path)
        # 最大功率点
        x = box.left() + (self._vmp / vmax) * box.width()
        y_value = self._vmp * self._imp if y_name.startswith("P") else self._imp
        y = box.bottom() - (y_value / ymax) * box.height()
        painter.setPen(QtGui.QPen(QtGui.QColor("#dc2626"), 1))
        painter.setBrush(QtGui.QColor("#dc2626"))
        painter.drawEllipse(QtCore.QPointF(x, y), 4, 4)
        painter.drawLine(QtCore.QLineF(x, box.top(), x, box.bottom()))
        painter.drawText(
            QtCore.QRect(box.left(), box.bottom() + 2, box.width(), 14),
            QtCore.Qt.AlignLeft,
            "0",
        )
        painter.drawText(
            QtCore.QRect(box.left(), box.bottom() + 2, box.width(), 14),
            QtCore.Qt.AlignRight,
            "%.0f V" % vmax,
        )
