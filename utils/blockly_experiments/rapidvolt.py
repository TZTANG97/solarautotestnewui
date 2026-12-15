# -*- coding: utf-8 -*-
"""快速电压变化积木队列。各阶跃的保持时间留在原查询行。"""
from __future__ import annotations

from utils.blockly_experiments.staticmppt import (
    apply_widgets,
    context_values,
    itech_factors,
    itech_resolver,
    open_dialog,
    queue_from_commands,
)


def plan_rows(actions, store, context):
    from utils.rapid_volt_commands import build_rapid_volt_plan

    ui = open_dialog("dialogs.Dialog_thairapidvolt", "Ui_Dialog_thairapidvolt")
    apply_widgets(ui, context_values(context))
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
