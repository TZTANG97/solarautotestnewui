# -*- coding: utf-8 -*-
"""电压适应性积木队列。压带优先走电压 list，调用 append_enabled_bands。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.ovuf import (
    bench_boot_row,
    chroma_flag,
    prepare_bench_ui,
    _finish,
)


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """list 文本原样交给 parse_voltage_ladder_text。264.5 与 312 不改数。"""
    from dialogs.Dialog_thaivoltageadaptability import Ui_Dialog_thaivoltageadaptability
    from utils.reconnect_blockly import plan_reconnect_rows
    from utils.voltage_adaptability_commands import (
        _row_wt_async_marker,
        append_enabled_bands,
        read_update_rate,
        want_split_ov_uv_recording,
    )

    base = plan_reconnect_rows(actions, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaivoltageadaptability, actions, context)
    phase = ui.comboBox_S1_AC_2.currentText()
    chroma = chroma_flag(context)
    ok, err, rate_interval_s, per_second = read_update_rate(ui)
    if not ok:
        return _finish(base, [], err or "电压适应性更新率无效")
    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    band: List[Any] = []
    wt_on = ui.checkBox_S2.isChecked()
    wt_armed = wt_on
    kw = {
        "rate_interval_s": rate_interval_s,
        "per_second_range": per_second,
        "global_rate_on": rate_interval_s is not None,
        "chroma_61800": chroma,
    }
    if want_split_ov_uv_recording(ui):
        ok_bands, band_err, metas_of, wt_armed = append_enabled_bands(
            ui, band, phase, list(range(3, 12)), "guoya", "checkBox_guoya_page",
            wt_armed=wt_armed, **kw,
        )
        if ok_bands and metas_of and wt_on:
            band.append(_row_wt_async_marker("WAIT_END"))
            wt_armed = True
        if ok_bands:
            ok_bands, band_err, metas_uf, wt_armed = append_enabled_bands(
                ui, band, phase, list(range(12, 21)), "qianya", "checkBox_qianya_page",
                wt_armed=wt_armed, **kw,
            )
            if ok_bands and metas_uf and wt_on:
                band.append(_row_wt_async_marker("WAIT_END"))
    else:
        ok_bands, band_err, _metas, wt_armed = append_enabled_bands(
            ui, band, phase, list(range(3, 12)), "guoya", "checkBox_guoya_page",
            wt_armed=wt_armed, **kw,
        )
        if ok_bands:
            ok_bands, band_err, _metas, wt_armed = append_enabled_bands(
                ui, band, phase, list(range(12, 21)), "qianya", "checkBox_qianya_page",
                wt_armed=wt_armed, **kw,
            )
        if ok_bands and wt_on and any(
            len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in band
        ):
            band.append(_row_wt_async_marker("WAIT_END"))
    if not ok_bands:
        return _finish(base, [], band_err or "电压适应性压带无效")
    extra.extend(band)
    return _finish(base, extra)
