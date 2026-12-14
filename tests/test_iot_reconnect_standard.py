# -*- coding: utf-8 -*-
import json

from utils.iot_reconnect_standard import (
    RECONNECT_STANDARD_DEFAULTS,
    apply_reconnect_standard_to_ui,
    apply_reconnect_standard_to_widgets,
    list_reconnect_standard_options,
    resolve_reconnect_standard_id,
)


def test_resolve_and_options():
    assert resolve_reconnect_standard_id(widgets={"solarStandard": "en50549"}) == "en50549"
    assert resolve_reconnect_standard_id(widgets={}) == "thai"
    ids = {o["id"] for o in list_reconnect_standard_options()}
    assert set(RECONNECT_STANDARD_DEFAULTS) <= ids
    assert {"it_cei016", "it_cei021", "th_pea2026", "th_mea230"} <= ids


def test_defaults_pairwise_distinct():
    sids = sorted(RECONNECT_STANDARD_DEFAULTS)
    for i, a in enumerate(sids):
        for b in sids[i + 1 :]:
            assert RECONNECT_STANDARD_DEFAULTS[a] != RECONNECT_STANDARD_DEFAULTS[b], f"{a} vs {b}"


def test_apply_force_and_fill_empty():
    thai = apply_reconnect_standard_to_widgets({}, "thai", force=True)
    assert thai["checkBox_S3"] is True
    assert thai["checkBox_S7"] is True
    assert thai["textEdit_S3_TIME"] == "2.5"
    assert thai["_reconnectPointCount"] == "5"
    thai_rows = json.loads(thai["RECONNECT_POINT_LIST_JSON"])
    assert len(thai_rows) == 5
    assert thai_rows[0]["dwell"] == "2.5"
    de = apply_reconnect_standard_to_widgets({}, "de_vde", force=True)
    assert len(json.loads(de["RECONNECT_POINT_LIST_JSON"])) == 2

    kept = apply_reconnect_standard_to_widgets(
        {"textEdit_S3_TIME": "99", "solarStandard": "en50549"},
        "en50549",
        force=False,
    )
    assert kept["textEdit_S3_TIME"] == "99"
    assert kept["comboBox_S1_AC_2"] == "三相"
    assert kept["checkBox_S6"] is False

    forced = apply_reconnect_standard_to_widgets(
        {"textEdit_S3_TIME": "99"},
        "uk_g99",
        force=True,
    )
    assert forced["textEdit_S3_TIME"] == "20"
    assert forced["checkBox_S4"] is False
    assert forced["comboBox_S1_AC_2"] == "单相"


def test_apply_reconnect_standard_to_ui_meta():
    class _Stub:
        pass

    ui = _Stub()
    sid = apply_reconnect_standard_to_ui(ui, "br_ord140", apply_defaults=True)
    assert sid == "br_ord140"
    assert ui._solar_standard == "br_ord140"
