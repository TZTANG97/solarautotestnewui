# -*- coding: utf-8 -*-
"""四套测试应力 → 开测控件。

选中对应国家标准时，用应力表里的电压、频率、保持时间和功率点替换对话框，
未列入的重联点、扫段关掉。额定电压：CEI、MEA 按 230 V，PEA-2026 按 220 V。
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

STRESS_STANDARDS: Dict[str, Dict[str, str]] = {
    "it_cei016": {
        "id": "it_cei016",
        "label": "意大利 CEI 0-16:2024",
        "country": "IT",
        "normative": "CEI 0-16:2024",
        "note": "按 CEI 0-16 测试应力替换。额定电压 230 V。",
    },
    "it_cei021": {
        "id": "it_cei021",
        "label": "意大利 CEI 0-21:2024",
        "country": "IT",
        "normative": "CEI 0-21:2024",
        "note": "按 CEI 0-21 测试应力替换。额定电压 230 V。",
    },
    "th_pea2026": {
        "id": "th_pea2026",
        "label": "泰国 PEA-2026",
        "country": "TH",
        "normative": "PEA-2026",
        "note": "按泰国 PEA-2026 测试应力替换。额定电压 220 V。",
    },
    "th_mea230": {
        "id": "th_mea230",
        "label": "泰国 MEA 230V",
        "country": "TH",
        "normative": "MEA 230V",
        "note": "按 230 V MEA 数据单测试应力替换。额定电压 230 V。",
    },
}

_ALIASES = {
    "cei016": "it_cei016",
    "cei0_16": "it_cei016",
    "cei_0_16": "it_cei016",
    "it_cei0_16": "it_cei016",
    "cei021": "it_cei021",
    "cei0_21": "it_cei021",
    "cei_0_21": "it_cei021",
    "it_cei0_21": "it_cei021",
    "pea2026": "th_pea2026",
    "pea_2026": "th_pea2026",
    "th_pea": "th_pea2026",
    "mea230": "th_mea230",
    "mea_230": "th_mea230",
    "th_mea": "th_mea230",
}


def ensure_freq_ladder_list(widgets: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """已有频率台阶行就保留。空的时候用共用电压和旧频率串展开。"""
    import re

    out = dict(widgets or {})
    raw = out.get("FREQ_LADDER_LIST_JSON")
    if isinstance(raw, list) and any(str((row or {}).get("freq") or "").strip() for row in raw if isinstance(row, dict)):
        out["FREQ_LADDER_LIST_JSON"] = json.dumps(raw, ensure_ascii=False)
        return out
    if isinstance(raw, str) and raw.strip() and raw.strip() != "[]":
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, list) and parsed:
            return out
    shared_volt = str(out.get("textEdit_FrequencyLadder_VOLT") or "230").strip() or "230"
    shared_dwell = str(out.get("textEdit_FrequencyLadder_TIME") or "60").strip() or "60"
    shared_unit = str(out.get("comboBox_FrequencyLadder_TIME") or "秒").strip() or "秒"
    rows = []
    for tok in re.split(r"[,，\s]+", str(out.get("textEdit_FrequencyLadder") or "").strip()):
        parts = [part.strip() for part in tok.replace("Hz", "").replace("hz", "").split("@")]
        freq = parts[0] if parts else ""
        if not freq:
            continue
        dwell_s = parts[1] if len(parts) > 1 and parts[1] else None
        power = parts[2] if len(parts) > 2 and parts[2] else None
        rows.append(
            {
                "enabled": True,
                "volt": shared_volt,
                "freq": freq,
                "dwell": str(dwell_s if dwell_s is not None else shared_dwell),
                "unit": "秒" if dwell_s is not None else shared_unit,
                "power": "" if power is None else str(power),
            }
        )
    out["FREQ_LADDER_LIST_JSON"] = json.dumps(rows, ensure_ascii=False)
    return out


def _ac(freq: str = "50", phase: str = "三相") -> Dict[str, Any]:
    return {
        "comboBox_S1_AC_2": phase,
        "textEdit_S1_AC_FR": freq,
    }


def _rated_volts(volt: str) -> Dict[str, str]:
    return {
        "textEdit_S1_AC_VOLT": volt,
        "textEdit_S1_AC_VOLT_2": volt,
        "textEdit_S1_AC_VOLT_3": volt,
    }


_HARM_POINT_FIELDS = (
    ("checkBox_S3", "textEdit_S1_DC1_PF_2"),
    ("checkBox_S3_2", "textEdit_S1_DC1_PF_3"),
    ("checkBox_S3_3", "textEdit_S1_DC1_PF_4"),
    ("checkBox_S3_4", "textEdit_S1_DC1_PF_5"),
    ("checkBox_S3_5", "textEdit_S1_DC1_PF_6"),
    ("checkBox_S3_10", "textEdit_S1_DC1_PF_10"),
    ("checkBox_S3_6", "textEdit_S1_DC1_PF_9"),
    ("checkBox_S3_7", "textEdit_S1_DC1_PF_7"),
    ("checkBox_S3_9", "textEdit_S1_DC1_PF_11"),
    ("checkBox_S3_8", "textEdit_S1_DC1_PF_8"),
    ("checkBox_S3_11", "textEdit_S1_DC1_PF_12"),
)

_DC_POINT_FIELDS = (
    ("checkBox_S3", "textEdit_S3_DC_PF"),
    ("checkBox_S4", "textEdit_S4_DC_PF"),
    ("checkBox_S5", "textEdit_S5_DC_PF"),
    ("checkBox_S6", "textEdit_S6_DC_PF"),
)

_FIXEDPF_POINT_FIELDS = (
    ("checkBox_S4", "textEdit_S1_DC1_PF_4"),
    ("checkBox_S5", "textEdit_S1_DC1_PF_5"),
    ("checkBox_S6", "textEdit_S1_DC1_PF_6"),
    ("checkBox_S7", "textEdit_S1_DC1_PF_7"),
    ("checkBox_S8", "textEdit_S1_DC1_PF_8"),
)


def _points(fields, pcts) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    values = [str(x) for x in pcts]
    for i, (cb, pf) in enumerate(fields):
        if i < len(values):
            out[cb] = True
            out[pf] = values[i]
        else:
            out[cb] = False
    return out


def _base(volt: str, *, phase: str = "三相") -> Dict[str, Any]:
    out = _ac("50", phase)
    out.update(_rated_volts(volt))
    return out


def _harmonic_pack(volt: str, pcts, *, dwell: str = "", order: int = 40) -> Dict[str, Any]:
    out = _base(volt)
    out.update(_points(_HARM_POINT_FIELDS, pcts))
    out["checkBox_DEW_HarmonicEnabled"] = True
    out["spinBox_DEW_MaxHarmonicOrder"] = order
    out["spinBox_DEW_THDOrder"] = order
    out["_harmonicThdLimit"] = "5"
    if dwell:
        out["textEdit_S3_TIME_2"] = dwell
    return out


def _dc_pack(volt: str, pcts, *, dwell_min: str = "") -> Dict[str, Any]:
    out = _base(volt)
    out.update(_points(_DC_POINT_FIELDS, pcts))
    out["_dccomponentIdcLimitPct"] = "0.5"
    if dwell_min:
        out["textEdit_S3_TIME_2"] = dwell_min
    return out


def _flicker_pack(
    volt: str,
    *,
    pst: str = "",
    plt: str = "",
    short_min: str = "",
    long_min: str = "",
    pst_limit: str = "1.0",
    plt_limit: str = "0.65",
) -> Dict[str, Any]:
    out = _base(volt)
    out["comboBox_DEW_WeightingType"] = "230V / 50Hz"
    out["textEdit_DEW_NominalVoltage"] = volt
    out["checkBox_DEW_FlickerStandard"] = True
    out["_flickerPstLimit"] = pst_limit
    out["_flickerPltLimit"] = plt_limit
    if short_min:
        out["textEdit_DEW_ShortFlickerTime"] = short_min
        out["textEdit_S2_TIME"] = short_min
        out["comboBox_S2_TIME"] = "分钟"
        out["textEdit_DEW_S2_TIME"] = short_min
        out["comboBox_DEW_S2_TIME"] = "分钟"
    if long_min:
        out["textEdit_DEW_LongFlickerTime"] = long_min
    if pst:
        out["_flickerPstLimit"] = pst
    if plt:
        out["_flickerPltLimit"] = plt
    return out


def _ladder_pack(volt: str, ladder: str, dwell: str, prefix: str) -> Dict[str, Any]:
    out = _base(volt)
    out["textEdit_PowerLadder"] = ladder
    out["_%sLadder" % prefix] = ladder
    if dwell:
        out["textEdit_S3_TIME_2"] = dwell
        out["_%sDwell" % prefix] = dwell
    return out


def _freq_ladder(volt: str, f_list: str, dwell: str, prefix: str) -> Dict[str, Any]:
    out = _base(volt)
    out["checkBox_S3"] = True
    out["textEdit_FrequencyLadder_VOLT"] = volt
    out["textEdit_FrequencyLadder"] = f_list
    out["_%sFList" % prefix] = f_list
    if dwell:
        out["textEdit_FrequencyLadder_TIME"] = dwell
        out["comboBox_FrequencyLadder_TIME"] = "秒"
        out["_%sDwellSec" % prefix] = dwell
    return ensure_freq_ladder_list(out)


def _cei_lvrt_rows() -> List[tuple]:
    rows: List[tuple] = []
    faults = (
        ("三相", True, True, True),
        ("两相", True, True, False),
    )
    levels = ((0.10, 0.20), (0.25, 0.40), (0.50, 0.85), (0.75, 1.30))
    ovrt = ((1.15, 60.0), (1.20, 0.50), (1.25, 0.10))
    for name, l1, l2, l3 in faults:
        for power in (100, 20):
            for pu, dwell in levels:
                rows.append((pu, dwell, "%s %d%% %.2f p.u." % (name, power, pu), l1, l2, l3, power))
            for pu, dwell in ovrt:
                rows.append((pu, dwell, "%s %d%% %.2f p.u." % (name, power, pu), l1, l2, l3, power))
    return rows


def _phasejump_pack(volt: str) -> Dict[str, Any]:
    out = _base(volt)
    rows = []
    for deg in (90, 180):
        rows.append(
            {
                "enabled": True,
                "label": "相角 +%d°" % deg,
                "t_pre": 1,
                "t_pre_unit": "秒",
                "t_dwell": 1,
                "t_dwell_unit": "秒",
                "t_post": 2,
                "t_post_unit": "秒",
                "phase_deg": deg,
                "repeats": 1,
            }
        )
    out["TIMING_PROFILE_JSON"] = json.dumps(rows, ensure_ascii=False)
    out["_phasejumpDeg"] = "90"
    out["_phasejumpDwell"] = "1"
    return out


def _reconnect(points: List[Optional[tuple]], *, freq: str = "50", phase: str = "三相") -> Dict[str, Any]:
    """重联点不限个数。(电压, 频率, 采集秒) 或再加说明。前五个同步到旧页面。"""
    rows: List[Dict[str, Any]] = []
    for item in points:
        if not item:
            continue
        volt, hz, sec = item[0], item[1], item[2]
        note = item[3] if len(item) > 3 else ""
        rows.append(
            {
                "enabled": True,
                "note": str(note or ""),
                "volt": str(volt),
                "freq": str(hz),
                "dwell": str(sec),
                "unit": "秒",
            }
        )
    out = _ac(freq, phase)
    out["RECONNECT_POINT_LIST_JSON"] = json.dumps(rows, ensure_ascii=False)
    for idx in range(5):
        sn = idx + 3
        if idx >= len(rows):
            out[f"checkBox_S{sn}"] = False
            continue
        row = rows[idx]
        out[f"checkBox_S{sn}"] = True
        out[f"textEdit_S{sn}_AC_VOLT"] = row["volt"]
        out[f"textEdit_S{sn}_AC_FR"] = row["freq"]
        out[f"textEdit_S{sn}_TIME"] = row["dwell"]
        out[f"comboBox_S{sn}_TIME"] = "秒"
    out["_reconnectPointCount"] = str(len(rows))
    out["_reconnectObserveSec"] = rows[0]["dwell"] if rows else ""
    return out


# 段间回到额定后再并网的等待。每点驻留写在扫描行上，不能拿跳闸时限填这里。
_OVUF_GRID_WAIT = "5"


def _span_step(start: str, end: str) -> str:
    try:
        delta = abs(float(end) - float(start))
    except (TypeError, ValueError):
        return "0"
    if delta == 0:
        return "0"
    text = ("%g" % delta).rstrip("0").rstrip(".") if "." in "%g" % delta else "%g" % delta
    return text or "0"


def _scan_row(kind: str, start: str, end: str, dwell: str, rated_v: str, rated_f: str) -> Dict[str, Any]:
    """一行扫描。保护档起止都写施加值，步长为 0，只停这一点。另一轴停在额定。"""
    if kind == "F":
        return {
            "enabled": True,
            "kind": "F",
            "volt_start": rated_v,
            "volt_end": rated_v,
            "freq_start": str(start),
            "freq_end": str(end),
            "step": _span_step(start, end),
            "value": str(end),
            "l1": True,
            "l2": True,
            "l3": True,
            "dwell": str(dwell),
            "unit": "秒",
        }
    return {
        "enabled": True,
        "kind": "V",
        "volt_start": str(start),
        "volt_end": str(end),
        "freq_start": rated_f,
        "freq_end": rated_f,
        "step": _span_step(start, end),
        "value": str(end),
        "l1": True,
        "l2": True,
        "l3": True,
        "dwell": str(dwell),
        "unit": "秒",
    }


def _mirror_seg(out: Dict[str, Any], sn: int, row: Optional[Dict[str, Any]], *, rated_v: str, rated_f: str) -> None:
    """S3 过压、S4 欠压、S5 过频、S6 欠频。没行就关掉，避免旧标准的终点留在这个槽。"""
    if not row:
        out[f"checkBox_S{sn}"] = False
        out[f"textEdit_S{sn}_AC_VOLT_Start"] = rated_v
        out[f"textEdit_S{sn}_AC_VOLT_End"] = rated_v
        out[f"textEdit_S{sn}_AC_FR_Start"] = rated_f
        out[f"textEdit_S{sn}_AC_FR_End"] = rated_f
        out[f"textEdit_S{sn}_Step_Size"] = "0"
        out[f"textEdit_S{sn}_TIME"] = ""
        out[f"comboBox_S{sn}_TIME"] = "秒"
        return
    out[f"checkBox_S{sn}"] = True
    out[f"textEdit_S{sn}_AC_VOLT_Start"] = row["volt_start"]
    out[f"textEdit_S{sn}_AC_VOLT_End"] = row["volt_end"]
    out[f"textEdit_S{sn}_AC_FR_Start"] = row["freq_start"]
    out[f"textEdit_S{sn}_AC_FR_End"] = row["freq_end"]
    out[f"textEdit_S{sn}_Step_Size"] = row["step"]
    out[f"textEdit_S{sn}_TIME"] = row["dwell"]
    out[f"comboBox_S{sn}_TIME"] = "秒"


# 应力表写「L1、L2、L3 逐相，再三相一起」。未勾选的相保持步骤①额定。
_EACH_THEN_ALL = (
    (True, False, False),
    (False, True, False),
    (False, False, True),
    (True, True, True),
)


def _expand_levels(
    kind: str,
    levels: Optional[List[tuple]],
    rated_v: str,
    rated_f: str,
    phases: tuple,
    repeats: int,
    *,
    phase_outer: bool,
) -> List[Dict[str, Any]]:
    """按应力表顺序展开。phase_outer 时先做完一相的各档，再换下一相。"""
    items = list(levels or [])
    if repeats < 1:
        repeats = 1

    def one(end: str, dwell: str, phase: tuple) -> Dict[str, Any]:
        row = _scan_row(kind, end, end, dwell, rated_v, rated_f)
        row["l1"], row["l2"], row["l3"] = phase
        return row

    rows: List[Dict[str, Any]] = []
    if phase_outer:
        for phase in phases:
            for end, dwell in items:
                for _ in range(repeats):
                    rows.append(one(end, dwell, phase))
    else:
        for end, dwell in items:
            for phase in phases:
                for _ in range(repeats):
                    rows.append(one(end, dwell, phase))
    return rows


def _ovuf_pack(
    *,
    rated_v: str,
    rated_f: str = "50",
    over_v: Optional[List[tuple]] = None,
    under_v: Optional[List[tuple]] = None,
    over_f: Optional[List[tuple]] = None,
    under_f: Optional[List[tuple]] = None,
    mask: str,
    voltage_phases: tuple = ((True, True, True),),
    voltage_repeats: int = 1,
    freq_repeats: int = 1,
    phase_outer: bool = False,
) -> Dict[str, Any]:
    """过压进 S3，欠压进 S4，过频进 S5，欠频进 S6。多档、分相和重复都写在扫描表里。"""
    groups = {
        3: _expand_levels("V", over_v, rated_v, rated_f, voltage_phases, voltage_repeats, phase_outer=phase_outer),
        4: _expand_levels("V", under_v, rated_v, rated_f, voltage_phases, voltage_repeats, phase_outer=phase_outer),
        5: _expand_levels("F", over_f, rated_v, rated_f, ((True, True, True),), freq_repeats, phase_outer=False),
        6: _expand_levels("F", under_f, rated_v, rated_f, ((True, True, True),), freq_repeats, phase_outer=False),
    }
    out = _ac(rated_f)
    out["textEdit_S1_AC_VOLT"] = rated_v
    for sn in (3, 4, 5, 6):
        _mirror_seg(out, sn, groups[sn][0] if groups[sn] else None, rated_v=rated_v, rated_f=rated_f)
    for sn in (7, 8):
        _mirror_seg(out, sn, None, rated_v=rated_v, rated_f=rated_f)
    out["OVUF_SCAN_LIST_JSON"] = {str(sn): groups[sn] for sn in (3, 4, 5, 6)}
    out["textEdit_ovuf_grid_wait"] = _OVUF_GRID_WAIT
    out["comboBox_ovuf_grid_wait"] = "秒"
    out["_ovufDwellSec"] = _OVUF_GRID_WAIT
    out["_ovufScanMask"] = mask
    return out


def _lvrt_rows(rows: List[tuple]) -> str:
    payload = []
    for item in rows:
        pu, dwell, label = item[0], item[1], item[2]
        l1 = item[3] if len(item) > 3 else True
        l2 = item[4] if len(item) > 4 else True
        l3 = item[5] if len(item) > 5 else True
        power = item[6] if len(item) > 6 else 100
        payload.append(
            {
                "enabled": True,
                "label": label,
                "t_pre": 1,
                "t_pre_unit": "秒",
                "t_dwell": dwell,
                "t_dwell_unit": "秒",
                "t_post": 3,
                "t_post_unit": "秒",
                "u_pu": pu,
                "l1": bool(l1),
                "l2": bool(l2),
                "l3": bool(l3),
                "p_pct": power,
                "repeats": 1,
            }
        )
    return json.dumps(payload, ensure_ascii=False)


def _pea_lvrt_matrix() -> List[tuple]:
    faults = (
        ("三相", True, True, True),
        ("相间 L1-L2", True, True, False),
        ("相间 L2-L3", False, True, True),
        ("相间 L3-L1", True, False, True),
        ("单相对地 L1", True, False, False),
        ("单相对地 L2", False, True, False),
        ("单相对地 L3", False, False, True),
    )
    levels = (
        (0.9, 120),
        (0.85, 10),
        (0.8, 10),
        (0.75, 2.4),
        (0.5, 1.6),
        (0.25, 0.9),
        (0.0, 0.15),
        (1.15, 10),
        (1.2, 10),
    )
    rows: List[tuple] = []
    for name, l1, l2, l3 in faults:
        for power in (100, 30, 10):
            for pu, dwell in levels:
                rows.append(
                    (pu, dwell, "%s %d%% %.2f p.u." % (name, power, pu), l1, l2, l3, power)
                )
    return rows


def _mea_reconnect_points() -> List[tuple]:
    """4.3.7：六个保护点各走步骤 c、d、g。重连时间按不少于 2 分钟。"""
    rated_v, rated_f = "230", "50"
    observe, twice = "120", "240"
    specs = (
        ("欠频", "230", "46.9", "uf"),
        ("过频", "230", "52.1", "of"),
        ("欠压二档", "115", "50", "uv"),
        ("欠压一档", "200", "50", "uv"),
        ("过压一档", "240", "50", "ov"),
        ("过压二档", "311", "50", "ov"),
    )

    def _outside(kind: str) -> tuple:
        if kind == "uv":
            return "218.5", "50"
        if kind == "ov":
            return "241.5", "50"
        if kind == "uf":
            return "230", "47.5"
        return "230", "52.5"

    rows: List[tuple] = []
    for name, volt, hz, kind in specs:
        out_v, out_f = _outside(kind)
        rows.extend(
            [
                (volt, hz, "5", "步骤c %s：保护值 5 秒" % name),
                (
                    volt,
                    hz,
                    twice,
                    "步骤c %s：两倍精度外默认仍停保护值，240 秒不得并网；现场精度不同就改这一格" % name,
                ),
                (volt, hz, "5", "步骤d %s：保护值 5 秒" % name),
                (rated_v, rated_f, observe, "步骤d %s：回额定，从这里起算，重连不少于 2 分钟" % name),
                (volt, hz, "10", "步骤g %s：保护值 10 秒（按中文）" % name),
                (rated_v, rated_f, "5", "步骤g %s：回额定 5 秒" % name),
                (
                    out_v,
                    out_f,
                    observe,
                    "步骤g %s：正常工作外 5%%，维持整个重连时间。表头减 5 秒和英文跳闸时限不写进这一格" % name,
                ),
                (rated_v, rated_f, observe, "步骤g %s：最后回额定，定时器重新计" % name),
            ]
        )
    return rows


def _build() -> Dict[str, Dict[str, Dict[str, Any]]]:
    cei016_reconn = _reconnect(
        [
            ("204.7", "50", "30", "电压过低，不得并网"),
            ("255.3", "50", "30", "电压过高，不得并网"),
            ("230", "50", "360", "电压启动，30秒后才允许并网"),
            ("230", "50", "600", "电压故障恢复，300秒后才允许并网"),
            ("230", "49.88", "30", "频率过低，不得并网"),
            ("230", "50.12", "30", "频率过高，不得并网"),
            ("230", "50", "360", "频率启动，30秒后才允许并网"),
            ("230", "50", "600", "频率故障恢复，300秒后才允许并网"),
        ]
    )
    cei016_reconn.update(_rated_volts("230"))
    cei021_reconn = _reconnect(
        [
            ("230", "50", "360"),
            ("230", "50", "600"),
            None,
            None,
            None,
        ]
    )
    cei021_reconn.update(_rated_volts("230"))
    # 先跳闸再恢复：欠压 176 V 后回到 209 V，过压 264 V 后回到 231 V。孤岛要手动合闸，不写进这五个点。
    pea_reconn = _reconnect(
        [
            ("176", "50", "2"),
            ("209", "50", "300"),
            ("264", "50", "0.5"),
            ("231", "50", "300"),
            None,
        ]
    )
    pea_reconn.update(_rated_volts("220"))
    mea_reconn = _reconnect(_mea_reconnect_points())
    mea_reconn.update(_rated_volts("230"))

    # CEI 0-21：过压 1.15Un/200ms；欠压 0.85Un/1500ms 与 0.15Un/200ms；
    # 过频 51.50 与 50.20；欠频 47.50 与 49.80。时限 100ms 的档每点驻留 0.1 秒。
    ovuf_021 = _ovuf_pack(
        rated_v="230",
        over_v=[("264.5", "0.2")],
        under_v=[("195.5", "1.5"), ("34.5", "0.2")],
        over_f=[("51.5", "0.1"), ("50.2", "0.1")],
        under_f=[("47.5", "0.1"), ("49.8", "0.1")],
        mask="ov+uv+of+uf",
    )
    # PEA 过欠压只有电压档，没有频率保护。两档过压进 S3，三档欠压进 S4。
    # PEA：每一相做完该侧各档，再换下一相，最后三相一起。连续运行的 1.0 Un 不是跳闸档。
    ovuf_pea = _ovuf_pack(
        rated_v="220",
        over_v=[("264", "0.5"), ("286", "0.16")],
        under_v=[("176", "2"), ("110", "2"), ("88", "0.3")],
        mask="ov+uv",
        voltage_phases=_EACH_THEN_ALL,
        phase_outer=True,
    )
    # MEA：每一档先 L1、L2、L3，再三相一起，每格 5 次。频率整机改，各 5 次。
    ovuf_mea = _ovuf_pack(
        rated_v="230",
        over_v=[("241", "2"), ("312", "0.05")],
        under_v=[("199", "2"), ("114", "0.1")],
        over_f=[("52.1", "0.1")],
        under_f=[("46.9", "0.1")],
        mask="ov+uv+of+uf",
        voltage_phases=_EACH_THEN_ALL,
        voltage_repeats=5,
        freq_repeats=5,
    )

    harmonic = _harmonic_pack("230", ["5", "10", "20", "30", "40", "50", "60", "70", "80", "90", "100"], dwell="60")
    harmonic_pea = _harmonic_pack("220", ["33", "66", "100"])
    harmonic_mea = _harmonic_pack("230", ["33", "66", "100"], dwell="60")
    harmonic_021 = _harmonic_pack("230", ["33", "66", "100"])

    qcap = _ladder_pack("230", "0,10,20,30,40,50,60,70,80,90,100", "60", "reactiveqcap")
    qcap_021 = _ladder_pack("230", "100,90,80,70,60,50,40,30,20,10,0", "180", "reactiveqcap")

    active = _ladder_pack("220", "100,90,80,70,60,50,40,30,20,10", "60", "activep")
    active["textEdit_DcPowerPct"] = "100"
    active_016 = _ladder_pack("230", "100,90,80,70,60,50,40,30,20,10", "120", "activep")
    active_016["textEdit_DcPowerPct"] = "100"
    active_021 = _ladder_pack("230", "100,90,80,70,60,50,40,30,20,10", "60", "activep")
    active_021["textEdit_DcPowerPct"] = "100"

    vad = _base("230")
    vad["textEdit_VoltageLadder_guoya"] = "230-253@300"
    vad["textEdit_VoltageLadder_qianya"] = "230-195.5@300"
    vad["_vadDwell"] = "300"
    vad["_vadOfHz"] = "51.5"
    vad["_vadUfHz"] = "47.5"
    vad_021 = _base("230")
    vad_021["textEdit_VoltageLadder_guoya"] = "230-253@300"
    vad_021["textEdit_VoltageLadder_qianya"] = "230-195.5@300"
    vad_021["_vadDwell"] = "300"

    fadapt = _base("230")
    fadapt.update(
        {
            "textEdit_S3_freq_start_guopin": "50",
            "textEdit_S3_freq_end_guopin": "51.5",
            "textEdit_S3_test_duration_guopin": "300",
            "textEdit_S12_freq_start_qianpin": "50",
            "textEdit_S12_freq_end_qianpin": "47.5",
            "textEdit_S12_test_duration_qianpin": "300",
            "_freqadaptOfEnd": "51.5",
            "_freqadaptUfEnd": "47.5",
            "_freqadaptDwell": "300",
        }
    )
    fadapt_pea = _base("220")
    fadapt_pea.update(
        {
            "textEdit_S3_freq_start_guopin": "50",
            "textEdit_S3_freq_end_guopin": "52",
            "textEdit_S3_test_duration_guopin": "10",
            "textEdit_S12_freq_start_qianpin": "50",
            "textEdit_S12_freq_end_qianpin": "47",
            "textEdit_S12_test_duration_qianpin": "10",
            "_freqadaptOfEnd": "52",
            "_freqadaptUfEnd": "47",
            "_freqadaptDwell": "10",
        }
    )
    fadapt_021 = _base("230")
    fadapt_021.update(
        {
            "textEdit_S3_freq_start_guopin": "50",
            "textEdit_S3_freq_end_guopin": "51.5",
            "textEdit_S3_test_duration_guopin": "300",
            "textEdit_S12_freq_start_qianpin": "50",
            "textEdit_S12_freq_end_qianpin": "50",
            "textEdit_S12_test_duration_qianpin": "300",
            "_freqadaptOfEnd": "51.5",
            "_freqadaptUfEnd": "50",
            "_freqadaptDwell": "300",
        }
    )

    guopin = _ac()
    guopin.update(_rated_volts("220"))
    guopin.update(
        {
            "checkBox_S3": True,
            "textEdit_FrequencyLadder_VOLT": "220",
            "textEdit_FrequencyLadder": "50@5@100,50.3@120@100,50@5@100,50.9@120@100,50@5@100,51.3@120@100,50@5@100,52@10@100",
            "textEdit_FrequencyLadder_TIME": "120",
            "comboBox_FrequencyLadder_TIME": "秒",
            "_guopinDwellSec": "120",
            "_guopinFList": "50@5@100,50.3@120@100,50@5@100,50.9@120@100,50@5@100,51.3@120@100,50@5@100,52@10@100",
        }
    )
    qianpin = _ac()
    qianpin.update(_rated_volts("220"))
    qianpin.update(
        {
            "checkBox_S3": True,
            "textEdit_FrequencyLadder_VOLT": "220",
            "textEdit_FrequencyLadder": "50@5@100,49.7@120@100,50@5@10,49.1@120@10,50@5@10,48.7@120@10,50@5@10,47.9@120@10,50@5@10,47@10@10",
            "textEdit_FrequencyLadder_TIME": "120",
            "comboBox_FrequencyLadder_TIME": "秒",
            "_qianpinDwellSec": "120",
            "_qianpinFList": "50@5@100,49.7@120@100,50@5@10,49.1@120@10,50@5@10,48.7@120@10,50@5@10,47.9@120@10,50@5@10,47@10@10",
        }
    )
    guopin = ensure_freq_ladder_list(guopin)
    qianpin = ensure_freq_ladder_list(qianpin)

    lvrt = _base("220")
    lvrt["TIMING_PROFILE_JSON"] = _lvrt_rows(_pea_lvrt_matrix())
    lvrt["_lvrtUPu"] = "0.9"
    lvrt["_lvrtDwell"] = "120"
    lvrt["textEdit_lvrt_grid_wait"] = "5"
    lvrt["comboBox_lvrt_grid_wait"] = "秒"
    lvrt_cei = _base("230")
    lvrt_cei["TIMING_PROFILE_JSON"] = _lvrt_rows(_cei_lvrt_rows())
    lvrt_cei["_lvrtUPu"] = "0.1"
    lvrt_cei["_lvrtDwell"] = "0.2"
    lvrt_cei["textEdit_lvrt_grid_wait"] = "5"
    lvrt_cei["comboBox_lvrt_grid_wait"] = "秒"

    flicker_pea = _flicker_pack("220", pst_limit="1.00", plt_limit="0.65")
    flicker_mea = _flicker_pack("230", short_min="10", long_min="120")
    flicker_016 = _flicker_pack("230", short_min="10", long_min="120")
    flicker_021 = _flicker_pack("230")

    dc_pea = _dc_pack("220", ["100", "66", "33"], dwell_min="5")
    dc_mea = _dc_pack("230", ["100", "66", "33"], dwell_min="5")
    dc_021 = _dc_pack("230", ["100", "66", "33"])

    reactiveqin = _ladder_pack("220", "10,20,30,40,50,60,70,80,90,100", "60", "reactiveqin")
    reactiveqin["textEdit_QLadder"] = "-100,100"
    reactiveqin["_reactiveqinQLadder"] = "-100,100"

    fixedpf = _base("220")
    fixedpf.update(_points(_FIXEDPF_POINT_FIELDS, ["100", "90", "80", "70", "60"]))
    fixedpf["_fixedpfLadder"] = "100,90,80,70,60,50,40,30,20,10"
    fixedpf["_fixedpfPfSet"] = "0.90lag,0.90lead,1.0"
    fixedpf["_fixedpfMinCos"] = "0.90"

    staticqu_pea = _base("220")
    staticqu_pea["textEdit_PowerLadder"] = "100,20,66"
    staticqu_pea["_staticquLadder"] = "100,20,66"
    pea_qu = "100,104,106,107.5,109,110,100,96,94,92.5,91,90"
    staticqu_pea["textEdit_VoltageLadder"] = pea_qu
    staticqu_pea["_staticquVoltLadder"] = pea_qu
    staticqu_016 = _base("230")
    staticqu_016["textEdit_PowerLadder"] = "100,30,10,5"
    staticqu_016["_staticquLadder"] = "100,30,10,5"
    staticqu_016["textEdit_S3_TIME_2"] = "60"
    staticqu_016["_staticquDwell"] = "60"
    qu_016 = "107,109,110,110,100"
    staticqu_016["textEdit_VoltageLadder"] = qu_016
    staticqu_016["_staticquVoltLadder"] = qu_016
    staticqu_016["textEdit_VoltageLadder_TIME"] = "1"
    staticqu_016["comboBox_VoltageLadder_TIME"] = "分钟"
    staticqu_021 = _base("230")
    staticqu_021["textEdit_PowerLadder"] = "100,30,10,5"
    staticqu_021["_staticquLadder"] = "100,30,10,5"
    qu_021 = "107,109,110,93,91,90"
    staticqu_021["textEdit_VoltageLadder"] = qu_021
    staticqu_021["_staticquVoltLadder"] = qu_021

    testpu = _base("220")
    testpu["textEdit_PowerLadder"] = "100"
    testpu["_testpuLadder"] = "100"
    testpu["textEdit_VoltageLadder"] = "1.0,1.04,1.06,1.075,1.09,1.1"
    testpu["_testpuVoltLadder"] = testpu["textEdit_VoltageLadder"]

    volt_016 = _base("230")
    volt_016.update(
        {
            "comboBox_S3_TIME": "分钟",
            "textEdit_S3_TIME": "10",
            "textEdit_S3_AC_VOLT": "257.6",
            "textEdit_S3_AC_VOLT_2": "257.6",
            "textEdit_S3_AC_VOLT_3": "257.6",
            "comboBox_S4_TIME": "分钟",
            "textEdit_S4_TIME": "1",
            "textEdit_S4_AC_VOLT": "248.4",
            "textEdit_S4_AC_VOLT_2": "248.4",
            "textEdit_S4_AC_VOLT_3": "248.4",
            "_voltprotectAvgMin": "10",
            "_voltprotectOvVolt": "257.6",
            "_voltprotectNominalV": "230",
            "_voltprotectBaseVolt": "248.4",
        }
    )
    volt_021 = _base("230")
    volt_021.update(
        {
            "comboBox_S3_TIME": "分钟",
            "textEdit_S3_TIME": "10",
            "textEdit_S3_AC_VOLT": "257.6",
            "textEdit_S3_AC_VOLT_2": "257.6",
            "textEdit_S3_AC_VOLT_3": "257.6",
            "comboBox_S4_TIME": "分钟",
            "textEdit_S4_TIME": "10",
            "textEdit_S4_AC_VOLT": "230",
            "textEdit_S4_AC_VOLT_2": "230",
            "textEdit_S4_AC_VOLT_3": "230",
            "_voltprotectAvgMin": "10",
            "_voltprotectOvVolt": "257.6",
            "_voltprotectNominalV": "230",
        }
    )

    guopin_016 = _freq_ladder(
        "230",
        "47.51@60@100,50.2@60@100,50.4@60@100,50.6@60@100,51.49@300@100,50.11@60@100,50@900@100",
        "60",
        "guopin",
    )
    guopin_021 = _freq_ladder(
        "230",
        "47.51@60@100,50.15@60@100,50.2@60@100,50.4@60@100,50.6@60@100,51.49@60@100,50.11@60@100,50@60@100",
        "60",
        "guopin",
    )
    qianpin_016 = _freq_ladder(
        "230",
        "51.49@60@50,49.85@60@50,49.6@60@50,49.4@60@50,49.11@60@50,49.89@60@50,50@600@50",
        "60",
        "qianpin",
    )
    qianpin_021 = _freq_ladder(
        "230",
        "50,49.5,49,48.5,48,47.5",
        "",
        "qianpin",
    )

    fixedq_016 = _ladder_pack("230", "50", "180", "fixedq")
    fixedq_016["textEdit_QLadder"] = "-43.6,0,43.6"
    fixedq_016["_fixedqQLadder"] = "-43.6,0,43.6"
    fixedq_021 = _ladder_pack("230", "50", "180", "fixedq")
    fixedq_021["textEdit_QLadder"] = "-48.43,0,48.43"
    fixedq_021["_fixedqQLadder"] = "-48.43,0,48.43"

    qacc_016 = _ladder_pack("230", "50,100", "15", "reactiveqacc")
    qacc_016["textEdit_QLadder"] = "0,-100,100,0"
    qacc_016["_reactiveqaccQLadder"] = "0,-100,100,0"
    qacc_021 = _ladder_pack("230", "100,50", "", "reactiveqacc")
    qacc_021["textEdit_QLadder"] = "0,-100,100,0"
    qacc_021["_reactiveqaccQLadder"] = "0,-100,100,0"

    cos_016 = _ladder_pack("230", "20,30,40,50,60,70,80,90,100", "60", "staticcosphi")
    cos_016["textEdit_S3_DC_PF"] = "1.0"
    cos_016["_staticcosphiPfSet"] = "1.0,0.98,0.96,0.94,0.92,0.90"
    cos_016["_staticcosphiVolt"] = "239.2,243.8,230"
    cos_021 = _ladder_pack("230", "20,30,40,50,60,70,80,90,100", "10", "staticcosphi")
    cos_021["textEdit_S3_DC_PF"] = "1.0"
    cos_021["_staticcosphiPfSet"] = "1.0,0.98,0.96,0.94,0.92,0.90"
    cos_021["_staticcosphiVolt"] = "239.2,243.8,227.7"

    rocof_021 = _base("230")
    rocof_021.update(
        {
            "textEdit_S3_freq_start_rocof": "47.55",
            "textEdit_S3_freq_end_rocof": "51.45",
            "textEdit_S3_rocof_hz_s_rocof": "2.5",
            "textEdit_S4_freq_start_rocof": "51.45",
            "textEdit_S4_freq_end_rocof": "47.55",
            "textEdit_S4_rocof_hz_s_rocof": "2.5",
            "_rocofHzS": "2.5",
            "_rocofOfEnd": "51.45",
            "_rocofUfEnd": "47.55",
        }
    )

    return {
        "reconnect": {
            "it_cei016": cei016_reconn,
            "it_cei021": cei021_reconn,
            "th_pea2026": pea_reconn,
            "th_mea230": mea_reconn,
        },
        "ovuf": {
            "it_cei021": ovuf_021,
            "th_pea2026": ovuf_pea,
            "th_mea230": ovuf_mea,
        },
        "harmonic": {
            "it_cei016": harmonic,
            "it_cei021": harmonic_021,
            "th_pea2026": harmonic_pea,
            "th_mea230": harmonic_mea,
        },
        "reactiveqcap": {"it_cei016": qcap, "it_cei021": qcap_021},
        "activep": {"th_pea2026": active, "it_cei016": active_016, "it_cei021": active_021},
        "voltageadaptability": {"it_cei016": vad, "it_cei021": vad_021},
        "frequencyadaptability": {
            "it_cei016": fadapt,
            "it_cei021": fadapt_021,
            "th_pea2026": fadapt_pea,
        },
        "guopinjiangzai": {
            "th_pea2026": guopin,
            "it_cei016": guopin_016,
            "it_cei021": guopin_021,
        },
        "qianpinshengzai": {
            "th_pea2026": qianpin,
            "it_cei016": qianpin_016,
            "it_cei021": qianpin_021,
        },
        "lvrt": {"th_pea2026": lvrt, "it_cei016": lvrt_cei, "it_cei021": lvrt_cei},
        "flicker": {
            "th_pea2026": flicker_pea,
            "th_mea230": flicker_mea,
            "it_cei016": flicker_016,
            "it_cei021": flicker_021,
        },
        "dccomponent": {"th_pea2026": dc_pea, "th_mea230": dc_mea, "it_cei021": dc_021},
        "reactiveqin": {"th_pea2026": reactiveqin},
        "fixedpf": {"th_pea2026": fixedpf},
        "staticqu": {
            "th_pea2026": staticqu_pea,
            "it_cei016": staticqu_016,
            "it_cei021": staticqu_021,
        },
        "testpu": {"th_pea2026": testpu},
        "voltprotect10min": {"it_cei016": volt_016, "it_cei021": volt_021},
        "fixedq": {"it_cei016": fixedq_016, "it_cei021": fixedq_021},
        "reactiveqacc": {"it_cei016": qacc_016, "it_cei021": qacc_021},
        "staticcosphi": {"it_cei016": cos_016, "it_cei021": cos_021},
        "phasejump": {"it_cei016": _phasejump_pack("230"), "it_cei021": _phasejump_pack("230")},
        "rocof": {"it_cei021": rocof_021},
    }


STRESS_BY_TEST: Dict[str, Dict[str, Dict[str, Any]]] = _build()


def canonical_stress_id(raw: Optional[str]) -> str:
    s = str(raw or "").strip().lower().replace("-", "_").replace(" ", "")
    return _ALIASES.get(s, s)


def stress_id_for_standard_name(name: Optional[str]) -> str:
    """标准库名称对到已整理的测试应力档。对不上则返回空串。"""
    text = str(name or "").strip()
    low = text.lower().replace(" ", "")
    if not low:
        return ""
    if "cei0-16" in low or "cei0_16" in low:
        return "it_cei016"
    if "cei0-21" in low or "cei0_21" in low:
        return "it_cei021"
    if low.startswith("pea") or low.startswith("pea:") or "pea-2026" in low or "pea2026" in low:
        return "th_pea2026"
    if low.startswith("mea") or low.startswith("mea:"):
        return "th_mea230"
    return ""


def resolve_stress_id(standard_id: Optional[str], *, label: str = "") -> str:
    """工况档、应力档、标准库 id 都收成应力档。没有对应应力表时返回空串。"""
    sid = canonical_stress_id(standard_id)
    if sid in STRESS_STANDARDS:
        return sid
    named = stress_id_for_standard_name(label)
    if named:
        return named
    raw = str(standard_id or "").strip()
    if raw.lower().startswith("utoo_"):
        try:
            from utils.utoo_standards import mapping_rows

            want = raw.lower()
            for row in mapping_rows():
                try:
                    raw_id = int(row.get("id"))
                except (TypeError, ValueError):
                    continue
                if "utoo_%s" % raw_id == want:
                    return stress_id_for_standard_name(str(row.get("standardName") or ""))
        except Exception:
            return ""
        return ""
    return stress_id_for_standard_name(raw)


def stress_widgets(test_type: str, standard_id: Optional[str], *, label: str = "") -> Dict[str, Any]:
    sid = resolve_stress_id(standard_id, label=label)
    block = STRESS_BY_TEST.get(str(test_type or "").strip().lower()) or {}
    raw = block.get(sid)
    if not isinstance(raw, dict):
        return {}
    out = dict(raw)
    if str(test_type or "").strip().lower() in ("guopinjiangzai", "qianpinshengzai"):
        out = ensure_freq_ladder_list(out)
    return out


def has_stress(test_type: str, standard_id: Optional[str], *, label: str = "") -> bool:
    return bool(stress_widgets(test_type, standard_id, label=label))


def stress_options(test_type: str) -> List[Dict[str, str]]:
    block = STRESS_BY_TEST.get(str(test_type or "").strip().lower()) or {}
    out: List[Dict[str, str]] = []
    for sid in block:
        meta = STRESS_STANDARDS.get(sid)
        if meta:
            out.append({"id": sid, "label": meta["label"]})
    return out


def stress_standard_rows(test_type: str) -> List[Dict[str, Any]]:
    block = STRESS_BY_TEST.get(str(test_type or "").strip().lower()) or {}
    rows: List[Dict[str, Any]] = []
    for sid, defaults in block.items():
        meta = STRESS_STANDARDS.get(sid)
        if not meta:
            continue
        rows.append(
            {
                "id": sid,
                "label": meta["label"],
                "country": meta["country"],
                "normative": meta["normative"],
                "note": meta["note"],
                "isDefault": False,
                "defaults": dict(defaults),
            }
        )
    return rows
