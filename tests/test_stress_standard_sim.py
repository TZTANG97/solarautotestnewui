# -*- coding: utf-8 -*-
"""四套应力标准按真实扫点函数模拟。保护档只能停在施加值上。"""
from utils.iot_ovuf_standard import apply_ovuf_standard_to_widgets
from utils.iot_reconnect_standard import apply_reconnect_standard_to_widgets
from utils.iot_stress_defaults import stress_widgets
from utils.ovuf_recording import scan_row_points


_EACH = (
    (True, False, False),
    (False, True, False),
    (False, False, True),
    (True, True, True),
)


def _played(rows, kind):
    played = []
    for row in rows:
        points = scan_row_points(row, kind)
        assert len(points) == 1, (kind, row, points)
        phase = (bool(row.get("l1")), bool(row.get("l2")), bool(row.get("l3")))
        played.append((points[0], str(row["dwell"]), phase))
        if kind == "V":
            assert row["freq_start"] == row["freq_end"] == "50"
            assert float(row["volt_start"]) == float(row["volt_end"]) == points[0]
        else:
            assert row["volt_start"] == row["volt_end"]
            assert float(row["freq_start"]) == float(row["freq_end"]) == points[0]
        assert str(row["step"]) == "0"
    return played


def _sheet_rows(levels, *, phases=_EACH, repeats=1, phase_outer=False):
    """应力表顺序：逐相再三相；MEA 是每一档做完各相再换档。"""
    out = []
    if phase_outer:
        for phase in phases:
            for value, dwell in levels:
                out.extend((float(value), dwell, phase) for _ in range(repeats))
    else:
        for value, dwell in levels:
            for phase in phases:
                out.extend((float(value), dwell, phase) for _ in range(repeats))
    return out


def _ovuf_play(standard_id):
    widgets = apply_ovuf_standard_to_widgets({}, standard_id, force=True)
    scan = widgets["OVUF_SCAN_LIST_JSON"]
    return widgets, {
        "ov": _played(scan["3"], "V"),
        "uv": _played(scan["4"], "V"),
        "of": _played(scan["5"], "F"),
        "uf": _played(scan["6"], "F"),
    }


def test_mea_ovuf_follows_phase_and_repeat_steps():
    widgets, played = _ovuf_play("th_mea230")
    assert played["uv"] == _sheet_rows([("199", "2"), ("114", "0.1")], repeats=5)
    assert played["ov"] == _sheet_rows([("241", "2"), ("312", "0.05")], repeats=5)
    assert played["of"] == _sheet_rows([("52.1", "0.1")], phases=((True, True, True),), repeats=5)
    assert played["uf"] == _sheet_rows([("46.9", "0.1")], phases=((True, True, True),), repeats=5)
    assert widgets["textEdit_S3_Step_Size"] == "0"
    assert widgets["textEdit_ovuf_grid_wait"] == "5"
    assert 230.0 not in [point for point, _dwell, _phase in played["ov"]]


def test_cei021_ovuf_is_one_step_per_threshold():
    _widgets, played = _ovuf_play("it_cei021")
    all_three = ((True, True, True),)
    assert played["ov"] == _sheet_rows([("264.5", "0.2")], phases=all_three)
    assert played["uv"] == _sheet_rows([("195.5", "1.5"), ("34.5", "0.2")], phases=all_three)
    assert played["of"] == _sheet_rows([("51.5", "0.1"), ("50.2", "0.1")], phases=all_three)
    assert played["uf"] == _sheet_rows([("47.5", "0.1"), ("49.8", "0.1")], phases=all_three)


