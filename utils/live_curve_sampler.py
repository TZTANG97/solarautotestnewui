# -*- coding: utf-8 -*-
"""试验中每秒从功率计已采到的最新行取一个点。不另向电源查询。"""
from __future__ import annotations

import threading
import time
from typing import Callable, Optional

from utils import live_curve_buffer as buf

_thread: Optional[threading.Thread] = None
_stop = threading.Event()
_job_lookup: Optional[Callable[[], int]] = None


def _current_measures():
    try:
        from utils.wt_scpi_session import latest_cloud_measures

        return latest_cloud_measures()
    except Exception:
        return None


def _resolve_job_id() -> int:
    if _job_lookup is not None:
        try:
            jid = int(_job_lookup() or 0)
            if jid > 0:
                return jid
        except Exception:
            pass
    try:
        from utils.iot_local_run import current_local_job_id

        jid = current_local_job_id()
        if jid:
            return int(jid)
    except Exception:
        pass
    return 0


def _loop(root) -> None:
    while not _stop.wait(1.0):
        try:
            jid = _resolve_job_id()
            if jid > 0:
                buf.bind_job_id(jid, root=root)
            buf.append_sample(_current_measures(), root=root)
        except Exception:
            continue


def start_sampler(*, job_lookup: Optional[Callable[[], int]] = None, root=None) -> None:
    global _thread, _job_lookup
    _job_lookup = job_lookup
    state = buf.session_state(root=root)
    if not state.get("active"):
        buf.start_session(_resolve_job_id(), root=root)
    if _thread is not None and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, args=(root,), name="live-curve-sample", daemon=True)
    _thread.start()


def stop_sampler(*, root=None) -> None:
    global _thread
    _stop.set()
    thread = _thread
    if thread is not None and thread.is_alive():
        thread.join(timeout=1.5)
    _thread = None
    buf.stop_session(root=root)
