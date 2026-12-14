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


def _ac(freq: str = "50", phase: str = "三相") -> Dict[str, Any]:
    return {
        "comboBox_S1_AC_2": phase,
        "textEdit_S1_AC_FR": freq,
    }


def _reconnect(points: List[Optional[tuple]], *, freq: str = "50", phase: str = "三相") -> Dict[str, Any]:
    """points 最多 5 个 (电压, 频率, 采集秒)。空位取消勾选。"""
    out = _ac(freq, phase)
    enabled = 0
    for idx in range(1, 6):
        sn = idx + 2
        item = points[idx - 1] if idx - 1 < len(points) else None
        if not item:
            out[f"checkBox_S{sn}"] = False
            continue
        volt, hz, sec = item
        enabled += 1
        out[f"checkBox_S{sn}"] = True
        out[f"textEdit_S{sn}_AC_VOLT"] = str(volt)
        out[f"textEdit_S{sn}_AC_FR"] = str(hz)
        out[f"textEdit_S{sn}_TIME"] = str(sec)
        out[f"comboBox_S{sn}_TIME"] = "秒"
    out["_reconnectPointCount"] = str(enabled)
    out["_reconnectObserveSec"] = str(points[0][2] if points and points[0] else "")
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
    """一行扫描。电压段只改电压，频率段只改频率，另一轴停在额定。"""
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


def _ovuf_pack(
    *,
    rated_v: str,
    rated_f: str = "50",
    over_v: Optional[List[tuple]] = None,
    under_v: Optional[List[tuple]] = None,
    over_f: Optional[List[tuple]] = None,
    under_f: Optional[List[tuple]] = None,
    mask: str,
) -> Dict[str, Any]:
    """过压进 S3，欠压进 S4，过频进 S5，欠频进 S6。多档写在该步的扫描表里。"""
    groups = {
        3: [_scan_row("V", rated_v, end, dwell, rated_v, rated_f) for end, dwell in (over_v or [])],
        4: [_scan_row("V", rated_v, end, dwell, rated_v, rated_f) for end, dwell in (under_v or [])],
        5: [_scan_row("F", rated_f, end, dwell, rated_v, rated_f) for end, dwell in (over_f or [])],
        6: [_scan_row("F", rated_f, end, dwell, rated_v, rated_f) for end, dwell in (under_f or [])],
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
    for pu, dwell, label in rows:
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
                "l1": True,
                "l2": True,
                "l3": True,
                "repeats": 1,
            }
        )
    return json.dumps(payload, ensure_ascii=False)


