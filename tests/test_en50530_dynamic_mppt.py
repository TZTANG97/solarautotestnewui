# -*- coding: utf-8 -*-
"""EN 50530:2010+A1:2013 Annex B dynamic MPPT presets and sequence."""

from utils.en50530_dynamic_mppt import (
    build_en50530_command_rows,
    default_en50530_bundle,
    estimate_en50530_total_duration_s,
    validate_en50530_bundle,
)


def test_table_b1_b2_and_startup_match_annex_b():
    bundle = validate_en50530_bundle(
        {
            "active_tab": "30_100",
            "stc": {"initial_setup_s": 300, "vmp": 100, "pmpp": 600, "ff": 0.8},
            "tabs": {tab_id: rows for tab_id, rows in default_en50530_bundle().tabs.items()},
        }
    )
    low = bundle.tabs["10_50"]
    assert [(r["slope_wm2_s"], r["repetitions"], r["ramp_up_s"]) for r in low] == [
        (0.5, 2, 800.0),
        (1.0, 2, 400.0),
        (2.0, 3, 200.0),
        (3.0, 4, 400.0 / 3.0),
        (5.0, 6, 80.0),
        (7.0, 8, 400.0 / 7.0),
        (10.0, 10, 40.0),
        (14.0, 10, 400.0 / 14.0),
        (20.0, 10, 20.0),
        (30.0, 10, 400.0 / 30.0),
        (50.0, 10, 8.0),
    ]
    assert all(r["dwell_up_s"] == 10.0 and r["dwell_dn_s"] == 10.0 for r in low)
    high = bundle.tabs["30_100"]
    assert [r["slope_wm2_s"] for r in high] == [10, 14, 20, 30, 50, 100]
    assert high[0]["ramp_up_s"] == 70.0
    assert high[3]["ramp_up_s"] == 700.0 / 30.0
    startup = bundle.tabs["startup_shutdown"][0]
    assert startup["slope_wm2_s"] == 0.1
    assert startup["repetitions"] == 1
    assert startup["dwell_up_s"] == 30.0
    assert startup["irr_min"] == 10.0
    assert startup["irr_max"] == 100.0
    assert startup["ramp_up_s"] == 900.0
    # Duration column includes one 300 s wait. Exact slopes, not the rounded printed seconds.
    assert estimate_en50530_total_duration_s(bundle) == sum(
        300.0 + (r["ramp_up_s"] + 10 + r["ramp_dn_s"] + 10) * r["repetitions"] for r in high
    )


def test_each_slope_waits_at_low_then_ramps_up():
    bundle = validate_en50530_bundle(
        {
            "active_tab": "30_100",
            "stc": {"initial_setup_s": 5, "vmp": 100, "pmpp": 600, "ff": 0.8, "irr_stc_wm2": 1000},
            "tabs": {
                "10_50": [],
                "30_100": [
                    {"enabled": True, "repetitions": 1, "slope_wm2_s": 700, "dwell_up_s": 0, "dwell_dn_s": 0},
                    {"enabled": True, "repetitions": 1, "slope_wm2_s": 700, "dwell_up_s": 0, "dwell_dn_s": 0},
                ],
                "startup_shutdown": [],
            },
        }
    )
    irrs = []

    def iv(_channel, irr):
        irrs.append(float(irr))
        return ["IV"]

    _rows, metas = build_en50530_command_rows(bundle, channels=[1], iv_for_channel_irr=iv)
    assert irrs == [300.0, 1000.0, 300.0, 1000.0, 300.0]
    setups = [m for m in metas if m.get("name") == "InitialSetup"]
    assert len(setups) == 2
    assert all(m["initial_setup_s"] == 5 for m in setups)
    slope_metas = [m for m in metas if str(m.get("name", "")).startswith("EN50530_")]
    assert slope_metas[0]["duration_s"] == 5 + 1 + 1
