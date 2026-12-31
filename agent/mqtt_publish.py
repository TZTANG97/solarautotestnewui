# -*- coding: utf-8 -*-
"""光伏 Agent → MQTT 上行（对齐温箱 /EquMessage 路径）。

进度/状态出站发布；Broker 由 IOT 订阅落库。无 Broker 配置时静默跳过。
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

logger = logging.getLogger("solar.agent.mqtt")


@dataclass
class MqttPublishConfig:
    enable: bool = False
    host: str = ""
    port: int = 1883
    username: str = ""
    password: str = ""
    topic_prefix: str = "/EquMessage"
    qos: int = 1
    use_ssl: bool = False
    client_id: str = "solar_agent_pub"


def mqtt_config_from_dict(raw: Optional[Dict[str, Any]]) -> MqttPublishConfig:
    """从 solar_agent.json 的 mqtt 段或扁平字段解析。"""
    data = raw if isinstance(raw, dict) else {}
    nested = data.get("mqtt") if isinstance(data.get("mqtt"), dict) else {}
    src = {**data, **nested}

    def _b(key: str, default: bool = False) -> bool:
        if key in nested:
            return bool(nested.get(key))
        if key in data and key.startswith("mqtt"):
            return bool(data.get(key))
        return bool(nested.get(key, default)) if nested else default

    enable = nested.get("enable")
    if enable is None:
        enable = data.get("mqtt_enable")
    host = str(nested.get("host") or data.get("mqtt_host") or "").strip()
    port = int(nested.get("port") or data.get("mqtt_port") or 1883)
    if enable is None:
        enable = bool(host)
    return MqttPublishConfig(
        enable=bool(enable) and bool(host),
        host=host,
        port=port,
        username=str(nested.get("username") or data.get("mqtt_username") or "").strip(),
        password=str(nested.get("password") or data.get("mqtt_password") or ""),
        topic_prefix=str(
            nested.get("topic_prefix") or data.get("mqtt_topic_prefix") or "/EquMessage"
        ).strip()
        or "/EquMessage",
        qos=int(nested.get("qos") or data.get("mqtt_qos") or 1),
        use_ssl=bool(nested.get("use_ssl") or data.get("mqtt_use_ssl") or False),
        client_id=str(nested.get("client_id") or data.get("mqtt_client_id") or "solar_agent_pub"),
    )


def resolve_publish_topic(prefix: str, pythonid: str) -> str:
    base = (prefix or "/EquMessage").rstrip("/")
    pid = (pythonid or "").strip()
    return f"{base}/{pid}" if pid else base


def build_experdata_payload(
    *,
    pythonid: str,
    job_id: int,
    progress_percent: int,
    progress_text: str = "",
    current_step: str = "",
    exper_id: str = "",
    measures: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """协议字段名对齐数据通信原则；type 用 Solar 前缀，避免与温箱 TH/TS 串道。"""
    pct = max(0, min(100, int(progress_percent)))
    equ: Dict[str, Any] = {
        "equ_id": f"SOLAR-JOB-{job_id}",
        "progress_percent": pct,
        "progress_text": str(progress_text or "")[:255],
        "current_step": str(current_step or "")[:64],
        "experId": str(exper_id or ""),
        "channel": "solar",
    }
    if isinstance(measures, dict) and measures:
        equ["measures"] = dict(measures)
    payload: Dict[str, Any] = {
        "type": "SolarEquipment_experdata_return",
        "pythonid": (pythonid or "").strip(),
        "experid": str(job_id),
        "time": "1",
        "equs": [equ],
    }
    if isinstance(measures, dict) and measures:
        payload["measures"] = dict(measures)
    return payload


def build_curve_points_payload(
    *,
    pythonid: str,
    job_id: int,
    points: list,
) -> Dict[str, Any]:
    """增量曲线批次。服务端按 seq 只追加还没有的点。"""
    clean = []
    for raw in points or []:
        if not isinstance(raw, dict):
            continue
        try:
            seq = int(raw.get("seq") or 0)
        except (TypeError, ValueError):
            continue
        if seq <= 0:
            continue
        clean.append(
            {
                "seq": seq,
                "t": str(raw.get("t") or raw.get("add_time") or ""),
                "u_rms": raw.get("u_rms"),
                "i_rms": raw.get("i_rms"),
                "p": raw.get("p"),
                "freq": raw.get("freq"),
            }
        )
    return {
        "type": "SolarEquipment_experdata_return",
        "pythonid": (pythonid or "").strip(),
        "experid": str(job_id),
        "time": "1",
        "points": clean,
        "equs": [
            {
                "equ_id": "SOLAR-JOB-%s" % job_id,
                "channel": "solar",
                "points": clean,
            }
        ],
    }


def build_exper_auto_end_payload(
    *,
    pythonid: str,
    job_id: int,
    status: str,
    fail_reason: str = "",
    result_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "type": "SolarEquipment_experautoend_return",
        "pythonid": (pythonid or "").strip(),
        "experid": str(job_id),
        "status": str(status or "FAIL"),
        "fail_reason": str(fail_reason or "")[:512],
        "result_summary": result_summary if isinstance(result_summary, dict) else {},
        "channel": "solar",
    }


def _status_equ_id(kind: str, slot: str = "") -> str:
    k = str(kind or "").strip().lower()
    s = str(slot or "").strip().lower()
    if k == "ac":
        return "SolarAC"
    if k == "dc":
        return "SolarDC1" if not s or s in ("dc", "dc1", "1") else f"SolarDC{s.replace('dc', '')}"
    if k in ("wt", "meter"):
        return "SolarWT"
    if k in ("dew", "dewesoft"):
        return "SolarDewesoft"
    if k in ("bench", "host"):
        return "SolarBench"
    return f"Solar{k.upper() or 'EQ'}"


def build_equipment_status_payload(
    *,
    pythonid: str,
    busy: bool = False,
    instruments: Optional[list] = None,
    agent_version: str = "",
    host_name: str = "",
) -> Dict[str, Any]:
    """学箱体 sendTHEquipmentstatus：周期在线/仪器态走 /EquMessage，不依赖有没有试验。"""
    equs: list = []
    for row in instruments or []:
        if not isinstance(row, dict):
            continue
        kind = str(row.get("kind") or "")
        slot = str(row.get("slot") or "")
        online = bool(row.get("online") or row.get("connected"))
        item: Dict[str, Any] = {
            "equ_id": _status_equ_id(kind, slot),
            "kind": kind,
            "slot": slot,
            "name": str(row.get("name") or "")[:64],
            "brand": str(row.get("brand") or "")[:64],
            "model": str(row.get("model") or "")[:64],
            "online": online,
            "connected": online,
            "equ_status": "on" if online else "off",
            "equ_test_status": "run" if busy else "standby",
            "channel": "solar",
        }
        for key in ("voltage", "frequency", "current", "resource", "host", "port"):
            if row.get(key) not in (None, ""):
                item[key] = row.get(key)
        measures = row.get("measures")
        if isinstance(measures, dict) and measures:
            item["measures"] = dict(measures)
        equs.append(item)
    if not equs:
        equs.append(
            {
                "equ_id": "SolarBench",
                "kind": "bench",
                "name": "光伏工控台架",
                "online": True,
                "connected": True,
                "equ_status": "on",
                "equ_test_status": "run" if busy else "standby",
                "channel": "solar",
            }
        )
    payload: Dict[str, Any] = {
        "type": "SolarEquipment_status",
        "pythonid": (pythonid or "").strip(),
        "channel": "solar",
        "busy": bool(busy),
        "equs": equs,
    }
    if agent_version:
        payload["app_version"] = str(agent_version)[:64]
    if host_name:
        payload["host_name"] = str(host_name)[:128]
    return payload


def publish_json(cfg: MqttPublishConfig, *, pythonid: str, payload: Dict[str, Any]) -> bool:
    """走订阅线程里的长连接。连不上就返回 False，调用方再走 HTTPS。"""
    if not cfg.enable or not cfg.host:
        return False
    topic = resolve_publish_topic(cfg.topic_prefix, pythonid)
    body = json.dumps(payload, ensure_ascii=False)
    try:
        from agent.mqtt_subscribe import publish_connected
    except ImportError:
        logger.warning("MQTT 会话不可用，跳过进度上报")
        return False
    ok = publish_connected(topic, body, qos=int(cfg.qos or 1))
    if ok:
        logger.debug(
            "MQTT 已发 type=%s topic=%s pythonid=%s",
            payload.get("type"),
            topic,
            pythonid,
        )
        return True
    logger.info("MQTT 长连接未就绪，本条不另开连接 topic=%s", topic)
    return False


_cfg: Optional[MqttPublishConfig] = None


def configure(cfg: MqttPublishConfig) -> None:
    global _cfg
    _cfg = cfg
    if cfg.enable:
        logger.info(
            "MQTT 上行已启用 broker=%s:%s prefix=%s",
            cfg.host,
            cfg.port,
            cfg.topic_prefix,
        )


def get_config() -> MqttPublishConfig:
    return _cfg or MqttPublishConfig()


def publish_experdata(
    *,
    pythonid: str,
    job_id: int,
    progress_percent: int,
    progress_text: str = "",
    current_step: str = "",
    exper_id: str = "",
    measures: Optional[Dict[str, Any]] = None,
) -> bool:
    cfg = get_config()
    payload = build_experdata_payload(
        pythonid=pythonid,
        job_id=job_id,
        progress_percent=progress_percent,
        progress_text=progress_text,
        current_step=current_step,
        exper_id=exper_id,
        measures=measures,
    )
    return publish_json(cfg, pythonid=pythonid, payload=payload)


def publish_exper_auto_end(
    *,
    pythonid: str,
    job_id: int,
    status: str,
    fail_reason: str = "",
    result_summary: Optional[Dict[str, Any]] = None,
) -> bool:
    cfg = get_config()
    payload = build_exper_auto_end_payload(
        pythonid=pythonid,
        job_id=job_id,
        status=status,
        fail_reason=fail_reason,
        result_summary=result_summary,
    )
    return publish_json(cfg, pythonid=pythonid, payload=payload)


def publish_equipment_status(
    *,
    pythonid: str,
    busy: bool = False,
    instruments: Optional[list] = None,
    agent_version: str = "",
    host_name: str = "",
) -> bool:
    cfg = get_config()
    payload = build_equipment_status_payload(
        pythonid=pythonid,
        busy=busy,
        instruments=instruments,
        agent_version=agent_version,
        host_name=host_name,
    )
    return publish_json(cfg, pythonid=pythonid, payload=payload)
