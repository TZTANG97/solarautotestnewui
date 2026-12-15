# -*- coding: utf-8 -*-
"""
光伏 Blockly 解释器（终态 B 试点）。

默认路径仍是 Dialog Append；仅当 job.executionMode=blockly_interpret
且试验类型支持时进入。失败可回退 Append。

解析语义对齐 IOT solar_procedure_package._parse_write_lines。
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

EXECUTION_DIALOG_APPEND = "dialog_append"
EXECUTION_BLOCKLY_INTERPRET = "blockly_interpret"

# 过欠压扫段：积木 writeKey / 字段名 → Dialog checkBox_SN
_OVUF_SEG_FIELD_RE = re.compile(
    r"(?:textEdit|comboBox)_S([3-8])_(?:AC_VOLT|AC_FR|Step_Size|TIME)",
    flags=re.I,
)
_OVUF_SCAN_TYPE_RE = re.compile(r"mid_ovuf_s([3-8])_scan", flags=re.I)
_OVUF_MAIN_KEYS = frozenset(
    {
        "solar_ovuf",
        "solar_guoqianya_pin",
        "guoqianya_pin",
        "过欠压_过欠频",
    }
)
_RECONN_WRITE_RE = re.compile(r"^Reconn([1-5])(Volt|Freq|Time)$", re.I)
_RECONN_WIDGET_RE = re.compile(
    r"(?:textEdit|comboBox)_S([3-7])_(?:AC_VOLT|AC_FR|TIME)",
    flags=re.I,
)
_RECONN_TYPES = frozenset(
    {"reconnect", "chonglian", "reconn", "重连", "重联", "重连测试"}
)
_SKIP_RECONN_WRITE = frozenset({"outp", "output"})
_WIDGET_PREFIXES = (
    "textEdit_",
    "comboBox_",
    "checkBox_",
    "radio_",
    "radioButton_",
    "lineEdit_",
    "spinBox_",
)
_DC_IV_WIDGETS = {
    "Vmp": "textEdit_S1_DC1_VOLT",
    "Imp": "textEdit_S1_DC1_CURR",
    "Voc": "textEdit_S1_DC1_Voc",
    "Isc": "textEdit_S1_DC1_Isc",
    "PF": "textEdit_S1_DC1_PF",
}


def normalize_execution_mode(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    # 仅显式 blockly_interpret（及同义 interpret）才进灰度；勿认 "blockly"/"b" 以免误开
    if s in ("blockly_interpret", "interpret"):
        return EXECUTION_BLOCKLY_INTERPRET
    return EXECUTION_DIALOG_APPEND


def parse_blockly_write_steps(code: str) -> List[Dict[str, str]]:
    """解析 EQID^…,write^key^val^unit; → 保序步骤。"""
    out: List[Dict[str, str]] = []
    for m in re.finditer(
        r"EQID\^([^,]+),write\^([^;\n]+);",
        code or "",
        flags=re.I,
    ):
        equ = (m.group(1) or "").strip()
        rest = (m.group(2) or "").strip()
        parts = rest.split("^")
        key = (parts[0] or "").strip() if parts else ""
        val = (parts[1] or "").strip() if len(parts) > 1 else ""
        unit = (parts[2] or "").strip() if len(parts) > 2 else ""
        if not key:
            continue
        out.append({"equId": equ, "writeKey": key, "value": val, "unit": unit})
    return out


def ovuf_segment_order_from_steps(steps: Sequence[Dict[str, Any]]) -> List[int]:
    """从积木步骤推断扫段顺序（首次出现的 S3~S8）。删掉的段不会出现。"""
    order: List[int] = []
    seen = set()
    for st in steps or []:
        key = str(st.get("writeKey") or st.get("blocklyName") or "")
        sn: Optional[int] = None
        m = _OVUF_SEG_FIELD_RE.search(key)
        if m:
            sn = int(m.group(1))
        else:
            m2 = _OVUF_SCAN_TYPE_RE.search(key)
            if m2:
                sn = int(m2.group(1))
        if sn is None or sn in seen:
            continue
        seen.add(sn)
        order.append(sn)
    return order


def plan_from_blockly(
    code: str,
    *,
    procedure_steps: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """生成可观测执行计划（不驱动设备）。"""
    writes = parse_blockly_write_steps(code or "")
    if not writes and procedure_steps:
        for i, row in enumerate(procedure_steps):
            if not isinstance(row, dict):
                continue
            key = str(row.get("blocklyName") or row.get("writeKey") or "").strip()
            if not key:
                continue
            writes.append(
                {
                    "equId": str(row.get("equId") or ""),
                    "writeKey": key,
                    "value": str(row.get("value") or ""),
                    "unit": str(row.get("unit") or ""),
                    "index": str(row.get("index") or i + 1),
                }
            )
    seg_order = ovuf_segment_order_from_steps(writes)
    reconn_order = reconnect_points_from_steps(writes)
    widget_writes = [
        w
        for w in writes
        if str(w.get("writeKey") or "").startswith(
            ("textEdit_", "comboBox_", "checkBox_", "radio_", "spinBox_")
        )
    ]
    return {
        "steps": writes,
        "widgetWrites": widget_writes,
        "ovufSegmentOrder": seg_order,
        "reconnectPointOrder": reconn_order,
        "stepCount": len(writes),
    }


def _set_checkbox(ui: Any, name: str, on: bool) -> None:
    cb = getattr(ui, name, None)
    if cb is None:
        return
    try:
        if hasattr(cb, "setChecked"):
            cb.setChecked(bool(on))
        elif hasattr(cb, "setCheckState"):
            from PyQt5.QtCore import Qt  # type: ignore

            cb.setCheckState(Qt.Checked if on else Qt.Unchecked)
    except Exception:
        pass


def sync_ovuf_checkboxes_from_plan(ui: Any, plan: Dict[str, Any]) -> List[int]:
    """按积木出现的扫段开关 Dialog checkBox_S3~S8；返回启用顺序。

    积木未带任何 S3~S8 字段时不改 Dialog 勾选（保持 handoff/表单原状）。
    """
    order = list(plan.get("ovufSegmentOrder") or [])
    if not order:
        try:
            ui._iot_blockly_segment_order = []
        except Exception:
            pass
        return []
    enabled = set(order)
    for sn in (3, 4, 5, 6, 7, 8):
        _set_checkbox(ui, f"checkBox_S{sn}", sn in enabled)
    try:
        ui._iot_blockly_segment_order = list(order)
    except Exception:
        pass
    return order


def apply_widget_writes_from_plan(
    ui: Any,
    plan: Dict[str, Any],
    *,
    apply_widget_values: Optional[Callable[[Any, Dict[str, Any]], List[str]]] = None,
) -> List[str]:
    """把积木 write^textEdit_/comboBox_ 保序合并后写入 Dialog。"""
    widgets: Dict[str, Any] = {}
    for w in plan.get("widgetWrites") or []:
        key = str(w.get("writeKey") or "").strip()
        if not key:
            continue
        widgets[key] = w.get("value")
        unit = str(w.get("unit") or "").strip()
        if unit and key.startswith("textEdit_"):
            ukey = key.replace("textEdit_", "comboBox_", 1)
            if ukey not in widgets:
                widgets[ukey] = unit
    if not widgets:
        return []
    if apply_widget_values is None:
        from utils.iot_ui_handoff import apply_widget_values as _apply

        apply_widget_values = _apply
    return list(apply_widget_values(ui, widgets) or [])


def shadow_compare_plan(
    plan: Dict[str, Any],
    *,
    procedure_steps: Optional[Sequence[Dict[str, Any]]] = None,
    widgets: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """影子对照：积木步骤 vs procedureSteps / widgets（不驱动设备）。"""
    keys_plan = [str(s.get("writeKey") or "") for s in (plan.get("steps") or [])]
    keys_proc: List[str] = []
    for row in procedure_steps or []:
        if isinstance(row, dict):
            keys_proc.append(str(row.get("blocklyName") or row.get("writeKey") or ""))
    missing_in_proc = [k for k in keys_plan if k and k not in keys_proc]
    extra_in_proc = [k for k in keys_proc if k and k not in keys_plan]
    w = widgets if isinstance(widgets, dict) else {}
    widget_mismatches: List[str] = []
    for step in plan.get("widgetWrites") or []:
        key = str(step.get("writeKey") or "")
        if not key or key not in w:
            continue
        if str(w.get(key) or "") != str(step.get("value") or ""):
            widget_mismatches.append(key)
    return {
        "planStepCount": len(keys_plan),
        "procedureStepCount": len(keys_proc),
        "missingInProcedure": missing_in_proc[:40],
        "extraInProcedure": extra_in_proc[:40],
        "widgetMismatches": widget_mismatches[:40],
        "ovufSegmentOrder": list(plan.get("ovufSegmentOrder") or []),
    }


def reconnect_points_from_steps(steps: Sequence[Dict[str, Any]]) -> List[int]:
    """积木里出现的重联点 1…5，按首次出现顺序。对应对话框步骤 S3…S7。

    第一组 VOLT/FREQ 是上电。后面的电压，或采集时长，才是重联点。
    """
    order: List[int] = []
    seen = set()
    volt_seen = 0
    meas_seen = 0
    for st in steps or []:
        key = str(st.get("writeKey") or st.get("blocklyName") or "")
        idx: Optional[int] = None
        matched = _RECONN_WRITE_RE.match(key)
        if matched:
            idx = int(matched.group(1))
        elif key.upper() == "VOLT":
            volt_seen += 1
            if volt_seen > 1:
                idx = volt_seen - 1
        elif key.lower() == "meastime":
            meas_seen += 1
            idx = meas_seen
        else:
            widget = _RECONN_WIDGET_RE.search(key)
            if widget:
                idx = int(widget.group(1)) - 2
        if idx is None or idx < 1 or idx > 5 or idx in seen:
            continue
        seen.add(idx)
        order.append(idx)
    return order


def _check_on(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in ("1", "true", "yes", "on", "开", "开启")


def _analyzer_step_on(key: str) -> bool:
    return key.startswith(
        (
            "checkBox_Set",
            "radio_wt",
            "radio_dew",
            "radio_S2",
            "radioButton_S2",
        )
    )


def reconnect_widgets_from_steps(steps: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """积木写值 → 重连对话框。

    交流上电、直流 IV、功率分析仪勾选、重联点都写进去。
    积木没写到的勾选不动。上电 OUT ON 写到交流开关；链尾的 OUT OFF 不再把它关掉。
    """
    out: Dict[str, Any] = {}
    saw_dc = False
    saw_analyzer_on = False
    saw_out_on = False
    saw_startup_volt = False
    saw_startup_freq = False
    point_volt = 0
    point_freq = 0
    point_meas = 0
    for st in steps or []:
        key = str(st.get("writeKey") or "")
        if not key or key.lower().startswith("solar_"):
            continue
        if key.lower() in _SKIP_RECONN_WRITE:
            raw_out = str(st.get("value") or "").strip().upper()
            if raw_out in ("ON", "1", "开启"):
                saw_out_on = True
                out["comboBox_S1_AC"] = "开启"
            elif raw_out in ("OFF", "0", "关闭") and not saw_out_on:
                out["comboBox_S1_AC"] = "关闭"
            continue
        value = st.get("value")
        unit = str(st.get("unit") or "").strip()
        matched = _RECONN_WRITE_RE.match(key)
        if matched:
            idx = int(matched.group(1))
            sn = idx + 2
            kind = matched.group(2).lower()
            if kind == "volt":
                out[f"textEdit_S{sn}_AC_VOLT"] = value
            elif kind == "freq":
                out[f"textEdit_S{sn}_AC_FR"] = value
            elif kind == "time":
                out[f"textEdit_S{sn}_TIME"] = value
                if unit:
                    out[f"comboBox_S{sn}_TIME"] = unit
            continue
        if key == "VOLT":
            if not saw_startup_volt:
                saw_startup_volt = True
                out["textEdit_S1_AC_VOLT"] = value
                out["textEdit_S1_AC_VOLT_2"] = value
                out["textEdit_S1_AC_VOLT_3"] = value
            else:
                point_volt += 1
                if 1 <= point_volt <= 5:
                    out["textEdit_S%d_AC_VOLT" % (point_volt + 2)] = value
            continue
        if key == "FREQ":
            if not saw_startup_freq:
                saw_startup_freq = True
                out["textEdit_S1_AC_FR"] = value
            else:
                point_freq += 1
                if 1 <= point_freq <= 5:
                    out["textEdit_S%d_AC_FR" % (point_freq + 2)] = value
            continue
        if key.lower() == "meastime":
            point_meas += 1
            if 1 <= point_meas <= 5:
                out["textEdit_S%d_TIME" % (point_meas + 2)] = value
                if unit:
                    out["comboBox_S%d_TIME" % (point_meas + 2)] = unit
            continue
        if key.lower() == "boottime":
            out["textEdit_S1_TIME"] = value
            if unit:
                out["comboBox_S1_TIME"] = unit
            continue
        if key == "Single_or_Three_Phase":
            raw = str(value or "").strip()
            out["comboBox_S1_AC_2"] = "单相" if raw in ("Single", "单相", "1") else "三相"
            continue
        if key == "WaitTime":
            out["textEdit_S1_ACWaitTIME"] = value
            if unit:
                out["comboBox_S1_ACWaitTIME"] = unit
            continue
        if key in _DC_IV_WIDGETS:
            saw_dc = True
            out[_DC_IV_WIDGETS[key]] = value
            continue
        if key.startswith(_WIDGET_PREFIXES):
            if key.startswith(("checkBox_", "radio")):
                on = _check_on(value)
                out[key] = on
                if on and _analyzer_step_on(key):
                    saw_analyzer_on = True
            else:
                out[key] = value
    if saw_dc:
        out["checkBox_S1_DC1"] = True
    if saw_analyzer_on:
        out["checkBox_S2"] = True
    return out


def sync_reconnect_checkboxes_from_plan(ui: Any, plan: Dict[str, Any]) -> List[int]:
    """按积木里的重联点开关 checkBox_S3~S7。积木没写重联点时不改勾选。"""
    order = list(plan.get("reconnectPointOrder") or [])
    if not order:
        return []
    enabled = set(order)
    for idx in range(1, 6):
        _set_checkbox(ui, f"checkBox_S{idx + 2}", idx in enabled)
    return order


def _interpret_kind(test_type: str) -> str:
    key = str(test_type or "").strip().lower().replace("-", "_")
    if key in ("ovuf", "guoqianya_pin", "volt_freq"):
        return "ovuf"
    if key in _RECONN_TYPES:
        return "reconnect"
    return ""


def _interpret_reconnect(
    *,
    ui: Any,
    params: Dict[str, Any],
    append_fn: Optional[Callable[[], None]],
    log: Callable[[str], None],
    apply_widget_values: Optional[Callable[[Any, Dict[str, Any]], List[str]]],
) -> Tuple[bool, str, Dict[str, Any]]:
    """按积木里的重联点填对话框，再走原来的重连追加一次。"""
    code = str((params or {}).get("blocklyCode") or (params or {}).get("blockly_code") or "")
    proc = (params or {}).get("procedureSteps")
    plan = plan_from_blockly(
        code, procedure_steps=proc if isinstance(proc, list) else None
    )
    if not plan.get("steps"):
        fb = (params or {}).get("fallbackDialogAppend", True)
        msg = "积木步骤为空"
        log(msg + ("，回退 Append" if fb else ""))
        if fb is False:
            return True, msg, {"plan": plan, "appended": False}
        return False, msg, {"plan": plan}

    detail: Dict[str, Any] = {"plan": plan, "mode": EXECUTION_BLOCKLY_INTERPRET}

    def _append_once(fallback: bool) -> Tuple[bool, str, Dict[str, Any]]:
        """追加只进一次。失败不再重试，交给交接记失败，避免队列叠两遍。"""
        if not append_fn:
            return True, "无 append 回调", {**detail, "appended": False}
        try:
            append_fn()
        except Exception as exc:
            log(f"blockly_interpret 重连追加失败: {exc}")
            detail["error"] = str(exc)
            detail["appendError"] = True
            detail["appended"] = False
            return True, f"append_failed:{exc}", detail
        detail["appended"] = True
        if fallback:
            detail["fallback"] = True
            return True, "fallback_append", detail
        detail["segmentPasses"] = order or "dialog_checkboxes"
        return True, "ok_reconnect_append", detail

    order: List[int] = []
    try:
        widgets = reconnect_widgets_from_steps(plan.get("steps") or [])
        missing: List[str] = []
        if widgets:
            if apply_widget_values is None:
                from utils.iot_ui_handoff import apply_widget_values as _apply

                apply_widget_values = _apply
            missing = list(apply_widget_values(ui, widgets) or [])
        detail["missingWidgets"] = missing
        order = sync_reconnect_checkboxes_from_plan(ui, plan)
        detail["reconnectPointOrder"] = order
        log(
            f"blockly_interpret 重连 计划 steps={plan.get('stepCount')} "
            f"points={order} missing={len(missing)}"
        )
    except Exception as exc:
        fb = (params or {}).get("fallbackDialogAppend", True)
        log(f"blockly_interpret 重连失败: {exc}")
        detail["error"] = str(exc)
        if fb is False:
            return True, f"interpret_failed:{exc}", {**detail, "appended": False}
        log("blockly_interpret 重连失败，回退 Dialog Append")
        return _append_once(True)
    return _append_once(False)


def try_run_blockly_interpret(
    *,
    ui: Any,
    test_type: str,
    params: Dict[str, Any],
    append_fn: Optional[Callable[[], None]],
    log: Optional[Callable[[str], None]] = None,
    apply_widget_values: Optional[Callable[[Any, Dict[str, Any]], List[str]]] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    尝试按积木解释执行 OVUF。

    返回 (handled, message, detail)：
    - handled=False：调用方应走原 Append
    - handled=True：已按积木路径处理（含回退 Append）
    """
    _log = log or (lambda _m: None)
    mode = normalize_execution_mode(
        (params or {}).get("executionMode") or (params or {}).get("execution_mode")
    )
    if mode != EXECUTION_BLOCKLY_INTERPRET:
        return False, "executionMode!=blockly_interpret", {}
    kind = _interpret_kind(test_type)
    if not kind:
        _log(f"blockly_interpret 暂不支持 testType={test_type}，回退 Append")
        return False, "unsupported_test_type", {"testType": test_type}
    if kind == "reconnect":
        return _interpret_reconnect(
            ui=ui,
            params=params,
            append_fn=append_fn,
            log=_log,
            apply_widget_values=apply_widget_values,
        )

    code = str((params or {}).get("blocklyCode") or (params or {}).get("blockly_code") or "")
    proc = (params or {}).get("procedureSteps")
    plan = plan_from_blockly(
        code, procedure_steps=proc if isinstance(proc, list) else None
    )
    if not plan.get("steps"):
        fb = (params or {}).get("fallbackDialogAppend", True)
        msg = "积木步骤为空"
        _log(msg + ("，回退 Append" if fb else ""))
        if fb is False:
            return True, msg, {"plan": plan, "appended": False}
        return False, msg, {"plan": plan}

    detail: Dict[str, Any] = {"plan": plan, "mode": mode}
    try:
        missing = apply_widget_writes_from_plan(
            ui, plan, apply_widget_values=apply_widget_values
        )
        detail["missingWidgets"] = missing
        order = sync_ovuf_checkboxes_from_plan(ui, plan)
        detail["ovufSegmentOrder"] = order
        _log(
            f"blockly_interpret OVUF 计划 steps={plan.get('stepCount')} "
            f"segments={order} missing={len(missing)}"
        )

        if not append_fn:
            return True, "无 append 回调", {**detail, "appended": False}

        # 积木未声明任何 S3~S8 扫段字段：尊重 Dialog 勾选，整段 Append 一次
        # （勿把「Dialog 已勾选的段」拆成多次 Append，否则会改跑法）
        if not order:
            append_fn()
            detail["appended"] = True
            detail["segmentPasses"] = "dialog_checkboxes"
            return True, "ok_single_append", detail

        # 按积木段序逐段 Append（每段只勾选一个 checkBox），实现拖块改序
        saved = {}
        for sn in (3, 4, 5, 6, 7, 8):
            cb = getattr(ui, f"checkBox_S{sn}", None)
            saved[sn] = bool(cb.isChecked()) if cb is not None and hasattr(cb, "isChecked") else False

        sw = None
        try:
            import SCPITestWave as sw  # type: ignore  # 与 handoff 同进程
        except Exception:
            sw = None

        segs = list(order)
        for i, sn in enumerate(segs):
            for n in (3, 4, 5, 6, 7, 8):
                _set_checkbox(ui, f"checkBox_S{n}", n == sn)
            # 首段覆盖队列，后续追加
            if sw is not None:
                try:
                    sw.strAddTestFlag = "0" if i == 0 else "1"
                except Exception:
                    pass
            append_fn()
            _log(f"blockly_interpret 已追加扫段 S{sn} ({i + 1}/{len(segs)})")

        for sn, on in saved.items():
            _set_checkbox(ui, f"checkBox_S{sn}", on)

        detail["appended"] = True
        detail["segmentPasses"] = segs
        return True, "ok_segmented", detail
    except Exception as exc:
        fb = (params or {}).get("fallbackDialogAppend", True)
        _log(f"blockly_interpret 失败: {exc}")
        detail["error"] = str(exc)
        if fb is False:
            return True, f"interpret_failed:{exc}", {**detail, "appended": False}
        _log("blockly_interpret 失败，回退 Dialog Append")
        if append_fn:
            append_fn()
            detail["appended"] = True
            detail["fallback"] = True
            return True, "fallback_append", detail
        return True, f"interpret_failed:{exc}", detail


def format_plan_log_lines(plan: Dict[str, Any], *, limit: int = 40) -> List[str]:
    lines = [
        f"blockly plan steps={plan.get('stepCount')} "
        f"ovufSegments={plan.get('ovufSegmentOrder')}"
    ]
    for i, st in enumerate((plan.get("steps") or [])[:limit]):
        lines.append(
            f"  [{i + 1}] {st.get('writeKey')}={st.get('value')}"
            f"{('^' + st['unit']) if st.get('unit') else ''}"
        )
    return lines
