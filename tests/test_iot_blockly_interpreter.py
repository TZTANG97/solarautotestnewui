# -*- coding: utf-8 -*-
"""光伏 Blockly 解释器：解析保序、扫段启用、默认不进 interpret。"""
from utils.iot_blockly_interpreter import (
    EXECUTION_BLOCKLY_INTERPRET,
    EXECUTION_DIALOG_APPEND,
    normalize_execution_mode,
    ovuf_segment_order_from_steps,
    parse_blockly_write_steps,
    plan_from_blockly,
    shadow_compare_plan,
    sync_ovuf_checkboxes_from_plan,
    try_run_blockly_interpret,
)


SAMPLE_CODE = """
ldw^control^start;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^DC1,write^Vmp^750^;
EQID^B1,write^textEdit_S1_TIME^2^min;
EQID^B1,write^textEdit_ovuf_grid_wait^5^s;
EQID^AC1,write^textEdit_S3_AC_VOLT_Start^230^;
EQID^AC1,write^textEdit_S3_AC_VOLT_End^255^;
EQID^AC1,write^textEdit_S5_AC_FR_Start^50^;
EQID^AC1,write^textEdit_S5_AC_FR_End^51.5^;
EQID^AC1,write^textEdit_S4_AC_VOLT_Start^230^;
EQID^AC1,write^textEdit_S4_AC_VOLT_End^182^;
EQID^B1,write^solar_guoqianya_pin^;
ldw^control^stop;
"""


def test_normalize_default_append():
    assert normalize_execution_mode(None) == EXECUTION_DIALOG_APPEND
    assert normalize_execution_mode("blockly_interpret") == EXECUTION_BLOCKLY_INTERPRET


def test_parse_preserves_order_and_skips_empty():
    steps = parse_blockly_write_steps(SAMPLE_CODE)
    keys = [s["writeKey"] for s in steps]
    assert keys[0] == "VOLT"
    assert "textEdit_S3_AC_VOLT_Start" in keys
    assert "textEdit_S5_AC_FR_Start" in keys
    assert "textEdit_S4_AC_VOLT_Start" in keys
    # 过压 → 过频 → 欠压（积木顺序，非自然 3,4,5）
    i3 = keys.index("textEdit_S3_AC_VOLT_Start")
    i5 = keys.index("textEdit_S5_AC_FR_Start")
    i4 = keys.index("textEdit_S4_AC_VOLT_Start")
    assert i3 < i5 < i4


def test_ovuf_segment_order_follows_blockly_not_natural():
    plan = plan_from_blockly(SAMPLE_CODE)
    assert plan["ovufSegmentOrder"] == [3, 5, 4]


def test_ovuf_segment_order_omits_deleted_scan():
    # 无 S5 字段 → 不含 5
    code = """
EQID^AC1,write^textEdit_S3_AC_VOLT_Start^230^;
EQID^AC1,write^textEdit_S4_AC_VOLT_End^182^;
"""
    assert ovuf_segment_order_from_steps(parse_blockly_write_steps(code)) == [3, 4]


class _FakeCb:
    def __init__(self, on=False):
        self._on = on

    def isChecked(self):
        return self._on

    def setChecked(self, v):
        self._on = bool(v)


class _FakeUi:
    def __init__(self):
        for sn in (3, 4, 5, 6, 7, 8):
            setattr(self, f"checkBox_S{sn}", _FakeCb(True))


def test_sync_checkboxes_disables_missing_segments():
    ui = _FakeUi()
    plan = plan_from_blockly(SAMPLE_CODE)
    order = sync_ovuf_checkboxes_from_plan(ui, plan)
    assert order == [3, 5, 4]
    assert ui.checkBox_S3.isChecked()
    assert ui.checkBox_S5.isChecked()
    assert ui.checkBox_S4.isChecked()
    assert not ui.checkBox_S6.isChecked()
    assert getattr(ui, "_iot_blockly_segment_order") == [3, 5, 4]


def test_try_run_skips_when_default_mode():
    calls = []
    handled, msg, _ = try_run_blockly_interpret(
        ui=_FakeUi(),
        test_type="ovuf",
        params={"executionMode": "dialog_append", "blocklyCode": SAMPLE_CODE},
        append_fn=lambda: calls.append(1),
    )
    assert handled is False
    assert calls == []


