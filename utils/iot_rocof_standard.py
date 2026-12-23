# -*- coding: utf-8 -*-
"""rocof 国家标准 → Dialog widgets（与 IOT solar_standard_profiles 对齐）。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

ROCOF_STANDARD_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "thai": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '52',
        'textEdit_S3_rocof_hz_s_rocof': '2.0',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '48',
        'textEdit_S4_rocof_hz_s_rocof': '2.0',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '2.0',
        '_rocofOfEnd': '52',
        '_rocofUfEnd': '48',
    },
    "de_vde": {
        'comboBox_S1_AC_2': '三相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '51.5',
        'textEdit_S3_rocof_hz_s_rocof': '2.5',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '47.5',
        'textEdit_S4_rocof_hz_s_rocof': '2.5',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '2.5',
        '_rocofOfEnd': '51.5',
        '_rocofUfEnd': '47.5',
    },
    "br_ord140": {
        'comboBox_S1_AC_2': '三相',
        'textEdit_S1_AC_FR': '60',
        'textEdit_S3_freq_start_rocof': '60',
        'textEdit_S3_freq_end_rocof': '62',
        'textEdit_S3_rocof_hz_s_rocof': '1.5',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '60',
        'textEdit_S4_freq_end_rocof': '58',
        'textEdit_S4_rocof_hz_s_rocof': '1.5',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '1.5',
        '_rocofOfEnd': '62',
        '_rocofUfEnd': '58',
    },
    "en50549": {
        'comboBox_S1_AC_2': '三相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '51.5',
        'textEdit_S3_rocof_hz_s_rocof': '2.0',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '47.5',
        'textEdit_S4_rocof_hz_s_rocof': '2.0',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '2.0',
        '_rocofOfEnd': '51.5',
        '_rocofUfEnd': '47.5',
    },
    "as_nzs": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '52',
        'textEdit_S3_rocof_hz_s_rocof': '1.0',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '47',
        'textEdit_S4_rocof_hz_s_rocof': '1.0',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '1.0',
        '_rocofOfEnd': '52',
        '_rocofUfEnd': '47',
    },
    "it_cei": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '51.5',
        'textEdit_S3_rocof_hz_s_rocof': '2.5',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '47.5',
        'textEdit_S4_rocof_hz_s_rocof': '2.5',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '2.5',
        '_rocofOfEnd': '51.5',
        '_rocofUfEnd': '47.5',
    },
    "uk_g99": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '52.0',
        'textEdit_S3_rocof_hz_s_rocof': '1.0',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '47.5',
        'textEdit_S4_rocof_hz_s_rocof': '1.0',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '1.0',
        '_rocofOfEnd': '52.0',
        '_rocofUfEnd': '47.5',
    },
    "iec61727": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S3_freq_start_rocof': '50',
        'textEdit_S3_freq_end_rocof': '51',
        'textEdit_S3_rocof_hz_s_rocof': '0.5',
        'textEdit_S3_test_duration_rocof': '2',
        'textEdit_S4_freq_start_rocof': '50',
        'textEdit_S4_freq_end_rocof': '49',
        'textEdit_S4_rocof_hz_s_rocof': '0.5',
        'textEdit_S4_test_duration_rocof': '2',
        '_rocofHzS': '0.5',
        '_rocofOfEnd': '51',
        '_rocofUfEnd': '49',
    },
}

ROCOF_STANDARD_OPTIONS = (
    {"id": "thai", "label": "泰国 PEA/MEA（现行）"},
    {"id": "de_vde", "label": "德国 VDE"},
    {"id": "br_ord140", "label": "巴西 Ordinance 140"},
    {"id": "en50549", "label": "欧洲 EN 50549"},
    {"id": "as_nzs", "label": "澳洲 AS/NZS"},
    {"id": "it_cei", "label": "意大利 CEI"},
    {"id": "uk_g99", "label": "英国 G99/G98"},
    {"id": "iec61727", "label": "IEC 61727"},
)

def list_rocof_standard_options() -> List[Dict[str, str]]:
    rows = [dict(x) for x in ROCOF_STANDARD_OPTIONS]
    from utils.iot_stress_defaults import stress_options
    rows.extend(stress_options("rocof"))
    from utils.utoo_standards import catalog_or_fallback
    return catalog_or_fallback('rocof', rows)


def normalize_rocof_standard_id(raw: Optional[str]) -> str:
    s = str(raw or "").strip().lower().replace("-", "_").replace(" ", "")
    aliases = {"iec": "iec61727", "cn_gb": "en50549"}
    s = aliases.get(s, s)
    from utils.iot_stress_defaults import canonical_stress_id, has_stress
    s = canonical_stress_id(s)
    if s in ROCOF_STANDARD_DEFAULTS or has_stress("rocof", s):
        return s
    from utils.utoo_standards import accept_catalog_id
    catalog_id = accept_catalog_id(raw)
    if catalog_id:
        return catalog_id
    return ""


def resolve_rocof_standard_id(
    *,
    params: Optional[Dict[str, Any]] = None,
    widgets: Optional[Dict[str, Any]] = None,
) -> str:
    p = params if isinstance(params, dict) else {}
    w = widgets if isinstance(widgets, dict) else {}
    for src in (p, w):
        sid = normalize_rocof_standard_id(
            src.get("solarStandard") or src.get("solar_standard") or src.get("standard")
        )
        if sid:
            return sid
    return "thai"


def _band_rows_from_standard_widgets(widgets: Dict[str, Any]) -> List[Dict[str, Any]]:
    """国家标准通常只填 S3/S4；生成列表时关掉其余槽。"""
    from utils.rocof_band_list import rows_from_legacy_slots

    rows = rows_from_legacy_slots(widgets)
    return [row for row in rows if str(row.get("start") or "").strip()]


def apply_rocof_standard_to_widgets(
    widgets: Optional[Dict[str, Any]],
    standard_id: str,
    *,
    force: bool = False,
) -> Dict[str, Any]:
    out = dict(widgets or {})
    stored = normalize_rocof_standard_id(standard_id) or "thai"
    from utils.utoo_standards import profile_for_execution
    sid = profile_for_execution(stored)
    from utils.iot_stress_defaults import stress_widgets
    from utils.rocof_band_list import (
        ROCOF_BAND_LIST_KEY,
        parse_rocof_band_list,
        sync_rocof_rows_to_widgets,
    )

    defaults = stress_widgets("rocof", stored) or stress_widgets("rocof", sid) or ROCOF_STANDARD_DEFAULTS.get(sid) or {}
    out["solarStandard"] = stored
    for k, v in defaults.items():
        if force:
            out[k] = v
            continue
        cur = out.get(k)
        if cur is None or cur == "":
            out[k] = v
    # 显式列表键（含 []）优先写回槽位；否则在 force/缺列表时从槽位重建。
    if ROCOF_BAND_LIST_KEY in out:
        out = sync_rocof_rows_to_widgets(out, parse_rocof_band_list(out.get(ROCOF_BAND_LIST_KEY)))
    elif force or out.get(ROCOF_BAND_LIST_KEY) is None:
        for step in range(5, 9):
            out["checkBox_S%d" % step] = False
            out["textEdit_S%d_freq_start_rocof" % step] = ""
            out["textEdit_S%d_freq_end_rocof" % step] = ""
            out["textEdit_S%d_rocof_hz_s_rocof" % step] = ""
            out["textEdit_S%d_test_duration_rocof" % step] = "2"
            out["comboBox_S%d_test_time_unit_rocof" % step] = "秒"
        rows = _band_rows_from_standard_widgets(out)
        out = sync_rocof_rows_to_widgets(out, rows)
    return out


def apply_rocof_standard_to_ui(
    ui: Any,
    standard_id: str,
    *,
    force: bool = True,
    apply_defaults: bool = True,
) -> str:
    from utils.iot_standard_widgets import apply_defaults_dict_to_ui, sync_standard_combo
    from utils.rocof_band_list import parse_rocof_band_list

    sid = normalize_rocof_standard_id(standard_id) or "thai"
    setattr(ui, "_solar_standard", sid)
    sync_standard_combo(ui, sid)
    if not apply_defaults:
        return sid
    defaults = apply_rocof_standard_to_widgets({}, sid, force=True)
    apply_defaults_dict_to_ui(ui, defaults, force=force)
    band = getattr(ui, "rocofBandList", None)
    if band is not None and hasattr(band, "set_rows"):
        band.set_rows(parse_rocof_band_list(defaults.get("ROCOF_BAND_LIST_JSON")))
    return sid
