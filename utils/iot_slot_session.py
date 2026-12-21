# -*- coding: utf-8 -*-
"""工控机槽位是否还连着，供 status.json 心跳。网页「已连接」只认这份标记。"""
from __future__ import annotations

from typing import Iterable


def session_open(
    *,
    connected: bool = False,
    handle_open: bool = False,
    button_texts: Iterable[str] = (),
) -> bool:
    """控制器旗标、句柄还在、或按钮已是「取消连接」，都算这路还连着。

    开跑后旗标偶尔被清掉，只看 connected 会把交流源、直流源报成未连接。
    """
    if connected or handle_open:
        return True
    for text in button_texts:
        if "取消" in str(text or ""):
            return True
    return False
