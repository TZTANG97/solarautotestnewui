# -*- coding: utf-8 -*-
"""转换效率：交流源输出后，按电压点 × 功率百分比发电源曲线并录功率计。

指导书里的 5/10/20/25/30/50/75/100% 与静态 MPPT 的功率段相同，
但记录的是功率计效率，不是 MPPT 跟踪效率。
每个功率段单独一个文件，不把整次试验合成一份。
效率按这一段的积分计算：有 WP 用仪器积分增量，否则用功率乘采样间隔。
"""
from __future__ import annotations

from typing import Any, Dict, List

from utils.static_mppt_commands import PN_PERCENT_CHECKS, build_static_mppt_bluesight_plan

POWER_PERCENTS = tuple(pct for _name, pct in PN_PERCENT_CHECKS)
# 指导书从轻载走到满载。勾选表本身是 100% 在前，这里只改转换效率的执行顺序。
SOP_POWER_ORDER = (5.0, 10.0, 20.0, 25.0, 30.0, 50.0, 75.0, 100.0)
FILE_PREFIX = "ConvEff"
# CGC/GF035：ΔU = 最大 − 最小。五档从高到低，中间三档不手填。
CONV_VOLTAGE_BANDS = ("Vmax", "V70", "V50", "V30", "Vmin")
_CONV_LEVEL_KEY = {"Max": "Vmax", "U07": "V70", "U05": "V50", "U03": "V30", "Min": "Vmin"}


def estimate_conversion_duration(
    power_minutes,
    *,
    band_count: int = 5,
    segment_wait_s: float = 0.0,
) -> Dict[str, float]:
    """预计总时长按总工况算：每个勾选功率点都要在每个电压档各测一次。

    段与段之间的等待只加在相邻工况之间。第一段前面没有这段等待。
    """
    minutes = []
    for item in power_minutes or []:
        try:
            value = float(item)
        except (TypeError, ValueError):
            continue
        if value > 0:
            minutes.append(value)
    bands = max(0, int(band_count or 0))
    conditions = len(minutes) * bands
    measure_min = sum(minutes) * bands
    try:
        wait_s = max(0.0, float(segment_wait_s or 0.0))
    except (TypeError, ValueError):
        wait_s = 0.0
    wait_min = 0.0 if conditions <= 1 else (conditions - 1) * wait_s / 60.0
    return {
        "conditions": float(conditions),
        "power_count": float(len(minutes)),
        "band_count": float(bands),
        "measure_min": measure_min,
        "wait_min": wait_min,
        "total_min": measure_min + wait_min,
    }


def format_conversion_duration(estimate: Dict[str, float], segment_wait_s: float = 0.0) -> str:
    total = float(estimate.get("total_min") or 0.0)
    conditions = int(estimate.get("conditions") or 0)
    powers = int(estimate.get("power_count") or 0)
    bands = int(estimate.get("band_count") or 0)
    measure = float(estimate.get("measure_min") or 0.0)
    wait_min = float(estimate.get("wait_min") or 0.0)
    total_text = ("%g" % round(total, 1)) if abs(total - round(total)) > 0.05 else ("%.0f" % round(total))
    text = (
        "预计总时长 ≈ %s min（%.2f h）= 总工况 %d 个（勾选功率点 %d × 电压档 %d）"
        % (total_text, total / 60.0, conditions, powers, bands)
    )
    if wait_min > 0:
        text += "，测量 %.1f min，段间等待 %.1f min" % (measure, wait_min)
    text += "。功率和测量时间可在表里改。"
    return text


def retag_static_mppt_plan(plan: Dict[str, Any], prefix: str = FILE_PREFIX) -> Dict[str, Any]:
    """把静态 MPPT 计划里的存盘名换成转换效率，不改原计划。"""
    cloned = dict(plan)

    def _swap(name: Any) -> str:
        return str(name).replace("StaticMPPT", prefix)

    cloned["file_names"] = [_swap(name) for name in (plan.get("file_names") or [])]
    metas: List[Dict[str, Any]] = []
    for meta in plan.get("point_metas") or []:
        item = dict(meta)
        if item.get("file"):
            item["file"] = _swap(item["file"])
        metas.append(item)
    cloned["point_metas"] = metas
    return cloned


