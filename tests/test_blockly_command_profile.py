# -*- coding: utf-8 -*-
from utils.blockly_command_profile import (
    CommandProfileStore,
    bind_blockly,
    bind_report,
    store_reported_profiles,
)

PROFILE = {
    "equId": "AC1",
    "equFirmId": 3,
    "equFirmName": "CHROMA",
    "equNum": "61800",
    "deviceType": "AC",
    "matched": True,
    "connection": {"host": "192.168.1.20", "port": 5025, "baudRate": None},
    "commands": [
        {
            "key": "VOLT",
            "aliases": ["VOLT"],
            "comContent": "VOLT {1}",
            "mode": "write",
        },
        {
            "key": "MEAS_VOLT",
            "aliases": ["MEAS_VOLT"],
            "comContent": "MEAS:VOLT?",
            "mode": "query",
        },
    ],
}

CODE = (
    "ldw^control^start;"
    "$$$^$do^"
    "EQID^AC1,write^VOLT^230^;"
    "WaitTime^1^s^;"
    "EQID^AC1,query^MEAS_VOLT^;"
    "ldw^control^stop;"
)


def test_whole_profile_replaces_model_then_blockly_maps():
    store = CommandProfileStore()
    actions = bind_blockly(CODE, {"commandProfile": PROFILE}, store=store)
    mapped = [item for item in actions if item["op"] in ("write", "query")]
    assert mapped[0]["comContent"] == "VOLT 230"
    assert mapped[0]["op"] == "write"
    assert any(item["op"] == "wait" and item["amount"] == "1" for item in actions)
    assert mapped[1]["comContent"] == "MEAS:VOLT?"
    assert mapped[1]["op"] == "query"


def test_unmatched_profile_does_not_overwrite():
    store = CommandProfileStore()
    store.replace(PROFILE)
    stale = dict(PROFILE)
    stale["matched"] = False
    stale["commands"] = [{"key": "VOLT", "comContent": "GONE {1}", "mode": "write"}]
    assert store.replace(stale) is False
    actions = bind_blockly(CODE, store=store)
    write = next(item for item in actions if item.get("key") == "VOLT")
    assert write["comContent"] == "VOLT 230"


def test_fetch_updates_latest_profile_for_any_device_type():
    store = CommandProfileStore()
    calls = []

    def fetch(**kwargs):
        calls.append(kwargs)
        profile = dict(PROFILE)
        profile["equId"] = kwargs["equ_id"]
        profile["deviceType"] = kwargs["device_type"]
        return profile

    actions = bind_blockly(
        "EQID^PV1,write^VOLT^220^;",
        {"devices": [{"equId": "PV1", "equFirmId": 3, "equNum": "61800", "deviceType": "PV"}]},
        fetch=fetch,
        store=store,
    )
    assert calls[0]["device_type"] == "PV"
    assert actions[0]["comContent"] == "VOLT 220"


def test_instrument_slot_maps_onto_blockly_equ_id():
    store = CommandProfileStore()

    def fetch(**kwargs):
        assert kwargs["equ_firm_name"] == "CHROMA"
        assert kwargs["equ_num"] == "61800"
        return {
            "equFirmName": "CHROMA",
            "equNum": "61800",
            "matched": True,
            "commands": [{"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"}],
        }

    actions = bind_blockly(
        "EQID^AC1,write^VOLT^230^;",
        {"instruments": [{"slot": "ac", "brand": "CHROMA", "model": "61800"}]},
        fetch=fetch,
        store=store,
    )
    assert actions[0]["comContent"] == "VOLT 230"


def test_catalog_verb_keeps_the_blockly_value():
    store = CommandProfileStore()
    store.replace(
        {
            "equId": "AC1",
            "equFirmName": "CHROMA",
            "equNum": "61800",
            "matched": True,
            "commands": [
                {"key": "VOLT", "comContent": "VOLT:AC", "mode": "write"},
                {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
            ],
        }
    )
    actions = bind_blockly(
        "EQID^AC1,write^VOLT^230^;EQID^AC1,write^FREQ^50^;",
        store=store,
    )
    by_key = {item["key"]: item["command"] for item in actions if item.get("key")}
    assert by_key["VOLT"] == "VOLT:AC 230"
    assert by_key["FREQ"] == "FREQ 50"


def test_compare_wait_and_missing_are_separate_ops():
    store = CommandProfileStore()
    store.replace(
        {
            "equId": "AC1",
            "equFirmName": "CHROMA",
            "equNum": "61800",
            "matched": True,
            "commands": [{"key": "VOLT", "comContent": "VOLT:AC {1}", "mode": "write"}],
        }
    )
    actions = bind_blockly(
        "MEAS^BOX.temp,<,50;EQID^AC1,write^VOLT^230^;WaitTime^5^min^;"
        "EQID^AC1,write^FREQ^50^;EQID^B1,write^solar_overload^;",
        store=store,
    )
    compare = next(item for item in actions if item["op"] == "compare")
    assert compare["equId"] == "BOX"
    assert compare["key"] == "temp"
    assert compare["cmp"] == "<"
    assert compare["value"] == "50"
    assert actions[1]["command"] == "VOLT:AC 230"
    assert actions[1]["args"] == ["230"]
    report = bind_report(actions)
    assert [item["key"] for item in report["missing"]] == ["FREQ"]
    assert [item["key"] for item in report["notInstrument"]] == ["solar_overload"]
    assert report["ready"] is False


def test_chroma_ip_brand_maps_to_chroma_profile():
    store = CommandProfileStore()

    def fetch(**kwargs):
        assert kwargs["equ_firm_name"] == "CHROMA"
        return {
            "equFirmName": "CHROMA",
            "equNum": "61800",
            "matched": True,
            "commands": [{"key": "VOLT", "comContent": "VOLT:AC {1}", "mode": "write"}],
        }

    actions = bind_blockly(
        "EQID^AC1,write^VOLT^230^;",
        {"instruments": [{"slot": "ac", "brand": "chroma_ip", "model": "61800"}]},
        fetch=fetch,
        store=store,
    )
    assert actions[0]["command"] == "VOLT:AC 230"


def test_heartbeat_profiles_replace_store_and_skip_unmatched():
    store = CommandProfileStore()
    updated = store_reported_profiles(
        [
            {
                "equFirmName": "YOKOGAWA",
                "equNum": "WT1806E",
                "deviceType": "wt",
                "matched": True,
                "commands": [{"key": "NUMERIC", "comContent": "NUMERIC?", "mode": "query"}],
            },
            {
                "equFirmName": "CHROMA",
                "equNum": "61800",
                "matched": False,
                "commands": [{"key": "VOLT", "comContent": "GONE", "mode": "write"}],
            },
        ],
        store=store,
    )
    assert updated == 1
    assert store.lookup("WT1", "NUMERIC")["comContent"] == "NUMERIC?"
    empty = {
        "equFirmName": "YOKOGAWA",
        "equNum": "WT1806E",
        "deviceType": "wt",
        "matched": True,
        "commands": [],
    }
    assert store_reported_profiles([empty], store=store) == 0
    assert store.lookup("WT1", "NUMERIC")["comContent"] == "NUMERIC?"
