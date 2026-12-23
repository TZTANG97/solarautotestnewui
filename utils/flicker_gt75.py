# -*- coding: utf-8 -*-
"""EN 50549 5.7.2.3.3：额定电流大于 75 A 的闪变。

现有 WT3000 / 德威创 IEC 闪变不走这里。只有对话框选了「EN 50549 >75A」才生成
0%…100% 分档命令，并在停录后把 CSV 落成处理器认得的功率档文件名。
"""
from __future__ import annotations

import re
import shutil
import time
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

DEFAULT_LEVELS = (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100)
ANGLES = (30, 50, 70, 85)
DEFAULT_DWELL_S = 600
DEFAULT_SETTLE_S = 30

_LEVEL_SPLIT = re.compile(r"[,，;；\s]+")


def parse_levels(text: str) -> List[int]:
    """解析功率档。空文本用 0,10,…,100。超出 0–100 或重复的档丢掉。"""
    raw = str(text or "").strip()
    if not raw:
        return list(DEFAULT_LEVELS)
    found: List[int] = []
    for part in _LEVEL_SPLIT.split(raw):
        token = part.strip().rstrip("%")
        if not token:
            continue
        try:
            level = int(float(token))
        except ValueError:
            continue
        if level < 0 or level > 100 or level in found:
            continue
        found.append(level)
    return found


def seconds_to_ticks(seconds: float) -> int:
    """命令队列等待按 0.1 秒计数。"""
    return max(1, int(round(float(seconds) * 10.0)))


def gt75_export_fields(phases: Sequence[int] = (1, 2, 3)) -> List[str]:
    """处理器要的 I*_fluc_Pst_角度。缺相时由处理器用剩下的相求均值。"""
    names: List[str] = []
    for phase in phases:
        for angle in ANGLES:
            names.append(f"I{int(phase)}_fluc_Pst_{int(angle)}")
    return names


def ensure_gt75_export_fields(fields: Optional[Iterable[str]]) -> List[str]:
    """在已勾选字段后面补上角度 Pst，不删操作员原来勾的列。"""
    out: List[str] = []
    seen = set()
    for item in list(fields or []) + gt75_export_fields():
        name = str(item or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def plan_gt75_steps(
    levels: Sequence[int],
    *,
    dwell_s: float = DEFAULT_DWELL_S,
    settle_s: float = DEFAULT_SETTLE_S,
) -> List[dict]:
    """每个功率档：改功率、等待稳定、开录、测满 Pst、停录。"""
    steps: List[dict] = []
    dwell = max(60.0, float(dwell_s or DEFAULT_DWELL_S))
    settle = max(0.0, float(settle_s or 0.0))
    for level in levels:
        steps.append({"kind": "power", "level": int(level)})
        if settle > 0:
            steps.append({"kind": "wait", "seconds": settle})
        steps.append({"kind": "dew_start", "level": int(level)})
        steps.append({"kind": "wait", "seconds": dwell, "measure": True})
        steps.append({"kind": "dew_stop", "level": int(level)})
    return steps


def canonical_level_csv(folder: Path, level: int) -> Path:
    """优先写成 10%.csv。同名已存在时加时分秒，结案仍能认出功率档。"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{int(level)}%.csv"
    if not dest.exists():
        return dest
    stamp = time.strftime("%H%M%S")
    return folder / f"{int(level)}%_{stamp}.csv"


def publish_gt75_csv(src: str, folder: str, level: int) -> str:
    """把这一档刚导出的 CSV 复制成功率档文件名，返回结案要认的路径。"""
    source = Path(str(src or ""))
    if not source.is_file():
        return str(src or "")
    dest = canonical_level_csv(Path(folder or source.parent), int(level))
    if source.resolve() != dest.resolve():
        shutil.copy2(source, dest)
    return str(dest)
