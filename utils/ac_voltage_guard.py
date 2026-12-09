# -*- coding: utf-8 -*-
"""PU / 静态 QU / 动态 QU：试验过程中核对功率档交流电压。

只记超过 1 V 的点。不改页面电压，也不在开测前去校。
"""
from __future__ import annotations

import json
from typing import Dict, List, Mapping, Optional

TOLERANCE_V = 1.0
WATCHED = ("动态QU", "静态QU", "Test_PU")

_findings: Dict[str, List[dict]] = {}


def make_volt_check_row(project, power_pct, volt_pct, phase, freq, targets) -> list:
    """驻留之后插一条检查。执行器读功率计当前录波，不改测量项。"""
    row = ["" for _ in range(10)]
    row[0] = "AC"
    row[1] = "volt_check"
    payload = {
        "project": str(project or ""),
        "power": None if power_pct is None else float(power_pct),
        "volt_pct": float(volt_pct),
        "phase": "三相" if str(phase or "") == "三相" else "单相",
        "freq": str(freq or "").strip() or "50",
        "targets": {str(int(k)): float(v) for k, v in dict(targets or {}).items()},
    }
    row[2] = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return row


def clear_findings(project) -> None:
    _findings[str(project or "")] = []


def projects_in_rows(rows) -> List[str]:
    """命令里实际带了电压检查的项目。不看界面当前选的是哪一项。"""
    found: List[str] = []
    for row in rows or []:
        if not row or len(row) < 3 or row[0] != "AC" or row[1] != "volt_check":
            continue
        try:
            spec = json.loads(row[2] or "")
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        name = str(spec.get("project") or "")
        if name and name not in found:
            found.append(name)
    return found


def clear_projects_in_rows(rows) -> None:
    for name in projects_in_rows(rows):
        clear_findings(name)


def list_errors(project) -> List[dict]:
    """只返回真正超差、可以拿去修的档。没比成的不在里面。"""
    rows = []
    for row in _findings.get(str(project or ""), []):
        if row.get("kind") == "incomplete":
            continue
        rows.append(row)
    return rows


def list_gaps(project) -> List[dict]:
    return [
        row
        for row in _findings.get(str(project or ""), [])
        if row.get("kind") == "incomplete"
    ]


def _pick_phase(item_map: Mapping[str, float], phase: int) -> Optional[float]:
    want = str(int(phase))
    for key, value in item_map.items():
        parts = [part.strip() for part in str(key).upper().split(",") if part.strip()]
        if len(parts) < 2 or parts[0] not in ("U", "URMS"):
            continue
        if parts[1] == want:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
    return None


def point_label(power_pct, volt_pct) -> str:
    power = "开测功率" if power_pct is None else "功率 %g%%" % float(power_pct)
    return "%s / 电压 %g%%" % (power, float(volt_pct))


def _remember(project, finding) -> None:
    _findings.setdefault(project, []).append(finding)


def _gap(project, label, phase, freq, reason) -> None:
    _remember(
        project,
        {
            "kind": "incomplete",
            "project": project,
            "label": label,
            "phase": phase,
            "freq": freq,
            "reason": reason,
        },
    )


def note_check(payload, item_map, *, fresh=True) -> str:
    """比对一档。

    三相必须每一相都有本档驻留之后的新采样。缺相、或采样不是这一档的，
    只记「没比成」，不当成合格，也不交给修复按钮。
    """
    try:
        spec = json.loads(payload or "")
    except (TypeError, ValueError, json.JSONDecodeError):
        return "[电压检查] 这一档的目标读不出来"
    project = str(spec.get("project") or "")
    phase_mode = spec.get("phase") or "单相"
    freq = spec.get("freq") or "50"
    targets = {}
    for key, value in dict(spec.get("targets") or {}).items():
        try:
            targets[int(key)] = float(value)
        except (TypeError, ValueError):
            continue
    label = point_label(spec.get("power"), spec.get("volt_pct") or 0)
    if not targets:
        return "[电压检查] 没有目标电压"
    if not fresh:
        _gap(project, label, phase_mode, freq, "录波没有这一档驻留后的新电压")
        return "[电压检查] %s 录波没有这一档驻留后的新电压，这一档没比成" % label
    measured = {}
    missing = []
    for phase in sorted(targets):
        value = _pick_phase(item_map or {}, phase)
        if value is None:
            missing.append(phase)
        else:
            measured[phase] = value
    if missing:
        bits = ["缺" + "、".join("相%d" % phase for phase in missing)]
        for phase in sorted(measured):
            delta = measured[phase] - targets[phase]
            if abs(delta) <= TOLERANCE_V + 1e-9:
                continue
            bits.append(
                "相%d 目标 %.1f V，功率计 %.1f V，差 %+.1f V"
                % (phase, targets[phase], measured[phase], delta)
            )
        _gap(project, label, phase_mode, freq, "；".join(bits))
        return "[电压检查] %s 没比全：%s" % (label, "；".join(bits))
    deltas = {phase: measured[phase] - target for phase, target in targets.items()}
    if not any(abs(delta) > TOLERANCE_V + 1e-9 for delta in deltas.values()):
        return ""
    _remember(
        project,
        {
            "kind": "over",
            "project": project,
            "label": label,
            "phase": phase_mode,
            "freq": freq,
            "targets": targets,
            "measured": measured,
            "deltas": deltas,
        },
    )
    bits = []
    for phase in sorted(deltas):
        if abs(deltas[phase]) <= TOLERANCE_V + 1e-9:
            continue
        bits.append(
            "相%d 目标 %.1f V，功率计 %.1f V，差 %+.1f V"
            % (phase, targets[phase], measured[phase], deltas[phase])
        )
    return "[电压检查] %s 超过 1 V：%s" % (label, "；".join(bits))


def end_prompt(project) -> str:
    overs = list_errors(project)
    gaps = list_gaps(project)
    if not overs and not gaps:
        return ""
    lines = []
    if overs:
        lines.append("这些功率档的交流电压和目标相差超过 1 V：")
        for row in overs:
            bits = []
            for phase in sorted(row.get("deltas") or {}):
                delta = row["deltas"][phase]
                if abs(delta) <= TOLERANCE_V + 1e-9:
                    continue
                bits.append(
                    "相%d 目标 %.1f / 功率计 %.1f"
                    % (phase, row["targets"][phase], row["measured"][phase])
                )
            lines.append("%s：%s" % (row.get("label") or "功率档", "；".join(bits)))
        lines.append("到本实验页点「修复电压误差」。不改页面上的电压。交流输出还开着才能修。")
    if gaps:
        lines.append("这些功率档没有比全，不按合格，也不拿去修：")
        for row in gaps:
            lines.append(
                "%s：%s" % (row.get("label") or "功率档", row.get("reason") or "没比成")
            )
    return "\n".join(lines)


def end_prompt_for_rows(rows) -> str:
    parts = []
    for name in projects_in_rows(rows):
        text = end_prompt(name)
        if text:
            parts.append(text)
    return "\n\n".join(parts)
