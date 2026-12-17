# -*- coding: utf-8 -*-
from utils.voltage_adapt_band_list import join_voltage_adapt_bands, parse_voltage_adapt_bands


def test_parse_and_join_keep_264_5():
    rows = parse_voltage_adapt_bands("230-253@30\n264.5-264.5@1")
    assert rows == [("230", "253", "30"), ("264.5", "264.5", "1")]
    assert join_voltage_adapt_bands(rows) == "230-253@30,264.5-264.5@1"