def _measure_after_first_curve(commands: List[Any]) -> List[Any]:
    """连续录的开始标记改到第一段功率曲线发出之后。

    静态计划把 ASYNC_START 放在曲线前面。转换效率若那样开测，
    自动量程和积分会落在启机 100% 上，5% 还没发出。
    """
    start = None
    for index, row in enumerate(commands):
        if row and len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START":
            start = index
            break
    if start is None:
        return commands
    end = None
    for index in range(start + 1, len(commands)):
        row = commands[index]
        if not row:
            continue
        # 同一功率点会先给每一路写曲线。中间夹着 SYST:MODE，不能在第一路 STC 处停下。
        if str(row[0]).startswith("DC"):
            end = index
            continue
        if end is not None:
            break
    if end is None:
        return commands
    marker = commands.pop(start)
    insert_at = end if start < end else end + 1
    commands.insert(insert_at, marker)
    return commands


def _prefix_file_name(name: str, prefix: str) -> str:
    """页面上的名字是前缀。ConvEff_Vmin_P5 配前缀 MyEff，得到 MyEff_Vmin_P5。"""
    stem = str(prefix or "").strip() or "ConvEff"
    body = str(name or "").strip()
    if body.startswith("ConvEff_"):
        body = body[len("ConvEff_"):]
    elif body in ("", "ConvEff"):
        body = ""
    if not body or body == stem:
        return stem
    return "%s_%s" % (stem, body)


def _settle_waits_do_not_start_a_file(commands: List[Any]) -> List[Any]:
    """功率段之间的等待留在 col9。只有带 CONV_SEG 的驻留占 col6，才会新开一个文件。"""
    for row in commands:
        if not row or len(row) < 7:
            continue
        if row[0] != "AC" or row[1] != "query":
            continue
        if str(row[2] or "").strip().upper() != "*IDN?":
            continue
        if str(row[3] or "").startswith("CONV_SEG|"):
            continue
        try:
            span = int(float(row[6]))
        except (TypeError, ValueError):
            continue
        while len(row) < 10:
            row.append("")
        if row[9] in ("", None):
            row[9] = span
        row[6] = ""
    return commands


def _max_segment_01s(commands: List[Any]) -> int:
    longest = 0
    for row in commands:
        if not row or not str(row[3] if len(row) > 3 else "").startswith("CONV_SEG|"):
            continue
        try:
            longest = max(longest, int(float(row[6] or 0)))
        except (TypeError, ValueError):
            continue
    return longest


def segment_gap_01s_from_ui(ui) -> int:
    """每段之间等待，单位 0.1 秒。0 表示功率一到就录。空着也是 0。"""
    panel = getattr(ui, "staticMpptPanel", None)
    widget = getattr(panel, "textEdit_ConvSegWait", None) if panel is not None else None
    if widget is None:
        widget = getattr(ui, "textEdit_ConvSegWait", None)
    if widget is None:
        return 0
    raw = widget.text() if hasattr(widget, "text") else widget.toPlainText()
    text = str(raw or "").strip()
    if not text:
        return 0
    seconds = float(text)
    if seconds < 0:
        raise ValueError("negative")
    return int(round(seconds * 10.0))


def conversion_voltage_points(vmin: float, vmax: float) -> List[Dict[str, Any]]:
    """五个电压档。只认最小和最大，中间三档按 ΔU 的 0.7、0.5、0.3 计算。"""
    from utils.en50530_static_mppt import LEVELS, level_vmp

    low = float(vmin)
    high = float(vmax)
    points: List[Dict[str, Any]] = []
    for key, label, ratio in LEVELS:
        points.append({
            "band": _CONV_LEVEL_KEY[key],
            "label": label,
            "vmp": level_vmp(low, high, ratio),
        })
    return points


def _widget_text(widget) -> str:
    if widget is None:
        return ""
    if hasattr(widget, "text"):
        return str(widget.text() or "").strip()
    try:
        return str(widget.toPlainText() or "").strip()
    except Exception:
        return ""


def _set_plain(widget, text: str) -> None:
    if widget is None:
        return
    if hasattr(widget, "setPlainText"):
        widget.blockSignals(True)
        widget.setPlainText(text)
        widget.blockSignals(False)
        return
    if hasattr(widget, "setText"):
        widget.blockSignals(True)
        widget.setText(text)
        widget.blockSignals(False)


