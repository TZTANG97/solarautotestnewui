# -*- coding: utf-8 -*-
from utils.rapidvolt_band_list import (
    DEFAULT_RAPIDVOLT_BAND_ROWS,
    dump_rapidvolt_band_list,
    expand_rapidvolt_list_into_widgets,
    parse_rapidvolt_band_list,
    sync_rapidvolt_rows_to_widgets,
)


def test_default_rows_roundtrip():
    text = dump_rapidvolt_band_list(DEFAULT_RAPIDVOLT_BAND_ROWS)
    rows = parse_rapidvolt_band_list(text)
    assert len(rows) == 4
    assert rows[0]["end"] == "207"
    assert rows[3]["end"] == "276"


def test_sync_writes_slots_and_clears_extra():
    out = sync_rapidvolt_rows_to_widgets({}, DEFAULT_RAPIDVOLT_BAND_ROWS)
    assert out["checkBox_S3"] is True
    assert out["textEdit_S3_volt_end_rvc"] == "207"
    assert out["textEdit_S3_pre_hold_rvc"] == "1"
    assert out["textEdit_S3_post_hold_rvc"] == "3"
    assert out["checkBox_S7"] is False
    assert out["textEdit_S7_volt_start_rvc"] == ""


def test_explicit_empty_list_clears_slots():
    form = expand_rapidvolt_list_into_widgets(
        {
            "RAPIDVOLT_BAND_LIST_JSON": "[]",
            "checkBox_S3": True,
            "textEdit_S3_volt_start_rvc": "230",
            "textEdit_S3_volt_end_rvc": "207",
        }
    )
    assert form["checkBox_S3"] is False
    assert form["textEdit_S3_volt_start_rvc"] == ""


def test_parse_truncates_to_six_rows():
    rows = [
        {
            "enabled": True,
            "start": "230",
            "end": str(200 + i),
            "pre": "1",
            "pre_unit": "秒",
            "post": "3",
            "post_unit": "秒",
            "return_start": True,
        }
        for i in range(8)
    ]
    assert len(parse_rapidvolt_band_list(rows)) == 6


def test_disabled_row_keeps_slot_values():
    out = sync_rapidvolt_rows_to_widgets(
        {},
        [
            {
                "enabled": False,
                "start": "230",
                "end": "207",
                "pre": "1",
                "pre_unit": "秒",
                "post": "3",
                "post_unit": "秒",
                "return_start": True,
            }
        ],
    )
    assert out["checkBox_S3"] is False
    assert out["textEdit_S3_volt_end_rvc"] == "207"
    assert out["textEdit_S3_volt_start_rvc"] == "230"