def test_pea_ovuf_does_each_phase_then_all_three():
    widgets, played = _ovuf_play("th_pea2026")
    assert played["ov"] == _sheet_rows(
        [("264", "0.5"), ("286", "0.16")], phase_outer=True
    )
    assert played["uv"] == _sheet_rows(
        [("176", "2"), ("110", "2"), ("88", "0.3")], phase_outer=True
    )
    assert played["of"] == []
    assert played["uf"] == []
    assert widgets["checkBox_S5"] is False
    assert widgets["checkBox_S6"] is False
    assert widgets["textEdit_S1_AC_VOLT"] == "220"
    assert 220.0 not in [point for point, _dwell, _phase in played["ov"] + played["uv"]]


def test_cei016_has_no_ovuf_sheet():
    assert stress_widgets("ovuf", "it_cei016") == {}


def _reconn(standard_id):
    widgets = apply_reconnect_standard_to_widgets({}, standard_id, force=True)
    import json
    raw = widgets.get("RECONNECT_POINT_LIST_JSON") or "[]"
    rows = json.loads(raw)
    return [(row["volt"], row["freq"], row["dwell"]) for row in rows]


def test_four_reconnect_standards_send_their_setpoints():
    cei = _reconn("it_cei016")
    assert cei[:4] == [
        ("204.7", "50", "30"),
        ("255.3", "50", "30"),
        ("230", "50", "360"),
        ("230", "50", "600"),
    ]
    assert cei[4:8] == [
        ("230", "49.88", "30"),
        ("230", "50.12", "30"),
        ("230", "50", "360"),
        ("230", "50", "600"),
    ]
    assert _reconn("it_cei021") == [
        ("230", "50", "360"),
        ("230", "50", "600"),
    ]
    assert _reconn("th_pea2026") == [
        ("176", "50", "2"),
        ("209", "50", "300"),
        ("264", "50", "0.5"),
        ("231", "50", "300"),
    ]
    mea = _reconn("th_mea230")
    assert len(mea) == 48
    assert mea[0] == ("230", "46.9", "5")
    assert ("311", "50", "5") in mea
    assert ("230", "50", "120") in mea


def test_switch_away_from_pea_restores_dialog_voltage():
    from utils.iot_harmonic_standard import apply_harmonic_standard_to_ui

    class _Edit:
        def __init__(self, value):
            self._value = str(value)

        def text(self):
            return self._value

        def setText(self, value):
            self._value = str(value)

    class _Ui:
        def __init__(self):
            self.textEdit_S1_AC_VOLT = _Edit("230")
            self.textEdit_S1_AC_VOLT_2 = _Edit("230")
            self.textEdit_S1_AC_VOLT_3 = _Edit("230")
            self.comboBox_SolarStandard = None

    ui = _Ui()
    apply_harmonic_standard_to_ui(ui, "utoo_4", apply_defaults=True)
    assert ui.textEdit_S1_AC_VOLT.text() == "220"
    apply_harmonic_standard_to_ui(ui, "de_vde", apply_defaults=True)
    assert ui.textEdit_S1_AC_VOLT.text() == "230"


def test_catalog_pea_uses_organized_reconnect_stress():
    filled = apply_reconnect_standard_to_widgets({}, "utoo_4", force=True)
    assert filled["solarStandard"] == "utoo_4"
    assert filled["textEdit_S1_AC_VOLT"] == "220"
    assert filled["textEdit_S3_AC_VOLT"] == "176"
    harmonic = __import__("utils.iot_stress_defaults", fromlist=["stress_widgets"]).stress_widgets(
        "harmonic", "utoo_4"
    )
    assert harmonic["textEdit_S1_AC_VOLT"] == "220"
    assert harmonic["textEdit_S1_DC1_PF_2"] == "33"


