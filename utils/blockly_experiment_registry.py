# -*- coding: utf-8 -*-
"""按试验名把积木句子交给该试验自己的规划。没有对应文件就继续走通用规划。"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_DIR = Path(__file__).resolve().parent / "blockly_experiments"


def experiment_key(actions: Sequence[Dict[str, Any]]) -> str:
    """句子里的试验块。重连仍走原来的规划，这里返回空。"""
    from utils.blockly_bench_rows import test_key_from_block

    found = ""
    for item in actions or []:
        if not isinstance(item, dict) or item.get("op") != "bench_test":
            continue
        key = test_key_from_block(item.get("key")).strip().lower().replace("-", "_")
        if not key or key in ("reconnect", "chonglian"):
            continue
        found = key
        break
    if not _KEY_RE.match(found or ""):
        return ""
    return found


def try_plan_experiment(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Optional[Tuple[List[List[Any]], List[str], List[str]]]:
    """有 utils/blockly_experiments/<试验>.py 且 plan_rows 返回三元组时用它。

    plan_rows 返回 None 表示这一句仍交给通用规划。
    """
    key = experiment_key(actions)
    if not key:
        return None
    path = _DIR / ("%s.py" % key)
    if not path.is_file():
        return None
    module = _load(key, path)
    plan = getattr(module, "plan_rows", None)
    if not callable(plan):
        return None
    planned = plan(actions, store, context)
    if planned is None:
        return None
    rows, skipped, errors = planned
    return list(rows or []), list(skipped or []), list(errors or [])


def _load(key: str, path: Path) -> Any:
    name = "blockly_experiments_%s" % key
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError("无法加载积木规划 %s" % path.name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
