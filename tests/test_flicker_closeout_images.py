# -*- coding: utf-8 -*-
"""闪变结案：本单截图、单相一张、三相三张。"""
from __future__ import annotations

import os
import time
from pathlib import Path

from utils.iot_analysis_input_adapt import (
    adapt_staged_analysis_input,
    collect_flicker_images,
    flicker_image_keep_limit,
)
from utils.iot_data_analysis_bridge import (
    _collect_analysis_params,
    _flicker_job_time_window,
)
from utils.wt_screen_image import next_wt_screen_path


def _png(path: Path) -> None:
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x00\x03\x00\x01\x00\x05\xfe\xd4\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def test_wt_screen_names_do_not_collide(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "utils.wt_screen_image.ensure_wt_save_dir", lambda: str(tmp_path)
    )
    first = Path(next_wt_screen_path())
    first.write_bytes(b"1")
    second = Path(next_wt_screen_path())
    assert first.name != second.name
    assert first.name.startswith("wt_screen_")
    assert second.name.startswith("wt_screen_")


def test_collect_skips_previous_job_images(tmp_path: Path):
    old = tmp_path / "wt_screen_old.png"
    new = tmp_path / "wt_screen_new.png"
    _png(old)
    _png(new)
    now = time.time()
    os.utime(old, (now - 3600, now - 3600))
    os.utime(new, (now - 10, now - 10))
    found = collect_flicker_images(
        [tmp_path], since_ts=now - 120, until_ts=now + 60
    )
    assert [p.name for p in found] == ["wt_screen_new.png"]


def test_three_phase_keeps_newest_three(tmp_path: Path):
    now = time.time()
    names = []
    for index in range(5):
        path = tmp_path / f"wt_screen_{index}.png"
        _png(path)
        os.utime(path, (now - 50 + index, now - 50 + index))
        names.append(path.name)
    found = collect_flicker_images(
        [tmp_path],
        since_ts=now - 120,
        until_ts=now + 60,
        limit=flicker_image_keep_limit("三相"),
    )
    assert [p.name for p in found] == list(reversed(names[-3:]))
    assert flicker_image_keep_limit("单相") == 1


def test_mea_staging_ignores_old_wt_save_images(tmp_path: Path):
    src = tmp_path / "wt_save"
    src.mkdir()
    old = src / "wt_screen_old.png"
    new = src / "wt_screen_new.png"
    _png(old)
    _png(new)
    now = time.time()
    os.utime(old, (now - 7200, now - 7200))
    os.utime(new, (now - 5, now - 5))
    staging = tmp_path / "staging"
    staging.mkdir()
    info = adapt_staged_analysis_input(
        staging,
        test_type="flicker",
        pack="CEI_Nbis_NanDe_MEA",
        image_roots=[src],
        since_ts=now - 120,
        until_ts=now + 60,
        image_limit=1,
    )
    assert info["adapted"] is True
    names = sorted(p.name for p in staging.iterdir() if p.is_file())
    assert names == ["wt_screen_new.png"]


def test_collect_phase_mode_from_widgets():
    params = _collect_analysis_params(
        {"widgets": {"comboBox_S2_WT": "三相"}}
    )
    assert params["phase_mode"] == "三相"
    assert params["comboBox_S2_WT"] == "三相"


def test_job_window_uses_started_at():
    started = time.time() - 300
    since, until = _flicker_job_time_window(
        {"result_summary": {"started_at": started, "elapsed_sec": 280}}
    )
    assert since == started - 120
    assert until >= time.time()
