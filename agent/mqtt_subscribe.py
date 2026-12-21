# -*- coding: utf-8 -*-
"""订阅 IOT 经 MQTT 下发的命令（/EquCommand/{pythonid}），对齐温箱。

WS 离线时 startexper 仍可到达 Agent。
"""
from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable, Dict, List, Optional

from agent.mqtt_publish import MqttPublishConfig, get_config, resolve_publish_topic

logger = logging.getLogger("solar.agent.mqtt.sub")

JobHandler = Callable[[Dict[str, Any]], None]

_lock = threading.Lock()
_pending: List[Dict[str, Any]] = []
_handler: Optional[JobHandler] = None
_thread: Optional[threading.Thread] = None
_stop = threading.Event()
_client = None
_pythonid = ""


def set_job_handler(handler: Optional[JobHandler]) -> None:
    global _handler
    _handler = handler


def pop_pending_job() -> Optional[Dict[str, Any]]:
    with _lock:
        if not _pending:
            return None
        return _pending.pop(0)


def _enqueue_job(job: Dict[str, Any]) -> None:
    if _handler:
        try:
            _handler(job)
            return
        except Exception as exc:
            logger.warning("MQTT startexper handler 失败: %s", exc)
    with _lock:
        jid = int(job.get("id") or 0)
        global _pending
        if jid:
            _pending = [x for x in _pending if int(x.get("id") or 0) != jid]
        _pending.append(job)


def _on_message(_client, _userdata, msg) -> None:
    try:
        text = msg.payload.decode("utf-8") if isinstance(msg.payload, (bytes, bytearray)) else str(msg.payload)
        data = json.loads(text)
    except Exception as exc:
        logger.warning("MQTT 命令解析失败: %s", exc)
        return
    if not isinstance(data, dict):
        return
    msg_type = str(data.get("type") or "").strip().lower()
    if msg_type not in ("startexper", "solar_startexper"):
        return
    from agent.job_normalize import normalize_startexper_job

    job = normalize_startexper_job(data)
    jid = int(job.get("id") or 0)
    if not jid:
        logger.warning(
            "MQTT startexper 缺少 solar_jobs.id experid=%s topic=%s，忽略",
            job.get("experid"),
            getattr(msg, "topic", ""),
        )
        return
    from agent.job_dedupe import remember_job

    if not remember_job(jid):
        logger.info("MQTT startexper 重复 id=%s，跳过", jid)
        return
    logger.info(
        "MQTT 收到 startexper id=%s experid=%s topic=%s",
        job.get("id"),
        job.get("experid"),
        getattr(msg, "topic", ""),
    )
    _enqueue_job(job)


def start_subscriber(*, pythonid: str, cfg: Optional[MqttPublishConfig] = None) -> bool:
    """后台线程订阅 /EquCommand/{pythonid}。"""
    global _thread, _client, _pythonid
    conf = cfg or get_config()
    pid = (pythonid or "").strip()
    if not conf.enable or not conf.host or not pid:
        return False
    if _thread and _thread.is_alive() and _pythonid == pid:
        return True
    stop_subscriber()
    _pythonid = pid
    _stop.clear()

    cmd_topic = f"/EquCommand/{pid}"
    # 兼容：也听上行同前缀（部分环境复用 EquMessage 下发）
    msg_topic = resolve_publish_topic(conf.topic_prefix, pid)

    def _run() -> None:
        global _client
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            logger.warning("未安装 paho-mqtt，无法订阅命令")
            return
        # 订阅和进度上报共用这一个 client id，避免发布时再连一次把订阅顶掉。
        client_id = f"{conf.client_id}-{pid[-12:]}"
        client = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        if conf.username:
            client.username_pw_set(conf.username, conf.password or None)
        if conf.use_ssl:
            import ssl

            # 仅在配置打开 use_ssl 时加密。公网 11883 是明文 TCP 中继，不能在这里强制 TLS。
            client.tls_set(cert_reqs=ssl.CERT_NONE)
            client.tls_insecure_set(True)
        client.on_message = _on_message

        def _on_connect(c, _u, _f, rc, *_a):
            if rc != 0:
                logger.warning("MQTT 订阅连接失败 rc=%s", rc)
                return
            for t in (cmd_topic, msg_topic):
                c.subscribe(t, qos=int(conf.qos or 1))
            logger.info("MQTT 已订阅命令 topic=%s,%s", cmd_topic, msg_topic)

        client.on_connect = _on_connect
        try:
            # connect_async + loop_start：断线后按 1～30 秒重连，线程保持这条连接。
            try:
                client.connect_timeout = 8
            except Exception:
                pass
            client.connect_async(conf.host, int(conf.port or 1883), keepalive=60)
            _client = client
            client.loop_start()
            logger.info(
                "MQTT 长连接已启动 host=%s:%s client_id=%s",
                conf.host,
                conf.port,
                client_id,
            )
            while not _stop.wait(1.0):
                pass
        except Exception as exc:
            msg = str(exc) or type(exc).__name__
            if "timed out" in msg.lower() or "timeout" in msg.lower():
                logger.info(
                    "MQTT 订阅超时（可忽略，HTTPS/WS 仍可领任务）host=%s:%s — %s",
                    conf.host,
                    conf.port,
                    msg,
                )
            else:
                logger.warning("MQTT 订阅异常: %s", exc)
        finally:
            try:
                client.loop_stop()
                client.disconnect()
            except Exception:
                pass
            _client = None

    _thread = threading.Thread(target=_run, name="solar-mqtt-sub", daemon=True)
    _thread.start()
    return True


def stop_subscriber() -> None:
    global _thread
    _stop.set()
    t = _thread
    if t and t.is_alive():
        t.join(timeout=3.0)
    _thread = None


def subscriber_running() -> bool:
    return bool(_thread and _thread.is_alive())


def publish_connected(
    topic: str, payload: str, qos: int = 1, *, wait_publish_s: float = 2.0
) -> bool:
    """经当前这条长连接发布。未连上或未确认入队送达时返回 False，由调用方走 HTTPS。

    QoS1 默认短等 ``wait_for_publish``，避免本地入队即算成功、随后断线丢进度。
    """
    import time

    client = _client
    if client is None:
        return False
    try:
        if not client.is_connected():
            return False
        info = client.publish(str(topic or ""), payload, qos=int(qos or 1))
    except Exception as exc:
        logger.warning("MQTT 长连接发布失败 topic=%s: %s", topic, exc)
        return False
    rc = getattr(info, "rc", 1)
    if int(rc) != 0:
        return False
    wait_s = float(wait_publish_s or 0.0)
    if wait_s <= 0:
        return True
    try:
        if hasattr(info, "wait_for_publish"):
            try:
                info.wait_for_publish(timeout=wait_s)
            except TypeError:
                deadline = time.time() + wait_s
                while not bool(getattr(info, "is_published", lambda: True)()):
                    if time.time() >= deadline:
                        logger.debug("MQTT wait_for_publish 超时 topic=%s", topic)
                        return False
                    time.sleep(0.05)
            if hasattr(info, "is_published") and not info.is_published():
                return False
    except Exception as exc:
        logger.debug("MQTT wait_for_publish 失败 topic=%s: %s", topic, exc)
        return False
    return True
