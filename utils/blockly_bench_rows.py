# -*- coding: utf-8 -*-
"""积木下发里对话框才会写的公共行：直流 IV、直流开关、功率计录波名单。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.dc_brand_cmd_guard import _canonical_brand
from utils.wt_job_save import continuous_filename_for_test
from utils.wt_recording_mode import (
    MODE_CONTINUOUS,
    MODE_SPLIT,
    reconnect_recommended_filenames,
)

_IV_FIELDS = ("vmp", "imp", "voc", "isc", "pf")


def _empty_row() -> List[Any]:
    return ["" for _ in range(10)]


def _num(value: Any) -> float:
    return float(str(value).strip().rstrip("%"))


def _fmt(value: float) -> str:
    text = "%.4f" % value
    return text.rstrip("0").rstrip(".")


def test_key_from_block(key: Any) -> str:
    text = str(key or "").strip()
    if text.lower().startswith("solar_"):
        text = text.split("_", 1)[1]
    return text


def recording_names(
    test_key: str,
    continuous: bool,
    step_nos: Sequence[int],
    ctx: Optional[Dict[str, Any]] = None,
) -> List[str]:
    key = test_key_from_block(test_key) or "reconnect"
    if key in ("reconnect", "chonglian", "重连"):
        mode = MODE_CONTINUOUS if continuous else MODE_SPLIT
        return reconnect_recommended_filenames(list(step_nos) or [3], mode)
    if key in ("staticqu", "static_qu") and not continuous:
        from utils.dynamic_qu_commands import parse_voltage_ladder
        from utils.staticqu_recording import split_filenames_from_percents

        bag = dict(ctx or {})
        nested = bag.get("widgets")
        if isinstance(nested, dict):
            merged = dict(nested)
            merged.update(bag)
            bag = merged
        percents = parse_voltage_ladder(bag.get("textEdit_VoltageLadder") or "")
        if percents:
            return split_filenames_from_percents(percents)
    if continuous:
        return [continuous_filename_for_test(key)]
    return [continuous_filename_for_test(key)]


def wt_config_row(
    *,
    test_key: str,
    continuous: bool,
    step_nos: Sequence[int],
    ctx: Optional[Dict[str, Any]] = None,
) -> List[Any]:
    """功率计配置行。文件名与对话框连续录/分开录一致，采集走 SCPI，不依赖 WTViewer 宏。"""
    body = ctx or {}
    names = recording_names(test_key, continuous, step_nos, ctx=body)
    config = {
        "textEdit_FileNameList": ",".join(names),
        "comboBox_AutoSave": 1,
        "textEdit_StopTime": str(body.get("textEdit_StopTime") or "00:05:00"),
        "textEdit_SavePath": str(body.get("textEdit_SavePath") or ""),
        "wt_acquire_mode": "scpi",
    }
    row = _empty_row()
    row[0] = "Upper_WT_Config"
    row[3] = "config_dict"
    row[4] = config
    return row


def _dc_column(equ_id: str) -> Tuple[str, int]:
    text = str(equ_id or "DC1").strip().upper()
    if text.startswith("DC") and text[2:].isdigit():
        number = int(text[2:])
        return "DC%d" % number, number - 1
    return "DC1", 0


def _column_from_profile(profile: Dict[str, Any], fallback: str) -> Tuple[str, int]:
    slot = str(profile.get("deviceType") or profile.get("slot") or fallback or "DC1")
    return _dc_column(slot)


def _only_dc_profile(store: Any) -> Optional[Dict[str, Any]]:
    if store is None or not hasattr(store, "iter_profiles"):
        return None
    from utils.blockly_command_profile import _profile_family

    found = [
        profile
        for profile in store.iter_profiles()
        if isinstance(profile, dict) and _profile_family(profile) == "dc"
    ]
    if len(found) == 1:
        return found[0]
    return None


def resolve_dc_binding(store: Any, equ_id: str) -> Tuple[str, int, str]:
    """曲线和直流开关用的列、通道下标、品牌。句子挂在台架上时，只用唯一的一台直流源。"""
    column, index = _dc_column(equ_id)
    profile = store.profile_for(equ_id) if store is not None and hasattr(store, "profile_for") else None
    from utils.blockly_command_profile import _profile_family

    if isinstance(profile, dict) and _profile_family(profile) == "dc":
        column, index = _column_from_profile(profile, equ_id)
        return column, index, _brand_from_store(store, str(profile.get("equId") or equ_id))
    unique = _only_dc_profile(store)
    if unique is not None:
        column, index = _column_from_profile(unique, "DC1")
        raw = str(unique.get("equFirmName") or unique.get("firm") or "")
        return column, index, _canonical_brand(raw) or ""
    return column, index, ""


def _brand_from_store(store: Any, equ_id: str) -> str:
    if store is None:
        return ""
    profile = store.profile_for(equ_id)
    if not isinstance(profile, dict):
        return ""
    raw = str(profile.get("equFirmName") or profile.get("firm") or "")
    return _canonical_brand(raw) or ""


def _live_iv(vmp, imp, voc, isc, pf, dc_index: int, brand: str):
    import sys

    mod = None
    for name in ("SCPITestWave", "__main__"):
        candidate = sys.modules.get(name)
        if candidate is not None and hasattr(candidate, "DCGetIVValueFunction"):
            mod = candidate
            break
    if mod is None:
        return None
    factors = getattr(mod, "per_dc_factor", None)
    if not isinstance(factors, dict) or not factors:
        return None
    try:
        from utils.dc_brand_cmd_guard import resolve_dc_iv_with_bridge
    except Exception:
        return None
    commands = getattr(mod, "command_list_DC", None) or {}
    try:
        status, cmds = resolve_dc_iv_with_bridge(
            vmp,
            imp,
            voc,
            isc,
            pf,
            dc_index,
            get_iv_fn=mod.DCGetIVValueFunction,
            per_dc_factor=factors,
            command_list_dc=commands if isinstance(commands, dict) else {},
        )
    except Exception:
        return None
    if status == "ok" and cmds:
        return list(cmds)
    if status == "err_brand" and brand:
        return None
    return status


def _with_preamble(brand: str, body: List[str]) -> List[str]:
    from utils.guochan_sim_matrix import DC_MODE_PREAMBLE

    pre = list(DC_MODE_PREAMBLE.get(brand) or [])
    if not pre:
        return list(body)
    if len(pre) == 1:
        return [pre[0], *body]
    return [pre[0], *body, pre[-1]]


def local_iv_commands(brand: str, vmp, imp, voc, isc, pf) -> Optional[List[str]]:
    """离线曲线。形状与对话框 DCGetIVValueFunction + 模式前缀一致。"""
    if brand == "Bluesight":
        from utils.guochan_sim_matrix import bluesight_stc_from_iv

        derived = bluesight_stc_from_iv(vmp, imp, voc, isc, pf)
        if derived is None:
            return []
        pmpp, umpp, ff = derived
        return _with_preamble(brand, ["BLUESIGHT:STC %s %s %s" % (pmpp, umpp, ff)])
    try:
        f_vmp = _num(vmp)
        f_imp = _num(imp)
        f_voc = _num(voc)
        f_isc = _num(isc)
        f_pf = _num(pf)
    except (TypeError, ValueError):
        return []
    if 0 < f_pf <= 1:
        f_pf *= 100.0
    scale = max(f_pf, 0.0) / 100.0
    imp_s = f_imp * scale
    isc_s = f_isc * scale
    if min(f_vmp, imp_s, f_voc, isc_s) <= 0 or imp_s >= isc_s or f_vmp >= f_voc:
        return []
    if isc_s > 0 and imp_s / isc_s >= 0.999:
        return []
    if f_voc > 0 and f_vmp / f_voc >= 0.999:
        return []
    if brand == "Itech":
        return _with_preamble(
            brand,
            [
                "SOL:USER:VOC %s" % _fmt(f_voc),
                "SOL:USER:IMP %s" % _fmt(imp_s),
                "SOL:USER:VMP %s" % _fmt(f_vmp),
                "SOL:USER:ISC %s" % _fmt(isc_s),
            ],
        )
    if brand in ("Chroma", "Keysight"):
        from utils.dc_iv_curve import sas_iv_table

        try:
            currents, voltages = sas_iv_table(f_vmp, imp_s, f_voc, isc_s, 128)
        except (ValueError, ZeroDivisionError, OverflowError):
            return []
        if brand == "Chroma":
            body = ["IVC:IT " + ",".join(currents), "IVC:VT " + ",".join(voltages)]
        else:
            body = [
                "SAS:TABL1:VOLT " + ",".join(voltages),
                "SAS:TABL1:CURR " + ",".join(currents),
            ]
        return _with_preamble(brand, body)
    return None


def iv_commands_for(
    store: Any,
    equ_id: str,
    fields: Dict[str, Any],
) -> Tuple[Optional[List[str]], str, str]:
    column, index, brand = resolve_dc_binding(store, equ_id)
    live = _live_iv(
        fields.get("vmp"),
        fields.get("imp"),
        fields.get("voc"),
        fields.get("isc"),
        fields.get("pf"),
        index,
        brand,
    )
    if isinstance(live, list) and live:
        return live, "", column
    if live in ("err1", "1"):
        return None, "%s 曲线赋值错误，未开始" % column, column
    if live in ("err2", "2"):
        return None, "%s 电流超范围，未开始" % column, column
    cmds = local_iv_commands(
        brand,
        fields.get("vmp"),
        fields.get("imp"),
        fields.get("voc"),
        fields.get("isc"),
        fields.get("pf"),
    )
    if cmds == []:
        return None, "%s 曲线赋值错误，未开始" % column, column
    if not cmds:
        return None, "%s 曲线对不上直流品牌，未开始" % column, column
    return cmds, "", column


def append_dc_setup(
    rows: List[List[Any]],
    *,
    equ_id: str,
    commands: Sequence[str],
    output_on: bool,
    column: str = "",
) -> str:
    column = column or _dc_column(equ_id)[0]
    lead = _empty_row()
    lead[0], lead[1], lead[2], lead[8] = "AC", "query", "*IDN?", 2
    rows.append(lead)
    for command in commands:
        row = _empty_row()
        row[0], row[1], row[2] = column, "write", command
        rows.append(row)
    mid = _empty_row()
    mid[0], mid[1], mid[2], mid[8] = "AC", "query", "*IDN?", 2
    rows.append(mid)
    out = _empty_row()
    out[0], out[1], out[2] = column, "write", "OUTP ON" if output_on else "OUTP OFF"
    rows.append(out)
    gap = _empty_row()
    gap[0], gap[1], gap[2], gap[8] = "AC", "query", "*IDN?", 5
    rows.append(gap)
    return column


def append_dc_shutdown(rows: List[List[Any]], columns: Sequence[Any], output_on: bool = False) -> None:
    for item in columns:
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            column, on = item[0], bool(item[1])
        else:
            column, on = item, output_on
        row = _empty_row()
        row[0], row[1], row[2] = column, "write", "OUTP ON" if on else "OUTP OFF"
        rows.append(row)
        gap = _empty_row()
        gap[0], gap[1], gap[2], gap[8] = "AC", "query", "*IDN?", 5
        rows.append(gap)
