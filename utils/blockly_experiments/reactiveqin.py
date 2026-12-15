# -*- coding: utf-8 -*-
"""无功注入：按积木句子里的功率和 Q 阶梯生成队列。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.blockly_experiments.reactiveqcap import plan_q_matrix
from utils.reactive_qin_commands import build_reactive_qin_plan


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    return plan_q_matrix(
        actions,
        store,
        context,
        builder=build_reactive_qin_plan,
        test_key="reactiveqin",
    )
