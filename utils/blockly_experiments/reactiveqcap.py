# -*- coding: utf-8 -*-
"""无功能力范围：按积木句子里的阶梯和对话框同一套命令生成队列。"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from utils.blockly_bench_rows import local_iv_commands, resolve_dc_binding, wt_config_row
from utils.reactive_qcap_commands import build_reactive_qcap_plan
from utils.time_helpers import SetTimeFunction

_SKIP_CONTEXT = {
    "widgets",
    "blocklyCode",
    "blockly_code",
    "commandProfile",
    "commandProfiles",
    "executionMode",
    "execution_mode",
}
_TIME_PAIRS = {
    "textEdit_S3_TIME_2": "comboBox_S3_TIME_2",
    "textEdit_S1_TIME": "comboBox_S1_TIME",
    "textEdit_S1_ACWaitTIME": "comboBox_S1_ACWaitTIME",
}
_LADDERS = ("textEdit_PowerLadder", "textEdit_QLadder")
_DC_FIELD = {
    "vmp": "VOLT",
    "imp": "CURR",
    "voc": "Voc",
    "isc": "Isc",
    "pf": "PF",
}


class _Widget:
    def __init__(self, text: str = "", checked: bool = False, index: int = 0) -> None:
        self.text = str(text)
        self.checked = bool(checked)
        self.index = int(index)

    def toPlainText(self) -> str:
        return self.text

    def currentText(self) -> str:
        return self.text

    def isChecked(self) -> bool:
        return self.checked

    def currentIndex(self) -> int:
        return self.index


class _FakeUi:
    pass


def plan_rows(
    actions: Sequence[Dict[str, Any]],
    store: Any = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    return plan_q_matrix(
        actions,
        store,
        context,
        builder=build_reactive_qcap_plan,
        test_key="reactiveqcap",
    )


def plan_q_matrix(
    actions: Sequence[Dict[str, Any]],
    store: Any,
    context: Optional[Dict[str, Any]],
    *,
    builder: Callable[..., Dict[str, Any]],
    test_key: str,
) -> Tuple[List[List[Any]], List[str], List[str]]:
    """用试验自己的计划函数出 SCPI，台架启机等待改成 BLOCKLY wait，关机先交流后直流。"""
    folded = _absorb_split_ladder(actions)
    bag = _context_values(context)
    _apply_actions(bag, folded)
    _fill_defaults(bag)
    skipped = [
        "%s %s" % (item.get("equId") or "", item.get("key") or "")
        for item in folded
        if item.get("op") == "unmapped" and item.get("role") == "not_instrument"
    ]
    missing = [
        "缺命令 %s %s" % (item.get("equId") or "", item.get("key") or "")
        for item in folded
        if item.get("op") == "unmapped" and item.get("role") == "missing"
    ]
    if missing:
        return [], skipped, missing
    ui = _fake_ui(bag)
    _column, _index, brand = resolve_dc_binding(store, "DC1")
    resolver = _iv_resolver(brand or "Itech")
    wt = wt_config_row(test_key=test_key, continuous=True, step_nos=[], ctx=bag)
    plan = builder(
        ui,
        wt_config_dict=dict(wt[4]) if isinstance(wt[4], dict) else {},
        str_add_flag="0",
        dc_iv_resolver=resolver,
    )
    if not plan.get("ok"):
        return [], skipped, [str(plan.get("error") or "积木无法生成队列")]
    if plan.get("dc_errors"):
        return [], skipped, [str(plan["dc_errors"][0])]
    rows = [list(row) for row in (plan.get("commands") or [])]
    names = [str(name).strip() for name in (plan.get("file_names") or []) if str(name).strip()]
    for row in rows:
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict) and names:
            row[4] = dict(row[4])
            row[4]["textEdit_FileNameList"] = ",".join(names)
            break
    boot = 0
    if ui.checkBox_S1.isChecked():
        boot = int(
            SetTimeFunction(
                float(ui.textEdit_S1_TIME.toPlainText() or "0"),
                ui.comboBox_S1_TIME.currentText(),
            )
        )
    rows = _boot_as_blockly(rows, boot)
    rows = _shutdown_ac_then_dc(rows)
    return rows, skipped, []


def _iv_resolver(brand: str) -> Callable[..., Tuple[str, Optional[List[str]]]]:
    def resolver(vmp, imp, voc, isc, pf, dc_num):
        _ = dc_num
        commands = local_iv_commands(brand, vmp, imp, voc, isc, pf)
        if commands is None:
            return "err_brand", None
        if not commands:
            return "err1", None
        return "ok", list(commands)

    return resolver


def _context_values(context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    ctx = context if isinstance(context, dict) else {}
    out: Dict[str, Any] = {}
    nested = ctx.get("widgets")
    if isinstance(nested, dict):
        out.update(nested)
    for key, value in ctx.items():
        if key in _SKIP_CONTEXT:
            continue
        out.setdefault(key, value)
    return out


def _apply_actions(bag: Dict[str, Any], actions: Sequence[Dict[str, Any]]) -> None:
    """句子盖过表单。后出现的电压、频率、采集和台架等待算数。"""
    seen_wait = False
    seen_ac_out = False
    seen_dc_out = set()
    for item in actions:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        if op == "reconnect_phase":
            bag["comboBox_S1_AC_2"] = _phase_text(item.get("value"))
            continue
        if op == "ac_phase_volt":
            key = "textEdit_S1_AC_VOLT_3" if item.get("phase") == "c" else "textEdit_S1_AC_VOLT_2"
            bag[key] = str(item.get("value") or "")
            continue
        if op == "wait" and not seen_wait:
            bag["textEdit_S1_ACWaitTIME"] = str(item.get("amount") or "")
            bag["comboBox_S1_ACWaitTIME"] = _cn_unit(item.get("unit"))
            seen_wait = True
            continue
        if op == "dc_iv_field":
            number = _dc_number(item.get("equId"))
            suffix = _DC_FIELD.get(str(item.get("field") or ""))
            if suffix:
                bag["textEdit_S1_DC%d_%s" % (number, suffix)] = str(item.get("value") or "")
                bag["checkBox_S1_DC%d" % number] = True
            continue
        if op == "boot_time":
            amount = str(item.get("amount") or "").strip()
            if amount:
                bag["textEdit_S1_TIME"] = amount
            unit = str(item.get("unit") or "").strip()
            if unit:
                bag["comboBox_S1_TIME"] = _cn_unit(unit)
            continue
        if op == "reconnect_dwell":
            amount = str(item.get("amount") or "").strip()
            if amount:
                bag["textEdit_S3_TIME_2"] = amount
            unit = str(item.get("unit") or "").strip()
            if unit:
                bag["comboBox_S3_TIME_2"] = _cn_unit(unit)
            continue
        if op == "write" and str(item.get("key") or "").upper() == "VOLT":
            args = item.get("args") or []
            if args and str(args[0]).strip() != "":
                bag["textEdit_S1_AC_VOLT"] = str(args[0])
            continue
        if op == "write" and str(item.get("key") or "").upper() == "FREQ":
            args = item.get("args") or []
            if args and str(args[0]).strip() != "":
                bag["textEdit_S1_AC_FR"] = str(args[0])
            continue
        if op == "write" and str(item.get("key") or "").upper() == "OUTP":
            args = item.get("args") or []
            state = str(args[0] if args else "OFF")
            opened = state not in ("OFF", "off", "关闭", "0")
            equ = str(item.get("equId") or "").upper()
            if equ.startswith("DC") and equ[2:].isdigit():
                if equ not in seen_dc_out:
                    bag["comboBox_S1_DC%s" % equ[2:]] = "开启" if opened else "关闭"
                    seen_dc_out.add(equ)
            elif not seen_ac_out:
                bag["comboBox_S1_AC"] = "开启" if opened else "关闭"
                seen_ac_out = True
            continue
        if op != "unmapped":
            continue
        key = str(item.get("key") or "")
        args = [str(part) for part in (item.get("args") or []) if str(part) != ""]
        if key.startswith("checkBox_"):
            bag[key] = _as_bool(args[0] if args else False)
            continue
        if key in _TIME_PAIRS:
            bag[key] = args[0] if args else ""
            if len(args) > 1:
                bag[_TIME_PAIRS[key]] = _cn_unit(args[1])
            continue
        if key.startswith(("textEdit_", "comboBox_", "lineEdit_")):
            bag[key] = args[0] if args else ""


def _fill_defaults(bag: Dict[str, Any]) -> None:
    bag.setdefault("comboBox_S1_AC_2", "三相")
    bag.setdefault("comboBox_S1_AC", "开启")
    bag.setdefault("textEdit_S1_AC_VOLT", "230")
    bag.setdefault("textEdit_S1_AC_VOLT_2", bag.get("textEdit_S1_AC_VOLT") or "230")
    bag.setdefault("textEdit_S1_AC_VOLT_3", bag.get("textEdit_S1_AC_VOLT") or "230")
    bag.setdefault("textEdit_S1_AC_FR", "50")
    bag.setdefault("textEdit_S1_ACWaitTIME", "5")
    bag.setdefault("comboBox_S1_ACWaitTIME", "秒")
    bag.setdefault("textEdit_S1_TIME", "5")
    bag.setdefault("comboBox_S1_TIME", "分钟")
    bag.setdefault("checkBox_S1", True)
    bag.setdefault("checkBox_S2", True)
    bag.setdefault("checkBox_S3", True)
    bag.setdefault("textEdit_PowerLadder", "100")
    bag.setdefault("textEdit_QLadder", "0")
    bag.setdefault("textEdit_S3_TIME_2", "1")
    bag.setdefault("comboBox_S3_TIME_2", "分钟")
    bag.setdefault("checkBox_cos_pos09", True)
    bag.setdefault("checkBox_cos_neg09", True)
    bag.setdefault("checkBox_cos_1", False)
    bag.setdefault("checkBox_S_END", True)
    bag.setdefault("comboBox_S_END_AC", "关闭")
    for number in range(1, 5):
        s1_key = "checkBox_S1_DC%d" % number
        bag.setdefault(s1_key, number == 1 and bool(bag.get("textEdit_S1_DC1_VOLT")))
        bag.setdefault("comboBox_S1_DC%d" % number, "开启")
        if "checkBox_S3_DC%d" % number not in bag:
            bag["checkBox_S3_DC%d" % number] = bool(bag.get(s1_key)) and _as_bool(bag.get("checkBox_S3"), True)
        end_key = "checkBox_S_END_DC%d" % number
        if end_key not in bag:
            bag[end_key] = bool(bag.get(s1_key)) and _as_bool(bag.get("checkBox_S_END"), True)
        bag.setdefault("comboBox_S_END_DC%d" % number, "关闭")
    for key in (
        "textEdit_S1_ACWaitTIME",
        "textEdit_S1_TIME",
        "textEdit_S3_TIME_2",
    ):
        unit_key = _TIME_PAIRS[key]
        bag[unit_key] = _cn_unit(bag.get(unit_key))


def _fake_ui(bag: Dict[str, Any]) -> _FakeUi:
    ui = _FakeUi()
    text_keys = (
        "comboBox_S1_AC_2",
        "comboBox_S1_AC",
        "textEdit_S1_AC_VOLT",
        "textEdit_S1_AC_VOLT_2",
        "textEdit_S1_AC_VOLT_3",
        "textEdit_S1_AC_FR",
        "textEdit_S1_ACWaitTIME",
        "comboBox_S1_ACWaitTIME",
        "textEdit_S1_TIME",
        "comboBox_S1_TIME",
        "textEdit_PowerLadder",
        "textEdit_QLadder",
        "textEdit_S3_TIME_2",
        "comboBox_S3_TIME_2",
        "comboBox_S_END_AC",
    )
    for key in text_keys:
        setattr(ui, key, _Widget(text=str(bag.get(key) or "")))
    for key in (
        "checkBox_S1",
        "checkBox_S2",
        "checkBox_S3",
        "checkBox_cos_pos09",
        "checkBox_cos_neg09",
        "checkBox_cos_1",
        "checkBox_S_END",
    ):
        setattr(ui, key, _Widget(checked=_as_bool(bag.get(key), False)))
    for number in range(1, 5):
        if not _as_bool(bag.get("checkBox_S1_DC%d" % number), False):
            continue
        setattr(ui, "checkBox_S1_DC%d" % number, _Widget(checked=True))
        setattr(ui, "comboBox_S1_DC%d" % number, _Widget(text=str(bag.get("comboBox_S1_DC%d" % number) or "开启")))
        for suffix in ("VOLT", "CURR", "Voc", "Isc", "PF"):
            name = "textEdit_S1_DC%d_%s" % (number, suffix)
            setattr(ui, name, _Widget(text=str(bag.get(name) or "")))
        setattr(
            ui,
            "checkBox_S3_DC%d" % number,
            _Widget(checked=_as_bool(bag.get("checkBox_S3_DC%d" % number), False)),
        )
        setattr(
            ui,
            "checkBox_S_END_DC%d" % number,
            _Widget(checked=_as_bool(bag.get("checkBox_S_END_DC%d" % number), False)),
        )
        setattr(
            ui,
            "comboBox_S_END_DC%d" % number,
            _Widget(text=str(bag.get("comboBox_S_END_DC%d" % number) or "关闭")),
        )
    setattr(ui, "comboBox_S3_record_mode", _Widget(index=_record_index(bag.get("comboBox_S3_record_mode"))))
    setattr(ui, "radioButton_S2_WT3000", _Widget(checked=True))
    setattr(ui, "radioButton_S2_WT1800", _Widget(checked=False))
    setattr(ui, "radioButton_S2_WT1806E", _Widget(checked=False))
    setattr(ui, "radioButton_S2_WT5000", _Widget(checked=False))
    setattr(ui, "radio_dewetron", _Widget(checked=False))
    setattr(ui, "radio_wt", _Widget(checked=True))
    return ui


def _boot_as_blockly(rows: List[List[Any]], tenths: int) -> List[List[Any]]:
    if tenths <= 0:
        return rows
    out: List[List[Any]] = []
    done = False
    for row in rows:
        if (
            not done
            and row[1] == "query"
            and row[2] == "*IDN?"
            and row[9] == tenths
        ):
            wait = ["" for _ in range(10)]
            wait[0], wait[1], wait[3] = "BLOCKLY", "wait", str(int(tenths))
            out.append(wait)
            done = True
            continue
        out.append(row)
    return out


def _shutdown_ac_then_dc(rows: List[List[Any]]) -> List[List[Any]]:
    index = len(rows)
    while index > 0:
        row = rows[index - 1]
        if (
            row[1] == "query"
            and row[2] == "*IDN?"
            and row[8] not in ("", None)
            and row[9] in ("", None)
            and row[6] in ("", None)
        ):
            index -= 1
            continue
        if row[1] == "write" and row[2] == "OUTP OFF":
            index -= 1
            continue
        break
    if index == len(rows):
        return rows
    head = rows[:index]
    tail = rows[index:]
    ac = [row for row in tail if row[0] == "AC" and row[2] == "OUTP OFF"]
    dc = [row for row in tail if str(row[0]).startswith("DC") and row[2] == "OUTP OFF"]
    if not ac and not dc:
        return rows
    out = list(head)
    for row in ac + dc:
        out.append(row)
        gap = ["" for _ in range(10)]
        gap[0], gap[1], gap[2], gap[8] = "AC", "query", "*IDN?", 5
        out.append(gap)
    return out


def _absorb_split_ladder(actions: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """句子拆字段时会把阶梯里的英文逗号切成下一条。能接回上一条阶梯就接回。"""
    out: List[Dict[str, Any]] = []
    for item in actions or []:
        if not isinstance(item, dict):
            out.append(item)
            continue
        key = str(item.get("key") or "")
        if (
            out
            and item.get("op") == "unmapped"
            and item.get("role") == "missing"
            and _is_number(key)
            and out[-1].get("op") == "unmapped"
            and str(out[-1].get("key") or "") in _LADDERS
        ):
            prev = dict(out[-1])
            args = [str(part) for part in (prev.get("args") or [])]
            if args:
                args[0] = "%s,%s" % (args[0], key)
            else:
                args = [key]
            prev["args"] = args
            out[-1] = prev
            continue
        out.append(item)
    return out


def _phase_text(value: Any) -> str:
    text = str(value or "").strip()
    if text.lower() in ("single", "1") or text == "单相":
        return "单相"
    return "三相"


def _cn_unit(unit: Any) -> str:
    text = str(unit or "").strip().lower()
    if text in ("min", "m", "分", "分钟"):
        return "分钟"
    if text in ("ms", "msec", "毫秒"):
        return "毫秒"
    if text in ("h", "hr", "hour", "时", "小时"):
        return "小时"
    if text in ("s", "sec", "秒", ""):
        return "秒"
    return str(unit)


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in ("", "0", "false", "no", "off", "关闭", "否", "关"):
        return False
    if text in ("1", "true", "yes", "on", "开启", "是", "开"):
        return True
    return default


def _record_index(value: Any) -> int:
    text = str(value or "").strip().lower()
    if text in ("1", "split") or "分开" in str(value or ""):
        return 1
    return 0


def _dc_number(equ_id: Any) -> int:
    text = str(equ_id or "DC1").upper()
    if text.startswith("DC") and text[2:].isdigit():
        return int(text[2:])
    return 1


def _is_number(value: Any) -> bool:
    try:
        float(str(value).replace("%", ""))
    except (TypeError, ValueError):
        return False
    return True