def _ensure_plain(ui, name: str):
    widget = getattr(ui, name, None)
    if widget is not None:
        return widget
    from PyQt5 import QtWidgets

    host = getattr(ui, "stackedWidget", None)
    parent = host.window() if host is not None else None
    widget = QtWidgets.QTextEdit(parent)
    widget.setObjectName(name)
    widget.hide()
    setattr(ui, name, widget)
    return widget


def ensure_conversion_band_widgets(ui) -> None:
    """五档勾选。原有 Vmin/Vmax 保持用户勾选；新的三档缺了才补上并默认勾选。"""
    from PyQt5 import QtWidgets

    from utils.dc_channels import channel_numbers

    host = getattr(ui, "stackedWidget", None)
    parent = host.window() if host is not None else None
    for channel in channel_numbers():
        for band in CONV_VOLTAGE_BANDS:
            name = "checkBox_S1_DC%d_%s" % (channel, band)
            box = getattr(ui, name, None)
            if box is None:
                box = QtWidgets.QCheckBox(parent)
                box.setObjectName(name)
                box.setChecked(True)
                box.hide()
                setattr(ui, name, box)
            for suffix in ("Vmp", "Imp", "Voc", "Isc"):
                _ensure_plain(ui, "textEdit_BS_%s_%s" % (band, suffix))


def sync_conversion_curve_fields(ui) -> None:
    """按当前最小、最大和填充因子，把五档 IV 写进下发用的字段。"""
    from utils.bluesight_static_curve import endpoints_from_pmpp

    ensure_conversion_band_widgets(ui)
    panel = getattr(ui, "staticMpptPanel", None)
    if panel is not None and hasattr(panel, "pmpp_w"):
        pmpp_w = float(panel.pmpp_w())
        ff = float(panel.fill_factor())
    else:
        pmpp_w = float(_widget_text(getattr(ui, "textEdit_Static_pmpp_w", None)) or "0")
        ff = float(_widget_text(getattr(ui, "textEdit_Conv_FF", None)) or _widget_text(getattr(ui, "textEdit_BS_FF", None)) or "0.85")
    vmin = float(_widget_text(getattr(panel, "textEdit_Static_vmin", None) if panel is not None else None) or _widget_text(getattr(ui, "textEdit_Static_vmin", None)) or "0")
    vmax = float(_widget_text(getattr(panel, "textEdit_Static_vmax", None) if panel is not None else None) or _widget_text(getattr(ui, "textEdit_Static_vmax", None)) or "0")
    ff_box = getattr(ui, "textEdit_BS_FF", None)
    _set_plain(ff_box, "%g" % ff)
    for point in conversion_voltage_points(vmin, vmax):
        ends = endpoints_from_pmpp(point["vmp"], pmpp_w / 1000.0, ff)
        band = point["band"]
        _set_plain(_ensure_plain(ui, "textEdit_BS_%s_Vmp" % band), "%.16g" % ends["vmp"])
        _set_plain(_ensure_plain(ui, "textEdit_BS_%s_Imp" % band), "%.16g" % ends["imp"])
        _set_plain(_ensure_plain(ui, "textEdit_BS_%s_Voc" % band), "%.16g" % ends["voc"])
        _set_plain(_ensure_plain(ui, "textEdit_BS_%s_Isc" % band), "%.16g" % ends["isc"])


