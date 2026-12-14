# -*- coding: utf-8 -*-
"""四套应力标准按真实扫点函数模拟。保护档只能停在施加值上。"""
from utils.iot_ovuf_standard import apply_ovuf_standard_to_widgets
from utils.iot_reconnect_standard import apply_reconnect_standard_to_widgets
from utils.iot_stress_defaults import stress_widgets
from utils.ovuf_recording import scan_row_points


def _played(rows, kind):
    played = []
    for row in rows:
        points = scan_row_points(row, kind)
        assert len(points) == 1, (kind, row, points)
        played.append((points[0], str(row["dwell"])))
        if kind == "V":
            assert row["freq_start"] == row["freq_end"] == "50"
            assert float(row["volt_start"]) == float(row["volt_end"]) == points[0]
        else:
            assert row["volt_start"] == row["volt_end"]
            assert float(row["freq_start"]) == float(row["freq_end"]) == points[0]
        assert str(row["step"]) == "0"
    return played


def _ovuf_play(standard_id):
    widgets = apply_ovuf_standard_to_widgets({}, standard_id, force=True)
    scan = widgets["OVUF_SCAN_LIST_JSON"]
    return widgets, {
        "ov": _played(scan["3"], "V"),
        "uv": _played(scan["4"], "V"),
        "of": _played(scan["5"], "F"),
        "uf": _played(scan["6"], "F"),
    }


def test_mea_ovuf_holds_only_the_applied_point():
    widgets, played = _ovuf_play("th_mea230")
    assert played == {
        "ov": [(241.0, "2"), (312.0, "0.05")],
        "uv": [(199.0, "2"), (114.0, "0.1")],
        "of": [(52.1, "0.1")],
        "uf": [(46.9, "0.1")],
    }
    assert widgets["textEdit_S3_AC_VOLT_Start"] == "241"
    assert widgets["textEdit_S3_AC_VOLT_End"] == "241"
    assert widgets["textEdit_S3_Step_Size"] == "0"
    assert widgets["textEdit_S3_TIME"] == "2"
    assert widgets["textEdit_ovuf_grid_wait"] == "5"
    assert 230.0 not in [point for point, _dwell in played["ov"]]


def test_cei021_ovuf_holds_only_the_applied_point():
    _widgets, played = _ovuf_play("it_cei021")
    assert played == {
        "ov": [(264.5, "0.2")],
        "uv": [(195.5, "1.5"), (34.5, "0.2")],
        "of": [(51.5, "0.1"), (50.2, "0.1")],
        "uf": [(47.5, "0.1"), (49.8, "0.1")],
    }


def test_pea_ovuf_holds_voltage_only():
    widgets, played = _ovuf_play("th_pea2026")
    assert played == {
        "ov": [(264.0, "0.5"), (286.0, "0.16")],
        "uv": [(176.0, "2"), (110.0, "2"), (88.0, "0.3")],
        "of": [],
        "uf": [],
    }
    assert widgets["checkBox_S5"] is False
    assert widgets["checkBox_S6"] is False
    assert widgets["textEdit_S1_AC_VOLT"] == "220"
    assert 220.0 not in [point for point, _dwell in played["ov"] + played["uv"]]


def test_cei016_has_no_ovuf_sheet():
    assert stress_widgets("ovuf", "it_cei016") == {}


def _reconn(standard_id):
    widgets = apply_reconnect_standard_to_widgets({}, standard_id, force=True)
    points = []
    for idx in range(3, 8):
        if widgets.get("checkBox_S%d" % idx) is not True:
            points.append(None)
            continue
        points.append(
            (
                widgets["textEdit_S%d_AC_VOLT" % idx],
                widgets["textEdit_S%d_AC_FR" % idx],
                widgets["textEdit_S%d_TIME" % idx],
            )
        )
    return points


def test_four_reconnect_standards_send_their_setpoints():
    assert _reconn("it_cei016") == [
        ("204.7", "50", "30"),
        ("255.3", "50", "30"),
        ("230", "50", "360"),
        ("230", "50", "600"),
        None,
    ]
    assert _reconn("it_cei021") == [
        ("230", "50", "360"),
        ("230", "50", "600"),
        None,
        None,
        None,
    ]
    assert _reconn("th_pea2026") == [
        ("209", "50", "300"),
        ("231", "50", "300"),
        None,
        None,
        None,
    ]
    assert _reconn("th_mea230") == [
        ("230", "46.9", "120"),
        ("230", "52.1", "120"),
        ("115", "50", "120"),
        ("200", "50", "120"),
        ("240", "50", "120"),
    ]
