# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

from utils.iot_analysis_input_adapt import (
    adapt_staged_analysis_input,
    percent_from_recording_name,
    split_continuous_by_power,
)
from utils.iot_data_analysis_bridge import _analysis_python, _analysis_root, _prefer_keys_for_test
from utils.iot_data_analysis_map import resolve_analysis_target


def _harmonic_csv(path: Path, scale: float, *, with_voltage: bool = True) -> None:
    headers = ["Abs Time", "Time [s]", "P-SIGMA"]
    for phase in (1, 2, 3):
        for order in range(1, 6):
            headers.append(f"I(k)-{phase}-{order}")
    if with_voltage:
        for order in range(1, 6):
            headers.append(f"U(k)-1-{order}")
    lines = [",".join(headers)]
    for i in range(8):
        row = ["t", str(i), str(10000 * scale)]
        for _phase in (1, 2, 3):
            for order in range(1, 6):
                row.append(str(40 * scale if order == 1 else 0.2 * scale / order))
        if with_voltage:
            for order in range(1, 6):
                row.append(str(220 if order == 1 else 0.4 / order))
        lines.append(",".join(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def test_percent_from_bench_names():
    assert percent_from_recording_name("Harmonic_P33.csv") == 33
    assert percent_from_recording_name("Harmonic_P66_085812.csv") == 66
    assert percent_from_recording_name("DCInj_S3_P100.csv") == 100
    assert percent_from_recording_name("33%.csv") == 33
    assert percent_from_recording_name("10%_092200.csv") == 10
    assert percent_from_recording_name("100%_092200.csv") == 100
    assert percent_from_recording_name("Harmonic_BR.csv") is None


def test_adapt_split_harmonic_for_nande(tmp_path: Path):
    _harmonic_csv(tmp_path / "Harmonic_P33_010101.csv", 0.33)
    _harmonic_csv(tmp_path / "Harmonic_P66_010101.csv", 0.66)
    _harmonic_csv(tmp_path / "Harmonic_P100_010101.csv", 1.0)
    info = adapt_staged_analysis_input(tmp_path, test_type="harmonic", pack="CEI_Nbis_NanDe")
    assert (tmp_path / "33%.csv").is_file()
    assert (tmp_path / "66%.csv").is_file()
    assert (tmp_path / "100%.csv").is_file()
    assert (tmp_path / "voltage harmonic.csv").is_file()
    text = (tmp_path / "100%.csv").read_text(encoding="utf-8-sig")
    assert "I(k)-1-1" in text
    assert "U(k)-1-1" in (tmp_path / "voltage harmonic.csv").read_text(encoding="utf-8-sig")
    assert info["adapted"] is True


def test_adapt_harmonic_columns_for_50549_and_beide(tmp_path: Path):
    _harmonic_csv(tmp_path / "Harmonic_P33.csv", 0.33, with_voltage=False)
    _harmonic_csv(tmp_path / "Harmonic_P66.csv", 0.66, with_voltage=False)
    _harmonic_csv(tmp_path / "Harmonic_P100.csv", 1.0, with_voltage=False)
    adapt_staged_analysis_input(tmp_path, test_type="harmonic", pack="CEI_Nbis_BeiDe_50549")
    header = (tmp_path / "33%.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    assert "I1_hRMS@AC_AVG[1]" in header
    other = tmp_path / "beide"
    other.mkdir()
    _harmonic_csv(other / "Harmonic_P33.csv", 0.33, with_voltage=False)
    _harmonic_csv(other / "Harmonic_P66.csv", 0.66, with_voltage=False)
    _harmonic_csv(other / "Harmonic_P100.csv", 1.0, with_voltage=False)
    adapt_staged_analysis_input(other, test_type="harmonic", pack="CEI_Nbis_BeiDe")
    header2 = (other / "100%.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    assert "I1_hRMS@POWER/0[2]" in header2


def test_split_continuous_harmonic(tmp_path: Path):
    headers = ["Time [s]", "P-SIGMA", "I(k)-1-1"]
    rows = [headers]
    for scale in (0.33, 0.66, 1.0):
        for i in range(6):
            rows.append(["%s" % i, str(10000 * scale), str(40 * scale)])
    body = rows[1:]
    parts = split_continuous_by_power(headers, body)
    assert set(parts) == {33, 66, 100}
    path = tmp_path / "Harmonic_BR.csv"
    path.write_text("\n".join(",".join(r) for r in rows) + "\n", encoding="utf-8-sig")
    adapt_staged_analysis_input(tmp_path, test_type="harmonic", pack="CEI_Nbis_NanDe")
    assert (tmp_path / "33%.csv").is_file()
    assert (tmp_path / "100%.csv").is_file()


def test_dc_aliases_power_and_names(tmp_path: Path):
    text = "Time [s],I(k)-1-DC,I(k)-2-DC,I(k)-3-DC,P-SIGMA\n" + "\n".join(
        "1,0.01,0.01,0.01,3000" for _ in range(5)
    )
    (tmp_path / "DCInj_S5_P33.csv").write_text(text + "\n", encoding="utf-8-sig")
    (tmp_path / "DCInj_S4_P66.csv").write_text(text + "\n", encoding="utf-8-sig")
    (tmp_path / "DCInj_S3_P100.csv").write_text(text + "\n", encoding="utf-8-sig")
    adapt_staged_analysis_input(tmp_path, test_type="dccomponent", pack="CEI_Nbis_BeiDe_50549")
    header = (tmp_path / "33%.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    assert "P-1" in header
    assert "P_t@AC_AVG [W]" in header
    assert "I1_hRMS@AC_AVG[0]" in header


def test_prefer_keys_cover_bench_dc_and_flicker_percent():
    assert "dcinj" in _prefer_keys_for_test("dccomponent")
    from utils.iot_data_analysis_bridge import _name_matches_prefer

    assert _name_matches_prefer("DCInj_BR.csv", _prefer_keys_for_test("dccomponent"), "dccomponent")
    assert _name_matches_prefer("0%.csv", _prefer_keys_for_test("flicker"), "flicker")
    assert _name_matches_prefer("Harmonic_BR.csv", _prefer_keys_for_test("harmonic"), "harmonic")


def test_stress_profile_ids_map_to_packs():
    assert resolve_analysis_target(test_type="harmonic", solar_standard="th_pea2026")[
        "standard_pack"
    ] == "CEI_Nbis_NanDe"
    assert resolve_analysis_target(test_type="harmonic", solar_standard="it_cei016")[
        "test_code"
    ] == "3.1"
    assert resolve_analysis_target(test_type="harmonic", solar_standard="utoo_4")[
        "standard_pack"
    ] == "CEI_Nbis_NanDe"


def test_mea_flicker_stages_png_without_extra_tif(tmp_path: Path):
    src_dir = tmp_path / "wt_save"
    src_dir.mkdir()
    png = src_dir / "wt_screen_element3.png"
    png.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x00\x03\x00\x01\x00\x05\xfe\xd4\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    staging = tmp_path / "staging"
    staging.mkdir()
    info = adapt_staged_analysis_input(
        staging,
        test_type="flicker",
        pack="CEI_Nbis_NanDe_MEA",
        image_roots=[src_dir],
    )
    assert info["adapted"] is True
    names = sorted(p.name for p in staging.iterdir() if p.is_file())
    assert names == ["wt_screen_element3.png"]


def test_analysis_python_has_pandas():
    root = _analysis_root()
    assert root is not None
    py = _analysis_python(root)
    assert py.is_file()
    import subprocess

    proc = subprocess.run(
        [str(py), "-c", "import pandas, openpyxl"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
