# -*- coding: utf-8 -*-
"""10min过压保护积木队列。电压仍走 resolve_ac_volt_input，保持时间改成台架等待。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.ovuf import (
    _muted,
    apply_boot,
    apply_volt_steps,
    bench_boot_row,
    chroma_flag,
    enabled_steps,
    prepare_bench_ui,
    split_power_program,
    _finish,
)


def _plain(ui: Any, name: str) -> str:
    widget = getattr(ui, name, None)
    if widget is None:
        return ""
    try:
        return widget.toPlainText()
    except Exception:
        return ""


def _append_hold(rows: List[Any], ticks: int) -> None:
    row = ["" for _ in range(10)]
    row[0] = "AC"
    row[1] = "wait"
    row[9] = int(ticks)
    rows.append(row)


def _append_marker(rows: List[Any], marker: str) -> None:
    row = ["" for _ in range(10)]
    row[0] = "AC"
    row[1] = "query"
    row[2] = "*IDN?"
    row[6] = marker
    rows.append(row)


def _resolve_phase(raw1: str, raw2: str, raw3: str, un1: float, un2: float, un3: float) -> Tuple[str, str, str]:
    from utils.ac_volt_helpers import format_volt_for_scpi, resolve_ac_volt_input

    first = raw1
    second = raw2 if (raw2 or "").strip() else raw1
    third = raw3 if (raw3 or "").strip() else raw1
    return (
        format_volt_for_scpi(resolve_ac_volt_input(first, un1)),
        format_volt_for_scpi(resolve_ac_volt_input(second, un2)),
        format_volt_for_scpi(resolve_ac_volt_input(third, un3)),
    )


def _append_volts(rows: List[Any], phase: str, v1: str, v2: str, v3: str, chroma: bool) -> None:
    from utils.ac_scpi_commands import append_volt_set

    if phase == "单相" or v1 == v2 == v3:
        append_volt_set(rows, phase, v1, chroma_61800=chroma)
        return
    for nsel, volt in ((1, v1), (2, v2), (3, v3)):
        row = ["" for _ in range(10)]
        row[0], row[1], row[2] = "AC", "write", "INST:NSEL %s" % nsel
        rows.append(row)
        row = ["" for _ in range(10)]
        row[0], row[1], row[2] = "AC", "write", "VOLT " + str(volt)
        rows.append(row)


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """过压、恢复电压与 thaivoltprotect10minSend 相同，312 与 264.5 原样进 VOLT。"""
    from dialogs.Dialog_thaivoltprotect10min import Ui_Dialog_thaivoltprotect10min
    from utils.reconnect_blockly import plan_reconnect_rows
    from utils.time_helpers import SetTimeFunction

    power, program = split_power_program(actions)
    base = plan_reconnect_rows(power, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaivoltprotect10min, power, context)
    with _muted(ui):
        apply_boot(ui, program, 0, "textEdit_S1_TIME", "comboBox_S1_TIME")
        apply_volt_steps(ui, program, enabled_steps(ui, (3, 4)))
    phase = ui.comboBox_S1_AC_2.currentText()
    chroma = chroma_flag(context)
    try:
        un1 = float(_plain(ui, "textEdit_S1_AC_VOLT").strip() or "230")
    except ValueError:
        un1 = 230.0
    try:
        un2 = float(_plain(ui, "textEdit_S1_AC_VOLT_2").strip() or un1)
    except ValueError:
        un2 = un1
    try:
        un3 = float(_plain(ui, "textEdit_S1_AC_VOLT_3").strip() or un1)
    except ValueError:
        un3 = un1

    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    s3 = ui.checkBox_S3.isChecked()
    s4 = ui.checkBox_S4.isChecked()
    wt = ui.checkBox_S2.isChecked()
    armed = False
    if wt and (s3 or s4) and ui.checkBox_S1.isChecked():
        _append_marker(extra, "ASYNC_START")
        armed = True

    def _one(step: int) -> Optional[str]:
        try:
            volts = _resolve_phase(
                _plain(ui, "textEdit_S%d_AC_VOLT" % step),
                _plain(ui, "textEdit_S%d_AC_VOLT_2" % step),
                _plain(ui, "textEdit_S%d_AC_VOLT_3" % step),
                un1,
                un2,
                un3,
            )
            ticks = int(
                SetTimeFunction(
                    float(_plain(ui, "textEdit_S%d_TIME" % step)),
                    getattr(ui, "comboBox_S%d_TIME" % step).currentText(),
                )
            )
        except (TypeError, ValueError) as exc:
            return "10min过压 step%d 电压或时间无效: %s" % (step, exc)
        _append_volts(extra, phase, volts[0], volts[1], volts[2], chroma)
        _append_hold(extra, ticks)
        return None

    if s3:
        if not armed and wt:
            _append_marker(extra, "ASYNC_START")
            armed = True
        err = _one(3)
        if err:
            return _finish(base, [], err)
    if s4:
        if not armed and wt:
            _append_marker(extra, "ASYNC_START")
            armed = True
        err = _one(4)
        if err:
            return _finish(base, [], err)
    if armed:
        _append_marker(extra, "WAIT_END")
    return _finish(base, extra)
