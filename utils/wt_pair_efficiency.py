# -*- coding: utf-8 -*-
"""两台功率计的转换效率。

同步线已经在仪器侧接好，软件不分主从。
交流台读三相有功，直流台读各路有功。
每个功率点先把各路加总，再对总数取平均，然后相除。
"""
from __future__ import annotations

import csv
import os
from typing import Any, Dict, List, Mapping, Optional, Sequence

MODELS = ("WT3000", "WT1800", "WT1806E", "WT5000")
MODEL_PAGE = {"WT3000": 0, "WT1800": 1, "WT1806E": 2, "WT5000": 3}
MAX_ELEMENTS = {
    "WT3000": 4,
    "WT1800": 6,
    "WT1806E": 6,
    "WT5000": 7,
}
AC_ELEMENTS = 3
DC_ELEMENTS = 6
RATE = "200ms"


def normalize_model(model: Any) -> str:
    text = str(model or "").strip().upper().replace(" ", "")
    aliases = {
        "WT3000E": "WT3000",
        "3000": "WT3000",
        "1800": "WT1800",
        "1806": "WT1806E",
        "1806E": "WT1806E",
        "5000": "WT5000",
    }
    if text in MAX_ELEMENTS:
        return text
    return aliases.get(text, "WT3000")


def max_elements(model: Any) -> int:
    return MAX_ELEMENTS[normalize_model(model)]


def clamp_elements(model: Any, count: Any, default: int) -> int:
    try:
        number = int(count)
    except (TypeError, ValueError):
        number = int(default)
    if number <= 0:
        number = int(default)
    return max(1, min(number, max_elements(model)))


def elements_in_items(items: Sequence[str]) -> List[int]:
    """测量项里出现的元件号。只勾了总和时没有元件号。"""
    found: List[int] = []
    for token in items or []:
        parts = [part.strip() for part in str(token).split(",") if part.strip()]
        if len(parts) < 2 or not parts[1].isdigit():
            continue
        number = int(parts[1])
        if number not in found:
            found.append(number)
    return found


def auto_range_commands(model: Any, items: Sequence[str]) -> List[str]:
    """指导书：每个要用的通道在开测前改为自动量程。"""
    name = normalize_model(model) if model else ""
    elements = elements_in_items(items)
    if not elements and name:
        elements = list(range(1, max_elements(name) + 1))
    commands: List[str] = []
    for number in elements:
        if name == "WT3000":
            commands.append(":VOLTAGE:RANGE:ELEMENT%d AUTO" % number)
            commands.append(":CURRENT:RANGE:ELEMENT%d AUTO" % number)
        else:
            commands.append(":INPUT:VOLTAGE:RANGE:ELEMENT%d AUTO" % number)
            commands.append(":INPUT:CURRENT:RANGE:ELEMENT%d AUTO" % number)
    return commands


def integration_start_commands() -> List[str]:
    """先清积分再开始积分，然后才允许读数。"""
    return [":INTEGRATE:RESET", ":INTEGRATE:START"]


def integration_stop_commands() -> List[str]:
    return [":INTEGRATE:STOP"]


def write_meter_commands(controller, commands: Sequence[str]) -> List[str]:
    """写下准备命令。某条被仪器拒绝时记下来，不中断后面的命令。"""
    warnings: List[str] = []
    if controller is None:
        return ["功率计未连接"]
    write = getattr(controller, "write", None)
    for command in commands:
        try:
            if callable(write):
                write(command)
            else:
                handle = getattr(controller, "handle", None)
                if handle is None:
                    raise RuntimeError("没有写入口")
                handle.write(command)
        except Exception as exc:
            warnings.append("%s (%s)" % (command, exc))
    return warnings


def power_tokens(model: Any, count: int) -> List[str]:
    """有功测量项。WT3000 要带 TOTAL，其余机型是 P,元件号。"""
    name = normalize_model(model)
    items = []
    for index in range(1, clamp_elements(name, count, 1) + 1):
        if name == "WT3000":
            items.append("P,%d,TOTAL" % index)
        else:
            items.append("P,%d" % index)
    return items


def finite_sum(values: Sequence[Any]) -> Optional[float]:
    total = 0.0
    seen = 0
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number != number:
            continue
        total += number
        seen += 1
    if seen == 0:
        return None
    return total


