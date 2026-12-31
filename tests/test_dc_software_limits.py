# -*- coding: utf-8 -*-
from utils.dc_software_limits import (
    apply_curr_ceiling_to_array,
    check_commanded_values,
    check_stc_command,
    effective_ceilings,
    persist_widgets_limits,
    save_slot,
)


def _cfg(**kwargs):
    base = {
        "ovp": 1000.0,
        "ocp": 396.0,
        "load_ocp": 396.0,
        "source_opp_kw": 198.0,
        "load_opp_kw": 198.0,
        "volt_upper": 1550.0,
        "volt_lower": 0.0,
        "curr_upper": 378.0,
        "curr_lower": -378.0,
        "pow_upper_kw": 189.0,
        "pow_lower_kw": -189.0,
    }
    base.update(kwargs)
    return base


def test_effective_uses_tighter_protection_or_upper():
    ceils = effective_ceilings(_cfg())
    assert ceils["volt_max"] == 1000.0
    assert ceils["curr_max"] == 378.0
    assert ceils["pow_max_kw"] == 189.0


def test_iv_over_voltage_blocked():
    reasons = check_commanded_values(
        0, voc=1000.1, vmp=900, imp=10, isc=12, pf=100, cfg=_cfg()
    )
    assert reasons
    assert "电压" in reasons[0]


def test_iv_over_current_after_percent():
    ok = check_commanded_values(
        0, voc=800, vmp=650, imp=200, isc=370, pf=100, cfg=_cfg()
    )
    assert ok == []
    bad = check_commanded_values(
        0, voc=800, vmp=650, imp=200, isc=380, pf=100, cfg=_cfg()
    )
    assert bad and "电流" in bad[0]


def test_stc_power_and_current(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    assert check_stc_command(0, "BLUESIGHT:STC 8 650 0.8", path=empty) == ""
    reason = check_commanded_values(0, pmpp_kw=190, umpp_v=650, ff=0.8, cfg=_cfg())
    assert reason and "功率" in reason[0]
    curr_reason = check_commanded_values(
        0, pmpp_kw=180, umpp_v=400, ff=0.8, cfg=_cfg()
    )
    assert curr_reason and "电流" in curr_reason[0]


def test_unset_limits_do_not_block():
    assert check_commanded_values(0, voc=2000, isc=999, cfg={}) == []


def test_extra_channel_limits_stay_on_their_slot(tmp_path):
    from utils.dc_software_limits import load_slot, slot_key

    path = tmp_path / "dc_software_limits.json"
    assert slot_key("dc5") == "dc5"
    assert slot_key(5) == "dc5"
    save_slot("dc5", {"ovp": 700}, path=path)
    save_slot("dc1", {"ovp": 1000}, path=path)
    assert load_slot("dc5", path=path)["ovp"] == 700.0
    assert load_slot("dc1", path=path)["ovp"] == 1000.0


def test_save_and_widget_persist(tmp_path):
    path = tmp_path / "dc_software_limits.json"
    saved = save_slot("dc1", _cfg(), path=path)
    assert saved["ovp"] == 1000.0
    persist_widgets_limits(
        "dc1",
        {"software_limits": {"ovp": 900, "volt_upper": 910, "curr_upper": 50}},
        path=path,
    )
    reasons = check_commanded_values(0, voc=905, path=path)
    assert reasons


def test_apply_curr_replaces_default_15_75():
    arr = [15.75, 15.75, 15.75, 15.75]
    path_cfg = _cfg(curr_upper=60, ocp=60, load_ocp=60)
    from utils import dc_software_limits as mod

    orig = mod.load_all
    try:
        mod.load_all = lambda path=None: {"dc1": path_cfg, "dc2": {}, "dc3": {}, "dc4": {}}
        apply_curr_ceiling_to_array(arr)
    finally:
        mod.load_all = orig
    assert arr[0] == 60
    assert arr[1] == 15.75
