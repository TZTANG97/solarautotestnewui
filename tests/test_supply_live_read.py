# -*- coding: utf-8 -*-
from utils.supply_live_read import (
    last_commanded_output,
    parse_output_on,
    parse_scpi_number,
    read_one_supply,
    visible_supplies,
)


def test_chroma_ac_reads_measured_queries_only():
    asked = []

    def query(command):
        asked.append(command)
        return {
            "OUTP?": "1",
            "MEAS:VOLT:AC?": "230.1",
            "MEAS:CURR:AC?": "1.25",
            "MEAS:POW:AC?": "280",
            "MEAS:FREQ?": "50.01",
        }.get(command, "")

    row = read_one_supply(
        name="交流电源",
        kind="ac",
        brand="chroma",
        connected=True,
        handle=object(),
        query=query,
    )
    assert row["output_on"] is True
    assert row["measure_ready"] is True
    assert abs(row["volt"] - 230.1) < 1e-6
    assert "VOLT?" not in asked
    assert "MEAS:VOLT:AC?" in asked


def test_itech_and_bluesight_do_not_invent_measure_queries():
    asked = []

    def query(command):
        asked.append(command)
        return "230"

    ac = read_one_supply(
        name="交流电源",
        kind="ac",
        brand="itech",
        connected=True,
        handle=object(),
        last_output=True,
        query=query,
    )
    dc = read_one_supply(
        name="直流电源1",
        kind="dc",
        brand="bluesight",
        connected=True,
        client=None,
        last_output=True,
        query=query,
    )
    assert asked == []
    assert ac["measure_ready"] is False
    assert dc["measure_ready"] is False
    assert "尚未确认" in ac["note"]
    assert visible_supplies([ac, dc]) == [ac, dc]


def test_hide_disconnected_or_output_off():
    rows = [
        {"connected": True, "output_on": True, "name": "a"},
        {"connected": True, "output_on": False, "name": "b"},
        {"connected": False, "output_on": True, "name": "c"},
    ]
    assert [r["name"] for r in visible_supplies(rows)] == ["a"]
    assert parse_output_on("ON") is True
    assert parse_scpi_number("8.120000e+01") == 81.2
    assert last_commanded_output({"output": "on"}) is True
