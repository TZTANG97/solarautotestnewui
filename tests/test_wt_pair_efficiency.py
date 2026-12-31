# -*- coding: utf-8 -*-
import time

from utils.wt_pair_efficiency import (
    auto_range_commands,
    build_paired_table,
    clamp_elements,
    efficiency_from_sums,
    integration_start_commands,
    meter_measure_widget_values,
    model_name_from_idn,
    power_tokens,
    saved_csv_label,
)


def test_each_meter_keeps_its_own_measure_items():
    saved = meter_measure_widget_values(
        {"checkBox_SetU": True, "checkBox_SetP": False, "comboBox_ReplaceRate": "50ms"},
        2,
    )
    assert saved == {"checkBox_ConvM2_SetU": True, "checkBox_ConvM2_SetP": False}


def test_model_comes_from_idn_and_blank_stays_blank():
    assert model_name_from_idn("YOKOGAWA,WT1806E,1,1.0") == "WT1806E"
    assert model_name_from_idn("YOKOGAWA,WT3004E,1,1.0") == "WT3000"
    assert model_name_from_idn("YOKOGAWA,WT5000,1,1.0") == "WT5000"
    assert model_name_from_idn("") == ""
    assert model_name_from_idn("CHROMA,62000") == ""


def test_checked_items_keep_voltage_out_of_the_power_sum():
    ac_rows = [(0.0, [10, 230, 20])]
    dc_rows = [(0.0, [40])]
    header, rows, eta = build_paired_table(
        ac_rows,
        dc_rows,
        3,
        1,
        ac_items=["P,1,TOTAL", "U,1,TOTAL", "P,2,TOTAL"],
        dc_items=["P,1"],
    )
    assert header[1:4] == ["AC_P,1,TOTAL", "AC_U,1,TOTAL", "AC_P,2,TOTAL"]
    assert rows[0][-3] == "30"
    assert rows[0][-2] == "40"
    assert eta == 30 / 40


def test_auto_range_is_sent_again_after_integration_starts(tmp_path):
    """先复位积分再打开自动量程，电流档锁死之前必须已经下发。"""
    from utils.wt_pair_session import run_pair_blocking

    class _Handle:
        def __init__(self):
            self.writes = []

        def write(self, command):
            self.writes.append(str(command))

        def query(self, command):
            text = str(command).upper()
            if "RATE" in text:
                return "100ms"
            if "ITEM" in text:
                return "P,1"
            if "VALUE" in text:
                return "12.5"
            return "0"

    class _Meter:
        def __init__(self):
            self.handle = _Handle()
            self.connected = True
            self.resource = "TCPIP0::192.168.0.10::10001::SOCKET"

        def write(self, command):
            self.handle.write(command)

    ac = _Meter()
    dc = _Meter()
    config = {
        "wt_pair": {
            "ac": {"slot": "wt1", "items": ["P,1"], "rate": "100ms", "model": "WT3000", "elements": 1},
            "dc": {"slot": "wt2", "items": ["P,1"], "rate": "100ms", "model": "WT5000", "elements": 1},
            "auto_range": True,
        },
        "textEdit_StopTime": "0:0:0",
        "textEdit_SavePath": str(tmp_path),
        "textEdit_FileNameList": "ConvEff_BR",
    }
    assert run_pair_blocking(config, ac_controller=ac, dc_controller=dc) is True
    for handle, marker in (
        (ac.handle, ":VOLTAGE:RANGE:ELEMENT1 AUTO"),
        (dc.handle, ":INPUT:VOLTAGE:AUTO:ELEMENT1 ON"),
    ):
        reset = next(i for i, cmd in enumerate(handle.writes) if "INTEGRATE:RESET" in cmd)
        start = next(i for i, cmd in enumerate(handle.writes) if "INTEGRATE:START" in cmd)
        assert any(cmd == marker and reset < i < start for i, cmd in enumerate(handle.writes))


def test_integration_waits_until_current_is_in_range(tmp_path):
    """电流还是超量程时不能开积分，否则这一档会被锁死。"""
    from utils.wt_pair_session import run_pair_blocking

    class _Handle:
        def __init__(self):
            self.item = "IRMS,1"
            self.values = ["9.9E+37", "9.9E+37", "8.5"]
            self.log = []

        def write(self, command):
            text = str(command)
            self.log.append(("W", text, ""))
            if "ITEM" in text.upper() and " " in text:
                self.item = text.split(" ", 1)[1].strip()

        def query(self, command):
            text = str(command).upper()
            if "RATE" in text:
                reply = "100ms"
            elif "ITEM" in text:
                reply = self.item
            elif "VALUE" in text:
                reply = self.values.pop(0) if self.values else "8.5"
            else:
                reply = "0"
            self.log.append(("Q", text, reply))
            return reply

    class _Meter:
        def __init__(self, handle):
            self.handle = handle
            self.connected = True

        def write(self, command):
            self.handle.write(command)

    handle = _Handle()
    config = {
        "wt_pair": {
            "meters": [
                {
                    "slot": "wt1",
                    "model": "WT1806E",
                    "items": ["IRMS,1"],
                    "rate": "100ms",
                    "ac_elements": [],
                    "dc_elements": [],
                }
            ]
        },
        "textEdit_StopTime": "0:0:0",
        "textEdit_SavePath": str(tmp_path),
        "textEdit_FileNameList": "ConvEff_BR",
    }
    assert run_pair_blocking(config, ac_controller=_Meter(handle), dc_controller=None) is True
    start_at = next(
        i for i, item in enumerate(handle.log)
        if item[0] == "W" and "INTEGRATE:START" in item[1]
    )
    finite_at = next(i for i, item in enumerate(handle.log) if item[2] == "8.5")
    over = [i for i, item in enumerate(handle.log) if item[2] == "9.9E+37"]
    assert over and over[-1] < finite_at < start_at


