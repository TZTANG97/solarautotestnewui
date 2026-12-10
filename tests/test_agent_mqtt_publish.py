# -*- coding: utf-8 -*-
"""Solar Agent MQTT 上行报文。"""
from __future__ import annotations

from agent.job_dedupe import claim_uplink, clear_for_tests, release_uplink
from agent.mqtt_publish import (
    MqttPublishConfig,
    build_exper_auto_end_payload,
    build_experdata_payload,
    mqtt_config_from_dict,
    publish_json,
    resolve_publish_topic,
)
from agent import mqtt_subscribe


def test_experdata_payload_shape():
    payload = build_experdata_payload(
        pythonid="SOLAR-PC-ABC",
        job_id=42,
        progress_percent=55,
        progress_text="直流分量 100%Pn",
        current_step="S3",
        exper_id="1001",
    )
    assert payload["type"] == "SolarEquipment_experdata_return"
    assert payload["pythonid"] == "SOLAR-PC-ABC"
    assert payload["experid"] == "42"
    assert payload["equs"][0]["progress_percent"] == 55
    assert payload["equs"][0]["experId"] == "1001"
    assert payload["equs"][0]["channel"] == "solar"
    assert resolve_publish_topic("/EquMessage", "SOLAR-PC-ABC") == "/EquMessage/SOLAR-PC-ABC"


def test_mqtt_config_from_nested():
    cfg = mqtt_config_from_dict(
        {
            "mqtt": {
                "enable": True,
                "host": "www.laidecloud.com",
                "port": 11883,
                "username": "mqtt_ops",
            }
        }
    )
    assert cfg.enable is True
    assert cfg.host == "www.laidecloud.com"
    assert cfg.port == 11883
    assert cfg.username == "mqtt_ops"


def test_auto_end_payload_and_command_topic():
    end = build_exper_auto_end_payload(
        pythonid="SOLAR-PC-ABC",
        job_id=9,
        status="OK",
        fail_reason="",
    )
    assert end["type"] == "SolarEquipment_experautoend_return"
    assert end["channel"] == "solar"
    assert end["experid"] == "9"
    assert end["status"] == "OK"
    # 下发命令主题与温箱一致
    assert f"/EquCommand/{end['pythonid']}" == "/EquCommand/SOLAR-PC-ABC"


def test_publish_json_uses_long_connection(monkeypatch):
    seen = {}

    def _pub(topic, payload, qos=1):
        seen["topic"] = topic
        seen["payload"] = payload
        seen["qos"] = qos
        return True

    monkeypatch.setattr(mqtt_subscribe, "publish_connected", _pub)
    ok = publish_json(
        MqttPublishConfig(enable=True, host="www.laidecloud.com", port=11883),
        pythonid="SOLAR-PC-ABC",
        payload={"type": "SolarEquipment_experdata_return"},
    )
    assert ok is True
    assert seen["topic"] == "/EquMessage/SOLAR-PC-ABC"
    assert "SolarEquipment_experdata_return" in seen["payload"]


def test_publish_json_does_not_open_when_session_down(monkeypatch):
    monkeypatch.setattr(mqtt_subscribe, "publish_connected", lambda *a, **k: False)
    ok = publish_json(
        MqttPublishConfig(enable=True, host="www.laidecloud.com", port=11883),
        pythonid="SOLAR-PC-ABC",
        payload={"type": "x"},
    )
    assert ok is False


def test_publish_connected_on_fake_client():
    class _Info:
        rc = 0

    class _Client:
        def is_connected(self):
            return True

        def publish(self, topic, payload, qos=1):
            self.topic = topic
            return _Info()

    old = mqtt_subscribe._client
    fake = _Client()
    mqtt_subscribe._client = fake
    try:
        assert mqtt_subscribe.publish_connected("/EquMessage/P", "{}", qos=1) is True
        assert fake.topic == "/EquMessage/P"
    finally:
        mqtt_subscribe._client = old


def test_uplink_claim_once_then_release():
    clear_for_tests()
    assert claim_uplink("end:9:OK") is True
    assert claim_uplink("end:9:OK") is False
    release_uplink("end:9:OK")
    assert claim_uplink("end:9:OK") is True
