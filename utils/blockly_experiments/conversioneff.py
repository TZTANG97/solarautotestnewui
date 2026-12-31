# -*- coding: utf-8 -*-
"""转换效率积木队列。功率段采集留在 CONV_SEG，只用功率计 1 时交直流都在这一台。"""
from __future__ import annotations

from utils.blockly_experiments.staticmppt import (
    apply_sentence,
    apply_widgets,
    context_values,
    itech_factors,
    itech_resolver,
    open_dialog,
    queue_from_commands,
    settle_tenths,
)


def plan_rows(actions, store, context):
    from utils.conversion_efficiency import build_conversion_efficiency_plan

    ui = open_dialog("dialogs.Dialog_thaiconversioneff", "Ui_Dialog_thaiconversioneff")
    values = context_values(context)
    apply_widgets(ui, values)
    apply_sentence(ui, actions)
    from utils.conversion_meter_apply import apply_conversion_meter_widgets

    # 句子盖过旧表之后，再把功率计测量项写回当前型号页。
    apply_conversion_meter_widgets(ui, values)
    try:
        plan = build_conversion_efficiency_plan(
            ui,
            wt_config_dict={},
            dc_iv_resolver=itech_resolver,
            per_dc_factor=itech_factors(),
        )
    except Exception as exc:
        return [], [], [str(exc)]
    if not plan.get("ok"):
        return [], [], [plan.get("error") or "转换效率计划失败"]
    rows = queue_from_commands(
        plan.get("commands") or [],
        actions,
        ui,
        settle_tenths(ui, plan),
    )
    if not rows:
        return [], [], ["转换效率没有生成仪器命令"]
    return rows, [], []
