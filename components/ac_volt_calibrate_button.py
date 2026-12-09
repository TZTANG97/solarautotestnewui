# -*- coding: utf-8 -*-
"""测试 PU、静态 QU、动态 QU：试验里超差的功率档，用本页按钮修。"""
from __future__ import annotations

import re
import time

from PyQt5 import QtWidgets

from utils.ac_voltage_calibrate import (
    MAX_ATTEMPTS,
    SETTLE_S,
    TOLERANCE_V,
    calibrate_current,
    voltage_tokens,
)

BUTTON_NAME = "pushButton_AcVoltRepair"
LABEL_NAME = "label_AcVoltCalibrate"

_TIP = (
    "试验跑完后，功率档交流电压和目标相差超过 1 V 的点记在这里。"
    "点这个按钮才改交流源，把功率计收到相差 1 V 以内（最多 5 次）。"
    "不开测前去校。不改页面上的电压。正在录波或试验没停时不能用。"
)


def place_repair_button(layout, ui, project):
    """只放在测试 PU、静态 QU、动态 QU 自己的页顶，不放进总试验栏。"""
    button = QtWidgets.QPushButton("修复电压误差")
    button.setObjectName(BUTTON_NAME)
    button.setToolTip(_TIP)
    button.setStyleSheet(
        "QPushButton { background-color: #2563eb; color: white; border: none; "
        "border-radius: 4px; padding: 6px 14px; font-size: 12px; font-weight: bold; }"
        "QPushButton:hover { background-color: #1d4ed8; }"
        "QPushButton:disabled { background-color: #94a3b8; color: white; }"
    )
    layout.addWidget(button)
    button.clicked.connect(lambda: _on_repair(str(project or ""), button))
    setattr(ui, BUTTON_NAME, button)
    return button


def _on_repair(project, button) -> None:
    if button.property("busy"):
        return
    if _test_is_running():
        QtWidgets.QMessageBox.warning(button.window(), "修复电压误差", "试验进行中，等结束再修")
        return
    from utils.ac_voltage_guard import list_errors, list_gaps

    findings = list_errors(project)
    if not findings:
        if list_gaps(project):
            text = "这次没有可修的超差。有功率档没比全，先看结束时的提示。"
        else:
            text = "这次没有超过 1 V 的功率档。"
        QtWidgets.QMessageBox.information(button.window(), "修复电压误差", text)
        return
    button.setProperty("busy", True)
    button.setEnabled(False)
    try:
        result = _device_io("AcVoltRepair", lambda: _repair_connected(findings))
    except Exception as exc:
        result = {"ok": False, "message": "修复失败：%s" % exc}
    _show_result(button, None, result)


def _repair_connected(findings):
    """按记下的超差点逐档改源。不改页面。"""
    lines = []
    ok = True
    for finding in findings:
        result = _calibrate_connected(
            finding.get("targets") or {},
            finding.get("phase") or "单相",
            finding.get("freq") or "50",
        )
        text = str((result or {}).get("message") or "")
        lines.append("%s：%s" % (finding.get("label") or "功率档", text))
        if not (result or {}).get("ok"):
            ok = False
            break
    return {"ok": ok, "message": "\n".join(lines)}


def _plain(widget) -> str:
    if widget is None:
        return ""
    if hasattr(widget, "toPlainText"):
        return str(widget.toPlainText() or "").strip()
    return ""


def _targets_from_ui(ui):
    phase = ""
    combo = getattr(ui, "comboBox_S1_AC_2", None)
    if combo is not None and hasattr(combo, "currentText"):
        phase = str(combo.currentText() or "").strip()
    try:
        volt1 = float(_plain(getattr(ui, "textEdit_S1_AC_VOLT", None)))
    except ValueError:
        return None, phase, "交流电压1 不是数字"
    if phase == "三相":
        targets = {1: volt1}
        for element, name in ((2, "textEdit_S1_AC_VOLT_2"), (3, "textEdit_S1_AC_VOLT_3")):
            text = _plain(getattr(ui, name, None))
            if not text:
                targets[element] = volt1
                continue
            try:
                targets[element] = float(text)
            except ValueError:
                return None, phase, "交流电压%d 不是数字" % element
        return targets, phase, ""
    return {1: volt1}, phase or "单相", ""


