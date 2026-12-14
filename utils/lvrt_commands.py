# -*- coding: utf-8 -*-
"""LVRT plan generation using direct, documented VOLT steps only."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from utils.dc_channels import channel_numbers
from utils.matrix_recording_commands import get_record_mode
from utils.timing_profile import LVRT_SCHEMA, TimingProfileValidationError, time_to_ticks
from utils.timing_profile_adapters import (
    append_ac_voltage,
    append_acquisition_end,
    append_acquisition_start,
    baseline_ac_voltages,
    baseline_dc_values,
    build_plan_context,
    command_row,
    device_write_row,
    ensure_ten_column_rows,
    finalize_plan,
    format_number,
    read_ui_profile,
    wait_row,
)
from utils.wt_recording_mode import MODE_CONTINUOUS, resolve_continuous_filename


def lvrt_file_name_for_meta(meta: Mapping[str, Any]) -> str:
    """Per-dip split filename: LVRT_<u_pu>_<phase_tag>."""
    return "LVRT_%s_%s" % (
        format_number(meta.get("u_pu")),
        meta.get("phase_tag") or "L123",
    )


def recommended_lvrt_split_names(ui: Any) -> List[str]:
    """UI autofill: one name per enabled timing-profile row."""
    try:
        profile = read_ui_profile(ui, LVRT_SCHEMA)
    except Exception:
        return ["LVRT"]
    names: List[str] = []
    for index, point in enumerate(
        [p for p in profile if p.get("enabled", True)], 1
    ):
        flags = _phase_flags(point)
        names.append(
            "LVRT_%s_%s"
            % (format_number(point.get("u_pu")), _phase_tag(flags) or "L123")
        )
        if not names[-1]:
            names[-1] = "LVRT_%d" % index
    return names or ["LVRT"]


def _scaled_voltages(nominal: Sequence[float], u_pu: float) -> List[float]:
    return [float(value) * float(u_pu) for value in nominal]


def _phase_flags(point: Mapping[str, Any]) -> List[bool]:
    """Per-row L1/L2/L3; missing keys default True (symmetric)."""
    return [
        bool(point.get("l1", True)),
        bool(point.get("l2", True)),
        bool(point.get("l3", True)),
    ]


def _phase_tag(flags: Sequence[bool]) -> str:
    letters = []
    for i, ch in enumerate(("1", "2", "3")):
        if i < len(flags) and flags[i]:
            letters.append(ch)
    return ("L" + "".join(letters)) if letters else "L123"


def phase_masked_voltages(
    nominal: Sequence[float],
    u_pu: float,
    *,
    l1: bool = True,
    l2: bool = True,
    l3: bool = True,
) -> List[float]:
    """Apply u_pu to selected phases; unselected phases stay at nominal.

    All selected → three-phase same scaled values (legacy).
    None selected → raise (validate_profile should already reject this).
    """
    nom = [float(v) for v in nominal]
    while len(nom) < 3:
        nom.append(nom[0] if nom else 230.0)
    nom = nom[:3]
    scaled = _scaled_voltages(nom, u_pu)
    flags = [bool(l1), bool(l2), bool(l3)]
    if not any(flags):
        raise TimingProfileValidationError("LVRT 工况请至少勾选 L1/L2/L3 中的一相")
    if all(flags):
        return scaled
    return [scaled[i] if flags[i] else nom[i] for i in range(3)]


def lvrt_grid_wait_01s(ui: Any = None, *, default_s: float = 5.0) -> int:
    """段间回额定后的并网等待（0.1s 刻度）。默认 5s。"""
    raw = ""
    unit = "秒"
    if ui is not None:
        te = getattr(ui, "textEdit_lvrt_grid_wait", None)
        if te is not None and hasattr(te, "toPlainText"):
            raw = str(te.toPlainText() or "").strip()
        elif te is not None and hasattr(te, "text"):
            raw = str(te.text() or "").strip()
        cmb = getattr(ui, "comboBox_lvrt_grid_wait", None)
        if cmb is not None and hasattr(cmb, "currentText"):
            unit = str(cmb.currentText() or "秒").strip() or "秒"
    if raw:
        try:
            ticks = time_to_ticks(float(raw), unit)
            if ticks > 0:
                return int(ticks)
        except (TypeError, ValueError):
            pass
    return max(1, int(round(float(default_s) * 10.0)))


def _named_wait_row(name: str, wait_01s: int) -> List[Any]:
    """AC wait with a stable marker in col2 (same shape as OVUF_GRID_RECOVERY)."""
    row = command_row("AC", "wait", str(name))
    row[9] = int(wait_01s)
    return row


def pea_lvrt_template_profile() -> List[Dict[str, Any]]:
    """PEA VFRT-style rows in LVRT timing-profile shape (p.u. + phase mask)."""

    def _row(
        label: str,
        u_pu: float,
        dwell: float,
        *,
        l1: bool = True,
        l2: bool = True,
        l3: bool = True,
        t_pre: float = 1.0,
        t_post: float = 3.0,
    ) -> Dict[str, Any]:
        return {
            "enabled": True,
            "label": label,
            "t_pre": t_pre,
            "t_pre_unit": "秒",
            "t_dwell": dwell,
            "t_dwell_unit": "秒",
            "t_post": t_post,
            "t_post_unit": "秒",
            "u_pu": u_pu,
            "l1": l1,
            "l2": l2,
            "l3": l3,
            "repeats": 1,
        }

    rows: List[Dict[str, Any]] = []
    for ratio, dwell in (
        (0.90, 120.0),
        (0.85, 120.0),
        (0.50, 10.0),
        (0.00, 0.16),
        (1.10, 120.0),
        (1.15, 120.0),
        (1.20, 0.16),
    ):
        rows.append(_row("三相 %.2f p.u." % ratio, ratio, dwell))
    for ratio, dwell in ((0.90, 120.0), (0.85, 120.0), (0.50, 10.0)):
        rows.append(
            _row("A-B %.2f p.u." % ratio, ratio, dwell, l1=True, l2=True, l3=False)
        )
    return rows


def append_lvrt_profile(
    out_rows: List[List[Any]],
    profile: Iterable[Mapping[str, Any]],
    *,
    phase_mode: str,
    nominal_voltages: Sequence[float],
    chroma_61800: Optional[bool] = None,
    grid_wait_01s: int = 50,
    on_power=None,
) -> List[Dict[str, Any]]:
    """Append nominal→dip→nominal events with optional per-row phase mask.

    This adapter intentionally has no LIST path.  Every disturbance is a direct
    ``VOLT`` write plus executor waits; three-phase channel-selection writes are
    emitted when phase voltages differ (partial L1/L2/L3 or unequal nominal).

    After each dip recovers to step① rated voltages, if another dip follows
    (next repeat or later enabled row), append ``LVRT_GRID_RECOVERY`` wait —
    same idea as OVUF segment grid wait.
    """

    enabled = [p for p in profile if p.get("enabled", True)]
    metas: List[Dict[str, Any]] = []
    grid_wait = max(0, int(grid_wait_01s or 0))
    prev_power = None
    for index, point in enumerate(enabled, 1):
        power = point.get("p_pct")
        try:
            power_num = float(power) if power is not None and str(power).strip() != "" else None
        except (TypeError, ValueError):
            power_num = None
        if on_power is not None and power_num is not None and power_num != prev_power:
            extra = on_power(power_num) or []
            out_rows.extend(extra)
            prev_power = power_num
        u_pu = float(point["u_pu"])
        pre = time_to_ticks(point["t_pre"], point["t_pre_unit"])
        dwell = time_to_ticks(point["t_dwell"], point["t_dwell_unit"])
        post = time_to_ticks(point["t_post"], point["t_post_unit"])
        repeats = int(point.get("repeats", 1))
        label = str(point.get("label") or "LVRT_%d" % index)
        flags = _phase_flags(point)
        dip = phase_masked_voltages(
            nominal_voltages,
            u_pu,
            l1=flags[0],
            l2=flags[1],
            l3=flags[2],
        )
        if phase_mode == "单相":
            dip = dip[:1]
            recover = list(nominal_voltages)[:1]
        else:
            recover = list(nominal_voltages)
            while len(recover) < 3:
                recover.append(recover[0] if recover else 230.0)
            recover = recover[:3]
        has_later_row = index < len(enabled)
        extra_grid = 0
        for repeat_i in range(repeats):
            if pre:
                out_rows.append(wait_row(pre))
            append_ac_voltage(
                out_rows, phase_mode, dip, chroma_61800=chroma_61800
            )
            if dwell:
                out_rows.append(wait_row(dwell))
            # Always return to step① rated before post / next dip.
            append_ac_voltage(
                out_rows, phase_mode, recover, chroma_61800=chroma_61800
            )
            if post:
                out_rows.append(wait_row(post))
            has_later = has_later_row or (repeat_i < repeats - 1)
            if has_later and grid_wait > 0:
                out_rows.append(_named_wait_row("LVRT_GRID_RECOVERY", grid_wait))
                extra_grid += grid_wait
        metas.append(
            {
                "name": label,
                "index": index,
                "u_pu": u_pu,
                "l1": flags[0],
                "l2": flags[1],
                "l3": flags[2],
                "phase_tag": _phase_tag(flags),
                "p_pct": power_num,
                "repeats": repeats,
                "duration_01s": (pre + dwell + post) * repeats + extra_grid,
            }
        )
    if any("LIST" in str(row[2]).upper() for row in out_rows):
        raise TimingProfileValidationError("LVRT 禁止生成 LIST 命令")
    return metas


def _error_result(message: str, existing_commands: Optional[Iterable[Sequence[Any]]]) -> Dict[str, Any]:
    try:
        commands = ensure_ten_column_rows(existing_commands or [])
    except Exception:
        commands = []
    return {
        "ok": False,
        "error": message,
        "dc_errors": [],
        "commands": commands,
        "steps": [],
        "test_program": [],
        "wt_is_checked": "0",
        "wt_type": None,
        "analyzer_mode": "wt3000",
        "profile_metas": [],
        "band_metas": [],
        "file_names": [],
        "wt_rounds": 0,
        "wt_continuous": False,
        "band_duration_01s": 0,
        "max_band_duration_01s": 0,
    }


def _lvrt_power_rows(ui: Any, resolver: Any):
    """功率变化时，按步骤①已勾选的直流和已填 IV，重算曲线。"""
    seen = {"pct": None}

    def on_power(pct: float):
        if resolver is None or pct == seen["pct"]:
            return []
        rows: List[List[Any]] = []
        for channel in channel_numbers():
            checkbox = getattr(ui, "checkBox_S1_DC%d" % channel, None)
            if checkbox is None or not checkbox.isChecked():
                continue
            try:
                baseline = baseline_dc_values(ui, channel)
                code, iv_commands = resolver(
                    baseline["vmp"],
                    baseline["imp"],
                    baseline["voc"],
                    baseline["isc"],
                    pct,
                    channel - 1,
                )
            except Exception:
                continue
            if code != "ok" or not iv_commands:
                continue
            rows.append(wait_row(2, slot=8))
            for command in iv_commands:
                rows.append(device_write_row("DC%d" % channel, command))
        if rows:
            seen["pct"] = pct
        return rows

    return on_power


def build_lvrt_plan(
    ui: Any,
    *,
    wt_config_dict: Optional[Mapping[str, Any]] = None,
    str_add_flag: str = "0",
    project_change: str = "0",
    existing_commands: Optional[Iterable[Sequence[Any]]] = None,
    dc_iv_resolver: Any = None,
    chroma_61800: Optional[bool] = None,
) -> Dict[str, Any]:
    """Build a ten-column LVRT command plan from the timing profile table.

    Continuous recording: one ASYNC…WAIT_END around the whole profile, single
    ``LVRT_BR`` (or ui override). Split: one ASYNC segment per enabled row;
    ``LVRT_GRID_RECOVERY`` waits sit between segments (outside recording).
    """

    try:
        context = build_plan_context(
            ui,
            wt_config_dict=wt_config_dict,
            str_add_flag=str_add_flag,
            project_change=project_change,
            existing_commands=existing_commands,
            dc_iv_resolver=dc_iv_resolver,
        )
        profile_rows: List[List[Any]] = []
        metas: List[Dict[str, Any]] = []
        continuous = get_record_mode(ui) == MODE_CONTINUOUS
        if getattr(ui, "checkBox_S3").isChecked():
            profile = read_ui_profile(ui, LVRT_SCHEMA)
            phase_mode, nominal = baseline_ac_voltages(ui)
            grid_wait = lvrt_grid_wait_01s(ui)
            on_power = _lvrt_power_rows(ui, dc_iv_resolver)
            if continuous:
                started = append_acquisition_start(context, profile_rows)
                metas = append_lvrt_profile(
                    profile_rows,
                    profile,
                    phase_mode=phase_mode,
                    nominal_voltages=nominal,
                    chroma_61800=chroma_61800,
                    grid_wait_01s=grid_wait,
                    on_power=on_power,
                )
                append_acquisition_end(started, profile_rows)
            else:
                enabled = [p for p in profile if p.get("enabled", True)]
                for index, point in enumerate(enabled):
                    started = append_acquisition_start(context, profile_rows)
                    row_metas = append_lvrt_profile(
                        profile_rows,
                        [point],
                        phase_mode=phase_mode,
                        nominal_voltages=nominal,
                        chroma_61800=chroma_61800,
                        grid_wait_01s=0,
                        on_power=on_power,
                    )
                    append_acquisition_end(started, profile_rows)
                    metas.extend(row_metas)
                    if index < len(enabled) - 1 and grid_wait > 0:
                        profile_rows.append(
                            _named_wait_row("LVRT_GRID_RECOVERY", grid_wait)
                        )
        if any("LIST" in str(row[2]).upper() for row in profile_rows):
            raise TimingProfileValidationError("LVRT 禁止生成 LIST 命令")
        if continuous:
            single = resolve_continuous_filename(ui) or "LVRT_BR"
            names = [single] if metas else []
        else:
            names = [lvrt_file_name_for_meta(meta) for meta in metas]
        fallback = ["LVRT_BR"] if continuous else ["LVRT"]
        result = finalize_plan(
            context,
            profile_rows,
            profile_metas=metas,
            file_names=names or fallback,
        )
        # finalize_plan always marks continuous; override for LVRT record mode.
        result["file_names"] = list(names or fallback)
        if context.get("analyzer_enabled") and metas:
            result["wt_continuous"] = continuous
            result["wt_rounds"] = 1 if continuous else max(1, len(result["file_names"]))
        else:
            result["wt_continuous"] = False
            result["wt_rounds"] = 0
        return result
    except (AttributeError, TypeError, ValueError, TimingProfileValidationError) as exc:
        return _error_result("LVRT 计划生成失败: %s" % exc, existing_commands)


# Integration branches have used both spellings.
build_thai_lvrt_plan = build_lvrt_plan


__all__ = [
    "append_lvrt_profile",
    "build_lvrt_plan",
    "build_thai_lvrt_plan",
    "lvrt_file_name_for_meta",
    "lvrt_grid_wait_01s",
    "pea_lvrt_template_profile",
    "phase_masked_voltages",
    "recommended_lvrt_split_names",
]
