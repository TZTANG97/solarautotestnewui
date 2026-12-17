# -*- coding: utf-8 -*-
"""快速电压变化积木队列。各阶跃的保持时间留在原查询行。"""
from __future__ import annotations

from utils.blockly_experiments.staticmppt import (
    apply_sentence,
    apply_widgets,
    context_values,
    itech_factors,
    itech_resolver,
    open_dialog,
    queue_from_commands,
)


def plan_rows(actions, store, context):
    from utils.rapid_volt_commands import build_rapid_volt_plan
    from utils.rapidvolt_band_list import (
        RAPIDVOLT_BAND_LIST_KEY,
        parse_rapidvolt_band_list,
        refresh_rapidvolt_band_list_from_slots,
        sync_rapidvolt_rows_to_ui,
    )

    ui = open_dialog("dialogs.Dialog_thairapidvolt", "Ui_Dialog_thairapidvolt")
    values = context_values(context)
    apply_widgets(ui, values)
    # prepare/apply 时信号可能被挡。有列表键才信 JSON；否则从已写入的槽位反推，避免默认四段盖掉交接槽位。
    if RAPIDVOLT_BAND_LIST_KEY in values:
        rows = parse_rapidvolt_band_list(values.get(RAPIDVOLT_BAND_LIST_KEY))
        sync_rapidvolt_rows_to_ui(ui, rows)
        band = getattr(ui, "rapidvoltBandList", None)
        if band is not None and hasattr(band, "set_rows"):
            band.set_rows(rows)
    else:
        refresh_rapidvolt_band_list_from_slots(ui)
    apply_sentence(ui, actions)
    try:
        plan = build_rapid_volt_plan(
            ui,
            wt_config_dict={},
            dc_iv_resolver=itech_resolver,
            per_dc_factor=itech_factors(),
        )
    except Exception as exc:
        return [], [], [str(exc)]
    if not plan.get("ok"):
        return [], [], [plan.get("error") or "快速电压变化计划失败"]
    rows = queue_from_commands(plan.get("commands") or [], actions, ui)
    if not rows:
        return [], [], ["快速电压变化没有生成仪器命令"]
    return rows, [], []
