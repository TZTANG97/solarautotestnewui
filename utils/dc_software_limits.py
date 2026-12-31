# -*- coding: utf-8 -*-
"""直流源保护 / 输出上下限：只在本软件内生效，不写仪器寄存器。

实验与设备页实际下发的电压、电流、功率不得超出这里保存的有效上限。
有效上限取保护值与上限值中更紧的一项。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SLOT_KEYS = ("dc1", "dc2", "dc3", "dc4")

LIMIT_FIELDS = (
    "ovp",
    "ocp",
    "load_ocp",
    "source_opp_kw",
    "load_opp_kw",
    "overload_comp_v",
    "overload_detect_v",
    "volt_upper",
    "volt_lower",
    "curr_upper",
    "curr_lower",
    "pow_upper_kw",
    "pow_lower_kw",
)

BOOL_FIELDS = ("remote_comp", "fault_auto_reset")

_EPS = 1e-9


def default_limits_path() -> Path:
    try:
        from utils.app_paths import data_root

        root = Path(data_root())
        path = root / "config" / "dc_software_limits.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path
    except Exception:
        return Path(__file__).resolve().parent.parent / "config" / "dc_software_limits.json"


def bundled_limits_path() -> Path:
    return Path(__file__).resolve().parent.parent / "config" / "dc_software_limits.json"


def slot_key(dc_index: Any) -> str:
    try:
        idx = int(dc_index)
    except (TypeError, ValueError):
        text = str(dc_index or "").strip().lower()
        if text.startswith("dc") and text[2:].isdigit() and int(text[2:]) >= 1:
            return "dc%s" % int(text[2:])
        return "dc1"
    if 0 <= idx <= 3:
        return "dc%d" % (idx + 1)
    if idx >= 1:
        return "dc%d" % idx
    return "dc1"


def slot_index(slot: Any) -> int:
    key = slot_key(slot)
    try:
        return max(0, int(key.replace("dc", "")) - 1)
    except ValueError:
        return 0


def _slot_keys_from(raw: Any) -> List[str]:
    keys = list(SLOT_KEYS)
    if isinstance(raw, dict):
        for name in raw:
            text = str(name or "").strip().lower()
            if text.startswith("dc") and text[2:].isdigit() and int(text[2:]) >= 1 and text not in keys:
                keys.append(text)
    return keys


def _as_number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return num if num == num else None
    text = str(value).strip()
    if not text or text.lower() in ("null", "none"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _as_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on", "开"):
        return True
    if text in ("0", "false", "no", "off", "关"):
        return False
    return None


def empty_slot() -> Dict[str, Any]:
    out: Dict[str, Any] = {key: None for key in LIMIT_FIELDS}
    out["remote_comp"] = False
    out["fault_auto_reset"] = True
    return out


def normalize_slot(raw: Any) -> Dict[str, Any]:
    src = raw if isinstance(raw, dict) else {}
    nested = src.get("software_limits")
    if isinstance(nested, dict):
        merged = dict(nested)
        for key, value in src.items():
            if key != "software_limits" and key not in merged:
                merged[key] = value
        src = merged
    out = empty_slot()
    aliases = {
        "ovp": ("ovp", "dc_lim_ovp", "volt_prot"),
        "ocp": ("ocp", "dc_lim_ocp", "curr_prot"),
        "load_ocp": ("load_ocp", "dc_lim_load_ocp"),
        "source_opp_kw": ("source_opp_kw", "dc_lim_source_opp_kw", "opp_kw"),
        "load_opp_kw": ("load_opp_kw", "dc_lim_load_opp_kw"),
        "overload_comp_v": ("overload_comp_v", "dc_lim_overload_comp_v"),
        "overload_detect_v": ("overload_detect_v", "dc_lim_overload_detect_v"),
        "volt_upper": ("volt_upper", "dc_lim_volt_upper", "volt_max"),
        "volt_lower": ("volt_lower", "dc_lim_volt_lower"),
        "curr_upper": ("curr_upper", "dc_lim_curr_upper", "curr_max"),
        "curr_lower": ("curr_lower", "dc_lim_curr_lower"),
        "pow_upper_kw": ("pow_upper_kw", "dc_lim_pow_upper_kw", "pow_max"),
        "pow_lower_kw": ("pow_lower_kw", "dc_lim_pow_lower_kw"),
    }
    for key, names in aliases.items():
        for name in names:
            if name in src:
                num = _as_number(src.get(name))
                if num is not None:
                    out[key] = num
                    break
    for key in BOOL_FIELDS:
        flag = _as_bool(src.get(key))
        if flag is None:
            flag = _as_bool(src.get("dc_lim_" + key))
        if flag is not None:
            out[key] = flag
    return out


def _min_defined(values: Iterable[Optional[float]]) -> Optional[float]:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return None
    return min(nums)


def effective_ceilings(slot_cfg: Any) -> Dict[str, Optional[float]]:
    cfg = normalize_slot(slot_cfg)
    return {
        "volt_max": _min_defined((cfg.get("ovp"), cfg.get("volt_upper"))),
        "volt_min": cfg.get("volt_lower"),
        "curr_max": _min_defined((cfg.get("ocp"), cfg.get("load_ocp"), cfg.get("curr_upper"))),
        "curr_min": cfg.get("curr_lower"),
        "pow_max_kw": _min_defined(
            (cfg.get("source_opp_kw"), cfg.get("load_opp_kw"), cfg.get("pow_upper_kw"))
        ),
        "pow_min_kw": cfg.get("pow_lower_kw"),
    }


def slot_has_ceilings(slot_cfg: Any) -> bool:
    ceils = effective_ceilings(slot_cfg)
    return any(ceils.get(key) is not None for key in ("volt_max", "curr_max", "pow_max_kw"))


def empty_file() -> Dict[str, Any]:
    return {
        "_note": "软件内保护与输出上下限。只约束本软件下发的设定，不写仪器寄存器。",
        "dc1": empty_slot(),
        "dc2": empty_slot(),
        "dc3": empty_slot(),
        "dc4": empty_slot(),
    }


def load_all(path: Optional[Any] = None) -> Dict[str, Any]:
    candidates: List[Path] = []
    if path is not None:
        candidates.append(Path(path))
    else:
        candidates.append(default_limits_path())
        bundled = bundled_limits_path()
        if bundled not in candidates:
            candidates.append(bundled)
    data: Dict[str, Any] = empty_file()
    for cand in candidates:
        if not cand.is_file():
            continue
        try:
            raw = json.loads(cand.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict):
            continue
        for slot in _slot_keys_from(raw):
            if slot in raw:
                data[slot] = normalize_slot(raw.get(slot))
            elif slot not in data:
                data[slot] = empty_slot()
        if raw.get("_note"):
            data["_note"] = raw.get("_note")
        return data
    return data


def load_slot(slot: Any, path: Optional[Any] = None) -> Dict[str, Any]:
    return normalize_slot(load_all(path).get(slot_key(slot)))


def save_slot(slot: Any, cfg: Any, path: Optional[Any] = None) -> Dict[str, Any]:
    dest = Path(path) if path is not None else default_limits_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = load_all(dest) if dest.is_file() else empty_file()
    if path is None and not dest.is_file():
        data = load_all()
    key = slot_key(slot)
    data[key] = normalize_slot(cfg)
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data[key]


def limits_from_widgets(widgets: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(widgets, dict):
        return None
    raw = widgets.get("software_limits")
    if isinstance(raw, dict) and raw:
        return normalize_slot(raw)
    flat = {k: widgets.get(k) for k in widgets if str(k).startswith("dc_lim_")}
    if not flat:
        return None
    cfg = normalize_slot(flat)
    if not slot_has_ceilings(cfg) and all(cfg.get(k) is None for k in LIMIT_FIELDS):
        return None
    return cfg


def persist_widgets_limits(slot: Any, widgets: Any, path: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    cfg = limits_from_widgets(widgets)
    if cfg is None:
        return None
    return save_slot(slot, cfg, path=path)


def _fmt(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    text = ("%.6f" % value).rstrip("0").rstrip(".")
    return text


def _over_high(value: Optional[float], high: Optional[float]) -> bool:
    return value is not None and high is not None and float(value) > float(high) + _EPS


def _under_low(value: Optional[float], low: Optional[float]) -> bool:
    return value is not None and low is not None and float(value) < float(low) - _EPS


def _parse_pf(raw: Any) -> float:
    num = _as_number(str(raw).replace("%", "") if raw is not None else None)
    if num is None:
        return 100.0
    if 0 < num <= 1:
        return num * 100.0
    return num


def check_commanded_values(
    slot: Any,
    *,
    volt: Optional[float] = None,
    curr: Optional[float] = None,
    pow_kw: Optional[float] = None,
    vmp: Optional[float] = None,
    voc: Optional[float] = None,
    imp: Optional[float] = None,
    isc: Optional[float] = None,
    pf: Any = 100,
    pmpp_kw: Optional[float] = None,
    umpp_v: Optional[float] = None,
    ff: Optional[float] = None,
    cfg: Any = None,
    path: Optional[Any] = None,
) -> List[str]:
    """返回超限原因；未配置上限时返回空列表。"""
    slot_cfg = normalize_slot(cfg) if cfg is not None else load_slot(slot, path=path)
    if not slot_has_ceilings(slot_cfg):
        lows = effective_ceilings(slot_cfg)
        if all(lows.get(k) is None for k in ("volt_min", "curr_min", "pow_min_kw")):
            return []
    ceils = effective_ceilings(slot_cfg)
    label = "直流电源%d" % (slot_index(slot) + 1)
    reasons: List[str] = []
    scale = max(_parse_pf(pf), 0.0) / 100.0

    volts = [volt, vmp, voc, umpp_v]
    currs = []
    if curr is not None:
        currs.append(curr)
    if imp is not None:
        currs.append(float(imp) * scale)
    if isc is not None:
        currs.append(float(isc) * scale)
    if pmpp_kw is not None and umpp_v not in (None, 0):
        currs.append(float(pmpp_kw) * 1000.0 / float(umpp_v))

    powers = []
    if pow_kw is not None:
        powers.append(pow_kw)
    if pmpp_kw is not None:
        powers.append(pmpp_kw)
    if vmp is not None and imp is not None:
        powers.append(float(vmp) * float(imp) * scale / 1000.0)

    for value in volts:
        if _over_high(value, ceils.get("volt_max")):
            reasons.append(
                "%s电压超软件上限：%s V > %s V"
                % (label, _fmt(float(value)), _fmt(float(ceils["volt_max"])))
            )
            break
        if _under_low(value, ceils.get("volt_min")):
            reasons.append(
                "%s电压低于软件下限：%s V < %s V"
                % (label, _fmt(float(value)), _fmt(float(ceils["volt_min"])))
            )
            break
    for value in currs:
        if _over_high(value, ceils.get("curr_max")):
            reasons.append(
                "%s电流超软件上限：%s A > %s A"
                % (label, _fmt(float(value)), _fmt(float(ceils["curr_max"])))
            )
            break
        if _under_low(value, ceils.get("curr_min")):
            reasons.append(
                "%s电流低于软件下限：%s A < %s A"
                % (label, _fmt(float(value)), _fmt(float(ceils["curr_min"])))
            )
            break
    for value in powers:
        if _over_high(value, ceils.get("pow_max_kw")):
            reasons.append(
                "%s功率超软件上限：%s kW > %s kW"
                % (label, _fmt(float(value)), _fmt(float(ceils["pow_max_kw"])))
            )
            break
        if _under_low(value, ceils.get("pow_min_kw")):
            reasons.append(
                "%s功率低于软件下限：%s kW < %s kW"
                % (label, _fmt(float(value)), _fmt(float(ceils["pow_min_kw"])))
            )
            break
    _ = ff
    return reasons


def first_fail_reason(slot: Any, **kwargs: Any) -> str:
    reasons = check_commanded_values(slot, **kwargs)
    return reasons[0] if reasons else ""


def check_stc_command(slot: Any, command: str, path: Optional[Any] = None) -> str:
    text = str(command or "").strip()
    if not text.upper().startswith("BLUESIGHT:STC"):
        return ""
    parts = text.split()
    if len(parts) < 4:
        return ""
    try:
        pmpp_kw = float(parts[1])
        umpp_v = float(parts[2])
        ff = float(parts[3])
    except ValueError:
        return ""
    return first_fail_reason(slot, pmpp_kw=pmpp_kw, umpp_v=umpp_v, ff=ff, path=path)


def apply_curr_ceiling_to_array(arr: Any, path: Optional[Any] = None) -> None:
    if not isinstance(arr, list):
        return
    data = load_all(path)
    for idx in range(len(arr)):
        curr_max = effective_ceilings(data.get("dc%d" % (idx + 1))).get("curr_max")
        if curr_max is None or curr_max <= 0:
            continue
        try:
            current = float(arr[idx])
        except (TypeError, ValueError, IndexError):
            current = 0.0
        if current <= 0 or abs(current - 15.75) < 1e-6:
            arr[idx] = float(curr_max)
        else:
            arr[idx] = min(current, float(curr_max))


def status_measures(slot: Any, path: Optional[Any] = None) -> Dict[str, float]:
    ceils = effective_ceilings(load_slot(slot, path=path))
    out: Dict[str, float] = {}
    if ceils.get("volt_max") is not None:
        out["volt_max"] = float(ceils["volt_max"])
    if ceils.get("curr_max") is not None:
        out["curr_max"] = float(ceils["curr_max"])
    if ceils.get("pow_max_kw") is not None:
        out["pow_max"] = float(ceils["pow_max_kw"])
    return out


_LAST_FAIL_REASON = ""


def set_last_fail_reason(reason: str) -> None:
    global _LAST_FAIL_REASON
    _LAST_FAIL_REASON = str(reason or "")


def get_last_fail_reason() -> str:
    return _LAST_FAIL_REASON


def software_limits_as_readback(slot: Any, path: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    measures = status_measures(slot, path=path)
    if not measures:
        return None
    out: Dict[str, Any] = dict(measures)
    out["_source"] = "software"
    return out
