"""云端仪器配置 → 连接计划。"""
from utils.iot_auto_connect import prepare_jobs_from_cloud_instruments


def test_prepare_jobs_from_cloud_instruments_ac_dc():
    jobs = prepare_jobs_from_cloud_instruments(
        [
            {"slot": "ac", "kind": "ac", "resource": "10.0.0.1:5025", "brand": "chroma"},
            {"slot": "dc1", "kind": "dc", "resource": "10.0.0.2:5025", "brand": "itech"},
            {"slot": "wt", "kind": "wt", "resource": "10.0.0.3:5025", "brand": ""},
            {"slot": "scope", "kind": "scope", "resource": "pending:scope", "brand": ""},
        ]
    )
    slots = [s for s, _, _ in jobs]
    assert "ac" in slots
    assert "dc1" in slots
    assert "wt" in slots
    assert "scope" not in slots  # pending 跳过
    ac_plan = next(p for s, p, _ in jobs if s == "ac")
    assert ac_plan.get("target") in ("ac_chroma_ip", "ac_itech", "ac_visa")


def test_dc_bluesight_display_name_routes_modbus_not_chroma():
    jobs = prepare_jobs_from_cloud_instruments(
        [
            {
                "slot": "dc1",
                "kind": "dc",
                "resource": "192.168.40.30:502",
                "host": "192.168.40.30",
                "port": 502,
                "brand": "蓝点(Bluesight)（Modbus 网口）",
            }
        ]
    )
    assert len(jobs) == 1
    _slot, plan, dev = jobs[0]
    assert plan.get("target") == "dc_modbus"
    assert plan.get("device_type") == "bluesight"
    assert (dev.protocol or "") == "modbus"


def test_prepare_skips_empty():
    assert prepare_jobs_from_cloud_instruments([]) == []
    assert prepare_jobs_from_cloud_instruments([{"slot": "ac", "resource": ""}]) == []


def test_saved_address_is_the_connect_target_brand_does_not_invent_one():
    """IOT 下发的地址原样去连。只带品牌、没有 resource 的设备不产生连接。"""
    jobs = prepare_jobs_from_cloud_instruments(
        [
            {"slot": "ac", "kind": "ac", "brand": "chroma", "resource": "ASRL3::INSTR"},
            {
                "slot": "dc2",
                "kind": "dc",
                "brand": "itech",
                "resource": "192.168.40.22:30000",
                "host": "192.168.40.22",
                "port": 30000,
            },
        ]
    )
    by_slot = {slot: (plan, dev) for slot, plan, dev in jobs}
    assert by_slot["ac"][1].resource == "ASRL3::INSTR"
    assert by_slot["dc2"][1].resource == "192.168.40.22:30000"
    assert by_slot["dc2"][1].host == "192.168.40.22"
    assert by_slot["dc2"][1].port == 30000
    assert prepare_jobs_from_cloud_instruments(
        [{"slot": "dc1", "kind": "dc", "brand": "bluesight", "model": "62012", "resource": ""}]
    ) == []


def test_ac_port_502_is_itech_modbus_not_chroma_scpi():
    """502 是 Modbus。占位品牌或空品牌都不能走 Chroma SCPI，否则桌面会在错误端口上空等。"""
    jobs = prepare_jobs_from_cloud_instruments(
        [
            {
                "slot": "ac",
                "kind": "ac",
                "resource": "192.168.40.210:502",
                "brand": "chroma / itech / bluesight",
            }
        ]
    )
    assert len(jobs) == 1
    _slot, plan, dev = jobs[0]
    assert plan.get("target") == "ac_itech"
    assert plan.get("port") == 502
    assert (dev.protocol or "") == "modbus"


def test_ac_chroma_ip_plus_502_is_rejected_by_explain():
    from utils.iot_auto_connect import explain_ac_brand_port_mismatch

    msg = explain_ac_brand_port_mismatch(brand="chroma_ip", port=502)
    assert "不匹配" in msg
    assert "502" in msg


def test_ac_chroma_brand_plus_502_coerces_to_itech_if_not_blocked():
    """未拦时端口 502 仍强制爱科，避免走 Chroma SCPI 空等。"""
    jobs = prepare_jobs_from_cloud_instruments(
        [
            {
                "slot": "ac",
                "kind": "ac",
                "resource": "192.168.40.210:502",
                "brand": "chroma",
                "host": "192.168.40.210",
                "port": 502,
            }
        ]
    )
    assert len(jobs) == 1
    _slot, plan, dev = jobs[0]
    assert plan.get("target") == "ac_itech"
    assert (dev.brand_hint or "") == "itech"


def test_ac_serial_is_chroma_visa_not_modbus():
    jobs = prepare_jobs_from_cloud_instruments(
        [
            {
                "slot": "ac",
                "kind": "ac",
                "resource": "ASRL3::INSTR",
                "brand": "chroma",
            }
        ]
    )
    assert len(jobs) == 1
    _slot, plan, _dev = jobs[0]
    assert plan.get("target") == "ac_visa"
    assert str(plan.get("resource") or "").upper().startswith("ASRL")


def test_failed_session_is_not_connected():
    from utils.iot_auto_connect import apply_prepared_connect_jobs

    called = {"n": 0}

    def _apply(slot, plan, dev):
        called["n"] += 1

    summary = apply_prepared_connect_jobs(
        [("ac", {"target": "ac_itech"}, type("D", (), {"resource": "192.168.40.210:502"})())],
        apply_plan=_apply,
        session_ok=lambda slot: False,
    )
    assert called["n"] == 1
    assert summary["connected"] == []
    assert summary["errors"]
    assert "会话未建立" in summary["errors"][0]
    assert "ac_itech" in summary["errors"][0]
