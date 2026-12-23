# -*- coding: utf-8 -*-
"""guoqianpin_immun 国家标准 → Dialog widgets（与 IOT solar_standard_profiles 对齐）。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

GUOQIANPIN_IMMUN_STANDARD_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "thai": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '200',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→51.5/47.5',
        '_immunRateMs': '200',
    },
    "de_vde": {
        'comboBox_S1_AC_2': '三相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '100',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→51.5/47.5',
        '_immunRateMs': '100',
    },
    "br_ord140": {
        'comboBox_S1_AC_2': '三相',
        'textEdit_S1_AC_FR': '60',
        'textEdit_S2_RATE_TIME': '200',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '60→62/57',
        '_immunRateMs': '200',
    },
    "en50549": {
        'comboBox_S1_AC_2': '三相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '150',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→51.5/47.5',
        '_immunRateMs': '150',
    },
    "as_nzs": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '250',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→52/47',
        '_immunRateMs': '250',
    },
    "it_cei": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '180',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→51.5/47.5',
        '_immunRateMs': '180',
    },
    "uk_g99": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '300',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→52/47',
        '_immunRateMs': '300',
    },
    "iec61727": {
        'comboBox_S1_AC_2': '单相',
        'textEdit_S1_AC_FR': '50',
        'textEdit_S2_RATE_TIME': '100',
        'comboBox_S2_RATE_TIME': '毫秒',
        '_immunBand': '50→51/49',
        '_immunRateMs': '100',
    },
}

GUOQIANPIN_IMMUN_STANDARD_OPTIONS = (
    {"id": "thai", "label": "泰国 PEA/MEA（现行）"},
    {"id": "de_vde", "label": "德国 VDE"},
    {"id": "br_ord140", "label": "巴西 Ordinance 140"},
    {"id": "en50549", "label": "欧洲 EN 50549"},
    {"id": "as_nzs", "label": "澳洲 AS/NZS"},
    {"id": "it_cei", "label": "意大利 CEI"},
    {"id": "uk_g99", "label": "英国 G99/G98"},
    {"id": "iec61727", "label": "IEC 61727"},
)

def list_guoqianpin_immun_standard_options() -> List[Dict[str, str]]:
    rows = [dict(x) for x in GUOQIANPIN_IMMUN_STANDARD_OPTIONS]
    from utils.iot_stress_defaults import stress_options
    rows.extend(stress_options("guoqianpin_immun"))
    from utils.utoo_standards import catalog_or_fallback
    return catalog_or_fallback('guoqianpin_immun', rows)


def normalize_guoqianpin_immun_standard_id(raw: Optional[str]) -> str:
    s = str(raw or "").strip().lower().replace("-", "_").replace(" ", "")
    aliases = {"iec": "iec61727", "cn_gb": "en50549"}
    s = aliases.get(s, s)
    from utils.iot_stress_defaults import canonical_stress_id, has_stress
    s = canonical_stress_id(s)
    if s in GUOQIANPIN_IMMUN_STANDARD_DEFAULTS or has_stress("guoqianpin_immun", s):
        return s
    from utils.utoo_standards import accept_catalog_id
    catalog_id = accept_catalog_id(raw)
    if catalog_id:
        return catalog_id
    return ""


def resolve_guoqianpin_immun_standard_id(
    *,
    params: Optional[Dict[str, Any]] = None,
    widgets: Optional[Dict[str, Any]] = None,
) -> str:
    p = params if isinstance(params, dict) else {}
    w = widgets if isinstance(widgets, dict) else {}
    for src in (p, w):
        sid = normalize_guoqianpin_immun_standard_id(
            src.get("solarStandard") or src.get("solar_standard") or src.get("standard")
        )
        if sid:
            return sid
    return "thai"


def apply_guoqianpin_immun_standard_to_widgets(
    widgets: Optional[Dict[str, Any]],
    standard_id: str,
    *,
    force: bool = False,
) -> Dict[str, Any]:
    out = dict(widgets or {})
    stored = normalize_guoqianpin_immun_standard_id(standard_id) or "thai"
    from utils.utoo_standards import profile_for_execution
    sid = profile_for_execution(stored)
    from utils.iot_stress_defaults import stress_widgets
    defaults = stress_widgets("guoqianpin_immun", stored) or stress_widgets("guoqianpin_immun", sid) or GUOQIANPIN_IMMUN_STANDARD_DEFAULTS.get(sid) or {}
    out["solarStandard"] = stored
    for k, v in defaults.items():
        if force:
            out[k] = v
            continue
        cur = out.get(k)
        if cur is None or cur == "":
            out[k] = v
    return out


def apply_guoqianpin_immun_standard_to_ui(
    ui: Any,
    standard_id: str,
    *,
    force: bool = True,
    apply_defaults: bool = True,
) -> str:
    from utils.iot_standard_widgets import apply_defaults_dict_to_ui, sync_standard_combo

    sid = normalize_guoqianpin_immun_standard_id(standard_id) or "thai"
    setattr(ui, "_solar_standard", sid)
    sync_standard_combo(ui, sid)
    if not apply_defaults:
        return sid
    defaults = apply_guoqianpin_immun_standard_to_widgets({}, sid, force=True)
    apply_defaults_dict_to_ui(ui, defaults, force=force)
    return sid