def _freq_from_ui(ui) -> str:
    text = _plain(getattr(ui, "textEdit_S1_AC_FR", None))
    return text or "50"


def _ac_controller():
    import sys

    for name in ("SCPITestWave", "__main__"):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        ctrl = getattr(mod, "ac_controller", None)
        if ctrl is not None:
            return ctrl
    return None


def _last_int(text) -> int:
    nums = re.findall(r"\d+", str(text or ""))
    if not nums:
        return 0
    return int(nums[-1])


def _token_from_item_reply(reply: str) -> str:
    text = str(reply or "").strip()
    if text.upper().startswith(":NUMERIC"):
        parts = text.split(None, 1)
        text = parts[1] if len(parts) > 1 else ""
    return text.strip()


def _snapshot_items(ctrl):
    try:
        count = _last_int(ctrl.query(":NUMERIC:NORMAL:NUMBER?"))
    except Exception:
        return []
    items = []
    for index in range(1, count + 1):
        try:
            items.append(_token_from_item_reply(ctrl.query(":NUMERIC:NORMAL:ITEM%d?" % index)))
        except Exception:
            items.append("")
    return [item for item in items if item]


def _restore_items(ctrl, items) -> None:
    if not items:
        return
    try:
        ctrl.write(":NUMERIC:FORMAT ASCII")
        ctrl.write(":NUMERIC:NORMAL:NUMBER %d" % len(items))
        for index, token in enumerate(items, start=1):
            ctrl.write(":NUMERIC:NORMAL:ITEM%d %s" % (index, token))
    except Exception:
        return


def _program_voltage_items(ctrl, tokens):
    from utils.wt_scpi_items import item_echo_matches

    ctrl.write(":NUMERIC:FORMAT ASCII")
    ctrl.write(":NUMERIC:NORMAL:NUMBER %d" % len(tokens))
    accepted = []
    for index, token in enumerate(tokens, start=1):
        ctrl.write(":NUMERIC:NORMAL:ITEM%d %s" % (index, token))
        reply = ctrl.query(":NUMERIC:NORMAL:ITEM%d?" % index)
        if item_echo_matches(token, reply):
            accepted.append(token)
    if len(accepted) != len(tokens):
        return []
    ctrl.write(":NUMERIC:NORMAL:NUMBER %d" % len(accepted))
    for index, token in enumerate(accepted, start=1):
        ctrl.write(":NUMERIC:NORMAL:ITEM%d %s" % (index, token))
    return accepted


def _read_meter(ctrl, tokens):
    from utils.live_measure_read import parse_numeric_list
    from utils.wt_scale_probe import parse_probe_values

    raw = ctrl.query(":NUMERIC:NORMAL:VALUE?")
    values = parse_numeric_list(str(raw or ""))
    if len(values) == len(tokens) + 1:
        values = values[1:]
    named = parse_probe_values(tokens, values)
    reading = {}
    for token in tokens:
        parts = [part for part in token.split(",") if part.strip()]
        if len(parts) < 2 or not parts[1].isdigit():
            continue
        key = "U%s" % parts[1]
        if key not in named:
            continue
        reading[int(parts[1])] = named[key]
    return reading


def _clear_live_cache(collector) -> None:
    if collector is None:
        return
    try:
        from utils.live_measure_read import _wt_prepared

        _wt_prepared.pop(id(collector), None)
    except Exception:
        return


def _widget_alive(widget) -> bool:
    if widget is None:
        return False
    try:
        from PyQt5 import sip

        if sip.isdeleted(widget):
            return False
    except Exception:
        pass
    try:
        widget.objectName()
    except RuntimeError:
        return False
    return True


