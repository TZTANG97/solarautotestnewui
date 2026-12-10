# -*- coding: utf-8 -*-
import time

from utils.wt_pair_efficiency import (
    auto_range_commands,
    build_paired_table,
    clamp_elements,
    efficiency_from_sums,
    integration_start_commands,
    model_name_from_idn,
    power_tokens,
    saved_csv_label,
)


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


def test_auto_range_uses_checked_elements_and_integration_is_before_measure():
    assert auto_range_commands("WT3000", ["P,1,TOTAL", "U,1,TOTAL", "P,3,TOTAL"]) == [
        ":VOLTAGE:RANGE:ELEMENT1 AUTO",
        ":CURRENT:RANGE:ELEMENT1 AUTO",
        ":VOLTAGE:RANGE:ELEMENT3 AUTO",
        ":CURRENT:RANGE:ELEMENT3 AUTO",
    ]
    assert auto_range_commands("WT1806E", ["P,2"]) == [
        ":INPUT:VOLTAGE:RANGE:ELEMENT2 AUTO",
        ":INPUT:CURRENT:RANGE:ELEMENT2 AUTO",
    ]
    assert auto_range_commands("WT1806E", ["P,SIGMA"]) == []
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
    assert len(rows) == 2
    assert eta == 30 / 40


def test_different_update_rates_keep_the_whole_recording():
    """快的那台不能只留下和慢的那台一样多的开头几行。"""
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
    assert "功率计1_P,1" in header and "功率计2_P,1" in header
    assert len(rows) == 6
    assert eta == 220 / 110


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
    text = (tmp_path / "ConvEff_BR.csv").read_text(encoding="utf-8-sig")
    assert "Eta" in text.splitlines()[0]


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


def test_two_meters_arm_together_then_share_one_csv(tmp_path):
    """两台准备和开积分叠在一起，积分都开始之后才采，停完拼成一个文件。"""
    import re

    from utils.wt_pair_session import run_pair_blocking

    class _Handle:
        def __init__(self, name):
            self.name = name
            self.items = {}
            self.log = []
            self.reading = 0

        def write(self, command):
            text = str(command)
            if "INTEGRATE:STOP" in text:
                assert self.reading == 0
            self.log.append((time.perf_counter(), text))
            matched = re.search(r"ITEM(\d+)\s+(\S+)", text, re.I)
            if matched:
                self.items[int(matched.group(1))] = matched.group(2)

        def query(self, command):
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
