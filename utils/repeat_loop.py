# -*- coding: utf-8 -*-
"""固定线程循环：同一条后台线程反复执行，不再每次新建 Timer 线程。"""
from __future__ import annotations

import time
from typing import Callable, Optional


def run_forever(
    tick: Callable[[], None],
    interval_sec: float,
    *,
    on_error: Optional[Callable[[BaseException], None]] = None,
    stop_when: Optional[Callable[[], bool]] = None,
) -> None:
    interval = max(0.01, float(interval_sec))
    while True:
        if stop_when is not None and stop_when():
            return
        started = time.monotonic()
        try:
            tick()
        except Exception as exc:
            if on_error is not None:
                try:
                    on_error(exc)
                except Exception:
                    pass
        remain = interval - (time.monotonic() - started)
        if remain > 0:
            time.sleep(remain)
