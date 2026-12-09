# -*- coding: utf-8 -*-
"""按 dc_channels 给已经建好的试验页补上缺少的直流路。"""
from __future__ import annotations

import re
from typing import List

from PyQt5 import QtCore, QtWidgets

from utils.dc_channels import channel_numbers, dc_token

_KNOWN_UIS: List[object] = []
_ADOPTING = False
_FAMILIES = (
    "checkBox_S1_DC%d",
    "checkBox_S3_DC%d",
    "checkBox_S_End_DC%d",
    "checkBox_S_END_DC%d",
    "checkBox_DC%d",
)
_DC_NUM = re.compile(r"DC(\d+)(?!\d)")


def remember_ui(ui) -> None:
    if ui is None or ui in _KNOWN_UIS:
        return
    _KNOWN_UIS.append(ui)


def ensure_dc_channels(ui) -> None:
    """试验页创建后调用：配置里有、界面上还没有的路，按第 1 路的样子补一行。新路默认不勾。"""
    if ui is None:
        return
    remember_ui(ui)
    _adopt_visible_home_spin()
    _fill_dc_select(getattr(ui, "comboBox_DC_Select", None))
    # 静态 MPPT 按台数自己画整块卡片。这里再克隆，会把直流电源5～8 塞进直流电源1。
    if callable(getattr(ui, "sync_dc_source_panels", None)):
        try:
            ui.sync_dc_source_panels()
        except Exception as exc:
            print("[直流路] 静态页同步台数失败: %s" % exc, flush=True)
        return
    for n in channel_numbers():
        if n <= 1:
            continue
        for fmt in _FAMILIES:
            _ensure_family(ui, fmt, n)
    _apply_cloned_visibility(ui)


def refresh_known_uis() -> None:
    for ui in list(_KNOWN_UIS):
        try:
            ensure_dc_channels(ui)
        except Exception as exc:
            print("[直流路] 刷新试验页失败: %s" % exc, flush=True)


def bind_dialog_show(dialog, ui) -> None:
    """每次打开试验页，按首页当前的直流源数量再藏一次多余路。"""
    if dialog is None or getattr(dialog, "_dc_show_bound", False):
        return
    dialog._dc_show_bound = True
    orig = dialog.show

    def _show(*args, **kwargs):
        try:
            ensure_dc_channels(ui)
        except Exception as exc:
            print("[直流路] 打开试验页时同步台数失败: %s" % exc, flush=True)
        return orig(*args, **kwargs)

    dialog.show = _show


def _visible_home_spin():
    app = QtWidgets.QApplication.instance()
    if app is None:
        return None
    for top in app.topLevelWidgets():
        try:
            if not top.isVisible():
                continue
            spin = top.findChild(QtWidgets.QSpinBox, "spinBox_DcSourceCount")
        except Exception:
            continue
        if spin is not None:
            return spin
    return None


def _adopt_visible_home_spin() -> None:
    """首页数量和配置文件不一致时，以首页上看到的数字为准。"""
    global _ADOPTING
    if _ADOPTING:
        return
    spin = _visible_home_spin()
    if spin is None:
        return
    try:
        wanted = int(spin.value())
    except (TypeError, ValueError):
        return
    if list(channel_numbers()) == list(range(1, wanted + 1)):
        return
    _ADOPTING = True
    try:
        host = getattr(spin, "_dc_host", None)
        if host is not None:
            from components.extra_dc_pages import apply_dc_source_count

            apply_dc_source_count(host, wanted)
        else:
            from utils.dc_channels import set_channel_count

            set_channel_count(wanted)
    except Exception as exc:
        print("[直流路] 按首页台数回写失败: %s" % exc, flush=True)
    finally:
        _ADOPTING = False


def _channel_of(name: str) -> int:
    found = _DC_NUM.findall(str(name or ""))
    if not found:
        return 0
    return int(found[-1])


def _row_widgets(widget):
    parent = widget.parentWidget() if widget is not None else None
    layout = parent.layout() if parent is not None else None
    if not isinstance(layout, QtWidgets.QGridLayout):
        return [widget]
    row = None
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if item is not None and item.widget() is widget:
            row = layout.getItemPosition(i)[0]
            break
    if row is None:
        return [widget]
    out = []
    for i in range(layout.count()):
        item = layout.itemAt(i)
        child = item.widget() if item is not None else None
        if child is None:
            continue
        if layout.getItemPosition(i)[0] == row:
            out.append(child)
    return out or [widget]


def _mark_hidden(widget) -> None:
    try:
        widget.setProperty("_hidden_by_dc_count", True)
        if isinstance(widget, QtWidgets.QCheckBox):
            widget.setChecked(False)
        widget.hide()
    except Exception:
        pass


def _mark_shown(widget) -> None:
    try:
        if not widget.property("_hidden_by_dc_count"):
            return
        widget.setProperty("_hidden_by_dc_count", False)
        widget.show()
    except Exception:
        pass


def _apply_cloned_visibility(ui) -> None:
    """第 5 路及以后：首页台数里没有的藏掉，加回来再显示。1～4 路不动。"""
    keep = set(channel_numbers())
    widgets = []
    for attr, widget in list(vars(ui).items()):
        if isinstance(widget, QtWidgets.QWidget):
            widgets.append((str(attr), widget))
    for _attr, widget in widgets:
        try:
            marked = bool(widget.property("_hidden_by_dc_count"))
        except Exception:
            continue
        if not marked:
            continue
        n = _channel_of(widget.objectName())
        if n in keep:
            for child in _row_widgets(widget):
                _mark_shown(child)
    for attr, widget in widgets:
        if not re.fullmatch(r".*DC\d+$", attr):
            continue
        n = _channel_of(attr)
        if n <= 4 or n in keep:
            continue
        for child in _row_widgets(widget):
            _mark_hidden(child)


