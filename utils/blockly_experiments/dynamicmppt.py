# -*- coding: utf-8 -*-
"""动态 MPPT 积木队列。斜坡和驻留仍留在原来的采集查询上。"""
from __future__ import annotations

from utils.blockly_experiments.staticmppt import (
    apply_sentence,
    apply_widgets,
    context_values,
    itech_factors,
    itech_get_iv,
    itech_resolver,
    open_dialog,
    queue_from_commands,
)


def plan_rows(actions, store, context):
    from utils.dynamic_mppt_plan import build_dynamic_mppt_plan
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE

    ui = open_dialog("dialogs.Dialog_thaidynamicmppt", "Ui_Dialog_thaidynamicmppt")
    apply_widgets(ui, context_values(context))
    apply_sentence(ui, actions)
    try:
        plan = build_dynamic_mppt_plan(
            ui,
            get_iv_fn=itech_get_iv,
            per_dc_factor=itech_factors(),
            command_list_dc=DC_MODE_PREAMBLE,
            wt_config_dict={},
            dc_iv_resolver=itech_resolver,
        )
    except Exception as exc:
        return [], [], [str(exc)]
    if not plan.get("ok"):
        return [], [], [plan.get("error") or "动态 MPPT 计划失败"]
    rows = queue_from_commands(plan.get("commands") or [], actions, ui)
    if not rows:
        return [], [], ["动态 MPPT 没有生成仪器命令"]
    return rows, [], []
