# -*- coding: utf-8 -*-
from pathlib import Path


def test_ws_presence_keeps_one_ping_thread():
    src = Path(__file__).resolve().parents[1] / "agent" / "ws_gateway.py"
    text = src.read_text(encoding="utf-8")
    assert "self._ping_thread = None" in text
    assert "if ping_thread is None or not ping_thread.is_alive():" in text
    assert "threading.Thread(target=ping_loop, name=\"solar-ws-ping\", daemon=True).start()" not in text