def test_viewer_csv_uses_the_meter_export_header():
    """两台录波的表头和功率计自己导出的 75% 文件同一套列。"""
    from utils.wt_pair_efficiency import as_viewer_csv, viewer_csv_header

    header = [
        "Abs Time",
        "Time [s]",
        "功率计1_URMS,1",
        "功率计1_WP,SIGMA",
        "",
        "功率计2_P,2",
        "功率计2_WP,6",
        "Pac_sum",
        "Pdc_sum",
        "Eta",
    ]
    rows = [[
        "2026/12/18 10:14:04.880",
        "0.000",
        "462.2",
        "384.31",
        "",
        "41676",
        "60.33",
        "247070",
        "250000",
        "0.988",
    ]]
    out_header, out_rows = as_viewer_csv(header, rows)
    expect = viewer_csv_header()
    assert out_header[:4] == ["StoreNo", "Date", "Time", "Millisecond"]
    assert out_header[4] == "WT1:Urms-1"
    assert out_header[23] == "WT1:WP-SIGMA"
    assert out_header[24] == "---------"
    assert out_header[52] == "WT2:Urms-1"
    assert out_header[81] == "WT2:WP-6"
    assert out_header[100] == "WT1:MeasureMode"
    assert out_header[107] == "WT2:UpdateRate"
    assert out_header[-4:] == ["Time [s]", "Pac_sum", "Pdc_sum", "Eta"]
    assert len(expect) == 112
    row = out_rows[0]
    assert row[0] == "1"
    assert row[1] == "2026/12/18"
    assert row[2] == "10:14:04"
    assert row[3] == "880"
    assert row[out_header.index("WT1:Urms-1")] == "462.2"
    assert row[out_header.index("WT1:WP-SIGMA")] == "384.31"
    assert row[out_header.index("WT2:P-2")] == "41676"
    assert row[out_header.index("WT2:WP-6")] == "60.33"
    assert row[24] == "---------"
    assert row[-1] == "0.988"


def test_wt3000_voltage_and_current_keep_their_viewer_columns():
    """WT3000 的 U,1,TOTAL / I,1,TOTAL 要落到 Urms / Irms，不能整列丢掉。"""
    from utils.wt_pair_efficiency import as_viewer_csv

    header = [
        "Abs Time",
        "Time [s]",
        "功率计1_U,1,TOTAL",
        "功率计1_I,1,TOTAL",
        "功率计1_P,1,TOTAL",
        "功率计2_P,1",
        "Pac_sum",
        "Pdc_sum",
        "Eta",
    ]
    rows = [[
        "2026/12/18 10:14:04.880",
        "0.100",
        "230.1",
        "1.5",
        "345",
        "400",
        "345",
        "400",
        "0.8625",
    ]]
    out_header, out_rows = as_viewer_csv(header, rows)
    row = out_rows[0]
    assert row[out_header.index("WT1:Urms-1")] == "230.1"
    assert row[out_header.index("WT1:Irms-1")] == "1.5"
    assert row[out_header.index("WT1:P-1")] == "345"
    assert row[out_header.index("WT2:P-1")] == "400"
    assert row[out_header.index("Time [s]")] == "0.100"


def test_auto_range_uses_checked_elements_and_integration_is_before_measure():
    assert auto_range_commands("WT3000", ["P,1,TOTAL", "U,1,TOTAL", "P,3,TOTAL"]) == [
        ":VOLTAGE:RANGE:ELEMENT1 AUTO",
        ":CURRENT:RANGE:ELEMENT1 AUTO",
        ":VOLTAGE:RANGE:ELEMENT3 AUTO",
        ":CURRENT:RANGE:ELEMENT3 AUTO",
    ]
    assert auto_range_commands("WT1806E", ["P,2"]) == [
        ":INPUT:VOLTAGE:AUTO:ELEMENT2 ON",
        ":INPUT:CURRENT:AUTO:ELEMENT2 ON",
    ]
    assert auto_range_commands("WT5000", ["URMS,1", "IRMS,1"]) == [
        ":INPUT:VOLTAGE:AUTO:ELEMENT1 ON",
        ":INPUT:CURRENT:AUTO:ELEMENT1 ON",
    ]
    assert auto_range_commands("WT3000", ["URMS,1", "IRMS,1"]) == [
        ":INPUT:VOLTAGE:AUTO:ELEMENT1 ON",
        ":INPUT:CURRENT:AUTO:ELEMENT1 ON",
    ]
    assert auto_range_commands("WT1806E", ["P,SIGMA"]) == []
    from utils.wt_pair_efficiency import current_item_tokens, measurement_in_range

    assert current_item_tokens(["URMS,1", "IRMS,1", "IRMS,SIGMA", "I,2,TOTAL"]) == [
        "IRMS,1",
        "I,2,TOTAL",
    ]
    assert measurement_in_range(8.5) is True
    assert measurement_in_range(float("inf")) is False
    assert measurement_in_range(9.9e37) is False
    assert auto_range_commands("WT5000", []) == []
    assert integration_start_commands() == [":INTEGRATE:RESET", ":INTEGRATE:START"]


