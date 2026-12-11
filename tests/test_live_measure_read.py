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
