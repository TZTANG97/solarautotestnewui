# -*- coding: utf-8 -*-
from utils.rocof_band_list import (
    DEFAULT_ROCOF_BAND_ROWS,
    dump_rocof_band_list,
    expand_rocof_list_into_widgets,
    parse_rocof_band_list,
    sync_rocof_rows_to_widgets,
)


def test_default_rows_roundtrip():
    text = dump_rocof_band_list(DEFAULT_ROCOF_BAND_ROWS)
    rows = parse_rocof_band_list(text)
    assert len(rows) == 4
    assert rows[0]["rate"] == "2"
    assert rows[2]["rate"] == "1"


def test_sync_writes_slots_and_clears_extra():
    out = sync_rocof_rows_to_widgets({}, DEFAULT_ROCOF_BAND_ROWS)
    assert out["checkBox_S3"] is True
    assert out["textEdit_S3_rocof_hz_s_rocof"] == "2"
    assert out["textEdit_S6_freq_end_rocof"] == "48"
    assert out["checkBox_S7"] is False
    assert out["textEdit_S7_freq_start_rocof"] == ""


def test_expand_list_into_widgets():
    form = expand_rocof_list_into_widgets(
        {
            "ROCOF_BAND_LIST_JSON": dump_rocof_band_list(
                [{"enabled": True, "start": "50", "end": "50.2", "rate": "2", "dwell": "2", "unit": "秒"}]
            )
        }
    )
    assert form["checkBox_S3"] is True
    assert form["textEdit_S3_freq_end_rocof"] == "50.2"
    assert form["checkBox_S4"] is False


def test_explicit_empty_list_clears_slots():
    form = expand_rocof_list_into_widgets(
        {
            "ROCOF_BAND_LIST_JSON": "[]",
            "checkBox_S3": True,
            "textEdit_S3_freq_start_rocof": "50",
            "textEdit_S3_rocof_hz_s_rocof": "2",
        }
    )
    assert form["checkBox_S3"] is False
    assert form["textEdit_S3_freq_start_rocof"] == ""
    assert form["textEdit_S3_rocof_hz_s_rocof"] == ""


def test_parse_truncates_to_six_rows():
    rows = [{"enabled": True, "start": str(50 + i), "end": "52", "rate": "1", "dwell": "2", "unit": "秒"} for i in range(8)]
    assert len(parse_rocof_band_list(rows)) == 6