def test_power_tokens_follow_the_model():
    assert power_tokens("WT3000", 3) == ["P,1,TOTAL", "P,2,TOTAL", "P,3,TOTAL"]
    assert power_tokens("WT1806E", 6) == ["P,%d" % i for i in range(1, 7)]
    assert power_tokens("WT5000", 7) == ["P,%d" % i for i in range(1, 8)]
    assert clamp_elements("WT3000", 6, 6) == 4
    assert power_tokens("WT1800", 6)[-1] == "P,6"


def test_one_wired_meter_does_not_require_the_second_connection():
    from utils.wt_pair_efficiency import slots_used_by_pair

    only_first = {
        "meters": [
            {"slot": "wt1", "ac_elements": [1, 2], "dc_elements": [3]},
            {"slot": "wt2", "ac_elements": [], "dc_elements": []},
        ]
    }
    assert slots_used_by_pair(only_first) == ["wt1"]
    both = {
        "meters": [
            {"slot": "wt1", "ac_elements": [1], "dc_elements": []},
            {"slot": "wt2", "ac_elements": [], "dc_elements": [1]},
        ]
    }
    assert slots_used_by_pair(both) == ["wt1", "wt2"]
    assert slots_used_by_pair({
        "ac": {"slot": "wt1", "items": ["P,1"]},
        "dc": {"slot": "wt2", "items": ["P,1"]},
    }) == ["wt1", "wt2"]


def test_harmonic_order_is_not_added_into_element_power():
    from utils.wt_pair_efficiency import build_wired_table, pair_connection_problems

    _header, _rows, eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(0.0, [10, 100, 40]), (1.0, [10, 100, 40])],
            "items": ["P,1,TOTAL", "P,1,1", "P,3,TOTAL"],
            "ac_elements": [1],
            "dc_elements": [3],
        }
    ])
    assert eta == 10 / 40
    problem = pair_connection_problems(
        {
            "meters": [
                {
                    "slot": "wt1",
                    "items": ["U,1,TOTAL"],
                    "rate": "100ms",
                    "ac_elements": [1],
                    "dc_elements": [2],
                }
            ]
        },
        {"wt1": type("Meter", (), {"connected": True})()},
    )
    assert "没有这一路有功" in problem


def test_one_meter_can_carry_both_ac_and_dc_elements():
    from utils.wt_pair_efficiency import build_wired_table

    header, rows, eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(0.0, [10, 20, 40]), (1.0, [10, 20, 40])],
            "items": ["P,1,TOTAL", "P,2,TOTAL", "P,3,TOTAL"],
            "ac_elements": [1, 2],
            "dc_elements": [3],
        }
    ])
    assert header[:4] == ["Time [s]", "功率计1_P,1,TOTAL", "功率计1_P,2,TOTAL", "功率计1_P,3,TOTAL"]
    assert "" not in header
    assert len(rows) == 2
    assert eta == 30 / 40


def test_different_update_rates_keep_the_whole_recording():
    """快的那台每个采样都留在时间轴上。慢的那台对齐到同一行，不按两台行数相加。"""
    from utils.wt_pair_efficiency import build_wired_table

    header, rows, eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(0.0, [10]), (1.0, [10]), (2.0, [100]), (3.0, [100])],
            "items": ["P,1"],
            "ac_elements": [1],
            "dc_elements": [],
        },
        {
            "label": "功率计2",
            "rows": [(0.0, [10]), (1.0, [100])],
            "items": ["P,1"],
            "ac_elements": [],
            "dc_elements": [1],
        },
    ])
    assert header == [
        "Time [s]",
        "功率计1_P,1",
        "",
        "功率计2_P,1",
        "Pac_sum",
        "Pdc_sum",
        "Eta",
    ]
    assert len(rows) == 4
    assert [row[0] for row in rows] == ["0.000", "1.000", "2.000", "3.000"]
    assert rows[0][1] == "10" and rows[0][3] == "10"
    assert rows[1][-3] == "10" and rows[1][-2] == "100"
    assert rows[2][1] == "100" and rows[2][3] == "100"
    assert rows[2][-3] == "100" and rows[2][-2] == "100"
    assert eta == 220 / 110
    assert rows[0][-1] == rows[-1][-1]


