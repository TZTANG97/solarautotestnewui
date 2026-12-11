# -*- coding: utf-8 -*-
"""IOT 按日期向本机要日志：打包后走现有运维日志上传。"""
from __future__ import annotations

import logging
import threading
from typing import Any, Dict, Set

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_seen: Set[str] = set()


def handle_fetch_logs(action: Dict[str, Any]) -> None:
    request_id = str((action or {}).get("requestId") or (action or {}).get("request_id") or "").strip()
    with _lock:
        if request_id and request_id in _seen:
            return
        if request_id:
            _seen.add(request_id)
    date_from = str((action or {}).get("dateFrom") or (action or {}).get("date_from") or "").strip()
    date_to = str((action or {}).get("dateTo") or (action or {}).get("date_to") or date_from).strip()
    try:
        from utils.ops_log_bundle import upload_logs_for_range

        url = upload_logs_for_range(date_from, date_to)
        logger.info("已按日期上传日志 %s 至 %s", date_from, date_to)
        if not url:
            logger.info("日志已上传，IOT 没有返回地址")
    except Exception as exc:
        logger.warning("按日期取日志失败: %s", exc)
        try:
            from agent.process_control import repo_root
            from utils.iot_error_journal import record_error

            record_error(
                "ops",
                "按日期取日志失败: {0}".format(str(exc)[:300]),
                base_dir=repo_root(),
                source="fetch_logs",
            )
        except Exception:
            logger.debug("取日志失败未能写入报错流水", exc_info=True)
