# -*- coding: utf-8 -*-
"""电压适应性压带：界面分列，下发仍是 start-end@dwell。"""
from __future__ import annotations

import re
from typing import List, Sequence, Tuple

_BAND_RE = re.compile(
    r"^\s*(?P<start>\d+(?:\.\d+)?)\s*(?:[-~～]\s*(?P<end>\d+(?:\.\d+)?))?"
    r"(?:\s*@\s*(?P<dwell>\d+(?:\.\d+)?)\s*(?:秒|[sS]|分钟|min|毫秒|ms)?)?\s*$"
)


def parse_voltage_adapt_bands(raw: str) -> List[Tuple[str, str, str]]:
    text = str(raw or "").replace("\r\n", "\n").replace("\n", ",").strip()
    if not text:
        return []
    rows: List[Tuple[str, str, str]] = []
    for chunk in re.split(r"[,，;；]+", text):
        piece = chunk.strip()
        if not piece or piece.startswith("#"):
            continue
        matched = _BAND_RE.match(piece)
        if not matched:
            rows.append((piece, piece, "30"))
            continue
        start = matched.group("start") or ""
        end = matched.group("end") or start
        dwell = matched.group("dwell") or "30"
        rows.append((start, end, dwell))
    return rows


def join_voltage_adapt_bands(rows: Sequence[Tuple[str, str, str]]) -> str:
    parts = []
    for start, end, dwell in rows or []:
        start_text = str(start or "").strip()
        if not start_text:
            continue
        end_text = str(end or "").strip() or start_text
        dwell_text = str(dwell or "").strip() or "30"
        parts.append("%s-%s@%s" % (start_text, end_text, dwell_text))
    return ",".join(parts)