def test_two_meters_share_a_row_with_a_blank_column_between_them():
    """两台各两个时间点时，行数等于时间轴点数，同一行能读到两台，中间空一列。"""
    from utils.wt_pair_efficiency import build_wired_table

    header, rows, eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(0.0, [11, 230.1]), (1.0, [12, 231.2])],
            "items": ["P,1", "URMS,1"],
            "ac_elements": [1],
            "dc_elements": [],
        },
        {
            "label": "功率计2",
            "rows": [(0.0, [40]), (1.0, [50])],
            "items": ["P,1"],
            "ac_elements": [],
            "dc_elements": [1],
        },
    ])
    assert len(rows) == 2
    assert header == [
        "Time [s]",
        "功率计1_P,1",
        "功率计1_URMS,1",
        "",
        "功率计2_P,1",
        "Pac_sum",
        "Pdc_sum",
        "Eta",
    ]
    assert header.index("") == 3
    wp_header, _wp_rows, _wp_eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(0.0, [1.0]), (1.0, [2.0])],
            "items": ["WH,1"],
            "ac_elements": [],
            "dc_elements": [],
        },
    ])
    assert "功率计1_WP,1" in wp_header
    assert "功率计1_WH,1" not in wp_header
    assert rows[0] == ["0.000", "11", "230.1", "", "40", "11", "40", "%.6g" % eta]
    assert rows[1][1] == "12" and rows[1][2] == "231.2" and rows[1][4] == "50"
    assert rows[1][-3] == "12" and rows[1][-2] == "50"
    assert rows[0][-1] == rows[1][-1]
    assert eta == (11 + 12) / (40 + 50)

    later_header, later_rows, _later_eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(1.0, [10]), (2.0, [20])],
            "items": ["URMS,1"],
            "ac_elements": [],
            "dc_elements": [],
        },
        {
            "label": "功率计2",
            "rows": [(0.0, [5]), (1.0, [6]), (2.0, [7])],
            "items": ["P,1"],
            "ac_elements": [],
            "dc_elements": [1],
        },
    ])
    assert len(later_rows) == 2
    assert later_header.index("") == 2
    assert later_header[1] == "功率计1_URMS,1"
    assert later_header[3] == "功率计2_P,1"
    assert later_rows[0][0] == "0.000"
    assert later_rows[0][1] == "10" and later_rows[0][3] == "6"
    assert later_rows[1][0] == "1.000"


def test_stop_during_a_slow_read_still_leaves_the_socket():
    """读数超过 2 秒时也要等它结束，不能把线程丢掉。"""
    import threading
    import time

    from devices.wt_data_collector import WtScpiCollector

    started = threading.Event()

    class _Handle:
        def write(self, _command):
            return None

        def query(self, command):
            if "VALUE" in str(command).upper():
                started.set()
                time.sleep(2.5)
                return "1,2"
            return "0"

    class _Meter:
        def __init__(self):
            self.handle = _Handle()
            self.connected = True
            self.resource = "TCPIP0::192.168.0.10::5025::SOCKET"

        def write(self, command):
            self.handle.write(command)

    collector = WtScpiCollector(_Meter())
    collector._items = ["P,1", "P,2"]
    collector._rate_ms = 5000
    collector._gather_start = time.time()
    collector.start()
    collector.start_gathering()
    assert started.wait(2)
    began = time.perf_counter()
    assert collector.release_for_setup() is True
    elapsed = time.perf_counter() - began
    assert elapsed < 4
    assert collector._thread is None


def test_one_meter_does_not_open_the_other_socket(tmp_path):
    from utils.wt_pair_session import run_pair_blocking

    class _Handle:
        def __init__(self):
            self.writes = []
            self.item = "P,1,TOTAL"

        def write(self, command):
            text = str(command)
            self.writes.append(text)
            if "ITEM" in text.upper() and " " in text:
                self.item = text.split(" ", 1)[1].strip()

        def query(self, command):
            text = str(command).upper()
            if "RATE" in text:
                return "100ms"
            if "ITEM" in text:
                return self.item
            if "VALUE" in text:
                return "10,40"
            return "0"

    class _Meter:
        def __init__(self, handle):
            self.handle = handle
            self.connected = True

        def write(self, command):
            self.handle.write(command)

    used = _Handle()
    idle = _Handle()
    config = {
        "wt_pair": {
            "meters": [
                {
                    "slot": "wt1",
                    "model": "WT3000",
                    "items": ["P,1,TOTAL", "P,2,TOTAL"],
                    "rate": "100ms",
                    "ac_elements": [1],
                    "dc_elements": [2],
                },
                {
                    "slot": "wt2",
                    "model": "",
                    "items": [],
                    "rate": "",
                    "ac_elements": [],
                    "dc_elements": [],
                },
            ],
            "auto_range": False,
        },
        "textEdit_StopTime": "0:0:0",
        "textEdit_SavePath": str(tmp_path),
        "textEdit_FileNameList": "ConvEff_BR",
    }
    assert run_pair_blocking(
        config,
        ac_controller=_Meter(used),
        dc_controller=_Meter(idle),
    ) is True
    assert idle.writes == []
    assert any("INTEGRATE:STOP" in cmd for cmd in used.writes)
    reset_at = next(i for i, cmd in enumerate(used.writes) if "INTEGRATE:RESET" in cmd)
    start_at = next(i for i, cmd in enumerate(used.writes) if "INTEGRATE:START" in cmd)
    assert any(cmd.endswith(" AUTO") and reset_at < i < start_at for i, cmd in enumerate(used.writes))
    text = (tmp_path / "ConvEff_BR.csv").read_text(encoding="utf-8-sig")
    assert "Eta" in text.splitlines()[0]