def mean(values: Sequence[float]) -> Optional[float]:
    if not values:
        return None
    return sum(values) / float(len(values))


def efficiency_from_sums(ac_sums: Sequence[float], dc_sums: Sequence[float]) -> Optional[float]:
    """η = 交流总有功的平均 / 直流总有功的平均。"""
    ac_avg = mean(list(ac_sums))
    dc_avg = mean(list(dc_sums))
    if ac_avg is None or dc_avg is None or dc_avg == 0:
        return None
    return ac_avg / dc_avg


def pair_spec(ac_model: Any, ac_count: Any, dc_model: Any, dc_count: Any, rate: str = RATE) -> Dict[str, Any]:
    ac_name = normalize_model(ac_model)
    dc_name = normalize_model(dc_model)
    ac_n = clamp_elements(ac_name, ac_count, AC_ELEMENTS)
    dc_n = clamp_elements(dc_name, dc_count, DC_ELEMENTS)
    return {
        "ac": {
            "model": ac_name,
            "elements": ac_n,
            "items": power_tokens(ac_name, ac_n),
            "role": "ac",
        },
        "dc": {
            "model": dc_name,
            "elements": dc_n,
            "items": power_tokens(dc_name, dc_n),
            "role": "dc",
        },
        "rate": str(rate or RATE),
    }


def model_name_from_idn(idn: str) -> str:
    """从 *IDN? 认出型号。认不出就返回空，不猜成 WT3000。"""
    text = str(idn or "").upper().replace(" ", "")
    if "WT5000" in text:
        return "WT5000"
    if "1806" in text:
        return "WT1806E"
    if "1800" in text:
        return "WT1800"
    if "3004" in text or "3000" in text or "WT300" in text:
        return "WT3000"
    return ""


def live_idn(controller) -> str:
    """已连接时用连接阶段记下的 *IDN?。没有记下再问一次。"""
    if controller is None or not bool(getattr(controller, "connected", False)):
        return ""
    saved = str(getattr(controller, "idn", "") or "").strip()
    if saved:
        return saved
    query = getattr(controller, "query", None)
    if not callable(query):
        return ""
    try:
        text = str(query("*IDN?")).strip()
    except Exception:
        return ""
    if text:
        try:
            controller.idn = text
        except Exception:
            pass
    return text


def _radio_flags(model_name: str) -> Dict[str, str]:
    flags = {
        "radio_S2_WT3000": "0",
        "radio_S2_WT1800": "0",
        "radio_S2_WT1806E": "0",
        "radio_S2_WT5000": "0",
    }
    key = {
        "WT3000": "radio_S2_WT3000",
        "WT1800": "radio_S2_WT1800",
        "WT1806E": "radio_S2_WT1806E",
        "WT5000": "radio_S2_WT5000",
    }.get(model_name)
    if key:
        flags[key] = "1"
    return flags


def _config_from_page(page, model_name: str) -> Dict[str, str]:
    from PyQt5 import QtWidgets

    cfg = _radio_flags(model_name)
    if model_name:
        cfg["Style"] = model_name
    if page is None:
        return cfg
    for box in page.findChildren(QtWidgets.QCheckBox):
        name = box.objectName()
        if name:
            cfg[name] = "1" if box.isChecked() else "0"
    return cfg


def side_measurement(ui, role: str):
    """读这一台当前型号页上勾选的测量项。型号为空或没勾，就返回空列表。"""
    from utils.wt_scpi_items import items_from_wt_config

    if role == "ac":
        combo = getattr(ui, "comboBox_ConvAcModel", None)
        stack = getattr(ui, "_wtStacked", None)
    else:
        combo = getattr(ui, "comboBox_ConvDcModel", None)
        stack = getattr(ui, "_convDcStack", None)
    model = combo.currentText().strip() if combo is not None else ""
    if model not in MODEL_PAGE or stack is None:
        return "", []
    page = stack.widget(MODEL_PAGE[model])
    cfg = _config_from_page(page, model)
    if not any(
        key.startswith("checkBox_Set") and value == "1" for key, value in cfg.items()
    ):
        return model, []
    items = items_from_wt_config(cfg, fallback=[])
    return model, items