def test_try_run_segmented_append_in_blockly_order():
    ui = _FakeUi()
    passes = []

    def append_fn():
        on = [sn for sn in (3, 4, 5, 6, 7, 8) if getattr(ui, f"checkBox_S{sn}").isChecked()]
        passes.append(on)

    handled, msg, detail = try_run_blockly_interpret(
        ui=ui,
        test_type="ovuf",
        params={
            "executionMode": "blockly_interpret",
            "blocklyCode": SAMPLE_CODE,
            "fallbackDialogAppend": True,
        },
        append_fn=append_fn,
        apply_widget_values=lambda _ui, _w: [],
    )
    assert handled is True
    assert detail.get("appended") is True
    assert passes == [[3], [5], [4]]
    assert msg.startswith("ok_")


def test_shadow_compare_reports_segment_order():
    plan = plan_from_blockly(SAMPLE_CODE)
    cmp_ = shadow_compare_plan(plan, procedure_steps=[], widgets={})
    assert cmp_["ovufSegmentOrder"] == [3, 5, 4]
    assert cmp_["planStepCount"] > 0


def test_sync_empty_order_keeps_dialog_checkboxes():
    ui = _FakeUi()
    # 全部勾选后，空 order 不得清掉
    order = sync_ovuf_checkboxes_from_plan(ui, {"ovufSegmentOrder": []})
    assert order == []
    assert all(getattr(ui, f"checkBox_S{sn}").isChecked() for sn in (3, 4, 5, 6, 7, 8))


RECONN_CODE = """
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^Reconn1Volt^220^;
EQID^AC1,write^Reconn1Freq^50^;
EQID^B1,write^Reconn1Time^2.5^s;
EQID^AC1,write^Reconn3Volt^200^;
EQID^AC1,write^Reconn3Freq^49.5^;
EQID^B1,write^Reconn3Time^3^s;
EQID^B1,write^solar_reconnect^;
"""


def test_reconnect_points_follow_blockly_and_skip_missing():
    plan = plan_from_blockly(RECONN_CODE)
    assert plan["reconnectPointOrder"] == [1, 3]


def test_reconnect_default_mode_does_not_append():
    calls = []
    handled, msg, _ = try_run_blockly_interpret(
        ui=_FakeUi(),
        test_type="reconnect",
        params={"executionMode": "dialog_append", "blocklyCode": RECONN_CODE},
        append_fn=lambda: calls.append(1),
    )
    assert handled is False
    assert msg == "executionMode!=blockly_interpret"
    assert calls == []


def test_reconnect_interpret_writes_points_then_appends_once():
    ui = _FakeUi()
    written = {}
    passes = []

    def apply_widget_values(_ui, widgets):
        written.update(widgets)
        return []

    def append_fn():
        on = [sn for sn in (3, 4, 5, 6, 7) if getattr(ui, f"checkBox_S{sn}").isChecked()]
        passes.append(on)

    handled, msg, detail = try_run_blockly_interpret(
        ui=ui,
        test_type="reconnect",
        params={"executionMode": "blockly_interpret", "blocklyCode": RECONN_CODE},
        append_fn=append_fn,
        apply_widget_values=apply_widget_values,
    )
    assert handled is True
    assert msg == "ok_reconnect_append"
    assert detail.get("appended") is True
    assert written["textEdit_S3_AC_VOLT"] == "220"
    assert written["textEdit_S3_AC_FR"] == "50"
    assert written["textEdit_S3_TIME"] == "2.5"
    assert written["comboBox_S3_TIME"] == "s"
    assert written["textEdit_S5_AC_VOLT"] == "200"
    assert passes == [[3, 5]]
    assert not ui.checkBox_S4.isChecked()
    assert ui.checkBox_S8.isChecked()


def test_reconnect_append_failure_is_not_retried():
    calls = []

    def append_fn():
        calls.append(1)
        raise RuntimeError("直流赋值失败")

    handled, msg, detail = try_run_blockly_interpret(
        ui=_FakeUi(),
        test_type="reconnect",
        params={"executionMode": "blockly_interpret", "blocklyCode": RECONN_CODE},
        append_fn=append_fn,
        apply_widget_values=lambda *_a, **_k: [],
    )
    assert handled is True
    assert detail.get("appendError") is True
    assert detail.get("appended") is False
    assert calls == [1]
    assert msg.startswith("append_failed:")
    if not handled:
        append_fn()
    assert calls == [1]


