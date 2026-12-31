# -*- coding: utf-8 -*-
from utils.live_measure_read import canonical_wt_item, filter_wt_sample, wanted_wt_keys
from utils.wt_scpi_items import items_from_wt_config

_LIVE = {
    "checkBox_SetElement1": "1",
    "checkBox_SetSigma": "1",
    "checkBox_SetU": "1",
    "checkBox_SetI": "1",
    "checkBox_SetP": "1",
    "checkBox_SetLambda": "1",
    "checkBox_SetFreqU": "1",
    "textEdit_SetStart": "1",
    "textEdit_SetStop": "1",
}

_THREE_PHASE = {
    "Style": "Thai_WT3000E_Config",
    "checkBox_SetElement1": "1",
    "checkBox_SetElement2": "1",
    "checkBox_SetElement3": "1",
    "checkBox_SetSigma": "1",
    "checkBox_SetU": "1",
    "checkBox_SetI": "1",
    "checkBox_SetP": "1",
    "checkBox_SetS": "1",
    "checkBox_SetQ": "1",
    "checkBox_SetLambda": "1",
    "checkBox_SetFreqU": "1",
    "textEdit_SetStart": "1",
    "textEdit_SetStop": "1",
}


def test_canonical_matches_3000_and_1800_tokens():
    assert canonical_wt_item("U,1,TOTAL") == "U,1"
    assert canonical_wt_item("URMS,1") == "U,1"
    assert canonical_wt_item("IRMS,SIGMAA") == "I,SIGMA"
    assert canonical_wt_item("U,1,1") == "U,1,1"
    assert canonical_wt_item("UK,1,1") == "U,1,1"
    assert canonical_wt_item("U,1,TOTAL|功率计1") == "U,1"
    assert canonical_wt_item("LAMBDA,SIGMA,TOTAL") == "LAMBDA,SIGMA"


def test_default_live_checks_are_the_wanted_keys():
    wanted = wanted_wt_keys(_LIVE)
    assert "U,1" in wanted
    assert "U,SIGMA" in wanted
    assert "I,1" in wanted
    assert "P,1" in wanted
    assert "LAMBDA,1" in wanted
    assert "FU,1" in wanted
    assert "U,2" not in wanted
    assert "S,1" not in wanted
    assert "U,1,1" not in wanted


def test_experiment_sample_keeps_only_checked_live_items():
    items = items_from_wt_config(_THREE_PHASE)
    sample = {f"{name}|功率计1": float(index) for index, name in enumerate(items)}
    filtered = filter_wt_sample(sample, _LIVE)
    bodies = {canonical_wt_item(name) for name in filtered}
    assert bodies == wanted_wt_keys(_LIVE)
    assert "U,2,TOTAL|功率计1" not in filtered
    assert "S,1,TOTAL|功率计1" not in filtered
    assert "U,1,TOTAL|功率计1" in filtered
    assert "FU,SIGMA|功率计1" in filtered
    assert len(filtered) < len(sample)


def test_two_meters_keep_their_own_checked_numbers():
    items = items_from_wt_config(_THREE_PHASE)
    sample = {}
    for index, name in enumerate(items):
        sample[f"{name}|功率计1"] = float(index)
        sample[f"{name}|功率计2"] = float(index) + 100
    filtered = filter_wt_sample(sample, _LIVE)
    assert filtered["U,1,TOTAL|功率计1"] == sample["U,1,TOTAL|功率计1"]
    assert filtered["U,1,TOTAL|功率计2"] == sample["U,1,TOTAL|功率计2"]
    assert "U,3,TOTAL|功率计2" not in filtered
    assert len(filtered) == 2 * len(wanted_wt_keys(_LIVE))


def test_harmonic_orders_stay_out_until_uk_is_checked():
    config = dict(_THREE_PHASE)
    config["checkBox_SetUk"] = "1"
    config["textEdit_SetStop"] = "13"
    items = items_from_wt_config(config)
    sample = {name: 1.0 for name in items}
    hidden = filter_wt_sample(sample, _LIVE)
    assert "U,1,1" not in hidden
    shown = dict(_LIVE)
    shown["checkBox_SetUk"] = "1"
    shown["textEdit_SetStop"] = "13"
    kept = filter_wt_sample(sample, shown)
    assert "U,1,1" in kept
    assert "U,1,13" in kept
    assert "U,2,1" not in kept
    assert "I,1,1" not in kept