def test_pea_frequency_and_lvrt_lists_follow_the_sheet():
    import json
    from utils.overfreq_ladder_commands import parse_freq_ladder_token

    guopin = stress_widgets("guopinjiangzai", "th_pea2026")
    assert "52@10@100" in guopin["textEdit_FrequencyLadder"]
    assert parse_freq_ladder_token("52@10@100") == ("52", "10", "100")
    qianpin = stress_widgets("qianpinshengzai", "th_pea2026")
    assert "49.1@120@10" in qianpin["textEdit_FrequencyLadder"]
    assert "47@10@10" in qianpin["textEdit_FrequencyLadder"]
    lvrt = json.loads(stress_widgets("lvrt", "th_pea2026")["TIMING_PROFILE_JSON"])
    assert len(lvrt) == 7 * 3 * 9
    assert lvrt[0]["label"].startswith("三相 100%")
    assert lvrt[0]["l1"] is True and lvrt[0]["l3"] is True
    single = next(row for row in lvrt if row["label"].startswith("单相对地 L1 10%"))
    assert single["l1"] is True and single["l2"] is False and single["p_pct"] == 10
    guopin_rows = json.loads(guopin["FREQ_LADDER_LIST_JSON"])
    assert len(guopin_rows) == 8
    assert guopin_rows[1]["volt"] == "220"
    assert guopin_rows[1]["freq"] == "50.3"
    assert guopin_rows[1]["dwell"] == "120"
    assert guopin_rows[1]["power"] == "100"
    qianpin_rows = json.loads(qianpin["FREQ_LADDER_LIST_JSON"])
    assert any(row["freq"] == "49.1" and row["power"] == "10" and row["volt"] == "220" for row in qianpin_rows)
    assert guopin["textEdit_S1_AC_VOLT"] == "220"
    assert qianpin["textEdit_S1_AC_VOLT"] == "220"
    assert stress_widgets("lvrt", "th_pea2026")["textEdit_S1_AC_VOLT"] == "220"


def test_freq_power_is_applied_after_the_new_frequency():
    from utils.overfreq_ladder_commands import append_freq_ladder_commands

    rows = []
    steps = []
    seen = []

    def on_power(pct):
        seen.append((pct, rows[-1][2] if rows else ""))
        rows.append(["DC1", "write", "POW %s" % pct, "", "", "", "", "", "", ""])

    append_freq_ladder_commands(
        rows,
        steps,
        "三相",
        [("49.7", "220", 120, "100"), ("50", "220", 5, "10")],
        initial_freq="50",
        on_power=on_power,
    )
    assert seen[1] == ("10", "FREQ 50")
    freq_at = [i for i, row in enumerate(rows) if row[2] == "FREQ 50"][-1]
    power_at = [i for i, row in enumerate(rows) if row[2] == "POW 10"][0]
    wait_at = [i for i, row in enumerate(rows) if row[2] == "*IDN?" and row[9] == 5][0]
    assert freq_at < power_at < wait_at


def test_lvrt_power_rows_are_emitted_before_the_dip():
    from utils.lvrt_commands import append_lvrt_profile

    rows = []

    def on_power(pct):
        return [["DC1", "write", "POW %s" % pct, "", "", "", "", "", "", ""]]

    append_lvrt_profile(
        rows,
        [
            {"enabled": True, "label": "a", "t_pre": 0, "t_pre_unit": "秒", "t_dwell": 1, "t_dwell_unit": "秒", "t_post": 0, "t_post_unit": "秒", "u_pu": 0.9, "l1": True, "l2": True, "l3": True, "p_pct": 100, "repeats": 1},
            {"enabled": True, "label": "b", "t_pre": 0, "t_pre_unit": "秒", "t_dwell": 1, "t_dwell_unit": "秒", "t_post": 0, "t_post_unit": "秒", "u_pu": 0.5, "l1": True, "l2": True, "l3": True, "p_pct": 30, "repeats": 1},
        ],
        phase_mode="三相",
        nominal_voltages=(220.0, 220.0, 220.0),
        grid_wait_01s=0,
        on_power=on_power,
    )
    commands = [row[2] for row in rows]
    assert commands.index("POW 100.0") < commands.index("VOLT 198")
    assert commands.index("POW 30.0") > commands.index("VOLT 198")
    assert commands.count("POW 100.0") == 1