def test_reconnect_without_points_keeps_dialog_checkboxes():
    ui = _FakeUi()
    passes = []

    def append_fn():
        on = [sn for sn in (3, 4, 5, 6, 7) if getattr(ui, f"checkBox_S{sn}").isChecked()]
        passes.append(on)

    code = """
EQID^AC1,write^VOLT^230^;
EQID^B1,write^solar_reconnect^;
"""
    handled, msg, detail = try_run_blockly_interpret(
        ui=ui,
        test_type="重连",
        params={"executionMode": "blockly_interpret", "blocklyCode": code},
        append_fn=append_fn,
        apply_widget_values=lambda *_a, **_k: [],
    )
    assert handled is True
    assert msg == "ok_reconnect_append"
    assert detail.get("segmentPasses") == "dialog_checkboxes"
    assert passes == [[3, 4, 5, 6, 7]]


CHAIN_CODE = """
EQID^AC1,write^Single_or_Three_Phase^Three;
EQID^AC1,write^VOLT^220^;
EQID^AC1,write^FREQ^50^;
EQID^AC1,write^OUTP^ON;
EQID^AC1,write^WaitTime^8^s;
EQID^DC1,write^Vmp^410^;
EQID^DC1,write^Imp^9^;
EQID^DC1,write^Voc^460^;
EQID^DC1,write^Isc^11^;
EQID^DC1,write^PF^80^;
EQID^WT1,write^checkBox_SetU^true^;
EQID^WT1,write^checkBox_SetI^false^;
EQID^WT1,write^radio_wt^true^;
EQID^AC1,write^Reconn1Volt^210^;
EQID^AC1,write^Reconn1Freq^50^;
EQID^B1,write^Reconn1Time^2^s;
EQID^AC1,write^Reconn2Volt^200^;
EQID^AC1,write^Reconn2Freq^49^;
EQID^B1,write^Reconn2Time^3^s;
EQID^B1,write^solar_reconnect^;
EQID^AC1,write^OUTP^OFF;
"""


def test_reconnect_chain_fills_dialog_then_appends_once():
    """积木整段：交流上电、直流、分析仪、重联点写进真对话框，只追加一次。默认模式不动。"""
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5 import QtWidgets

    from dialogs.Dialog_thaichonglian import Ui_Dialog_thaichonglian
    from utils.iot_ui_handoff import apply_widget_values

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaichonglian()
    ui.setupUi(dialog)
    page = ui._wtStacked.currentWidget()
    untouched = page.findChild(QtWidgets.QCheckBox, "checkBox_SetP")
    untouched.setChecked(True)
    ui.checkBox_S1_DC1.setChecked(False)
    ui.radio_dewetron.setChecked(True)
    ui.comboBox_S1_AC.setCurrentText("关闭")

    calls = []
    handled, msg, _ = try_run_blockly_interpret(
        ui=ui,
        test_type="reconnect",
        params={"executionMode": "dialog_append", "blocklyCode": CHAIN_CODE},
        append_fn=lambda: calls.append("append"),
        apply_widget_values=apply_widget_values,
    )
    assert handled is False
    assert msg == "executionMode!=blockly_interpret"
    assert calls == []
    assert ui.textEdit_S1_AC_VOLT.toPlainText() == "230"
    assert ui.comboBox_S1_AC.currentText() == "关闭"
    assert ui.radio_dewetron.isChecked()
    assert ui.checkBox_S3.isChecked()
    assert ui.checkBox_S5.isChecked()

    handled, msg, detail = try_run_blockly_interpret(
        ui=ui,
        test_type="重连",
        params={"executionMode": "blockly_interpret", "blocklyCode": CHAIN_CODE},
        append_fn=lambda: calls.append("append"),
        apply_widget_values=apply_widget_values,
    )
    assert handled is True
    assert msg == "ok_reconnect_append"
    assert detail.get("appended") is True
    assert calls == ["append"]
    assert ui.comboBox_S1_AC.currentText() == "开启"
    assert ui.comboBox_S1_AC_2.currentText() == "三相"
    assert ui.textEdit_S1_AC_VOLT.toPlainText() == "220"
    assert ui.textEdit_S1_AC_VOLT_2.toPlainText() == "220"
    assert ui.textEdit_S1_AC_VOLT_3.toPlainText() == "220"
    assert ui.textEdit_S1_AC_FR.toPlainText() == "50"
    assert ui.textEdit_S1_ACWaitTIME.toPlainText() == "8"
    assert ui.comboBox_S1_ACWaitTIME.currentText() == "秒"
    assert ui.checkBox_S1_DC1.isChecked()
    assert ui.textEdit_S1_DC1_VOLT.toPlainText() == "410"
    assert ui.textEdit_S1_DC1_CURR.toPlainText() == "9"
    assert ui.textEdit_S1_DC1_PF.toPlainText() == "80"
    assert page.findChild(QtWidgets.QCheckBox, "checkBox_SetU").isChecked()
    assert not page.findChild(QtWidgets.QCheckBox, "checkBox_SetI").isChecked()
    assert untouched.isChecked()
    assert ui.radio_wt3000.isChecked()
    assert ui.checkBox_S2.isChecked()
    assert ui.textEdit_S3_AC_VOLT.toPlainText() == "210"
    assert ui.comboBox_S3_TIME.currentText() == "秒"
    assert ui.textEdit_S4_AC_VOLT.toPlainText() == "200"
    assert ui.checkBox_S3.isChecked()
    assert ui.checkBox_S4.isChecked()
    assert not ui.checkBox_S5.isChecked()
    assert not ui.checkBox_S7.isChecked()
    dialog.deleteLater()
    app.processEvents()


