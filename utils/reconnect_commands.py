# -*- coding: utf-8 -*-
"""重连：录波方式（连续录 ASYNC / 分开录 col7）。"""

from __future__ import annotations

from utils.matrix_recording_commands import row_wt_async_marker
from utils.wt_recording_mode import MODE_CONTINUOUS, reconnect_recommended_filenames


def reconnect_run_points(ui):
    """有重联列表时按表逐行；否则用五个固定页。

    返回 [(步骤号, 电压, 频率, 采集值, 单位), ...]。列表行的步骤号从 3 起编，
    只用于分开录的文件名，不表示还停在五个旧页上。
    """
    widget = getattr(ui, "RECONNECT_POINT_LIST_JSON", None)
    raw = None
    if widget is not None and hasattr(widget, "toPlainText"):
        raw = widget.toPlainText()
    elif isinstance(widget, str):
        raw = widget
    if raw is not None and str(raw).strip() not in ("", "[]"):
        from utils.reconnect_point_list import enabled_reconnect_rows

        rows = enabled_reconnect_rows(raw)
        if rows:
            return [
                (index + 3, row["volt"], row["freq"], row["dwell"], row.get("unit") or "秒")
                for index, row in enumerate(rows)
            ]
    out = []
    for step_no in (3, 4, 5, 6, 7):
        cb = getattr(ui, "checkBox_S%d" % step_no, None)
        if cb is None or not cb.isChecked():
            continue
        volt = getattr(ui, "textEdit_S%d_AC_VOLT" % step_no, None)
        freq = getattr(ui, "textEdit_S%d_AC_FR" % step_no, None)
        dwell = getattr(ui, "textEdit_S%d_TIME" % step_no, None)
        unit = getattr(ui, "comboBox_S%d_TIME" % step_no, None)
        out.append(
            (
                step_no,
                volt.toPlainText() if volt is not None else "",
                freq.toPlainText() if freq is not None else "",
                dwell.toPlainText() if dwell is not None else "",
                unit.currentText() if unit is not None else "秒",
            )
        )
    return out


def enabled_reconnect_steps(ui):
    """返回要执行的重连步骤号。列表模式下从 3 连续编号。"""
    return [item[0] for item in reconnect_run_points(ui)]


def recommended_reconnect_names(ui, mode: str = MODE_CONTINUOUS):
    return reconnect_recommended_filenames(enabled_reconnect_steps(ui), mode)


def append_reconnect_measure(
    commands,
    step_rows,
    *,
    dwell_01s,
    wt_continuous: bool,
    wt_on: bool,
    first_point: bool,
    last_point: bool,
):
    """每个重连点的采集等待。连续录首点 ASYNC_START、末点 WAIT_END。"""
    if wt_on and wt_continuous and first_point:
        row = row_wt_async_marker("ASYNC_START")
        commands.append(row)
        step_rows.append(row)
    row = ["" for _ in range(10)]
    row[0], row[1], row[2] = "AC", "query", "*IDN?"
    if wt_on and wt_continuous:
        row[9] = dwell_01s
    else:
        row[7] = dwell_01s
    commands.append(row)
    step_rows.append(row)
    if not (wt_on and wt_continuous):
        row = ["" for _ in range(10)]
        row[0], row[1], row[2] = "AC", "query", "*IDN?"
        row[8] = 10
        commands.append(row)
        step_rows.append(row)
    if wt_on and wt_continuous and last_point:
        row = row_wt_async_marker("WAIT_END")
        commands.append(row)
        step_rows.append(row)
