# -*- coding: utf-8 -*-
"""国家标准 → Dialog 控件回填（闪变/谐波等共用，避免循环导入 handoff）。"""
from __future__ import annotations

from typing import Any


def get_ui_control_value(ctrl: Any) -> Any:
    """读出控件当前值，供切换标准时恢复基线。"""
    if ctrl is None:
        return None
    try:
        from PyQt5.QtWidgets import (
            QCheckBox,
            QComboBox,
            QDoubleSpinBox,
            QLineEdit,
            QSpinBox,
            QTextEdit,
        )
    except Exception:
        QCheckBox = QComboBox = QDoubleSpinBox = QLineEdit = QSpinBox = QTextEdit = ()  # type: ignore
    try:
        if QCheckBox and isinstance(ctrl, QCheckBox):
            return bool(ctrl.isChecked())
        if QComboBox and isinstance(ctrl, QComboBox):
            return str(ctrl.currentText() or "")
        if (QSpinBox and isinstance(ctrl, QSpinBox)) or (QDoubleSpinBox and isinstance(ctrl, QDoubleSpinBox)):
            return ctrl.value()
        if QTextEdit and isinstance(ctrl, QTextEdit):
            return str(ctrl.toPlainText() or "")
        if QLineEdit and isinstance(ctrl, QLineEdit):
            return str(ctrl.text() or "")
        if hasattr(ctrl, "isChecked") and hasattr(ctrl, "setChecked"):
            return bool(ctrl.isChecked())
        if hasattr(ctrl, "currentText"):
            return str(ctrl.currentText() or "")
        if hasattr(ctrl, "toPlainText"):
            return str(ctrl.toPlainText() or "")
        if hasattr(ctrl, "text") and callable(ctrl.text):
            return str(ctrl.text() or "")
        if hasattr(ctrl, "value") and callable(ctrl.value):
            return ctrl.value()
    except Exception:
        return None
    return None


def _standard_ui_keys(defaults: dict) -> list:
    keys = []
    for key in (defaults or {}):
        sk = str(key)
        if not sk or sk.startswith("_") or sk in ("solarStandard", "solar_standard", "standard"):
            continue
        keys.append(sk)
    return keys


def set_ui_control_value(ctrl: Any, value: Any) -> bool:
    """按控件类型写值。"""
    if ctrl is None:
        return False
    try:
        from PyQt5.QtWidgets import (
            QCheckBox,
            QComboBox,
            QDoubleSpinBox,
            QLineEdit,
            QSpinBox,
            QTextEdit,
        )
    except Exception:
        return False
    if isinstance(ctrl, QCheckBox):
        ctrl.setChecked(
            value in (True, "1", 1, "true", "True", "on", "ON", "yes", "YES")
        )
        return True
    if isinstance(ctrl, (QSpinBox, QDoubleSpinBox)):
        try:
            ctrl.setValue(int(float(value)))
            return True
        except (TypeError, ValueError):
            return False
    if isinstance(ctrl, QComboBox):
        text = str(value)
        idx = ctrl.findText(text)
        if idx >= 0:
            ctrl.setCurrentIndex(idx)
            return True
        for i in range(ctrl.count()):
            if str(ctrl.itemText(i)).strip() == text.strip():
                ctrl.setCurrentIndex(i)
                return True
        return False
    if isinstance(ctrl, QTextEdit):
        ctrl.setPlainText(str(value))
        return True
    if isinstance(ctrl, QLineEdit):
        ctrl.setText(str(value))
        return True
    if hasattr(ctrl, "setPlainText"):
        ctrl.setPlainText(str(value))
        return True
    if hasattr(ctrl, "setText"):
        ctrl.setText(str(value))
        return True
    if hasattr(ctrl, "setValue"):
        try:
            ctrl.setValue(int(float(value)))
            return True
        except Exception:
            return False
    return False


def _combo_index_for_legacy_profile(combo: Any, sid: str) -> int:
    """旧任务存的是 thai/de_vde。新下拉是 utoo id，按工况档对上，泰国优先 PEA。"""
    profile = str(sid or "").strip().lower()
    if not profile:
        return -1
    try:
        from utils.utoo_standards import is_catalog_id, profile_id_for_catalog_id
    except Exception:
        return -1
    if is_catalog_id(profile):
        return -1
    first = -1
    for i in range(combo.count()):
        data = str(combo.itemData(i) or "")
        if not is_catalog_id(data):
            continue
        if profile_id_for_catalog_id(data) != profile:
            continue
        if first < 0:
            first = i
        if profile == "thai" and str(combo.itemText(i) or "").strip().lower().startswith("pea"):
            return i
    return first


def sync_standard_combo(ui: Any, sid: str) -> None:
    """同步 comboBox_SolarStandard 选中项（阻信号，避免二次回填）。"""
    combo = getattr(ui, "comboBox_SolarStandard", None)
    if combo is None or not hasattr(combo, "findData"):
        return
    idx = combo.findData(sid)
    if idx < 0:
        for i in range(combo.count()):
            if combo.itemData(i) == sid:
                idx = i
                break
    if idx < 0:
        idx = _combo_index_for_legacy_profile(combo, sid)
    if idx >= 0 and combo.currentIndex() != idx:
        blocked = combo.blockSignals(True)
        try:
            combo.setCurrentIndex(idx)
        finally:
            combo.blockSignals(blocked)


def apply_defaults_dict_to_ui(
    ui: Any,
    defaults: dict,
    *,
    force: bool = True,
) -> None:
    """把 defaults 字典写到 Dialog；跳过 _ 元数据与 solarStandard。

    切换标准时，上一套标准写过、这一套没有的键恢复成首次回填前的基线，
    避免 PEA 的 220 V 留在没有额定电压的标准上。
    """
    new_keys = set(_standard_ui_keys(defaults or {}))
    baseline = getattr(ui, "_solar_standard_baseline", None)
    if not isinstance(baseline, dict):
        baseline = {}
        setattr(ui, "_solar_standard_baseline", baseline)
    prev_keys = getattr(ui, "_solar_standard_applied_keys", set()) or set()
    for key in set(prev_keys) | new_keys:
        if key in baseline:
            continue
        baseline[key] = get_ui_control_value(getattr(ui, key, None))
    if force:
        for key in set(prev_keys) - new_keys:
            if key in baseline and baseline[key] is not None:
                set_ui_control_value(getattr(ui, key, None), baseline[key])
    for key, val in (defaults or {}).items():
        sk = str(key)
        if sk.startswith("_") or sk in ("solarStandard", "solar_standard", "standard"):
            continue
        ctrl = getattr(ui, sk, None)
        if ctrl is None:
            continue
        if not force:
            try:
                if hasattr(ctrl, "toPlainText") and str(ctrl.toPlainText() or "").strip():
                    continue
                if hasattr(ctrl, "text") and not hasattr(ctrl, "currentText"):
                    t = ctrl.text() if callable(ctrl.text) else ""
                    if str(t or "").strip():
                        continue
            except Exception:
                pass
        set_ui_control_value(ctrl, val)
    setattr(ui, "_solar_standard_applied_keys", new_keys)