def build_conversion_efficiency_plan(ui, **kwargs) -> Dict[str, Any]:
    """功率从 5% 走到 100%。每个功率段单独录一个文件，两台仍写进这一个文件。"""
    from utils.wt_recording_mode import MODE_SPLIT

    try:
        sync_conversion_curve_fields(ui)
    except (TypeError, ValueError):
        return {"ok": False, "error": "最小/最大电压、Pmpp 或填充因子格式错误"}
    kwargs["voltage_bands"] = CONV_VOLTAGE_BANDS
    if "pn_order" not in kwargs:
        kwargs["pn_order"] = SOP_POWER_ORDER
    # 静态 MPPT 启机用额定 100%。转换效率要从 5% 轻载走起，不能先打满。
    kwargs["boot_at_first_point"] = True
    kwargs["segment_tag"] = True
    try:
        kwargs["segment_gap_01s"] = segment_gap_01s_from_ui(ui)
    except (TypeError, ValueError):
        return {"ok": False, "error": "每段之间等待时间格式错误"}
    # 不看功率计页上的连续录。转换效率按功率段分文件。
    kwargs["record_mode"] = MODE_SPLIT
    from utils.wt_pair_efficiency import merge_pair_into_config

    config = merge_pair_into_config(kwargs.get("wt_config_dict"), ui)
    from utils.wt_pair_efficiency import rate_mismatch, uses_one_meter, wiring_gap

    if uses_one_meter(ui):
        gap = wiring_gap(config.get("wt_pair") or {})
        if gap:
            return {"ok": False, "error": gap}
    else:
        mismatch = rate_mismatch(ui)
        if mismatch:
            return {"ok": False, "error": mismatch}
    kwargs["wt_config_dict"] = config
    plan = build_static_mppt_bluesight_plan(ui, **kwargs)
    plan = retag_static_mppt_plan(plan)
    commands = _measure_after_first_curve(list(plan.get("commands") or []))
    plan["commands"] = _settle_waits_do_not_start_a_file(commands)
    from utils.wt_pair_efficiency import apply_user_save_target, save_target_from_ui

    prefix = save_target_from_ui(ui).get("textEdit_FileNameList") or FILE_PREFIX
    names = [_prefix_file_name(name, prefix) for name in (plan.get("file_names") or [])]
    plan["file_names"] = names
    for meta in plan.get("point_metas") or []:
        if isinstance(meta, dict) and meta.get("file"):
            meta["file"] = _prefix_file_name(meta["file"], prefix)
    apply_user_save_target(plan["commands"], ui)
    if plan.get("ok") and names:
        from utils.wt_recording_mode import patch_last_upper_wt_config

        # 配置里先写下最长那段的停机时间。开测时每一段会改成自己的时长，避免短段还在录时下一段曲线已经发出。
        patch_last_upper_wt_config(
            plan["commands"],
            file_list_text=",".join(names),
            stop_time=stop_time_for_segment(_max_segment_01s(plan["commands"])),
        )
    return plan


# 测完这一段后再留几秒把最后几个点写完。必须短于录波收尾的 180 秒。
SEGMENT_STOP_MARGIN_SEC = 5


def apply_segment_stop(config, measure_01s) -> str:
    """这一段自己的停机时间。多留几秒收尾，下一段曲线不会混进这个文件。"""
    stop = stop_time_for_segment(measure_01s)
    if isinstance(config, dict):
        config["textEdit_StopTime"] = stop
    return stop


def stop_time_for_segment(measure_01s) -> str:
    """分开录：停机时间等于这一段的测量时长，再留几秒。不要加成整次试验。"""
    try:
        span_01s = int(measure_01s or 0)
    except (TypeError, ValueError):
        span_01s = 0
    stop_sec = max(20, int(round(span_01s / 10.0 + SEGMENT_STOP_MARGIN_SEC)))
    hours, rem = divmod(stop_sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return "%02d:%02d:%02d" % (hours, minutes, seconds)


def describe_startup_power(point_metas, rated_w=0.0) -> str:
    """告诉操作员第一下写的是轻载，不是额定功率。"""
    if not point_metas:
        return ""
    first = point_metas[0] or {}
    try:
        pct = float(first.get("pn_pct") or 0)
        watts = float(first.get("p_w") or 0)
        rated = float(rated_w or 0)
    except (TypeError, ValueError):
        return ""
    if pct <= 0:
        return ""
    # 启机曲线按勾选百分比，不按表里改过的那一格。说明跟第一下写入走。
    nominal = rated * pct / 100.0 if rated > 0 else watts
    if nominal <= 0:
        return ""
    text = "先从 %g%% 写起，这一档 %.3f kW" % (pct, nominal / 1000.0)
    if rated > 0 and watts > 0 and abs(watts - nominal) > 1.0:
        text += "（表里这一行是 %.3f kW，启机曲线仍按 %g%%）" % (watts / 1000.0, pct)
    elif rated > 0:
        text += "（额定 %.3f kW，100%% 那一点才写满额定）" % (rated / 1000.0)
    return text


def stop_time_for_measure(measure_01s) -> str:
    """按各功率点测量时长合计，再留 90 秒给启停。连续录才用这个。"""
    try:
        total_01s = int(measure_01s or 0)
    except (TypeError, ValueError):
        total_01s = 0
    stop_sec = max(20, int(round(total_01s / 10.0 + 90)))
    hours, rem = divmod(stop_sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return "%02d:%02d:%02d" % (hours, minutes, seconds)
