# -*- coding: utf-8 -*-
"""频率适应性积木队列。频带直接调用 append_enabled_bands，不另写扫频。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.ovuf import (
    bench_boot_row,
    prepare_bench_ui,
    _finish,
)


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """过频 3–11、欠频 12–20。更新率没进积木白名单时用 widgets 里的勾选。"""
    from dialogs.Dialog_thaifrequencyadaptability import Ui_Dialog_thaifrequencyadaptability
    from utils.frequency_adaptability_commands import (
        _row_wt_async_marker,
        append_enabled_bands,
        read_update_rate,
    )
    from utils.reconnect_blockly import plan_reconnect_rows

    base = plan_reconnect_rows(actions, store, context)
    if base[2]:
        return base
    ui = prepare_bench_ui(Ui_Dialog_thaifrequencyadaptability, actions, context)
    phase = ui.comboBox_S1_AC_2.currentText()
    ok, err, rate_interval_s, per_second = read_update_rate(ui)
    if not ok:
        return _finish(base, [], err or "频率适应性更新率无效")
    extra: List[Any] = []
    boot = bench_boot_row(ui)
    if boot:
        extra.append(boot)
    band: List[Any] = []
    wt_on = ui.checkBox_S2.isChecked()
    wt_armed = wt_on
    rate_on = rate_interval_s is not None
    ok_bands, band_err, _metas, wt_armed = append_enabled_bands(
        ui,
        band,
        phase,
        list(range(3, 12)),
        "guopin",
        "checkBox_guopin_page",
        rate_interval_s=rate_interval_s,
        per_second_range=per_second,
        global_rate_on=rate_on,
        wt_armed=wt_armed,
    )
    if ok_bands:
        ok_bands, band_err, _metas, wt_armed = append_enabled_bands(
            ui,
            band,
            phase,
            list(range(12, 21)),
            "qianpin",
            "checkBox_qianpin_page",
            rate_interval_s=rate_interval_s,
            per_second_range=per_second,
            global_rate_on=rate_on,
            wt_armed=wt_armed,
        )
    if not ok_bands:
        return _finish(base, [], band_err or "频率适应性频带无效")
    if wt_on and any(len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START" for row in band):
        band.append(_row_wt_async_marker("WAIT_END"))
    extra.extend(band)
    return _finish(base, extra)
