# -*- coding: utf-8 -*-
from utils.live_measure_sim import simulated_frame, simulated_sample


def test_simulated_sample_follows_checked_names_only():
    sample = simulated_sample(["U,1", "I,1"], 4, kind="wt")
    assert set(sample) == {"U,1", "I,1"}
    assert 200 < sample["U,1"] < 250
    assert sample["I,1"] > 0


def test_energy_channel_climbs():
    first = simulated_sample(["W_t"], 2, kind="dew")["W_t"]
    later = simulated_sample(["W_t"], 20, kind="dew")["W_t"]
    assert later > first


def test_empty_selection_asks_to_check():
    sample, message = simulated_frame([], 1, kind="wt")
    assert sample == {}
    assert "勾选" in message


def test_wt_and_dew_frames_are_labeled():
    wt, wt_msg = simulated_frame(["P,SIGMA"], 3, kind="wt")
    dew, dew_msg = simulated_frame(["U1_tRMS"], 3, kind="dew")
    assert wt["P,SIGMA"] > 1000
    assert 200 < dew["U1_tRMS"] < 250
    assert wt_msg.startswith("模拟 WT")
    assert "德威创" in dew_msg