def pair_spec_from_ui(ui) -> Dict[str, Any]:
    ac_model, ac_items = side_measurement(ui, "ac")
    dc_model, dc_items = side_measurement(ui, "dc")
    return {
        "ac": {
            "model": ac_model,
            "elements": len(ac_items),
            "items": ac_items,
            "role": "ac",
        },
        "dc": {
            "model": dc_model,
            "elements": len(dc_items),
            "items": dc_items,
            "role": "dc",
        },
        "rate": RATE,
    }


def merge_pair_into_config(config: Optional[Mapping], ui) -> Dict[str, Any]:
    """写进 Upper_WT_Config。采集走 SCPI，效率不用单台 ETA1。"""
    out = dict(config or {})
    out["wt_acquire_mode"] = "scpi"
    out["comboBox_wt_acquire_mode"] = 1
    out["wt_pair"] = pair_spec_from_ui(ui)
    return out


def _active_power_indexes(names: Sequence[str]) -> List[int]:
    """有功列。勾了分路就只加分路，避免和 Σ 加两次。只勾了总和就用总和。"""
    element: List[int] = []
    sigma: List[int] = []
    for index, name in enumerate(names):
        parts = [part.strip().upper() for part in str(name).split(",") if part.strip()]
        if not parts or parts[0] != "P":
            continue
        target = parts[1] if len(parts) > 1 else ""
        if target.isdigit():
            element.append(index)
        elif "SIGMA" in target:
            sigma.append(index)
    return element or sigma


def build_paired_table(
    ac_rows,
    dc_rows,
    ac_count: int,
    dc_count: int,
    ac_items: Optional[Sequence[str]] = None,
    dc_items: Optional[Sequence[str]] = None,
):
    """左右拼成一张表。Eta 是整段平均数之比，每一行都写同一个值。"""
    width = min(len(ac_rows), len(dc_rows))
    ac_names = list(ac_items) if ac_items else ["P%d" % i for i in range(1, ac_count + 1)]
    dc_names = list(dc_items) if dc_items else ["P%d" % i for i in range(1, dc_count + 1)]
    header = (
        ["Time [s]"]
        + ["AC_%s" % name for name in ac_names]
        + ["DC_%s" % name for name in dc_names]
        + ["Pac_sum", "Pdc_sum", "Eta"]
    )
    ac_sums: List[float] = []
    dc_sums: List[float] = []
    staged = []
    for index in range(width):
        ac_time, ac_vals = ac_rows[index]
        _dc_time, dc_vals = dc_rows[index]
        ac_vals = _pad(ac_vals, len(ac_names))
        dc_vals = _pad(dc_vals, len(dc_names))
        if ac_items is None:
            pac = finite_sum(ac_vals)
        else:
            picked = _active_power_indexes(ac_names)
            pac = finite_sum([ac_vals[i] for i in picked]) if picked else None
        if dc_items is None:
            pdc = finite_sum(dc_vals)
        else:
            picked = _active_power_indexes(dc_names)
            pdc = finite_sum([dc_vals[i] for i in picked]) if picked else None
        if pac is not None:
            ac_sums.append(pac)
        if pdc is not None:
            dc_sums.append(pdc)
        staged.append((ac_time, ac_vals, dc_vals, pac, pdc))
    eta = efficiency_from_sums(ac_sums, dc_sums)
    rows = []
    for ac_time, ac_vals, dc_vals, pac, pdc in staged:
        rows.append(
            ["%.3f" % float(ac_time)]
            + [_cell(v) for v in ac_vals]
            + [_cell(v) for v in dc_vals]
            + [_cell(pac), _cell(pdc), _cell(eta)]
        )
    return header, rows, eta


def write_paired_csv(path: str, header: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(list(header))
        for row in rows:
            writer.writerow(list(row))
    return path


def _pad(values, count: int) -> List[float]:
    out: List[float] = []
    for value in list(values or [])[:count]:
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = float("nan")
        out.append(number)
    while len(out) < count:
        out.append(float("nan"))
    return out


def _cell(value: Any) -> str:
    if value is None:
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if number != number:
        return ""
    return "%.6g" % number
