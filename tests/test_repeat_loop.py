# -*- coding: utf-8 -*-
from __future__ import annotations

from utils.repeat_loop import run_forever


def test_run_forever_stops_and_survives_tick_error():
    calls = {"n": 0, "err": 0}

    def tick():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")

    def on_error(_exc):
        calls["err"] += 1

    run_forever(
        tick,
        0.01,
        on_error=on_error,
        stop_when=lambda: calls["n"] >= 3,
    )
    assert calls["n"] >= 3
    assert calls["err"] == 1
