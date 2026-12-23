# -*- coding: utf-8 -*-
from pathlib import Path

from utils.flicker_gt75 import (
    ensure_gt75_export_fields,
    parse_levels,
    plan_gt75_steps,
    publish_gt75_csv,
)
from utils.iot_analysis_input_adapt import (
    is_percent_csv_name,
    percent_from_recording_name,
)


def test_default_levels_and_plan():
    assert parse_levels("") == [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert parse_levels("10, 100, 10, 140") == [10, 100]
    steps = plan_gt75_steps([0, 10], dwell_s=600, settle_s=30)
    kinds = [step["kind"] for step in steps]
    assert kinds.count("dew_start") == 2
    assert kinds.count("dew_stop") == 2
    assert steps[0] == {"kind": "power", "level": 0}


def test_export_fields_keep_existing_and_add_angles():
    fields = ensure_gt75_export_fields(["U1_tRMS", "I1_fluc_Pst_30"])
    assert fields[0] == "U1_tRMS"
    assert "I1_fluc_Pst_85" in fields
    assert "I3_fluc_Pst_50" in fields
    assert fields.count("I1_fluc_Pst_30") == 1


def test_publish_and_recognize_level_csv(tmp_path: Path):
    src = tmp_path / "flicker_raw.csv"
    src.write_text("Time [s],I1_fluc_Pst_30\n600,0.12\n", encoding="utf-8")
    published = publish_gt75_csv(str(src), str(tmp_path), 10)
    assert Path(published).name == "10%.csv"
    assert percent_from_recording_name("10%.csv") == 10
    assert percent_from_recording_name("10%_092200.csv") == 10
    assert percent_from_recording_name("100%_092200.csv") == 100
    assert is_percent_csv_name("0%.csv")
    assert percent_from_recording_name("Harmonic_P33.csv") == 33
