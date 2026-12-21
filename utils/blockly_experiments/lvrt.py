# -*- coding: utf-8 -*-
"""低电压穿越积木队列。跌落驻留留在原查询行，段间并网等待不发给交流源。"""
from __future__ import annotations

from utils.blockly_experiments.staticmppt import (
    apply_sentence,
    apply_widgets,
    context_values,
    itech_resolver,
    open_dialog,
    queue_from_commands,
)


def plan_rows(actions, store, context):
    from utils.lvrt_commands import build_lvrt_plan

    ui = open_dialog("dialogs.Dialog_thailvrt", "Ui_Dialog_thailvrt")
    apply_widgets(ui, context_values(context))
    apply_sentence(ui, actions)
    try:
        plan = build_lvrt_plan(ui, wt_config_dict={}, dc_iv_resolver=itech_resolver)
    except Exception as exc:
        return [], [], [str(exc)]
    if not plan.get("ok"):
        return [], [], [plan.get("error") or "低电压穿越计划失败"]
    rows = queue_from_commands(plan.get("commands") or [], actions, ui)
    if not rows:
        return [], [], ["低电压穿越没有生成仪器命令"]
    return rows, [], []
