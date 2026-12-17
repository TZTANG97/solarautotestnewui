# -*- coding: utf-8 -*-
"""ROCOF保护积木队列。扫频步长认句子里的 RocofRate，再交给 append_enabled_rocof_bands。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.ovuf import (
    _muted,
    _set_plain,
    apply_boot,
    apply_named_pairs,
    bench_boot_row,
    chroma_flag,
    enabled_steps,
    page_on,
    prepare_bench_ui,
    program_texts,
    split_power_program,
    _finish,
)


def apply_rocof_rates(ui: Any, program: Sequence[Dict[str, Any]], steps: Sequence[int]) -> None:
    rates = program_texts(program, "RocofRate")
    for step, rate in zip(steps, rates):
        text = str(rate or "").strip()
        if text:
            _set_plain(ui, "textEdit_S%d_rocof_hz_s_rocof" % step, text)


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """S5/S6 不在积木白名单里，勾选以 widgets 为准，避免对话框默认四段被漏掉或硬加。"""
    from dialogs.Dialog_thairocof import Ui_Dialog_thairocof
    from utils.frequency_adaptability_commands import _row_wt_async_marker, read_update_rate
    from utils.reconnect_blockly import plan_reconnect_rows
    from utils.rocof_commands import append_enabled_rocof_bands

    from utils.rocof_band_list import (
        ROCOF_BAND_LIST_KEY,
        parse_rocof_band_list,
        sync_rocof_rows_to_ui,
    )

    power, program = split_power_program(actions)
    base = plan_reconnect_rows(power, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thairocof, power, context)
    # prepare 时信号被挡住，JSON 写到隐藏框后不会自动灌卡片；这里补一次。
    hidden = getattr(ui, ROCOF_BAND_LIST_KEY, None)
    if hidden is not None and hasattr(hidden, "toPlainText"):
        sync_rocof_rows_to_ui(ui, parse_rocof_band_list(hidden.toPlainText()))
        band = getattr(ui, "rocofBandList", None)
        if band is not None and hasattr(band, "set_rows"):
            band.set_rows(parse_rocof_band_list(hidden.toPlainText()))
    names = []
    steps: List[int] = []
    if page_on(ui, "checkBox_rocof_page", True):
        for step in enabled_steps(ui, range(3, 9)):
            steps.append(step)
            names.append(
                (
                    "textEdit_S%d_freq_start_rocof" % step,
                    "textEdit_S%d_freq_end_rocof" % step,
                    "textEdit_S%d_test_duration_rocof" % step,
                    "comboBox_S%d_test_time_unit_rocof" % step,
                )
            )
    with _muted(ui):
        apply_boot(ui, program, 0, "textEdit_S1_TIME", "comboBox_S1_TIME")
        apply_named_pairs(ui, program, names)
        apply_rocof_rates(ui, program, steps)
    phase = ui.comboBox_S1_AC_2.currentText()
    chroma = chroma_flag(context)
    ok_rate, _err, rate_interval_s, _per = read_update_rate(ui)
    if not ok_rate:
        rate_interval_s = 0.05
    dt_s = float(rate_interval_s) if rate_interval_s else 0.05
    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    band: List[Any] = []
    wt_on = ui.checkBox_S2.isChecked()
    ok_bands, band_err, _metas, _armed, _sweep = append_enabled_rocof_bands(
        ui,
        band,
        phase,
        list(range(3, 9)),
        dt_s=dt_s,
        wt_armed=wt_on,
        chroma_61800=chroma,
    )
    if not ok_bands:
        return _finish(base, [], band_err or "ROCOF 频带无效")
    if wt_on and any(len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in band):
        band.append(_row_wt_async_marker("WAIT_END"))
    extra.extend(band)
    return _finish(base, extra)
