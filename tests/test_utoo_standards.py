# -*- coding: utf-8 -*-
from utils.iot_flicker_standard import (
    apply_flicker_standard_to_widgets,
    flicker_cycle_seconds,
    list_flicker_standard_options,
    resolve_flicker_standard_id,
)
from utils.utoo_standards import catalog_options_for_test, profile_for_standard_name, reset_cache


PV_ROWS = [
    {
        "id": 4,
        "standardName": "PEA:2016",
        "firstId": 31,
        "secId": 32,
        "firstName": "电网性能保护",
        "secName": "光伏并/离网逆变器",
    },
    {
        "id": 1,
        "standardName": "VDE AR-N 4105:2018",
        "firstId": 31,
        "secId": 32,
        "firstName": "电网性能保护",
        "secName": "光伏并/离网逆变器",
    },
    {
        "id": 99,
        "standardName": "储能样例",
        "firstId": 8,
        "secId": 9,
        "firstName": "储能系统",
        "secName": "储能变流器",
    },
]


def test_catalog_options_skip_other_categories():
    rows = catalog_options_for_test("flicker", PV_ROWS)
    assert [row["id"] for row in rows] == ["utoo_4", "utoo_1"]
    assert profile_for_standard_name("VDE AR-N 4105:2018") == "de_vde"


def test_flicker_catalog_id_keeps_label_and_uses_vde_defaults(monkeypatch):
    monkeypatch.setenv("SOLAR_UTOO_STANDARDS", "1")
    reset_cache()
    monkeypatch.setattr("utils.utoo_standards.load_pv_standards", lambda force=False: list(PV_ROWS))
    opts = list_flicker_standard_options()
    assert opts[0]["id"] == "utoo_4"
    assert opts[0]["label"] == "PEA:2016"
    assert resolve_flicker_standard_id(widgets={"solarStandard": "utoo_1"}) == "utoo_1"
    applied = apply_flicker_standard_to_widgets({}, "utoo_1", force=True)
    vde = apply_flicker_standard_to_widgets({}, "de_vde", force=True)
    assert applied["solarStandard"] == "utoo_1"
    assert applied["textEdit_S2_TIME"] == vde["textEdit_S2_TIME"]
    assert flicker_cycle_seconds("utoo_1", applied) == flicker_cycle_seconds("de_vde", vde)
    reset_cache()


def test_offline_reads_standards_from_config_file(monkeypatch, tmp_path):
    from utils import utoo_standards

    cache = tmp_path / "utoo_pv_standards.json"
    cache.write_text(
        '[{"id": 4, "standardName": "PEA:2016", "firstId": 31, "secId": 32,'
        ' "firstName": "电网性能保护", "secName": "光伏并/离网逆变器"}]',
        encoding="utf-8",
    )
    monkeypatch.setenv("SOLAR_UTOO_STANDARDS", "1")
    reset_cache()
    monkeypatch.setattr(utoo_standards, "config_cache_path", lambda: str(cache))
    monkeypatch.setattr(
        "utils.utoo_standards._fetch_rows",
        lambda: (_ for _ in ()).throw(OSError("offline")),
    )
    rows = utoo_standards.load_pv_standards(force=True)
    assert [row["standardName"] for row in rows] == ["PEA:2016"]
    reset_cache()


def test_online_fetch_writes_standards_config_file(monkeypatch, tmp_path):
    from utils import utoo_standards

    cache = tmp_path / "utoo_pv_standards.json"
    monkeypatch.setenv("SOLAR_UTOO_STANDARDS", "1")
    reset_cache()
    monkeypatch.setattr(utoo_standards, "config_cache_path", lambda: str(cache))
    monkeypatch.setattr("utils.utoo_standards._fetch_rows", lambda: list(PV_ROWS[:2]))
    rows = utoo_standards.load_pv_standards(force=True)
    assert [row["id"] for row in rows] == [4, 1]
    saved = cache.read_text(encoding="utf-8")
    assert "PEA:2016" in saved
    assert "VDE AR-N 4105:2018" in saved
    reset_cache()


def test_offline_vde_catalog_id_keeps_vde_defaults(monkeypatch):
    monkeypatch.setenv("SOLAR_UTOO_STANDARDS", "1")
    reset_cache()
    monkeypatch.setattr(
        "utils.utoo_standards._fetch_rows",
        lambda: (_ for _ in ()).throw(OSError("offline")),
    )
    monkeypatch.setattr("utils.utoo_standards._read_disk_rows", lambda: [])
    applied = apply_flicker_standard_to_widgets({}, "utoo_1", force=True)
    vde = apply_flicker_standard_to_widgets({}, "de_vde", force=True)
    assert applied["solarStandard"] == "utoo_1"
    assert applied["textEdit_S2_TIME"] == vde["textEdit_S2_TIME"]
    reset_cache()