def _build() -> Dict[str, Dict[str, Dict[str, Any]]]:
    cei016_reconn = _reconnect(
        [
            ("204.7", "50", "30"),
            ("255.3", "50", "30"),
            ("230", "50", "360"),
            ("230", "50", "600"),
            None,
        ]
    )
    cei021_reconn = _reconnect(
        [
            ("230", "50", "360"),
            ("230", "50", "600"),
            None,
            None,
            None,
        ]
    )
    pea_reconn = _reconnect(
        [
            ("209", "50", "300"),
            ("231", "50", "300"),
            None,
            None,
            None,
        ]
    )
    mea_reconn = _reconnect(
        [
            ("230", "46.9", "120"),
            ("230", "52.1", "120"),
            ("115", "50", "120"),
            ("200", "50", "120"),
            ("240", "50", "120"),
        ]
    )
    mea_reconn["_reconnectExtra"] = "过压二档 311 V 超出 5 个重联点，需另开一单"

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
    ovuf_pea = _ovuf_pack(
        rated_v="220",
        over_v=[("264", "0.5"), ("286", "0.16")],
        under_v=[("176", "2"), ("110", "2"), ("88", "0.3")],
        mask="ov+uv",
    )
    # MEA：过压 241/312，欠压 199/114，过频 52.1，欠频 46.9。附加频率槽保持关闭。
    ovuf_mea = _ovuf_pack(
        rated_v="230",
        over_v=[("241", "2"), ("312", "0.05")],
        under_v=[("199", "2"), ("114", "0.1")],
        over_f=[("52.1", "0.1")],
        under_f=[("46.9", "0.1")],
        mask="ov+uv+of+uf",
    )

    harm_pcts = ["5", "10", "20", "30", "40", "50", "60", "70", "80", "90", "100"]
    harm_fields = (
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
    harmonic = _ac()
    harmonic["textEdit_S3_TIME_2"] = "60"
    harmonic["spinBox_DEW_MaxHarmonicOrder"] = 40
    harmonic["spinBox_DEW_THDOrder"] = 40
    harmonic["_harmonicThdLimit"] = "5"
    for i, (cb, pf) in enumerate(harm_fields):
        harmonic[cb] = True
        harmonic[pf] = harm_pcts[i]

    qcap = _ac()
    qcap["textEdit_PowerLadder"] = "0,10,20,30,40,50,60,70,80,90,100"
    qcap["textEdit_S3_TIME_2"] = "60"
    qcap["_reactiveqcapLadder"] = qcap["textEdit_PowerLadder"]
    qcap["_reactiveqcapDwell"] = "60"

    active = _ac()
    active["textEdit_PowerLadder"] = "100,90,80,70,60,50,40,30,20,10"
    active["textEdit_S3_TIME_2"] = "60"
    active["_activepLadder"] = active["textEdit_PowerLadder"]
    active["_activepDwell"] = "60"
    active["textEdit_DcPowerPct"] = "100"

    vad = _ac()
    vad["textEdit_VoltageLadder_guoya"] = "230-253@300"
    vad["textEdit_VoltageLadder_qianya"] = "230-195.5@300"
    vad["_vadDwell"] = "300"

    fadapt = _ac()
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

    guopin = _ac()
    guopin.update(
        {
            "checkBox_S3": True,
            "textEdit_FrequencyLadder_VOLT": "220",
            "textEdit_FrequencyLadder": "50,50.3,50.9,51.3,52",
            "textEdit_FrequencyLadder_TIME": "120",
            "comboBox_FrequencyLadder_TIME": "秒",
            "_guopinDwellSec": "120",
            "_guopinFList": "50,50.3,50.9,51.3,52",
        }
    )
    qianpin = _ac()
    qianpin.update(
        {
            "checkBox_S3": True,
            "textEdit_FrequencyLadder_VOLT": "220",
            "textEdit_FrequencyLadder": "50,49.7,49.1,48.7,47.9,47",
            "textEdit_FrequencyLadder_TIME": "120",
            "comboBox_FrequencyLadder_TIME": "秒",
            "_qianpinDwellSec": "120",
            "_qianpinFList": "50,49.7,49.1,48.7,47.9,47",
        }
    )

    lvrt = _ac()
    lvrt_rows = [
        (0.9, 120, "0.90 p.u. >120s"),
        (0.85, 10, "0.85 p.u. >10s"),
        (0.8, 10, "0.80 p.u. >10s"),
        (0.75, 2.4, "0.75 p.u. >2.4s"),
        (0.5, 1.6, "0.50 p.u. >1.6s"),
        (0.25, 0.9, "0.25 p.u. >0.9s"),
        (0.0, 0.15, "0 p.u. >0.15s"),
        (1.15, 10, "1.15 p.u. >10s"),
        (1.2, 10, "1.20 p.u. >10s"),
    ]
    lvrt["TIMING_PROFILE_JSON"] = _lvrt_rows(lvrt_rows)
    lvrt["_lvrtUPu"] = "0.9"
    lvrt["_lvrtDwell"] = "120"
    lvrt["textEdit_lvrt_grid_wait"] = "5"
    lvrt["comboBox_lvrt_grid_wait"] = "秒"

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
        "harmonic": {"it_cei016": harmonic},
        "reactiveqcap": {"it_cei016": qcap},
        "activep": {"th_pea2026": active},
        "voltageadaptability": {"it_cei016": vad},
        "frequencyadaptability": {"it_cei016": fadapt},
        "guopinjiangzai": {"th_pea2026": guopin},
        "qianpinshengzai": {"th_pea2026": qianpin},
        "lvrt": {"th_pea2026": lvrt},
    }


STRESS_BY_TEST: Dict[str, Dict[str, Dict[str, Any]]] = _build()


def canonical_stress_id(raw: Optional[str]) -> str:
    s = str(raw or "").strip().lower().replace("-", "_").replace(" ", "")
    return _ALIASES.get(s, s)


def stress_widgets(test_type: str, standard_id: Optional[str]) -> Dict[str, Any]:
    sid = canonical_stress_id(standard_id)
    block = STRESS_BY_TEST.get(str(test_type or "").strip().lower()) or {}
    raw = block.get(sid)
    return dict(raw) if isinstance(raw, dict) else {}


def has_stress(test_type: str, standard_id: Optional[str]) -> bool:
    return bool(stress_widgets(test_type, standard_id))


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
