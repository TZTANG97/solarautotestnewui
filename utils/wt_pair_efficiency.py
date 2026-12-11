# -*- coding: utf-8 -*-
"""两台功率计的转换效率。

同步线已经在仪器侧接好，软件不分主从。
交流、直流按元件分。同一台可以两种都接，不按整台固定。
更新率用各台测量页上的选择。两台一起用时更新率必须相同，追加前会拦住。自动量程只在勾选后才下发。
每一行先把这一侧勾选的有功加总。效率按积分：勾了 WP 就用仪器积分的增量，没勾就用功率乘采样间隔。没分功率段时用整段；分了段就按每一段各自的积分。
合成表以采样更密的那一台为时间轴，同一时刻写在同一行；两台列之间空一列。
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


def _item_parts(token: str) -> List[str]:
    return [part.strip().upper() for part in str(token).split(",") if part.strip()]


def _fundamental_element(parts: Sequence[str]) -> Optional[int]:
    """元件总有功。P,1 和 P,1,TOTAL 算，谐波 P,1,1 不算。"""
    if len(parts) < 2 or parts[0] != "P" or not parts[1].isdigit():
        return None
    if len(parts) >= 3 and parts[2] != "TOTAL":
        return None
    return int(parts[1])


def elements_in_items(items: Sequence[str]) -> List[int]:
    """测量项里出现的元件号。只勾了总和时没有元件号。"""
    found: List[int] = []
    for token in items or []:
        parts = _item_parts(token)
        if len(parts) < 2 or not parts[1].isdigit():
            continue
        number = int(parts[1])
        if number not in found:
            found.append(number)
    return found


def power_elements_in_items(items: Sequence[str]) -> List[int]:
    """只有总有功才算这一路采到了功率。电压、谐波阶次不算。"""
    found: List[int] = []
    for token in items or []:
        number = _fundamental_element(_item_parts(token))
        if number is not None and number not in found:
            found.append(number)
    return found


def auto_range_commands(model: Any, items: Sequence[str]) -> List[str]:
    """只给测量项里出现的元件改自动量程。没写元件号就不补全。"""
    name = normalize_model(model) if model else ""
    elements = elements_in_items(items)
    if not elements:
        return []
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


def efficiency_from_sums(ac_sums: Sequence[float], dc_sums: Sequence[float]) -> Optional[float]:
    """η = 交流总量 / 直流总量。按同一行对齐后再把两边分别相加。"""
    ac_total = 0.0
    dc_total = 0.0
    paired = 0
    for ac_value, dc_value in zip(ac_sums, dc_sums):
        try:
            ac_number = float(ac_value)
            dc_number = float(dc_value)
        except (TypeError, ValueError):
            continue
        if ac_number != ac_number or dc_number != dc_number:
            continue
        ac_total += ac_number
        dc_total += dc_number
        paired += 1
    if paired == 0 or dc_total == 0:
        return None
    return ac_total / dc_total


def _named_model(model: Any) -> str:
    text = str(model or "").strip()
    if text in MAX_ELEMENTS:
        return text
    return ""


def _requested_count(model: str, count: Any) -> int:
    if model not in MAX_ELEMENTS:
        return 0
    try:
        number = int(count)
    except (TypeError, ValueError):
        return 0
    if number <= 0:
        return 0
    return min(number, MAX_ELEMENTS[model])


def pair_spec(
    ac_model: Any,
    ac_count: Any,
    dc_model: Any,
    dc_count: Any,
    rate: str = "",
    dc_rate: str = "",
) -> Dict[str, Any]:
    ac_name = _named_model(ac_model)
    dc_name = _named_model(dc_model)
    ac_n = _requested_count(ac_name, ac_count)
    dc_n = _requested_count(dc_name, dc_count)
    ac_rate = str(rate or "").strip()
    return {
        "ac": {
            "model": ac_name,
            "elements": ac_n,
            "items": power_tokens(ac_name, ac_n) if ac_n else [],
            "role": "ac",
            "rate": ac_rate,
        },
        "dc": {
            "model": dc_name,
            "elements": dc_n,
            "items": power_tokens(dc_name, dc_n) if dc_n else [],
            "role": "dc",
            "rate": str(dc_rate or rate or "").strip(),
        },
        "auto_range": False,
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
    """只读这一页上的勾选。同名框里有一个勾上，就算勾上。

    findChildren 会按树顺序把同名框扫多遍。后写若直接覆盖，
    后面没勾的会把前面勾了的清掉，P、S、WP 就进不了测量项。
    只看传入的这一页，不会把另一台功率计的勾选抄过来。
    """
    from PyQt5 import QtWidgets

    cfg = _radio_flags(model_name)
    if model_name:
        cfg["Style"] = model_name
    if page is None:
        return cfg
    for box in page.findChildren(QtWidgets.QCheckBox):
        name = box.objectName()
        if not name:
            continue
        if box.isChecked():
            cfg[name] = "1"
        elif name not in cfg:
            cfg[name] = "0"
    return cfg


def _checked_model(ui, role: str) -> str:
    """页面上勾着的型号。没读过仪器时，也按这个型号取测量项。"""
    if role == "ac":
        names = (
            ("radioButton_S2_WT3000", "WT3000"),
            ("radioButton_S2_WT1800", "WT1800"),
            ("radioButton_S2_WT1806E", "WT1806E"),
            ("radioButton_S2_WT5000", "WT5000"),
        )
    else:
        names = tuple(("radioButton_ConvMeter2_%s" % model, model) for model in MODELS)
    for name, model in names:
        radio = getattr(ui, name, None)
        if radio is not None and radio.isChecked():
            return model
    return ""


def _side_page(ui, role: str):
    if role == "ac":
        combo = getattr(ui, "comboBox_ConvAcModel", None)
        stack = getattr(ui, "_wtStacked", None)
    else:
        combo = getattr(ui, "comboBox_ConvDcModel", None)
        stack = getattr(ui, "_convDcStack", None)
    model = combo.currentText().strip() if combo is not None else ""
    if model not in MODEL_PAGE:
        model = _checked_model(ui, role)
    if model not in MODEL_PAGE or stack is None:
        return model, None
    return model, stack.widget(MODEL_PAGE[model])


def _page_rate(page) -> str:
    from PyQt5 import QtWidgets

    if page is None:
        return ""
    combo = page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate")
    if combo is None:
        return ""
    return combo.currentText().strip()


def side_measurement(ui, role: str):
    """读这一台当前型号页上勾选的测量项。型号为空或没勾，就返回空列表。"""
    from utils.wt_scpi_items import items_from_wt_config

    model, page = _side_page(ui, role)
    if page is None:
        return "", []
    cfg = _config_from_page(page, model)
    if not any(
        key.startswith("checkBox_Set") and value == "1" for key, value in cfg.items()
    ):
        return model, []
    items = items_from_wt_config(cfg, fallback=[])
    return model, items


def _wiring_lists(ui, slot: str, model: str):
    """勾选的元件就是测量通道。超出该型号路数的勾选不算。"""
    key = "ConvM1" if slot == "wt1" else "ConvM2"
    limit = MAX_ELEMENTS.get(model, 0)
    ac_elements: List[int] = []
    dc_elements: List[int] = []
    for number in range(1, limit + 1):
        ac_box = getattr(ui, "checkBox_%s_Ac%d" % (key, number), None)
        dc_box = getattr(ui, "checkBox_%s_Dc%d" % (key, number), None)
        if ac_box is not None and ac_box.isChecked():
            ac_elements.append(number)
        elif dc_box is not None and dc_box.isChecked():
            dc_elements.append(number)
    return ac_elements, dc_elements


def _meter_from_slot(ui, slot: str, stack_key: str) -> Dict[str, Any]:
    model, items = side_measurement(ui, stack_key)
    _model, page = _side_page(ui, stack_key)
    ac_elements, dc_elements = _wiring_lists(ui, slot, model)
    return {
        "slot": slot,
        "model": model,
        "elements": len(ac_elements) + len(dc_elements),
        "items": items,
        "rate": _page_rate(page),
        "ac_elements": ac_elements,
        "dc_elements": dc_elements,
    }


def rate_mismatch(ui) -> str:
    """两台功率计的更新率必须相同。只用一台时不查。空字符串表示可以追加。"""
    if uses_one_meter(ui):
        return ""
    rates = []
    for role, label in (("ac", "功率计 1"), ("dc", "功率计 2")):
        _model, page = _side_page(ui, role)
        rates.append((label, _page_rate(page)))
    missing = [label for label, rate in rates if not rate]
    if missing:
        return "请为%s选择更新率。两台功率计的更新率必须相同。" % "、".join(missing)
    if rates[0][1] != rates[1][1]:
        return (
            "两台功率计的更新率必须一致。功率计 1 是 %s，功率计 2 是 %s。请改成相同后再追加。"
            % (rates[0][1], rates[1][1])
        )
    return ""


def uses_one_meter(ui) -> bool:
    """页面选了只用功率计 1。没这个选项时仍按两台。"""
    radio = getattr(ui, "radioButton_ConvOneMeter", None)
    return radio is not None and bool(radio.isChecked())


def meter_measure_widget_values(page_values: Dict[str, Any], meter: int) -> Dict[str, Any]:
    """功率计页上的 checkBox_Set* 按台改名，避免两台同名控件互相覆盖。"""
    prefix = "checkBox_ConvM%d_" % int(meter)
    out: Dict[str, Any] = {}
    for name, value in (page_values or {}).items():
        key = str(name or "")
        if key.startswith("checkBox_Set"):
            out[prefix + key[len("checkBox_") :]] = value
    return out


def collect_conversion_meter_items(ui) -> Dict[str, Any]:
    """读两台当前型号页上勾着的测量项。"""
    out: Dict[str, Any] = {}
    stacks = (
        (1, getattr(ui, "_wtStacked", None)),
        (2, getattr(ui, "_convDcStack", None)),
    )
    try:
        from PyQt5 import QtWidgets
    except Exception:
        return out
    for meter, stack in stacks:
        page = stack.currentWidget() if stack is not None and hasattr(stack, "currentWidget") else None
        if page is None:
            continue
        values: Dict[str, Any] = {}
        for box in page.findChildren(QtWidgets.QCheckBox):
            name = str(box.objectName() or "")
            if name.startswith("checkBox_Set"):
                values[name] = bool(box.isChecked())
        out.update(meter_measure_widget_values(values, meter))
    return out


def pair_spec_from_ui(ui) -> Dict[str, Any]:
    meters = [_meter_from_slot(ui, "wt1", "ac")]
    if not uses_one_meter(ui):
        meters.append(_meter_from_slot(ui, "wt2", "dc"))
    auto_box = getattr(ui, "checkBox_ConvAutoRange", None)
    return {
        "meters": meters,
        "auto_range": bool(auto_box is not None and auto_box.isChecked()),
    }


def _plain_text(widget) -> str:
    if widget is None:
        return ""
    reader = getattr(widget, "toPlainText", None)
    if reader is None:
        return ""
    return str(reader() or "").strip()


def _meter_page_text(ui, object_name: str) -> str:
    """保存目录和文件名用功率计页上那一套，不另做一块。"""
    stack = getattr(ui, "_wtStacked", None)
    page = stack.currentWidget() if stack is not None else None
    if page is None:
        return ""
    from PyQt5 import QtWidgets

    box = page.findChild(QtWidgets.QTextEdit, object_name)
    text = _plain_text(box)
    if object_name == "textEdit_FileNameList" and text:
        return text.split(",")[0].strip()
    return text


def save_target_from_ui(ui) -> Dict[str, str]:
    """两台合成一个文件，只认第②步上面那一个目录和文件名。"""
    folder = _plain_text(getattr(ui, "textEdit_ConvSavePath", None))
    name = _plain_text(getattr(ui, "textEdit_ConvFileName", None))
    if not folder:
        folder = _meter_page_text(ui, "textEdit_SavePath")
    if not name:
        name = _meter_page_text(ui, "textEdit_FileNameList")
    return {"textEdit_SavePath": folder, "textEdit_FileNameList": name}


def saved_csv_label(commands: Sequence[Sequence[Any]], fallback: str = "") -> str:
    """提示里写真正落盘的目录和文件名。第②步的名字盖过自动加的时分秒。"""
    for row in reversed(list(commands or [])):
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict):
            name = str(row[4].get("textEdit_FileNameList") or "").strip()
            folder = str(row[4].get("textEdit_SavePath") or "").strip().rstrip("\\/")
            chosen = name or fallback
            if folder and chosen:
                return folder + "\\" + chosen
            return chosen or fallback
    return fallback


def apply_user_save_target(commands: Sequence[Sequence[Any]], ui, keep_file_names: bool = False) -> None:
    """第②步写的目录和文件名覆盖自动生成的录波名。

    keep_file_names：文件名已经按功率段写好（哪怕只有一个，也带时分秒）时只改目录。
    """
    target = save_target_from_ui(ui)
    for row in reversed(list(commands or [])):
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict):
            if target.get("textEdit_SavePath"):
                row[4]["textEdit_SavePath"] = target["textEdit_SavePath"]
            existing = str(row[4].get("textEdit_FileNameList") or "")
            # 多个功率段用逗号隔开。只有一段时没有逗号，也要留下防覆盖的时分秒。
            if (
                not keep_file_names
                and target.get("textEdit_FileNameList")
                and "," not in existing
                and "，" not in existing
            ):
                row[4]["textEdit_FileNameList"] = target["textEdit_FileNameList"]
            return


def _meter_label(slot: str) -> str:
    return "功率计 1" if slot == "wt1" else "功率计 2"


def _active_wired_meters(pair: Mapping) -> Optional[List[Mapping]]:
    """有元件接线表时返回全部功率计。没有这张表就返回 None，走原来的两侧配置。"""
    meters = pair.get("meters") if isinstance(pair, Mapping) else None
    if not isinstance(meters, list):
        return None
    return [meter for meter in meters if isinstance(meter, Mapping)]


def meter_has_work(meter: Mapping) -> bool:
    """勾了测量项，或标了交流/直流，这台就要采。"""
    return bool(
        list(meter.get("items") or [])
        or list(meter.get("ac_elements") or [])
        or list(meter.get("dc_elements") or [])
    )


def slots_used_by_pair(pair: Mapping) -> List[str]:
    """开测前要连上的功率计。没勾测量项的那台不要求连接。"""
    meters = _active_wired_meters(pair)
    if meters is None:
        slots: List[str] = []
        for role, default in (("ac", "wt1"), ("dc", "wt2")):
            side = pair.get(role) if isinstance(pair.get(role), Mapping) else {}
            if not side.get("items"):
                continue
            slot = str(side.get("slot") or default)
            if slot and slot not in slots:
                slots.append(slot)
        return slots
    slots = []
    for meter in meters:
        if not meter_has_work(meter):
            continue
        slot = str(meter.get("slot") or "")
        if slot and slot not in slots:
            slots.append(slot)
    return slots


def wiring_gap(pair: Mapping) -> str:
    """没勾任何测量项才拦住。交流/直流只用来算效率，不挡采数和导出。"""
    meters = _active_wired_meters(pair)
    if meters is None:
        return ""
    if any(meter_has_work(meter) for meter in meters):
        return ""
    if len(meters) == 1:
        return "功率计 1 上还没有勾选测量项。勾上元件后再点测试追加。"
    return "请在功率计上勾选要测的元件。勾上后再点测试追加。"


def pair_connection_problems(pair: Mapping, by_slot: Mapping) -> str:
    """空字符串表示可以开测。交流、直流按元件，不要求一台只能是一侧。"""
    meters = _active_wired_meters(pair)
    if meters is None:
        return _legacy_side_problems(pair, by_slot)
    gap = wiring_gap(pair)
    if gap:
        return gap
    active = [meter for meter in meters if meter_has_work(meter)]
    missing = []
    for meter in active:
        slot = str(meter.get("slot") or "")
        label = _meter_label(slot)
        ctrl = by_slot.get(slot)
        if ctrl is None or not bool(getattr(ctrl, "connected", False)):
            missing.append(label)
            continue
        items = list(meter.get("items") or [])
        tagged = list(meter.get("ac_elements") or []) + list(meter.get("dc_elements") or [])
        have = set(power_elements_in_items(items))
        bare = [number for number in tagged if number not in have]
        if bare:
            return "%s的元件%s标了接线，测量项里没有这一路有功。" % (
                label,
                "、".join(str(number) for number in bare),
            )
        if not str(meter.get("rate") or "").strip():
            return "请为%s选择更新率。" % label
    if missing:
        return "还没连上：" + "、".join(missing) + "。请到设备管理连接对应的 IP。"
    return ""


def _legacy_side_problems(pair: Mapping, by_slot: Mapping) -> str:
    """旧配置仍按整台一侧。新页面不再生成这种配置。"""
    ac_side = pair.get("ac") if isinstance(pair.get("ac"), Mapping) else {}
    dc_side = pair.get("dc") if isinstance(pair.get("dc"), Mapping) else {}
    if not ac_side.get("items") or not dc_side.get("items"):
        return "交流或直流测量项为空"
    missing = []
    for side, label in ((ac_side, "交流侧"), (dc_side, "直流侧")):
        ctrl = by_slot.get(side.get("slot"))
        if ctrl is None or not bool(getattr(ctrl, "connected", False)):
            missing.append(label)
    if missing:
        return "还没连上：" + "、".join(missing) + "。"
    return ""


def merge_pair_into_config(config: Optional[Mapping], ui) -> Dict[str, Any]:
    """写进 Upper_WT_Config。采集走 SCPI，效率不用单台 ETA1。"""
    out = dict(config or {})
    out["wt_acquire_mode"] = "scpi"
    out["comboBox_wt_acquire_mode"] = 1
    out["wt_pair"] = pair_spec_from_ui(ui)
    target = save_target_from_ui(ui)
    if target.get("textEdit_SavePath"):
        out["textEdit_SavePath"] = target["textEdit_SavePath"]
    if target.get("textEdit_FileNameList"):
        out["textEdit_FileNameList"] = target["textEdit_FileNameList"]
    return out


def _active_power_indexes(names: Sequence[str]) -> List[int]:
    """有功列。勾了分路就只加分路，避免和 Σ 加两次。只勾了总和就用总和。"""
    element: List[int] = []
    sigma: List[int] = []
    for index, name in enumerate(names):
        parts = [part.strip().upper() for part in str(name).split(",") if part.strip()]
        if not parts or parts[0] != "P":
            continue
        if _fundamental_element(parts) is not None:
            element.append(index)
            continue
        target = parts[1] if len(parts) > 1 else ""
        if "SIGMA" in target:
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
    """左右拼成一张表。Eta 是整段交流总量 / 直流总量，每一行都写同一个值。"""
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
        if pac is not None and pdc is not None:
            ac_sums.append(pac)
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


def _element_of_power(name: str) -> Optional[int]:
    return _fundamental_element(_item_parts(name))


def _side_power(names: Sequence[str], values: Sequence[Any], elements: Sequence[int]) -> Optional[float]:
    wanted = {int(number) for number in elements}
    if not wanted:
        return None
    picked = []
    for index, name in enumerate(names):
        number = _element_of_power(name)
        if number in wanted and index < len(values):
            picked.append(values[index])
    return finite_sum(picked)


def _sample_seconds(rows: Sequence[Any], index: int) -> float:
    """这一拍代表多长。最后一拍沿用前一拍的间隔，单点按 1 秒，比例不变。"""
    count = len(rows)
    if count <= 1:
        return 1.0
    if index + 1 < count:
        gap = float(rows[index + 1][0]) - float(rows[index][0])
    else:
        gap = float(rows[index][0]) - float(rows[index - 1][0])
    return gap if gap > 0 else 0.0


def drop_leading_blank_samples(rows: Sequence[Any]) -> List[Any]:
    """去掉开头测量值全空的几行。时间不改，后面的绝对时间仍对得上开录时刻。"""
    kept = list(rows or [])
    start = 0
    while start < len(kept):
        values = kept[start][1] if len(kept[start]) > 1 else None
        if not _values_blank(values):
            break
        start += 1
    return kept[start:]


def _values_blank(values: Any) -> bool:
    if not values:
        return True
    for value in values:
        if value is None or value == "":
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number == number:
            return False
    return True


def _energy_column_element(name: str) -> Optional[int]:
    """WP/WH 的元件号。WH,1 和 WH,1,TOTAL 算，谐波阶次不算。"""
    parts = _item_parts(name)
    if len(parts) < 2 or parts[0] not in ("WH", "WP") or not parts[1].isdigit():
        return None
    if len(parts) >= 3 and parts[2] != "TOTAL":
        return None
    return int(parts[1])


def _integrated_side(rows: Sequence[Any], names: Sequence[str], elements: Sequence[int]) -> Optional[float]:
    """仪器积分。开录时已 RESET，这一侧用各元件 WP 的末值减初值。"""
    wanted = {int(number) for number in elements}
    if not wanted:
        return None
    indexes = []
    for index, name in enumerate(names):
        number = _energy_column_element(name)
        if number in wanted:
            indexes.append(index)
    if not indexes:
        return None
    total = 0.0
    seen = False
    for index in indexes:
        first = None
        last = None
        for row in rows:
            values = row[1] if len(row) > 1 else ()
            if index >= len(values):
                continue
            try:
                number = float(values[index])
            except (TypeError, ValueError):
                continue
            if number != number:
                continue
            if first is None:
                first = number
            last = number
        if last is None:
            continue
        delta = last - (0.0 if first is None else first)
        if delta < 0:
            delta = last
        total += delta
        seen = True
    if not seen:
        return None
    return total


def _side_energy(rows: Sequence[Any], names: Sequence[str], elements: Sequence[int]) -> Optional[float]:
    if not rows or not elements:
        return None
    total = 0.0
    seen = 0
    for index, (_stamp, values) in enumerate(rows):
        power = _side_power(names, _pad(values, len(names)), elements)
        if power is None:
            continue
        total += power * _sample_seconds(rows, index)
        seen += 1
    if seen == 0:
        return None
    return total


_MENU_ITEM_NAME = {"WH": "WP", "WHP": "WP+", "WHM": "WP-"}


def _display_item_name(token: str) -> str:
    """表头用菜单上的名字。命令 WH 在页面和文件里都是 WP。"""
    parts = [part.strip() for part in str(token or "").split(",") if part.strip()]
    if not parts:
        return str(token or "")
    parts[0] = _MENU_ITEM_NAME.get(parts[0].upper(), parts[0])
    return ",".join(parts)


def _sorted_samples(rows: Sequence[Any]) -> List[tuple]:
    samples = [(float(stamp), values) for stamp, values in rows]
    samples.sort(key=lambda sample: sample[0])
    return samples


def _sampling_rank(samples: Sequence[tuple]) -> tuple:
    """点数多的更密。点数相同则平均间隔更短的更密。"""
    count = len(samples)
    if count <= 1:
        return (count, 0.0)
    gaps = [
        samples[index + 1][0] - samples[index][0]
        for index in range(count - 1)
        if samples[index + 1][0] > samples[index][0]
    ]
    if not gaps:
        return (count, 0.0)
    return (count, -(sum(gaps) / float(len(gaps))))


def _advance_hold(samples: Sequence[tuple], cursor: int, held: Any, stamp: float):
    """不晚于 stamp 的最近一点。前面还没有点时，保持空。"""
    while cursor < len(samples) and samples[cursor][0] <= stamp:
        held = samples[cursor][1]
        cursor += 1
    return cursor, held


def _window_bounds(segment: Mapping, gather_start: float):
    """段界用采集起点换算成这一台的相对时间。测试可直接给 start_s/end_s。"""
    gather = float(gather_start or 0.0)
    if segment.get("t0") is not None and gather > 0:
        start = float(segment["t0"]) - gather
        if segment.get("t1") is not None:
            end = float(segment["t1"]) - gather
        else:
            end = start + float(segment.get("dwell_s") or 0.0)
        return start, end
    return float(segment.get("start_s") or 0.0), float(segment.get("end_s") or 0.0)


def _rows_between(rows: Sequence[Any], start: float, end: float) -> List[Any]:
    kept = []
    for row in rows:
        try:
            stamp = float(row[0])
        except (TypeError, ValueError, IndexError):
            continue
        if start <= stamp < end:
            kept.append(row)
    return kept


def _segment_label(segment: Mapping) -> str:
    label = str(segment.get("label") or "").strip()
    if label:
        return label
    band = str(segment.get("band") or "").strip()
    pn = str(segment.get("pn") or "").strip()
    if band or pn:
        return ("%s %s%%" % (band, pn)).strip()
    return ""


def _energy_eta(usable: Sequence[Mapping], rows_of) -> Optional[float]:
    """优先用仪器 WP 积分。两侧没有 WP 时，改用功率乘采样间隔。"""
    ac_wp = 0.0
    dc_wp = 0.0
    saw_ac_wp = False
    saw_dc_wp = False
    for item in usable:
        names = item["names"]
        rows = rows_of(item)
        ac_integrated = _integrated_side(rows, names, list(item.get("ac_elements") or []))
        dc_integrated = _integrated_side(rows, names, list(item.get("dc_elements") or []))
        if ac_integrated is not None:
            ac_wp += ac_integrated
            saw_ac_wp = True
        if dc_integrated is not None:
            dc_wp += dc_integrated
            saw_dc_wp = True
    if saw_ac_wp and saw_dc_wp:
        if dc_wp:
            return ac_wp / dc_wp
        return None
    ac_energy = 0.0
    dc_energy = 0.0
    saw_ac = False
    saw_dc = False
    for item in usable:
        names = item["names"]
        rows = rows_of(item)
        pac = _side_energy(rows, names, list(item.get("ac_elements") or []))
        pdc = _side_energy(rows, names, list(item.get("dc_elements") or []))
        if pac is not None:
            ac_energy += pac
            saw_ac = True
        if pdc is not None:
            dc_energy += pdc
            saw_dc = True
    if saw_ac and saw_dc and dc_energy:
        return ac_energy / dc_energy
    return None


def build_wired_table(recordings: Sequence[Mapping], segments: Optional[Sequence[Mapping]] = None):
    """按元件把有功分进交流总量、直流总量。同一台的两侧来自同一次读数。

    两台写在同一行。时间轴用采样更密的那一台，另一台取不晚于该时刻的最近点。
    两台都在时，列中间空一列。只有一台时不加这列。每台仍用自己的测量项。
    没给功率段时，效率是整段交流能量除以整段直流能量，每一行同一个数。
    给了功率段时，每一段用自己时间窗里的采样单独算，换段就换一个效率。
    每一行的 Pac_sum、Pdc_sum 用这一行对齐后的数值，按各自的交流、直流元件相加。
    有开录时刻时，第一列是绝对时间，和单台录波、德威创一样，不从 0 开始。
    """
    from utils.wt_csv_abs_time import format_wall_time_for_csv

    usable = []
    for item in recordings:
        if not item.get("rows"):
            continue
        copied = dict(item)
        copied["rows"] = drop_leading_blank_samples(copied.get("rows") or [])
        if copied["rows"]:
            usable.append(copied)
    if not usable:
        return [], [], None
    header = ["Time [s]"]
    for index, item in enumerate(usable):
        if index:
            header.append("")
        label = str(item.get("label") or item.get("slot") or "功率计")
        names = list(item.get("items") or [])
        item["names"] = names
        header.extend("%s_%s" % (label, _display_item_name(name)) for name in names)
    segment_list = [item for item in (segments or []) if isinstance(item, Mapping)]
    if segment_list:
        header.extend(["功率段", "Pac_sum", "Pdc_sum", "Eta"])
    else:
        header.extend(["Pac_sum", "Pdc_sum", "Eta"])
    prepared = []
    for segment in segment_list:
        def _subset(item, _segment=segment):
            start, end = _window_bounds(_segment, item.get("gather_start") or 0.0)
            return _rows_between(item["rows"], start, end)

        prepared.append({
            "seg": segment,
            "label": _segment_label(segment),
            "eta": _energy_eta(usable, _subset),
        })
    eta = _energy_eta(usable, lambda item: item["rows"]) if not prepared else [
        (item["label"], item["eta"]) for item in prepared
    ]
    samples = [_sorted_samples(item["rows"]) for item in usable]
    axis = max(range(len(usable)), key=lambda index: _sampling_rank(samples[index]))
    axis_start = float(usable[axis].get("gather_start") or 0.0)
    use_abs = axis_start > 0
    if use_abs:
        header.insert(0, "Abs Time")
    cursors = [0] * len(usable)
    held: List[Any] = [None] * len(usable)
    rows = []
    for stamp, axis_values in samples[axis]:
        cells: List[Any] = []
        pac_parts: List[float] = []
        pdc_parts: List[float] = []
        for index, item in enumerate(usable):
            if index:
                cells.append(None)
            if index == axis:
                values = axis_values
            else:
                cursors[index], held[index] = _advance_hold(
                    samples[index], cursors[index], held[index], stamp
                )
                values = held[index]
            names = item["names"]
            if values is None:
                cells.extend([None] * len(names))
                continue
            padded = _pad(values, len(names))
            cells.extend(padded)
            side_ac = _side_power(names, padded, list(item.get("ac_elements") or []))
            side_dc = _side_power(names, padded, list(item.get("dc_elements") or []))
            if side_ac is not None:
                pac_parts.append(side_ac)
            if side_dc is not None:
                pdc_parts.append(side_dc)
        matched = None
        if prepared:
            for item in prepared:
                start, end = _window_bounds(item["seg"], axis_start)
                if start <= stamp < end:
                    matched = item
                    break
        row_eta = matched["eta"] if matched is not None else (None if prepared else eta)
        tail = [_cell(finite_sum(pac_parts)), _cell(finite_sum(pdc_parts)), _cell(row_eta)]
        if prepared:
            tail.insert(0, matched["label"] if matched is not None else "")
        lead = ["%.3f" % stamp]
        if use_abs:
            lead.insert(0, format_wall_time_for_csv(axis_start + float(stamp)))
        rows.append(lead + [_cell(value) for value in cells] + tail)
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
