# -*- coding: utf-8 -*-
from utils.live_measure_read import append_history, parse_numeric_list, split_item_names, zip_items


def test_parse_skips_absolute_time():
    values = parse_numeric_list(':NUM:NORM:VALue? 2026-09-21 14:17:38,230.1,1.5')
    assert values == [230.1, 1.5]
    split = parse_numeric_list("2026/12/11,09:57:01.123,230.1,1.5")
    assert split == [230.1, 1.5]


def test_zip_items_drops_nan():
    mapped = zip_items(["U", "I"], [230.0, float("nan")])
    assert mapped == {"U": 230.0}


def test_append_history_keeps_channels_aligned():
    history = {}
    append_history(history, {"U": 1.0}, limit=2)
    append_history(history, {"U": 2.0, "I": 3.0}, limit=2)
    assert history["U"] == [1.0, 2.0]
    assert history["I"][1] == 3.0
    assert history["I"][0] != history["I"][0]


def test_split_item_names():
    assert split_item_names(":NUM:NORM:ITEMs? U1,I1") == ["U1", "I1"]


def _recording(items, values):
    from devices.wt_data_collector import WtScpiCollector

    class Ctrl:
        connected = True

    collector = WtScpiCollector(Ctrl())
    collector._items = list(items)
    assert collector.start_gathering()
    with collector._rows_lock:
        collector._rows.append((0.2, list(values)))
    return collector


def test_two_meters_show_their_own_numbers_while_recording(monkeypatch):
    from devices.wt_data_collector import gathering_collector
    from utils.live_measure_read import read_wt_checks

    meter1 = _recording(["URMS,1", "P,1"], [230.9, 673.8])
    meter2 = _recording(["URMS,1", "P,4"], [586.7, 1002.0])
    for collector in (meter1, meter2):
        collector.prepare = lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("录波中不能改测量项")
        )
    monkeypatch.setattr(
        "utils.live_measure_read.connected_wt_meters",
        lambda: [("功率计1", meter1._ctrl), ("功率计2", meter2._ctrl)],
    )
    try:
        sample, message = read_wt_checks({})
    finally:
        meter1.stop_gathering()
        meter2.stop_gathering()
    assert sample["URMS,1|功率计1"] == 230.9
    assert sample["P,1|功率计1"] == 673.8
    assert sample["URMS,1|功率计2"] == 586.7
    assert sample["P,4|功率计2"] == 1002.0
    assert "功率计1 试验录波" in message
    assert "功率计2 试验录波" in message
    assert gathering_collector(meter1._ctrl) is None
    assert gathering_collector(meter2._ctrl) is None


def test_missing_second_meter_does_not_hide_the_first(monkeypatch):
    from utils.live_measure_read import read_wt_checks

    meter1 = _recording(["URMS,1"], [230.0])
    monkeypatch.setattr(
        "utils.live_measure_read.connected_wt_meters",
        lambda: [("功率计1", meter1._ctrl)],
    )
    try:
        sample, message = read_wt_checks({})
    finally:
        meter1.stop_gathering()
    assert sample == {"URMS,1|功率计1": 230.0}
    assert "功率计2" not in message


def test_idle_view_peeks_without_saving_rows(monkeypatch):
    from utils.live_measure_read import _wt_prepared, read_wt_checks

    class Ctrl:
        connected = True

    class Collector:
        def __init__(self):
            self._ctrl = Ctrl()
            self._save_path = r"E:\keep\wave.csv"
            self.rows = []

        def prepare(self, items=None, rate_text="100ms", save_path="", **kwargs):
            assert kwargs.get("keep_save_path") is True
            assert self._save_path.endswith("wave.csv")
            self._items = list(items or [])
            return True, self._items, []

        def peek_item_map(self):
            return {"U,1,TOTAL": 230.0, "I,1,TOTAL": 4.0, "FU,1": 50.0}

        def sample_once(self):
            raise AssertionError("查看不能写入录波缓冲")

    collector = Collector()
    _wt_prepared.clear()
    monkeypatch.setattr(
        "utils.live_measure_read.connected_wt_meters",
        lambda: [("功率计1", collector._ctrl)],
    )
    monkeypatch.setattr("utils.live_measure_read._idle_collector", lambda ctrl, logger: collector)
    monkeypatch.setattr("utils.live_measure_read.model_for_controller", lambda ctrl: "1806")
    monkeypatch.setattr("utils.live_measure_read._test_owns_meter", lambda collector=None: False)
    sample, message = read_wt_checks(
        {
            "checkBox_SetElement1": "1",
            "checkBox_SetU": "1",
            "checkBox_SetI": "1",
            "checkBox_SetFreqU": "1",
        }
    )
    assert sample["U,1,TOTAL|功率计1"] == 230.0
    assert sample["I,1,TOTAL|功率计1"] == 4.0
    assert sample["FU,1|功率计1"] == 50.0
    assert collector.rows == []
    assert "WT1806" in message


def test_running_test_does_not_rewrite_items(monkeypatch):
    from utils.live_measure_read import read_wt_checks

    class Ctrl:
        connected = True

    class Collector:
        def __init__(self):
            self._ctrl = Ctrl()

        def latest_item_map(self):
            return {"URMS,1": 230.0, "IRMS,1": 4.0, "FU,1": 50.0}

        def prepare(self, *args, **kwargs):
            raise AssertionError("试验进行中不能改测量项")

        def peek_item_map(self):
            raise AssertionError("试验进行中不能另开一帧查询")

    collector = Collector()
    monkeypatch.setattr(
        "utils.live_measure_read.connected_wt_meters",
        lambda: [("功率计1", collector._ctrl)],
    )
    monkeypatch.setattr("utils.live_measure_read._idle_collector", lambda ctrl, logger: collector)
    monkeypatch.setattr("utils.live_measure_read._test_owns_meter", lambda collector=None: True)
    sample, message = read_wt_checks({})
    assert sample["URMS,1|功率计1"] == 230.0
    assert sample["IRMS,1|功率计1"] == 4.0
    assert sample["FU,1|功率计1"] == 50.0
    assert "不写文件" in message


