# -*- coding: utf-8 -*-
"""桌面启动后挂上电源实测小窗，并在试验期间采功率计曲线点。"""
from __future__ import annotations

import sys
import threading
from typing import Any, Optional

_watch = None
_curve_on = False
_uplink_started = False


def _mod() -> Any:
    return sys.modules.get("__main__") or sys.modules.get("SCPITestWave")


def _start_gui_uplink() -> None:
    global _uplink_started
    if _uplink_started:
        return
    try:
        from agent.client import IotSolarClient
        from agent.config import load_config
        from agent.live_curve_uplink import start_uplink

        cfg = load_config(None)
        if not cfg.agent_token or str(cfg.agent_token).startswith("请填写"):
            return
        pythonid = ""
        try:
            import json
            from pathlib import Path

            raw = json.loads(
                (Path(__file__).resolve().parent.parent / "config" / "solar_agent.json").read_text(
                    encoding="utf-8"
                )
            )
            pythonid = str(raw.get("pythonid") or raw.get("python_id") or "")
        except Exception:
            pythonid = ""
        client = IotSolarClient(cfg.iot_base, cfg.agent_token, pythonid=pythonid)
        start_uplink(client)
        _uplink_started = True
    except Exception:
        return


def install_desktop_live_hooks(main_window) -> None:
    from PyQt5.QtCore import QTimer

    from components.supply_live_panel import attach_supply_live_panel
    from utils.live_curve_buffer import start_session
    from utils.live_curve_sampler import start_sampler, stop_sampler
    from utils.supply_live_snapshot import collect_supply_rows, experiment_running

    def _reader():
        mod = _mod()
        if mod is None or experiment_running(mod):
            return []
        return collect_supply_rows(mod)

    def _running():
        mod = _mod()
        return bool(mod is not None and experiment_running(mod))

    attach_supply_live_panel(main_window, _reader, _running)
    _start_gui_uplink()

    global _watch
    _watch = QTimer(main_window)
    _watch.setInterval(500)

    def _tick():
        global _curve_on
        running = _running()
        if running and not _curve_on:
            try:
                from utils.iot_local_run import current_local_job_id

                start_session(int(current_local_job_id() or 0))
            except Exception:
                start_session(0)
            start_sampler()
            _curve_on = True
        elif (not running) and _curve_on:
            stop_sampler()
            _curve_on = False

    _watch.timeout.connect(_tick)
    _watch.start()
    _tick()
