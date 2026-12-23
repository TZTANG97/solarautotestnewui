# -*- coding: utf-8 -*-
"""闪变国家标准 → Dialog widgets 默认（与 IOT solar_standard_profiles 对齐）。

桌面 handoff / Send 认 solarStandard：闪变 8 套标准均已拉开可验收工况默认。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

# 与 IOT app/services/solar_standard_profiles.py 保持同步
_FLICKER_DEW_230_50 = {
    "comboBox_DEW_WeightingType": "230V / 50Hz",
    "textEdit_DEW_NominalVoltage": "230",
}
_FLICKER_AC_230_50_1P = {
    "textEdit_S1_AC_VOLT": "230",
    "textEdit_S1_AC_VOLT_2": "230",
    "textEdit_S1_AC_VOLT_3": "230",
    "textEdit_S1_AC_FR": "50",
    "comboBox_S1_AC_2": "单相",
}
_FLICKER_AC_230_50_3P = {
    "textEdit_S1_AC_VOLT": "230",
    "textEdit_S1_AC_VOLT_2": "230",
    "textEdit_S1_AC_VOLT_3": "230",
    "textEdit_S1_AC_FR": "50",
    "comboBox_S1_AC_2": "三相",
}
_FLICKER_AC_220_60_3P = {
    "textEdit_S1_AC_VOLT": "220",
    "textEdit_S1_AC_VOLT_2": "220",
    "textEdit_S1_AC_VOLT_3": "220",
    "textEdit_S1_AC_FR": "60",
    "comboBox_S1_AC_2": "三相",
}
_FLICKER_STRESS_PROFILE = {
    "th_pea2026": "thai",
    "th_mea230": "thai",
    "it_cei016": "it_cei",
    "it_cei021": "it_cei",
}


def _flicker_profile_id(standard_id: str) -> str:
    stored = str(standard_id or "").strip()
    mapped = _FLICKER_STRESS_PROFILE.get(stored)
    if mapped:
        return mapped
    from utils.utoo_standards import profile_for_execution
    sid = profile_for_execution(stored)
    return _FLICKER_STRESS_PROFILE.get(sid, sid)

FLICKER_STANDARD_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "thai": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_1P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "4",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "3",
        "textEdit_DEW_S2_TIME": "5",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "3",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "15",
        "textEdit_S3_TIME_2": "2",
        "textEdit_S3_CYCLE_TIME": "12",
        "comboBox_S2_WT": "单相",
        "_flickerCycleSec": "600",
    },
    "en50549": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_3P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "10",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_S2_TIME": "10",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "10",
        "textEdit_S3_TIME_2": "5",
        "textEdit_S3_CYCLE_TIME": "10",
        "comboBox_S2_WT": "三相",
        "_flickerCycleSec": "600",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
    "de_vde": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_3P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "12",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_S2_TIME": "12",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "20",
        "textEdit_S3_TIME_2": "1",
        "textEdit_S3_CYCLE_TIME": "12",
        "comboBox_S2_WT": "三相",
        "_flickerCycleSec": "720",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
    "br_ord140": {
        "comboBox_DEW_WeightingType": "230V / 60Hz",
        "textEdit_DEW_NominalVoltage": "220",
        **_FLICKER_AC_220_60_3P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "10",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_S2_TIME": "10",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "10",
        "textEdit_S3_TIME_2": "3",
        "textEdit_S3_CYCLE_TIME": "10",
        "comboBox_S2_WT": "三相",
        "_flickerCycleSec": "600",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
    "iec61727": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_1P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "10",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "2",
        "textEdit_DEW_S2_TIME": "10",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "2",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "10",
        "textEdit_S3_TIME_2": "2",
        "textEdit_S3_CYCLE_TIME": "10",
        "comboBox_S2_WT": "单相",
        "_flickerCycleSec": "600",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
    "as_nzs": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_1P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "10",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_S2_TIME": "10",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "10",
        "textEdit_S3_TIME_2": "4",
        "textEdit_S3_CYCLE_TIME": "10",
        "comboBox_S2_WT": "单相",
        "_flickerCycleSec": "600",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
    "it_cei": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_1P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "10",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "3",
        "textEdit_DEW_S2_TIME": "10",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "3",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "8",
        "textEdit_S3_TIME_2": "4",
        "textEdit_S3_CYCLE_TIME": "12",
        "comboBox_S2_WT": "单相",
        "_flickerCycleSec": "600",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
    "uk_g99": {
        **_FLICKER_DEW_230_50,
        **_FLICKER_AC_230_50_1P,
        "checkBox_DEW_FlickerStandard": True,
        "textEdit_S2_TIME": "10",
        "comboBox_S2_TIME": "分钟",
        "comboBox_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_S2_TIME": "10",
        "comboBox_DEW_S2_TIME": "分钟",
        "comboBox_DEW_S2_PER_FLICK_COUNT": "1",
        "textEdit_DEW_ShortFlickerTime": "10",
        "textEdit_DEW_LongFlickerTime": "120",
        "textEdit_S3_TIME": "15",
        "textEdit_S3_TIME_2": "2",
        "textEdit_S3_CYCLE_TIME": "12",
        "comboBox_S2_WT": "单相",
        "_flickerCycleSec": "7200",
        "_flickerPstLimit": "1.0",
        "_flickerPltLimit": "0.65",
    },
}


def normalize_flicker_standard_id(raw: Optional[str]) -> str:
    s = str(raw or "").strip().lower().replace("-", "_").replace(" ", "")
    aliases = {"iec": "iec61727", "cn_gb": "en50549"}
    s = aliases.get(s, s)
    from utils.iot_stress_defaults import canonical_stress_id, has_stress
    s = canonical_stress_id(s)
    if s in FLICKER_STANDARD_DEFAULTS or has_stress("flicker", s):
        return s
    from utils.utoo_standards import accept_catalog_id
    catalog_id = accept_catalog_id(raw)
    if catalog_id:
        return catalog_id
    return ""


def resolve_flicker_standard_id(
    *,
    params: Optional[Dict[str, Any]] = None,
    widgets: Optional[Dict[str, Any]] = None,
) -> str:
    p = params if isinstance(params, dict) else {}
    w = widgets if isinstance(widgets, dict) else {}
    for src in (p, w):
        sid = normalize_flicker_standard_id(
            src.get("solarStandard") or src.get("solar_standard") or src.get("standard")
        )
        if sid:
            return sid
    return "thai"


def flicker_cycle_seconds(standard_id: str, widgets: Optional[Dict[str, Any]] = None) -> int:
    w = widgets if isinstance(widgets, dict) else {}
    raw = w.get("_flickerCycleSec")
    if raw not in (None, ""):
        try:
            return max(60, int(float(raw)))
        except (TypeError, ValueError):
            pass
    sid = normalize_flicker_standard_id(standard_id) or "thai"
    sid = _flicker_profile_id(sid)
    d = FLICKER_STANDARD_DEFAULTS.get(sid) or {}
    try:
        return max(60, int(float(d.get("_flickerCycleSec") or 600)))
    except (TypeError, ValueError):
        return 600


def apply_flicker_standard_to_widgets(
    widgets: Optional[Dict[str, Any]],
    standard_id: str,
    *,
    force: bool = False,
) -> Dict[str, Any]:
    """把标准默认合并进 widgets；force 时覆盖同名键（空/_ 元数据除外的标准键）。"""
    out = dict(widgets or {})
    stored = normalize_flicker_standard_id(standard_id) or "thai"
    sid = _flicker_profile_id(stored)
    from utils.iot_stress_defaults import stress_widgets
    # 应力表只覆盖电压、限值这类增量；闪变时长、次数、步骤3 仍用该标准自己的工况。
    defaults = dict(FLICKER_STANDARD_DEFAULTS.get(sid) or {})
    stress = stress_widgets("flicker", stored) or stress_widgets("flicker", sid)
    if stress:
        defaults.update(stress)
    out["solarStandard"] = stored
    for k, v in defaults.items():
        if force:
            out[k] = v
            continue
        cur = out.get(k)
        if cur is None or cur == "":
            out[k] = v
    return out


# 桌面 Dialog 下拉：与 IOT 目录一致；默认 thai = 现行台架
FLICKER_STANDARD_OPTIONS = (
    {"id": "thai", "label": "泰国 PEA/MEA（现行）"},
    {"id": "de_vde", "label": "德国 VDE"},
    {"id": "br_ord140", "label": "巴西 Ordinance 140"},
    {"id": "en50549", "label": "欧洲 EN 50549"},
    {"id": "as_nzs", "label": "澳洲 AS/NZS"},
    {"id": "it_cei", "label": "意大利 CEI"},
    {"id": "uk_g99", "label": "英国 G99/G98"},
    {"id": "iec61727", "label": "IEC 61727"},
)


def list_flicker_standard_options() -> list:
    rows = [dict(x) for x in FLICKER_STANDARD_OPTIONS]
    from utils.iot_stress_defaults import stress_options
    rows.extend(stress_options("flicker"))
    from utils.utoo_standards import catalog_or_fallback
    return catalog_or_fallback('flicker', rows)


def apply_flicker_standard_to_ui(
    ui: Any,
    standard_id: str,
    *,
    force: bool = True,
    apply_defaults: bool = True,
) -> str:
    """
    把国家标准挂到闪变 Dialog，并（可选）回填默认工况。
    不改 WT/德威创模式单选；_ 元数据只写到 ui 属性。
    返回归一化 standard id。
    """
    from utils.iot_standard_widgets import apply_defaults_dict_to_ui, sync_standard_combo

    sid = normalize_flicker_standard_id(standard_id) or "thai"
    setattr(ui, "_solar_standard", sid)
    setattr(ui, "_flicker_cycle_sec", flicker_cycle_seconds(sid))
    sync_standard_combo(ui, sid)
    if not apply_defaults:
        return sid
    defaults = apply_flicker_standard_to_widgets({}, sid, force=True)
    apply_defaults_dict_to_ui(ui, defaults, force=force)
    return sid
