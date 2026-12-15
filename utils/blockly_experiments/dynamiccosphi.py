# -*- coding: utf-8 -*-
"""动态 Cos(φ)：功率档按步骤③基准功率缩放后重下直流曲线。驻留是台架等待。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    from utils.blockly_experiments.staticcosphi import plan_cosphi_rows

    return plan_cosphi_rows(actions, store, context, scale=True)
