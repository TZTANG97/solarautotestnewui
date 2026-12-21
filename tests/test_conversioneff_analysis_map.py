# -*- coding: utf-8 -*-
"""转换效率结案可走巴西 5.4.26 效率计算。"""
from __future__ import annotations

from utils.iot_data_analysis_map import (
    PHASE1_AUTO_TESTS,
    normalize_test_type_for_analysis,
    resolve_analysis_target,
)


def test_conversioneff_in_phase1_and_maps_brazil_5426():
    assert "conversioneff" in PHASE1_AUTO_TESTS
    assert normalize_test_type_for_analysis("转换效率测试") == "conversioneff"
    target = resolve_analysis_target(test_type="conversioneff", solar_standard="br_ord140")
    assert target is not None
    assert target["standard_pack"] == "BRAZIL_140"
    assert target["test_code"] == "5.4.26"
