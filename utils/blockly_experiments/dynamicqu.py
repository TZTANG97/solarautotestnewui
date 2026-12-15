# -*- coding: utf-8 -*-
"""动态 Q(U)：电压档与功率档一一对应，命令与 build_dynamic_qu_plan 相同。

驻留走台架等待。功率计勾上时才包连续录标记。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    from utils.blockly_experiments.staticqu import plan_qu_rows

    return plan_qu_rows(actions, store, context, project="动态QU", async_always=False)
