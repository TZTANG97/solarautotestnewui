# -*- coding: utf-8 -*-
"""结束闪变时，停测量不能堵在界面线程上。"""
from __future__ import annotations

import threading
import time

from utils.wt_flicker_scpi import request_flicker_stop


def test_stop_returns_while_instrument_write_is_stuck():
    started = threading.Event()
    release = threading.Event()

    class _Handle:
        timeout = 10000

        def write(self, _cmd: str) -> None:
            started.set()
            release.wait(2)

    began = time.perf_counter()
    request_flicker_stop(_Handle(), timeout_ms=200)
    assert time.perf_counter() - began < 0.3
    assert started.wait(1)
    release.set()


def test_stop_sends_flicker_stop_then_restores_timeout():
    seen = []

    class _Handle:
        timeout = 10000

        def write(self, cmd: str) -> None:
            seen.append((cmd, self.timeout))

    handle = _Handle()
    request_flicker_stop(handle, timeout_ms=1500)
    deadline = time.time() + 1
    while not seen and time.time() < deadline:
        time.sleep(0.01)
    assert seen == [("FLICKER:STOP", 1500)]
    time.sleep(0.05)
    assert handle.timeout == 10000
