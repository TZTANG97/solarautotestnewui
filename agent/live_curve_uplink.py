# -*- coding: utf-8 -*-
"""每 2 秒把尚未确认的采点成批送出。MQTT 发出后仍以服务端连续序号为准。"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Optional

from utils import live_curve_buffer as buf

logger = logging.getLogger("solar.agent.curve")

_thread: Optional[threading.Thread] = None
_stop = threading.Event()


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def publish_curve_batch(
    *,
    pythonid: str,
    job_id: int,
    points: list,
) -> bool:
    from agent.mqtt_publish import build_curve_points_payload, get_config, publish_json

    payload = build_curve_points_payload(pythonid=pythonid, job_id=job_id, points=points)
    return bool(publish_json(get_config(), pythonid=pythonid, payload=payload))


def _uplink_job(client: Any, job_id: int, base: Path, pythonid: str) -> int:
    local_ack = buf.acked_seq(root=base)
    try:
        remote = client.curve_ack(job_id)
        remote_ack = int((remote or {}).get("ackedSeq") or (remote or {}).get("acked_seq") or 0)
        if remote_ack > local_ack:
            local_ack = buf.mark_acked(remote_ack, job_id=job_id, root=base)
    except Exception as exc:
        logger.debug("曲线确认查询失败 job=%s: %s", job_id, exc)
    points = buf.unacked_points(root=base)
    if not points:
        return local_ack
    pid = str(pythonid or getattr(client, "pythonid", "") or "")
    try:
        publish_curve_batch(pythonid=pid, job_id=job_id, points=points)
    except Exception as exc:
        logger.debug("MQTT 曲线发送失败 job=%s: %s", job_id, exc)
    try:
        reply = client.append_curve_points(job_id, points)
    except Exception as exc:
        logger.info("曲线补传失败 job=%s: %s", job_id, exc)
        return local_ack
    data = reply.get("data") if isinstance(reply, dict) and isinstance(reply.get("data"), dict) else reply
    try:
        acked = int((data or {}).get("ackedSeq") or (data or {}).get("acked_seq") or 0)
    except (TypeError, ValueError):
        acked = 0
    if acked > 0:
        return buf.mark_acked(acked, job_id=job_id, root=base)
    return local_ack


def uplink_once(client: Any, *, root: Optional[Path] = None, pythonid: str = "") -> int:
    """发送一批未确认点。返回服务端连续确认到的序号；失败返回本地已确认序号。"""
    base = Path(root) if root is not None else _repo_root()
    for old_id in buf.leftover_job_ids(root=base):
        try:
            _uplink_job(client, int(old_id), buf.job_root(old_id, root=base), pythonid)
        except Exception as exc:
            logger.debug("上一局曲线补传跳过 job=%s: %s", old_id, exc)
    job_id = buf.current_job_id(root=base)
    if job_id <= 0:
        return buf.acked_seq(root=base)
    return _uplink_job(client, job_id, base, pythonid)


def _loop(client: Any, root: Path) -> None:
    while not _stop.wait(2.0):
        try:
            uplink_once(client, root=root)
        except Exception as exc:
            logger.debug("曲线上行跳过: %s", exc)


def start_uplink(client: Any, *, root: Optional[Path] = None) -> None:
    global _thread
    if _thread is not None and _thread.is_alive():
        return
    _stop.clear()
    base = Path(root) if root is not None else _repo_root()
    _thread = threading.Thread(
        target=_loop, args=(client, base), name="live-curve-uplink", daemon=True
    )
    _thread.start()