def test_checked_elements_export_without_ac_dc_labels(tmp_path):
    """勾了测量元件就导出。没标交流/直流时效率列留空，不因此不写文件。"""
    from utils.wt_pair_efficiency import pair_connection_problems, wiring_gap
    from utils.wt_pair_session import run_pair_blocking

    class _Handle:
        def __init__(self):
            self.writes = []
            self.item = "URMS,1"

        def write(self, command):
            text = str(command)
            self.writes.append(text)
            if "ITEM" in text.upper() and " " in text:
                self.item = text.split(" ", 1)[1].strip()

        def query(self, command):
            text = str(command).upper()
            if "RATE" in text:
                return "100ms"
            if "ITEM" in text:
                return self.item
            if "VALUE" in text:
                return "230.1,8.2,1000"
            return "0"

    class _Meter:
        def __init__(self, handle):
            self.handle = handle
            self.connected = True

        def write(self, command):
            self.handle.write(command)

    pair = {
        "meters": [
            {
                "slot": "wt1",
                "model": "WT3000",
                "items": ["URMS,1", "IRMS,1", "P,1"],
                "rate": "100ms",
                "ac_elements": [],
                "dc_elements": [],
            }
        ]
    }
    assert wiring_gap(pair) == ""
    assert pair_connection_problems(pair, {"wt1": _Meter(_Handle())}) == ""
    config = {
        "wt_pair": pair,
        "textEdit_StopTime": "0:0:0",
        "textEdit_SavePath": str(tmp_path),
        "textEdit_FileNameList": "ConvEff_BR",
    }
    assert run_pair_blocking(config, ac_controller=_Meter(_Handle()), dc_controller=None) is True
    import csv

    with (tmp_path / "ConvEff_BR.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0][:3] == ["Abs Time", "Time [s]", "功率计1_URMS,1"]
    assert rows[0][-3:] == ["Pac_sum", "Pdc_sum", "Eta"]
    assert "/" in rows[1][0] and ":" in rows[1][0]
    assert rows[1][-3:] == ["", "", ""]


def test_efficiency_is_total_ac_over_total_dc():
    assert efficiency_from_sums([10, 30], [20, 20]) == 40 / 40
    assert efficiency_from_sums([9, 11], [20, 20]) == 20 / 40
    assert efficiency_from_sums([10, 100], [20]) == 10 / 20
    assert efficiency_from_sums([], [1]) is None
    assert efficiency_from_sums([1], [0, 0]) is None


def test_csv_splices_ac_on_the_left_and_repeats_eta():
    ac_rows = [(0.0, [1, 2, 3]), (0.25, [3, 3, 3])]
    dc_rows = [(0.0, [2, 2, 2, 2, 2, 2]), (0.25, [4, 4, 4, 4, 4, 4])]
    header, rows, eta = build_paired_table(ac_rows, dc_rows, 3, 6)
    assert header[:4] == ["Time [s]", "AC_P1", "AC_P2", "AC_P3"]
    assert header[4] == "DC_P1"
    assert header[-3:] == ["Pac_sum", "Pdc_sum", "Eta"]
    assert rows[0][1:4] == ["1", "2", "3"]
    assert rows[0][4] == "2"
    assert rows[0][-3] == "6"
    assert rows[1][-2] == "24"
    assert eta == 7.5 / 18.0
    assert rows[0][-1] == rows[1][-1]


def test_prompt_names_the_file_the_operator_typed():
    commands = [[
        "Upper_WT_Config", "", "", "",
        {"textEdit_FileNameList": "ConvEff_BR_092100", "textEdit_SavePath": r"D:\tmp"},
    ]]

    class _Box:
        def __init__(self, text):
            self._text = text

        def toPlainText(self):
            return self._text

    class _Ui:
        textEdit_ConvFileName = _Box("MyEff")
        textEdit_ConvSavePath = _Box(r"D:\EnergyTest\conv")

    from utils.wt_pair_efficiency import apply_user_save_target

    apply_user_save_target(commands, _Ui())
    assert saved_csv_label(commands, "ConvEff_BR_092100") == r"D:\EnergyTest\conv\MyEff"


def test_one_segment_keeps_the_timestamped_name():
    """只有一个功率段时文件名没有逗号，也不能被收成前缀。"""
    commands = [[
        "Upper_WT_Config", "", "", "",
        {"textEdit_FileNameList": "ConvEff_Vmin_P5_092100", "textEdit_SavePath": r"D:\tmp"},
    ]]

    class _Box:
        def __init__(self, text):
            self._text = text

        def toPlainText(self):
            return self._text

    class _Ui:
        textEdit_ConvFileName = _Box("ConvEff")
        textEdit_ConvSavePath = _Box(r"D:\EnergyTest\conv")

    from utils.wt_pair_efficiency import apply_user_save_target

    apply_user_save_target(commands, _Ui(), keep_file_names=True)
    assert commands[0][4]["textEdit_FileNameList"] == "ConvEff_Vmin_P5_092100"
    assert commands[0][4]["textEdit_SavePath"] == r"D:\EnergyTest\conv"


def test_two_meters_arm_together_then_share_one_csv(tmp_path):
    """两台准备和开积分叠在一起，积分都开始之后才采，停完拼成一个文件。"""
    import re
    import threading

    from utils.wt_pair_session import run_pair_blocking

    # 两台都进到第一条命令才继续。若准备被排成先后，先到的那台会一直等。
    together = threading.Barrier(2, timeout=2)

    class _Handle:
        def __init__(self, name):
            self.name = name
            self.items = {}
            self.log = []
            self.reading = 0
            self.entered = False

        def _enter_together(self):
            if self.entered:
                return
            self.entered = True
            together.wait()

        def write(self, command):
            self._enter_together()
            text = str(command)
            if "INTEGRATE:STOP" in text:
                assert self.reading == 0
            self.log.append((time.perf_counter(), text))
            matched = re.search(r"ITEM(\d+)\s+(\S+)", text, re.I)
            if matched:
                self.items[int(matched.group(1))] = matched.group(2)

        def query(self, command):
            self._enter_together()
            text = str(command).upper()
            if "RATE" in text:
                return "100ms"
            matched = re.search(r"ITEM(\d+)", text)
            if matched:
                return self.items.get(int(matched.group(1)), "P,1")
            if "VALUE" in text:
                self.reading += 1
                try:
                    time.sleep(0.3)
                    return "12.5"
                finally:
                    self.reading -= 1
            return "0"

    class _Meter:
        def __init__(self, handle):
            self.handle = handle
            self.connected = True
            self.resource = "TCPIP0::192.168.0.10::10001::SOCKET"

        def write(self, command):
            self.handle.write(command)

    ac = _Meter(_Handle("ac"))
    dc = _Meter(_Handle("dc"))
    config = {
        "wt_pair": {
            "ac": {
                "slot": "wt1",
                "items": ["P,1"],
                "rate": "100ms",
                "model": "WT3000",
                "elements": 1,
            },
            "dc": {
                "slot": "wt2",
                "items": ["P,1"],
                "rate": "100ms",
                "model": "WT1806E",
                "elements": 1,
            },
            "auto_range": True,
        },
        "textEdit_StopTime": "0:0:0",
        "textEdit_SavePath": str(tmp_path),
        "textEdit_FileNameList": "ConvEff_BR",
    }
    assert run_pair_blocking(config, ac_controller=ac, dc_controller=dc) is True
    ac_prepare_end = max(stamp for stamp, cmd in ac.handle.log if "NUMERIC:NORMAL:NUMBER" in cmd)
    dc_first = min(stamp for stamp, _cmd in dc.handle.log)
    assert dc_first < ac_prepare_end
    ac_start = next(stamp for stamp, cmd in ac.handle.log if "INTEGRATE:START" in cmd)
    dc_start = next(stamp for stamp, cmd in dc.handle.log if "INTEGRATE:START" in cmd)
    assert abs(ac_start - dc_start) < 0.15
    for handle in (ac.handle, dc.handle):
        start_at = next(i for i, (_stamp, cmd) in enumerate(handle.log) if "INTEGRATE:START" in cmd)
        reset_at = next(i for i, (_stamp, cmd) in enumerate(handle.log) if "INTEGRATE:RESET" in cmd)
        auto_at = [
            i for i, (_stamp, cmd) in enumerate(handle.log)
            if cmd.endswith(" AUTO") or ":AUTO:ELEMENT" in cmd
        ]
        assert auto_at and reset_at < auto_at[0] < start_at
    csv_path = tmp_path / "ConvEff_BR.csv"
    assert csv_path.is_file()
    text = csv_path.read_text(encoding="utf-8-sig")
    assert "Eta" in text.splitlines()[0]
    assert any("INTEGRATE:STOP" in cmd for _stamp, cmd in ac.handle.log)
    assert any("INTEGRATE:STOP" in cmd for _stamp, cmd in dc.handle.log)


def test_failed_integration_still_stops_the_meter_that_started(tmp_path):
    from utils.wt_pair_session import run_pair_blocking

    class _Handle:
        def __init__(self, name):
            self.name = name
            self.writes = []

        def write(self, command):
            text = str(command)
            self.writes.append(text)
            if self.name == "ac" and "INTEGRATE:START" in text:
                raise RuntimeError("rejected")

        def query(self, command):
            text = str(command).upper()
            if "RATE" in text:
                return "100ms"
            if "ITEM" in text:
                return "P,1"
            if "VALUE" in text:
                return "12.5"
            return "0"

    class _Meter:
        def __init__(self, handle):
            self.handle = handle
            self.connected = True
            self.resource = "TCPIP0::192.168.0.10::10001::SOCKET"

        def write(self, command):
            self.handle.write(command)

    ac = _Meter(_Handle("ac"))
    dc = _Meter(_Handle("dc"))
    config = {
        "wt_pair": {
            "ac": {"slot": "wt1", "items": ["P,1"], "rate": "100ms", "model": "WT3000", "elements": 1},
            "dc": {"slot": "wt2", "items": ["P,1"], "rate": "100ms", "model": "WT1806E", "elements": 1},
            "auto_range": False,
        },
        "textEdit_StopTime": "0:0:0",
        "textEdit_SavePath": str(tmp_path),
        "textEdit_FileNameList": "ConvEff_BR",
    }
    assert run_pair_blocking(config, ac_controller=ac, dc_controller=dc) is False
    assert any("INTEGRATE:START" in cmd for cmd in dc.handle.writes)
    assert any("INTEGRATE:STOP" in cmd for cmd in dc.handle.writes)
    assert any("INTEGRATE:STOP" in cmd for cmd in ac.handle.writes)
    assert dc.handle.writes.index(next(cmd for cmd in dc.handle.writes if "INTEGRATE:START" in cmd)) < dc.handle.writes.index(
        next(cmd for cmd in dc.handle.writes if "INTEGRATE:STOP" in cmd)
    )


def test_two_meters_run_their_setup_together():
    from utils.wt_pair_session import run_side_by_side

    def _busy(name, log):
        log.append((name, "start", time.perf_counter()))
        time.sleep(0.06)
        log.append((name, "end", time.perf_counter()))
        return name

    log = []
    left, right = run_side_by_side(lambda: _busy("ac", log), lambda: _busy("dc", log))
    assert (left, right) == ("ac", "dc")
    starts = {name: stamp for name, phase, stamp in log if phase == "start"}
    ends = {name: stamp for name, phase, stamp in log if phase == "end"}
    assert starts["dc"] < ends["ac"]
    assert ends["dc"] - starts["ac"] < 0.11


def test_eta_is_calculated_per_power_segment():
    """5% 和 10% 各算各的。同一段里效率相同，换段就变。段外的行留空。"""
    from utils.wt_pair_efficiency import build_wired_table
    rows = [
        (0.0, [10.0, 20.0]),
        (1.0, [10.0, 20.0]),
        (2.0, [10.0, 20.0]),
        (3.0, [30.0, 40.0]),
        (4.0, [30.0, 40.0]),
        (5.0, [30.0, 40.0]),
        (6.0, [1.0, 1.0]),
    ]
    recording = {
        "label": "功率计1",
        "rows": rows,
        "items": ["P,1", "P,2"],
        "ac_elements": [1],
        "dc_elements": [2],
    }
    header, table, etas = build_wired_table(
        [recording],
        segments=[
            {"start_s": 0.0, "end_s": 3.0, "label": "Vmin 5%"},
            {"start_s": 3.0, "end_s": 6.0, "label": "Vmin 10%"},
        ],
    )
    assert header[-4:] == ["功率段", "Pac_sum", "Pdc_sum", "Eta"]
    assert [row[3] for row in table[:3]] == ["Vmin 5%"] * 3
    assert [row[3] for row in table[3:6]] == ["Vmin 10%"] * 3
    assert table[0][-1] == table[1][-1] == table[2][-1] == "0.5"
    assert table[3][-1] == table[4][-1] == table[5][-1] == "0.75"
    assert table[0][-1] != table[3][-1]
    assert table[6][3] == "" and table[6][-1] == ""
    assert etas == [("Vmin 5%", 0.5), ("Vmin 10%", 0.75)]

    gather = 1_700_000_000.0
    _header, wall_table, wall_etas = build_wired_table(
        [{**recording, "gather_start": gather}],
        segments=[
            {"t0": gather, "t1": gather + 3.0, "label": "Vmin 5%"},
            {"t0": gather + 3.0, "t1": gather + 6.0, "label": "Vmin 10%"},
        ],
    )
    assert [row[-1] for row in wall_table[:6]] == ["0.5"] * 3 + ["0.75"] * 3
    assert wall_etas == etas


def test_finished_recording_starts_with_absolute_time():
    """做完一轮后第一列是墙上时间，不从 0 开始。相对秒仍留在后面。"""
    from utils.wt_pair_efficiency import build_wired_table

    gather = 1_700_000_000.257
    header, table, _eta = build_wired_table([
        {
            "label": "功率计1",
            "rows": [(0.0, [10.0, 20.0]), (1.5, [10.0, 20.0])],
            "items": ["P,1", "P,2"],
            "ac_elements": [1],
            "dc_elements": [2],
            "gather_start": gather,
        }
    ])
    assert header[:2] == ["Abs Time", "Time [s]"]
    assert table[0][0].startswith("202")
    assert " " in table[0][0] and ":" in table[0][0]
    assert not table[0][0].startswith("0")
    assert table[0][1] == "0.000"
    assert table[1][0] != table[0][0]
    assert table[1][1] == "1.500"


def test_leading_blank_rows_are_dropped_and_time_starts_at_zero():
    from utils.wt_pair_efficiency import build_wired_table

    header, table, _eta = build_wired_table([
        {
            "label": "功率计1",
            "items": ["P,1"],
            "ac_elements": [1],
            "dc_elements": [],
            "rows": [
                (0.1, [float("nan")]),
                (0.2, [float("nan")]),
                (1.0, [100.0]),
                (2.0, [100.0]),
            ],
        },
        {
            "label": "功率计2",
            "items": ["P,1"],
            "ac_elements": [],
            "dc_elements": [1],
            "rows": [
                (0.0, [float("nan")]),
                (1.0, [200.0]),
                (2.0, [200.0]),
            ],
        },
    ])
    assert header[0] == "Time [s]"
    assert table[0][0] == "0.000"
    assert table[0][1] != ""
    assert table[-1][0] == "1.000"


def test_integral_warmup_rows_are_dropped_before_both_meters_measure():
    """开头只有 WP=0、或只有一台出了电压，不写进行。留下的第一行从 0 计。"""
    from utils.wt_pair_efficiency import build_wired_table

    header, table, eta = build_wired_table([
        {
            "label": "功率计1",
            "items": ["URMS,1", "WH,1"],
            "ac_elements": [1],
            "dc_elements": [],
            "rows": [
                (0.307, [float("nan"), 0.0]),
                (0.409, [461.9, 0.27]),
                (0.510, [461.8, 0.50]),
                (1.510, [462.0, 10.0]),
            ],
            "gather_start": 1_700_000_000.0,
        },
        {
            "label": "功率计2",
            "items": ["URMS,1", "WH,1"],
            "ac_elements": [],
            "dc_elements": [1],
            "rows": [
                (0.307, [float("nan"), 0.0]),
                (0.409, [float("nan"), 0.0]),
                (0.510, [116.7, 0.10]),
                (1.510, [116.8, 20.0]),
            ],
            "gather_start": 1_700_000_000.0,
        },
    ])
    assert header[0] == "Abs Time"
    assert header[1] == "Time [s]"
    assert len(table) == 2
    assert table[0][1] == "0.000"
    assert table[1][1] == "1.000"
    assert table[0][0].startswith("202")
    assert table[0][2] == "461.8"
    assert "116.7" in table[0]
    # 开始值是两边都出数的第一行，不用更早那一拍的 WP=0
    assert abs(eta - ((10.0 - 0.50) / (20.0 - 0.10))) < 1e-9
    assert table[0][-1] == "%.6g" % eta


def test_eta_uses_the_instrument_integral_when_wp_is_present():
    """勾了 WP 时用末值减初值，不用这一拍的功率比。"""
    from utils.wt_pair_efficiency import build_wired_table

    _header, _table, eta = build_wired_table([
        {
            "label": "功率计1",
            "items": ["P,1", "WH,1"],
            "ac_elements": [1],
            "dc_elements": [],
            "rows": [(0.0, [100.0, 1.0]), (1.0, [100.0, 11.0])],
        },
        {
            "label": "功率计2",
            "items": ["P,1", "WH,1"],
            "ac_elements": [],
            "dc_elements": [1],
            "rows": [(0.0, [50.0, 2.0]), (1.0, [50.0, 42.0])],
        },
    ])
    assert abs(eta - (10.0 / 40.0)) < 1e-9


def test_eta_keeps_both_meters_on_the_same_wp_update():
    """一台末尾多走一拍 WP 时，效率仍按两边同一更新次数，不把多出来的电量算进去。"""
    from utils.wt_pair_efficiency import build_wired_table

    ac_wp = [10.0, 14.6, 19.2, 28.4, 33.0, 37.6]
    dc_wp = [10.0, 14.65, 19.3, 23.95, 28.6, 33.25]
    _header, table, eta = build_wired_table([
        {
            "label": "功率计1",
            "items": ["P,1", "WH,1"],
            "ac_elements": [1],
            "dc_elements": [],
            "rows": [(index * 0.1, [165600.0, value]) for index, value in enumerate(ac_wp)],
        },
        {
            "label": "功率计2",
            "items": ["P,1", "WH,1"],
            "ac_elements": [],
            "dc_elements": [1],
            "rows": [(index * 0.1, [167400.0, value]) for index, value in enumerate(dc_wp)],
        },
    ])
    # 交流在倒数第二拍走了两拍，后面又各走一拍。收尾应停在两边都到第 5 拍。
    assert abs(eta - ((33.0 - 10.0) / (33.25 - 10.0))) < 1e-9
    assert abs(eta - ((37.6 - 10.0) / (33.25 - 10.0))) > 1e-3
    assert table[-1][2] == "%.6g" % 33.0
    assert table[-1][-1] == "%.6g" % eta


def test_power_segment_mark_opens_and_closes():
    from utils.wt_pair_session import (
        clear_power_segments,
        close_power_segment,
        note_power_segment_row,
        power_segment_windows,
    )

    clear_power_segments()
    assert note_power_segment_row(["AC", "wait", "IDN_NOP", "", "", "", "", "", "", 1800]) is None
    slot = note_power_segment_row(
        ["AC", "wait", "IDN_NOP", "CONV_SEG|Vmin|5", "", "", "", "", "", 1800]
    )
    assert slot == 0
    close_power_segment(slot)
    windows = power_segment_windows()
    assert windows[0]["label"] == "Vmin 5%"
    assert windows[0]["t1"] >= windows[0]["t0"]
    assert windows[0]["dwell_s"] == 180.0
    clear_power_segments()
    assert power_segment_windows() == []