def _test_is_running() -> bool:
    import sys

    for name in ("SCPITestWave", "__main__"):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        if getattr(mod, "strTestStatusFlag", "") in ("运行", "暂停"):
            return True
    return False


def _device_io(job_id, work_fn):
    """走主程序的设备线程。主程序还没起来时就在当前线程做完。"""
    import sys

    for name in ("SCPITestWave", "__main__"):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        runner = getattr(mod, "_run_device_io", None)
        if runner is not None:
            return runner(job_id, work_fn)
    return work_fn()


def _calibrate_connected(targets, phase, freq):
    """在设备线程里写交流源、读功率计。不要碰界面控件。"""
    ac = _ac_controller()
    if ac is None or getattr(ac, "handle", None) is None:
        return {"ok": False, "message": "交流源还没连接"}
    from utils.wt_scpi_session import ensure_collector

    collector = ensure_collector()
    if collector is None:
        return {"ok": False, "message": "功率分析仪还没连接"}
    if collector.is_gather.is_set():
        return {"ok": False, "message": "正在录波，先停下来再校准，避免改掉正在记的测量项"}
    ctrl = getattr(collector, "_ctrl", None)
    if ctrl is None or not getattr(ctrl, "connected", False):
        return {"ok": False, "message": "功率分析仪还没连接"}

    from utils.wt_scale_probe import resolve_connected_model

    model = resolve_connected_model(ctrl)
    tokens = voltage_tokens(model, sorted(targets))

    def write_volts(setpoints):
        volts = {int(phase_no): float(value) for phase_no, value in setpoints.items()}
        try:
            ok = ac.write_phase_volts(phase, freq, volts)
        except Exception as exc:
            return False, "交流源写入失败：%s" % exc
        if not ok:
            return False, "交流源没有写下电压（检查连接和频率）"
        return True, ""

    snapshot = _snapshot_items(ctrl)

    def read_volts():
        try:
            accepted = _program_voltage_items(ctrl, tokens)
            if not accepted:
                return None, "功率计没有接受电压测量项 %s" % "、".join(tokens)
            return _read_meter(ctrl, accepted), ""
        except Exception as exc:
            return None, "读功率计失败：%s" % exc

    try:
        return calibrate_current(
            targets,
            write_volts,
            read_volts,
            time.sleep,
            tolerance=TOLERANCE_V,
            attempts=MAX_ATTEMPTS,
            settle_s=SETTLE_S,
        )
    finally:
        _restore_items(ctrl, snapshot)
        _clear_live_cache(collector)


def _show_result(button, label, result) -> None:
    if not _widget_alive(button):
        return
    button.setProperty("busy", False)
    button.setEnabled(True)
    message = ""
    ok = False
    if isinstance(result, dict):
        message = str(result.get("message") or "")
        ok = bool(result.get("ok"))
    elif result is None:
        message = "设备通信进行中，请稍候再校准"
    else:
        message = str(result)
    if _widget_alive(label):
        label.setText(message)
    parent = button.window() if _widget_alive(button) else None
    if ok:
        QtWidgets.QMessageBox.information(parent, "校准", message)
    else:
        QtWidgets.QMessageBox.warning(parent, "校准", message or "校准没有完成")


def _on_click(ui, button, label) -> None:
    if button.property("busy"):
        return
    targets, phase, error = _targets_from_ui(ui)
    if error:
        QtWidgets.QMessageBox.warning(button.window(), "校准", error)
        return
    if _test_is_running():
        QtWidgets.QMessageBox.warning(button.window(), "校准", "试验进行中，先停下来再校准")
        return
    button.setProperty("busy", True)
    button.setEnabled(False)
    if _widget_alive(label):
        label.setText("正在校准…")
    freq = _freq_from_ui(ui)
    try:
        result = _device_io(
            "AcVoltCalibrate",
            lambda: _calibrate_connected(targets, phase, freq),
        )
    except Exception as exc:
        result = {"ok": False, "message": "校准失败：%s" % exc}
    _show_result(button, label, result)