def test_blank_idn_is_not_treated_as_wt3000(monkeypatch):
    from utils import live_measure_read as mod

    class Ctrl:
        connected = True

    class Collector:
        def __init__(self, ctrl):
            self._ctrl = ctrl
            self.is_gather = type("Flag", (), {"is_set": staticmethod(lambda: False)})()

        def _query(self, command):
            return ""

    ctrl = Ctrl()
    mod._model_by_ctrl.pop(id(ctrl), None)
    monkeypatch.setattr("devices.wt_data_collector.gathering_collector", lambda _ctrl: None)
    monkeypatch.setattr(mod, "_idle_collector", lambda _ctrl, logger: Collector(ctrl))
    assert mod.model_for_controller(ctrl) == ""


def test_peek_does_not_append_rows(monkeypatch):
    from devices.wt_data_collector import WtScpiCollector

    class Ctrl:
        connected = True
        handle = object()
        resource = "TCPIP0::192.168.40.28::INSTR"

    collector = WtScpiCollector(Ctrl())
    collector._save_path = r"E:\keep\wave.csv"
    collector._items = ["U,1,TOTAL", "FU,1"]
    monkeypatch.setattr(collector, "_query", lambda command: "230.5,50.01")
    assert collector.peek_item_map()["U,1,TOTAL"] == 230.5
    assert collector.peek_item_map()["FU,1"] == 50.01
    assert collector.total_rows() == 0
    assert collector._save_path.endswith("wave.csv")


def test_urms_rows_do_not_lock_the_model_to_1800():
    from utils import live_measure_read as mod

    meter = _recording(["URMS,1", "IRMS,1", "FU,1"], [230.0, 4.0, 50.0])
    mod._model_by_ctrl.pop(id(meter._ctrl), None)
    mod._last_wt_model = "3000"
    try:
        assert mod.model_for_controller(meter._ctrl) == ""
        assert mod._model_by_ctrl.get(id(meter._ctrl)) != "1800"
    finally:
        meter.stop_gathering()


def test_unrecognized_idn_is_not_wt3000(monkeypatch):
    from utils import live_measure_read as mod

    class Ctrl:
        connected = True

    class Collector:
        def __init__(self, ctrl):
            self._ctrl = ctrl
            self.is_gather = type("Flag", (), {"is_set": staticmethod(lambda: False)})()

        def _query(self, command):
            return "YOKOGAWA,WT-UNKNOWN,1"

    ctrl = Ctrl()
    mod._model_by_ctrl.pop(id(ctrl), None)
    monkeypatch.setattr("devices.wt_data_collector.gathering_collector", lambda _ctrl: None)
    monkeypatch.setattr(mod, "_idle_collector", lambda _ctrl, logger: Collector(ctrl))
    monkeypatch.setattr(mod, "_test_owns_meter", lambda collector=None: False)
    assert mod.model_for_controller(ctrl) == ""
    assert mod._model_by_ctrl.get(id(ctrl)) != "3000"


def test_prepare_refuses_while_gathering():
    collector = _recording(["URMS,1", "FU,1"], [230.0, 50.0])
    try:
        ok, items, warnings = collector.prepare(
            items=["FU,1"],
            rate_text="500ms",
            keep_save_path=True,
        )
        assert ok is False
        assert items == []
        assert collector._items == ["URMS,1", "FU,1"]
        assert "不能改测量项" in " ".join(warnings)
    finally:
        collector.stop_gathering()


def test_configure_live_meter_skips_when_the_test_holds_it(monkeypatch):
    from utils import wt_scpi_session as sess

    class Collector:
        is_gather = type("Flag", (), {"is_set": staticmethod(lambda: False)})()

        def prepare(self, *args, **kwargs):
            raise AssertionError("试验占着功率计时不能改测量项")

    monkeypatch.setattr(sess, "_desktop_test_running", lambda: None)
    sess._record_hold = True
    sess._active = False
    try:
        assert sess.configure_live_meter(Collector(), items=["U,1,TOTAL"]) is None
    finally:
        sess.release_record_hold()
        sess._active = False


def test_recording_hold_drops_when_the_test_is_no_longer_running(monkeypatch):
    import sys

    from utils import wt_scpi_session as sess

    fake = type("Main", (), {"strTestStatusFlag": "结束"})()
    monkeypatch.setitem(sys.modules, "SCPITestWave", fake)
    sess._record_hold = True
    sess._active = False
    try:
        assert sess.recording_hold() is False
        assert sess._record_hold is False
    finally:
        sess.release_record_hold()


def test_stop_and_export_releases_record_hold():
    from utils import wt_scpi_session as sess

    class Collector:
        def stop_gathering(self):
            return None

        def export_to_csv(self, path=None):
            return "kept.csv"

    sess._collector = Collector()
    sess._record_hold = True
    sess._active = True
    try:
        assert sess.stop_and_export() == "kept.csv"
        assert sess._record_hold is False
        assert sess._active is False
    finally:
        sess._collector = None
        sess.reset_session_state()