def test_interpret_without_scan_fields_single_append():
    """真实实验常见：积木只有主块/等待，无 S3~S8 → 整段一次 Append。"""
    ui = _FakeUi()
    passes = []

    def append_fn():
        on = [sn for sn in (3, 4, 5, 6, 7, 8) if getattr(ui, f"checkBox_S{sn}").isChecked()]
        passes.append(on)

    code = """
EQID^DC1,write^Vmp^750^;
EQID^B1,write^textEdit_ovuf_grid_wait^5^s;
EQID^B1,write^solar_guoqianya_pin^;
"""
    handled, msg, detail = try_run_blockly_interpret(
        ui=ui,
        test_type="ovuf",
        params={"executionMode": "blockly_interpret", "blocklyCode": code},
        append_fn=append_fn,
        apply_widget_values=lambda *_a, **_k: [],
    )
    assert handled is True
    assert msg == "ok_single_append"
    assert detail.get("segmentPasses") == "dialog_checkboxes"
    assert len(passes) == 1
    assert passes[0] == [3, 4, 5, 6, 7, 8]


def test_reconnect_simulated_chain_from_iot_seed():
    """云端按表单种出重连积木，再交给工控机解释。不勾选时不改对话框勾选。"""
    import os
    from pathlib import Path

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    iot = Path(r"E:\IOT\iot")
    classic_path = iot / "app" / "services" / "solar_blockly_classic.py"
    mode_path = iot / "app" / "services" / "solar_execution_mode.py"
    if not classic_path.is_file() or not mode_path.is_file():
        import pytest

        pytest.skip("旁边没有 IOT 仓库")
    # 工控机自己也有 app 包。按文件加载，避免和云端 app.services 撞名。
    import importlib.util

    def _load(mod_name: str, path: Path):
        spec = importlib.util.spec_from_file_location(mod_name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    classic = _load("_iot_solar_blockly_classic", classic_path)
    mode = _load("_iot_solar_execution_mode", mode_path)
    classic_chain_code_lines = classic.classic_chain_code_lines
    prune_disabled_reconnect_code = classic.prune_disabled_reconnect_code
    apply_execution_mode_to_job_params = mode.apply_execution_mode_to_job_params
    from PyQt5 import QtWidgets

    from dialogs.Dialog_thaichonglian import Ui_Dialog_thaichonglian
    from utils.iot_ui_handoff import apply_widget_values

    widgets = {
        "comboBox_S1_AC_2": "三相",
        "textEdit_S1_AC_VOLT": "220",
        "textEdit_S1_AC_FR": "50",
        "textEdit_S1_ACWaitTIME": "8",
        "comboBox_S1_ACWaitTIME": "秒",
        "textEdit_S1_DC1_VOLT": "410",
        "textEdit_S1_DC1_CURR": "9",
        "textEdit_S1_DC1_Voc": "460",
        "textEdit_S1_DC1_Isc": "11",
        "textEdit_S1_DC1_PF": "80",
        "textEdit_S3_AC_VOLT": "210",
        "textEdit_S3_AC_FR": "50",
        "textEdit_S3_TIME": "2",
        "comboBox_S3_TIME": "秒",
        "textEdit_S4_AC_VOLT": "200",
        "textEdit_S4_AC_FR": "49",
        "textEdit_S4_TIME": "3",
        "comboBox_S4_TIME": "秒",
        "checkBox_S3": True,
        "checkBox_S4": True,
        "checkBox_S5": False,
        "checkBox_S6": False,
        "checkBox_S7": False,
        "checkBox_SetU": True,
    }
    code = "\n".join(
        classic_chain_code_lines(
            ac_equ_id="AC1",
            bench_equ_id="B1",
            dc_equ_id="DC1",
            test_blockly_name="solar_reconnect",
            test_type="reconnect",
            widgets=widgets,
        )
    )
    code = prune_disabled_reconnect_code(code, widgets)
    assert "write^VOLT^210^" in code
    assert "write^VOLT^200^" in code
    assert "write^VOLT^190^" not in code
    assert "Reconn" not in code
    assert "write^OUTP^OFF" in code

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaichonglian()
    ui.setupUi(dialog)
    ui.checkBox_S5.setChecked(True)
    ui.checkBox_S7.setChecked(True)
    ui.comboBox_S1_AC.setCurrentText("关闭")
    apply_widget_values(ui, {"checkBox_SetU": True})

    calls = []
    plain = {}
    apply_execution_mode_to_job_params(plain, {"executionMode": "dialog_append"})
    plain["blocklyCode"] = code
    handled, msg, _ = try_run_blockly_interpret(
        ui=ui,
        test_type="reconnect",
        params=plain,
        append_fn=lambda: calls.append("append"),
        apply_widget_values=apply_widget_values,
    )
    assert handled is False
    assert msg == "executionMode!=blockly_interpret"
    assert calls == []
    assert ui.checkBox_S5.isChecked()
    assert ui.checkBox_S7.isChecked()
    assert ui.comboBox_S1_AC.currentText() == "关闭"

    job = {"blocklyCode": code}
    apply_execution_mode_to_job_params(job, {"executionMode": "blockly_interpret"})
    handled, msg, detail = try_run_blockly_interpret(
        ui=ui,
        test_type="重连",
        params=job,
        append_fn=lambda: calls.append("append"),
        apply_widget_values=apply_widget_values,
    )
    assert job["executionMode"] == "blockly_interpret"
    assert handled is True
    assert msg == "ok_reconnect_append"
    assert detail.get("appended") is True
    assert calls == ["append"]
    assert ui.comboBox_S1_AC.currentText() == "开启"
    assert ui.comboBox_S1_AC_2.currentText() == "三相"
    assert ui.textEdit_S1_AC_VOLT.toPlainText() == "220"
    assert ui.textEdit_S1_AC_FR.toPlainText() == "50"
    assert ui.textEdit_S1_ACWaitTIME.toPlainText() == "8"
    assert ui.textEdit_S1_DC1_VOLT.toPlainText() == "410"
    assert ui.textEdit_S1_DC1_PF.toPlainText() == "80"
    assert ui.textEdit_S3_AC_VOLT.toPlainText() == "210"
    assert ui.textEdit_S4_AC_VOLT.toPlainText() == "200"
    assert ui.comboBox_S3_TIME.currentText() == "秒"
    assert ui.checkBox_S3.isChecked()
    assert ui.checkBox_S4.isChecked()
    assert not ui.checkBox_S5.isChecked()
    assert not ui.checkBox_S7.isChecked()
    page = ui._wtStacked.currentWidget()
    assert page.findChild(QtWidgets.QCheckBox, "checkBox_SetU").isChecked()
    dialog.deleteLater()
    app.processEvents()
