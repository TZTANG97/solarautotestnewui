# -*- coding: utf-8 -*-
"""巴西过欠频稳定性积木队列。扫频点用 build_immun_freq_sweep_points，频率用 append_freq_set。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.ovuf import (
    _muted,
    apply_boot,
    apply_named_pairs,
    bench_boot_row,
    chroma_flag,
    enabled_steps,
    prepare_bench_ui,
    split_power_program,
    _finish,
)


def _idn(dwell: int, *, first_col6: bool) -> List[Any]:
    row = ["" for _ in range(10)]
    row[0], row[1], row[2] = "AC", "query", "*IDN?"
    if first_col6:
        row[6] = int(dwell)
    else:
        row[9] = int(dwell)
    return row


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """与 thaiguoqianpin_immunSend 一致：S3 首点驻留在 col6，其后各步都在 col9。"""
    from dialogs.Dialog_thaiguoqianpin_immun import Ui_Dialog_thaiguoqianpin_immun
    from utils.ac_scpi_commands import append_freq_set
    from utils.immun_freq_sweep import build_immun_freq_sweep_points
    from utils.reconnect_blockly import plan_reconnect_rows
    from utils.time_helpers import SetTimeFunction

    power, program = split_power_program(actions)
    base = plan_reconnect_rows(power, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaiguoqianpin_immun, power, context)
    names = []
    for step in enabled_steps(ui, range(3, 12)):
        names.append(
            (
                "textEdit_S%d_AC_FR_Start" % step,
                "textEdit_S%d_AC_FR_End" % step,
                "textEdit_S%d_TIME" % step,
                "comboBox_S%d_TIME" % step,
            )
        )
    with _muted(ui):
        apply_boot(ui, program, 0, "textEdit_S1_TIME", "comboBox_S1_TIME")
        apply_named_pairs(ui, program, names)
    phase = ui.comboBox_S1_AC_2.currentText()
    chroma = chroma_flag(context)
    rate_s = None
    if ui.checkBox_RATE.isChecked():
        try:
            tenths = SetTimeFunction(
                float(ui.textEdit_S2_RATE_TIME.toPlainText().strip() or "0"),
                ui.comboBox_S2_RATE_TIME.currentText(),
            )
        except (TypeError, ValueError):
            return _finish(base, [], "巴西过欠频稳定性更新率无效")
        if int(tenths) <= 0:
            return _finish(base, [], "巴西过欠频稳定性更新率无效")
        rate_s = int(tenths) / 10.0
    rate_wait = int(round((rate_s or 1.0) * 10))

    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    for step in range(3, 12):
        box = getattr(ui, "checkBox_S%d" % step, None)
        if box is None or not box.isChecked():
            continue
        try:
            start = getattr(ui, "textEdit_S%d_AC_FR_Start" % step).toPlainText()
            end = getattr(ui, "textEdit_S%d_AC_FR_End" % step).toPlainText()
            ticks = int(
                SetTimeFunction(
                    float(getattr(ui, "textEdit_S%d_TIME" % step).toPlainText()),
                    getattr(ui, "comboBox_S%d_TIME" % step).currentText(),
                )
            )
        except (TypeError, ValueError, AttributeError):
            return _finish(base, [], "巴西过欠频稳定性 step%d 频率或时间无效" % step)
        step_rate = getattr(ui, "checkBox_S%d_RATE" % step).isChecked()
        points = build_immun_freq_sweep_points(
            float(start),
            float(end),
            duration_s=ticks / 10.0,
            rate_s=float(rate_s or 1.0),
            use_rate=bool(rate_s) and bool(step_rate),
        )
        # 步上的更新率勾选决定驻留用更新率还是整段时长，与 Send 的 if checkBox_Sn_RATE 一致。
        dwell = rate_wait if step_rate else ticks
        for index, point in enumerate(points):
            append_freq_set(extra, phase, str(point), edit_all=True, chroma_61800=chroma)
            # 对话框里只有 S3 的第一个点把驻留放在 col6，S4 起全部放 col9。
            extra.append(_idn(dwell, first_col6=(step == 3 and index == 0)))
    return _finish(base, extra)