def _fill_dc_select(combo) -> None:
    if combo is None or not hasattr(combo, "clear"):
        return
    current = ""
    try:
        current = str(combo.currentText() or "").strip()
    except Exception:
        current = ""
    combo.blockSignals(True)
    try:
        combo.clear()
        for n in channel_numbers():
            combo.addItem(dc_token(n))
        if current:
            idx = combo.findText(current)
            if idx >= 0:
                combo.setCurrentIndex(idx)
    finally:
        combo.blockSignals(False)


def _ensure_family(ui, fmt: str, channel: int) -> None:
    name = fmt % channel
    if getattr(ui, name, None) is not None:
        return
    template = getattr(ui, fmt % 1, None)
    if template is None:
        return
    parent = template.parentWidget()
    layout = parent.layout() if parent is not None else None
    if isinstance(layout, QtWidgets.QGridLayout):
        _clone_grid_row(ui, layout, template, channel)
        return
    if isinstance(layout, (QtWidgets.QHBoxLayout, QtWidgets.QVBoxLayout)):
        _clone_loose_checkbox(ui, layout, template, channel)


def _clone_grid_row(ui, grid, template, channel: int) -> None:
    src_row = None
    for i in range(grid.count()):
        item = grid.itemAt(i)
        if item is None or item.widget() is not template:
            continue
        src_row = grid.getItemPosition(i)[0]
        break
    if src_row is None:
        return
    cells = []
    for i in range(grid.count()):
        item = grid.itemAt(i)
        widget = item.widget() if item is not None else None
        if widget is None:
            continue
        row, col, row_span, col_span = grid.getItemPosition(i)
        if row == src_row and row_span == 1 and col_span == 1:
            cells.append((col, widget))
    if not cells:
        return
    dest = 0
    for i in range(grid.count()):
        row = grid.getItemPosition(i)[0]
        if row >= dest:
            dest = row + 1
    for col, widget in cells:
        created = _clone_widget(ui, widget, channel)
        if created is None:
            continue
        grid.addWidget(created, dest, col)


def _clone_loose_checkbox(ui, layout, template, channel: int) -> None:
    created = _clone_widget(ui, template, channel)
    if created is None:
        return
    # 插在弹簧前面，避免新路被挤出可视区域
    insert_at = layout.count()
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if item is not None and item.spacerItem() is not None:
            insert_at = i
            break
    layout.insertWidget(insert_at, created)


def _clone_widget(ui, widget, channel: int):
    name = _rename(str(widget.objectName() or ""), 1, channel)
    if not name or getattr(ui, name, None) is not None:
        return None
    if isinstance(widget, QtWidgets.QCheckBox):
        created = QtWidgets.QCheckBox(_rename(widget.text(), 1, channel))
        created.setChecked(False)
    elif isinstance(widget, QtWidgets.QComboBox):
        created = QtWidgets.QComboBox()
        for i in range(widget.count()):
            created.addItem(widget.itemText(i))
        close_at = created.findText("关闭")
        if close_at >= 0:
            created.setCurrentIndex(close_at)
        created.setFixedWidth(widget.width() or 100)
    elif isinstance(widget, QtWidgets.QTextEdit):
        created = QtWidgets.QTextEdit()
        try:
            created.setPlainText(widget.toPlainText())
        except Exception:
            pass
        # 跟模板一样压成单行高，否则会变成大块 textarea
        max_h = int(widget.maximumHeight() or 0)
        min_h = int(widget.minimumHeight() or 0)
        if 0 < max_h < 16_000_000:
            created.setMaximumHeight(max_h)
        else:
            created.setMaximumHeight(40)
        if min_h > 0:
            created.setMinimumHeight(min_h)
        else:
            created.setMinimumHeight(36)
        created.setFixedWidth(max(int(widget.width() or 0), int(widget.minimumWidth() or 0), 70))
        created.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        created.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        try:
            created.setTabChangesFocus(True)
        except Exception:
            pass
        if widget.styleSheet():
            created.setStyleSheet(widget.styleSheet())
        for prop in ("_ui_design_max_h", "_ui_design_min_h", "_ui_design_w", "_ui_ss_orig"):
            val = widget.property(prop)
            if val not in (None, ""):
                created.setProperty(prop, val)
        if created.property("_ui_design_max_h") in (None, ""):
            created.setProperty("_ui_design_max_h", 40)
            created.setProperty("_ui_design_min_h", 40)
    else:
        return None
    created.setObjectName(name)
    setattr(ui, name, created)
    try:
        from utils.ui_field_helpers import polish_input_widgets

        polish_input_widgets(created)
    except Exception:
        pass
    return created


def _rename(text: str, src: int, dst: int) -> str:
    """只改路号。checkBox_S1_DC1 里步骤号 S1 不动，变成 checkBox_S1_DC5。"""
    s = str(text or "")
    s = re.sub(r"DC%d(?!\d)" % src, "DC%d" % dst, s)
    if not re.search(r"DC%d(?!\d)" % dst, s):
        s = re.sub(r"%d$" % src, str(dst), s)
    return s
