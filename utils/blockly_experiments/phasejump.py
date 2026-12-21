# -*- coding: utf-8 -*-
"""相角突变积木队列。扰动仍用对话框里已证实的致茂相位差命令。"""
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
    from utils.phase_jump_commands import build_phase_jump_plan

    ui = open_dialog("dialogs.Dialog_thaiphasejump", "Ui_Dialog_thaiphasejump")
    apply_widgets(ui, context_values(context))
    apply_sentence(ui, actions)
    try:
        plan = build_phase_jump_plan(
            ui,
            ac_brand="chroma",
            wt_config_dict={},
            dc_iv_resolver=itech_resolver,
        )
    except Exception as exc:
        return [], [], [str(exc)]
    if not plan.get("ok"):
        return [], [], [plan.get("error") or "相角突变计划失败"]
    rows = queue_from_commands(plan.get("commands") or [], actions, ui)
    if not rows:
        return [], [], ["相角突变没有生成仪器命令"]
    return rows, [], []
