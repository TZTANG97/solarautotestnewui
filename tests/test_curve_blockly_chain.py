# -*- coding: utf-8 -*-
"""静态 MPPT、动态 MPPT、转换效率、Test_PU、低穿、快速电压、相角突变的积木下发整链。"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
import types
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QLineEdit,
    QPlainTextEdit,
    QRadioButton,
    QSpinBox,
    QTextEdit,
)

from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import execute_blockly_row, try_dispatch_blockly
from utils.blockly_experiments.staticmppt import (
    itech_factors,
    itech_get_iv,
    itech_resolver,
    queue_from_commands,
    settle_tenths,
)
from utils.time_helpers import SetTimeFunction

IOT_ROOT = Path(r"E:\IOT\iot")
CLASSIC_PATH = IOT_ROOT / "app" / "services" / "solar_blockly_classic.py"

AC_PROFILE = {
    "equId": "AC1",
    "equFirmName": "ITECH",
    "equNum": "IT7800",
    "deviceType": "ac",
    "matched": True,
    "commands": [
        {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
        {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
        {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
    ],
}
DC_PROFILE = {
    "equId": "DC1",
    "equFirmName": "ITECH",
    "equNum": "IT6000",
    "deviceType": "dc",
    "matched": True,
    "commands": [
        {"key": "Vmp", "comContent": "Vmp {1}", "mode": "write"},
        {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
    ],
}
# 这四个词是 Test_PU 句子里的试验参数，不在爱科交流源配置档里。
CASES = (
    "staticmppt",
    "dynamicmppt",
    "conversioneff",
    "testpu",
    "lvrt",
    "rapidvolt",
    "phasejump",
)
DIALOG = {
    "staticmppt": ("dialogs.Dialog_thaistaticmppttest", "Ui_Dialog_thaistaticmppttest"),
    "dynamicmppt": ("dialogs.Dialog_thaidynamicmppt", "Ui_Dialog_thaidynamicmppt"),
    "conversioneff": ("dialogs.Dialog_thaiconversioneff", "Ui_Dialog_thaiconversioneff"),
    "testpu": ("dialogs.Dialog_thaitestPU", "Ui_Dialog_thaitestPU"),
    "lvrt": ("dialogs.Dialog_thailvrt", "Ui_Dialog_thailvrt"),
    "rapidvolt": ("dialogs.Dialog_thairapidvolt", "Ui_Dialog_thairapidvolt"),
    "phasejump": ("dialogs.Dialog_thaiphasejump", "Ui_Dialog_thaiphasejump"),
}


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def classic():
    _stub_iot_db()
    if str(IOT_ROOT) not in sys.path:
        sys.path.insert(0, str(IOT_ROOT))
    spec = importlib.util.spec_from_file_location("_iot_classic_curve", CLASSIC_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["_iot_classic_curve"] = module
    spec.loader.exec_module(module)
    return module


def test_dialog_append_does_not_enter_the_interpreter(qapp, classic):
    for key in CASES:
        ui, dialog = _open(key)
        try:
            code = _code(classic, key, _harvest(ui))
            installed = []
            handled, _msg, detail = try_dispatch_blockly(
                {"executionMode": "dialog_append", "blocklyCode": code},
                log=lambda _line: None,
                install_rows=installed.append,
                store=_store(),
            )
            assert handled is False
            assert detail == {}
            assert installed == []
        finally:
            dialog.close()


@pytest.mark.parametrize("key", CASES)
def test_blockly_chain_matches_the_dialog(qapp, classic, key):
    ui, dialog = _open(key)
    try:
        _assert_chain(classic, key, ui)
    finally:
        dialog.close()


@pytest.mark.parametrize("key", CASES)
def test_sentence_overrides_the_old_form(qapp, classic, key):
    ui, dialog = _open(key)
    try:
        widgets = _harvest(ui)
        code = _code(classic, key, widgets)
        edited = _edit_sentence(key, code)
        assert edited != code
        before = ui.textEdit_S1_AC_VOLT.toPlainText()
        rows = _dispatch(edited, widgets)
        assert ui.textEdit_S1_AC_VOLT.toPlainText() == before
        _assert_override(key, ui, rows)
    finally:
        dialog.close()


def test_conversion_one_meter_puts_ac_and_dc_on_meter_1(qapp, classic):
    ui, dialog = _open("conversioneff")
    try:
        ui.radioButton_ConvOneMeter.setChecked(True)
        qapp.processEvents()
        ui.checkBox_ConvM1_Ac1.setChecked(True)
        ui.checkBox_ConvM1_Dc2.setChecked(True)
        page = ui._wtStacked.widget(0)
        for name in ("checkBox_SetP", "checkBox_SetElement1", "checkBox_SetElement2"):
            box = page.findChild(QCheckBox, name)
            if box is not None:
                box.setChecked(True)
        rows, _plan = _assert_chain(classic, "conversioneff", ui)
        pair = _wt_pair(rows)
        meters = pair.get("meters") or []
        assert len(meters) == 1
        assert meters[0]["slot"] == "wt1"
        assert meters[0]["ac_elements"]
        assert meters[0]["dc_elements"]
    finally:
        dialog.close()


def _assert_chain(classic, key, ui):
    widgets = _harvest(ui)
    code = _code(classic, key, widgets)
    assert ("solar_%s" % key) in code
    if key == "testpu":
        from utils.blockly_command_profile import resolve_script
        from utils.blockly_experiments.testpu import fill_blank_dc_channels

        fill_blank_dc_channels(ui, resolve_script(code, _store()))
        widgets = _harvest(ui)
    plan = _reference_plan(key, ui)
    assert plan.get("ok"), plan.get("error")
    actions = [{"op": "boot_time"}] if _minute_boot(code) else []
    expected = queue_from_commands(
        plan.get("commands") or [],
        actions,
        ui,
        settle_tenths(ui, plan) if key in ("staticmppt", "conversioneff") else [],
    )
    rows = _dispatch(code, widgets)
    _assert_same(key, rows, expected)
    _assert_power_on(ui, rows)
    _assert_shutdown(rows)
    _assert_no_ac_wait(rows)
    _assert_steps(key, ui, plan, rows, keep_boot=bool(actions))
    _walk(rows)
    return rows, plan


def _assert_power_on(ui, rows):
    phase = ui.comboBox_S1_AC_2.currentText()
    head = []
    outp = None
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            head.append(str(row[2]))
            if str(row[2]).startswith("OUTP"):
                outp = row
                break
    assert head, "没有交流上电"
    if phase == "单相":
        assert head[0] == "INST:PHAS SINGLE"
    elif phase == "三相":
        assert head[0] == "INST:PHAS THREE"
    volt = str(ui.textEdit_S1_AC_VOLT.toPlainText()).strip()
    freq = str(ui.textEdit_S1_AC_FR.toPlainText()).strip()
    assert any(item.startswith("VOLT %s" % volt) for item in head)
    assert any(item.startswith("FREQ %s" % freq) for item in head)
    assert outp is not None and str(outp[2]).startswith("OUTP ON")
    waited = SetTimeFunction(
        float(ui.textEdit_S1_ACWaitTIME.toPlainText() or "0"),
        ui.comboBox_S1_ACWaitTIME.currentText(),
    )
    assert int(float(outp[9])) == int(waited)


def _assert_shutdown(rows):
    ac_off = [
        index
        for index, row in enumerate(rows)
        if row[0] == "AC" and str(row[2]).strip().upper().startswith("OUTP OFF")
    ]
    dc_on = [
        index
        for index, row in enumerate(rows)
        if str(row[0]).startswith("DC") and str(row[2]).strip().upper() == "OUTP ON"
    ]
    dc_off = [
        index
        for index, row in enumerate(rows)
        if str(row[0]).startswith("DC") and str(row[2]).strip().upper().startswith("OUTP OFF")
    ]
    assert ac_off, "没有交流关机"
    if dc_on:
        assert dc_off, "直流开过，关机里没有 OUTP OFF"
        assert ac_off[-1] < dc_off[-1]


def _assert_no_ac_wait(rows):
    assert not any(row[0] == "AC" and row[1] == "wait" for row in rows)


def _assert_steps(key, ui, plan, rows, keep_boot):
    boot = _boot(ui)
    blockly = _blockly_tenths(rows)
    if keep_boot:
        assert blockly.count(boot) == 1
    else:
        assert boot not in blockly
    if key == "staticmppt":
        panel = ui.staticMpptPanel
        percents = [int(float(item)) for item in panel.enabled_percents()]
        assert panel.en50530_active()
        assert percents == [5, 10, 20, 30, 50, 75, 100]
        assert int(panel.point_dwell_01s()) == 1800
        assert int(panel.wait_dwell_01s()) == 1500
        assert ui.textEdit_S3_TOTAL_H.toPlainText().strip() == "9"
        points = len(plan["point_metas"])
        assert points == 35
        assert blockly.count(1500) == points
        assert _query_tenths(rows).count(1800) == points
    elif key == "conversioneff":
        assert ui.staticMpptPanel.en50530_active() is False
        assert ui.textEdit_S3_TOTAL_H.toPlainText().strip() == "2"
        assert ui.textEdit_S3_PER_M.toPlainText().strip() == "3"
        segs = [row for row in rows if str(row[3]).startswith("CONV_SEG|")]
        assert len(segs) == len(plan["point_metas"]) == 40
        assert all(int(float(row[6])) == 1800 for row in segs)
        names = [str(item) for item in plan.get("file_names") or []]
        assert _has_power(names, "5") and _has_power(names, "25") and _has_power(names, "100")
        meters = _wt_pair(rows).get("meters") or []
        if ui.radioButton_ConvOneMeter.isChecked():
            assert len(meters) == 1
            assert meters[0].get("slot") == "wt1"
        else:
            assert len(meters) == 2
    elif key == "testpu":
        from utils.test_pu_commands import build_pu_voltage_power_rows

        ladder = build_pu_voltage_power_rows(
            ui,
            phase_mode=ui.comboBox_S1_AC_2.currentText(),
            dc_iv_resolver=itech_resolver,
            record_meter=False,
        )
        assert ladder["ok"]
        dwell = int(ladder["dwell_01s"])
        count = len(ladder["u_pct_list"]) * (len(ladder["power_levels"]) or 1)
        assert dwell == 600
        assert boot == 3000
        assert count > 1
        assert blockly.count(dwell) == count
        assert any(str(row[2]).startswith("SOL:USER:VMP") for row in rows)
    elif key == "lvrt":
        nominal = float(ui.textEdit_S1_AC_VOLT.toPlainText())
        volts = _volt_numbers(rows)
        assert any(abs(item - nominal * 0.2) < 0.2 for item in volts)
        assert _query_tenths(rows)
    elif key == "rapidvolt":
        volts = _volt_numbers(rows)
        for target in (207, 253, 184, 276):
            assert any(abs(item - target) < 0.2 for item in volts)
    elif key == "phasejump":
        commands = [str(row[2]) for row in rows if row[1] == "write"]
        assert "PHASe:ON 0" in commands
        assert "PHASe:OFF 360" in commands
        assert "PHASe:THREE SAMEFREQ" in commands
        assert any(item.startswith("PHASe:P12 ") for item in commands)
        assert any(item.startswith("PHASe:P13 ") for item in commands)
    elif key == "dynamicmppt":
        curves = [row for row in rows if str(row[2]).startswith("SOL:USER:VMP")]
        assert len(curves) > 1
        assert any(item > 5 for item in _query_tenths(rows))


def _assert_same(key, rows, expected):
    left = [_fingerprint(row) for row in rows]
    right = [_fingerprint(row) for row in expected]
    if left == right:
        return
    limit = min(len(left), len(right))
    for index in range(limit):
        if left[index] != right[index]:
            raise AssertionError(
                "%s 第 %s 行不一致\n队列 %s\n对话框 %s" % (key, index, left[index], right[index])
            )
    raise AssertionError("%s 行数 %s / %s" % (key, len(left), len(right)))


def _walk(rows):
    for row in rows:
        assert len(row) >= 10
        if row[1] == "write":
            assert str(row[2]).strip()
        if row[0] == "BLOCKLY" and row[1] == "wait":
            assert str(row[2]) == ""
            assert execute_blockly_row(
                row,
                sleep_fn=lambda _sec: None,
                flag_fn=lambda: "",
            ) == "ok"


def _dispatch(code, widgets):
    profiles = [AC_PROFILE, DC_PROFILE]
    installed = []
    body = dict(widgets)
    body.update(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": code,
            "commandProfiles": profiles,
        }
    )
    handled, msg, detail = try_dispatch_blockly(
        body,
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True, (msg, detail.get("missing"), detail.get("errors"))
    assert msg == "ok_blockly_dispatch", (msg, detail.get("errors"), detail.get("missing"))
    assert detail.get("appended") is True
    assert not detail.get("errors")
    assert installed
    return installed[0]


def _reference_plan(key, ui):
    factors = itech_factors()
    if key == "staticmppt":
        from utils.static_mppt_commands import build_static_mppt_bluesight_plan

        return build_static_mppt_bluesight_plan(
            ui, wt_config_dict={}, dc_iv_resolver=itech_resolver, per_dc_factor=factors
        )
    if key == "conversioneff":
        from utils.conversion_efficiency import build_conversion_efficiency_plan

        return build_conversion_efficiency_plan(
            ui, wt_config_dict={}, dc_iv_resolver=itech_resolver, per_dc_factor=factors
        )
    if key == "dynamicmppt":
        from utils.dynamic_mppt_plan import build_dynamic_mppt_plan
        from utils.guochan_sim_matrix import DC_MODE_PREAMBLE

        return build_dynamic_mppt_plan(
            ui,
            get_iv_fn=itech_get_iv,
            per_dc_factor=factors,
            command_list_dc=DC_MODE_PREAMBLE,
            wt_config_dict={},
            dc_iv_resolver=itech_resolver,
        )
    if key == "testpu":
        from utils.blockly_experiments.testpu import dialog_command_rows

        commands, error = dialog_command_rows(ui)
        return {"ok": not error, "error": error, "commands": commands, "point_metas": []}
    if key == "lvrt":
        from utils.lvrt_commands import build_lvrt_plan

        return build_lvrt_plan(ui, wt_config_dict={}, dc_iv_resolver=itech_resolver)
    if key == "rapidvolt":
        from utils.rapid_volt_commands import build_rapid_volt_plan

        return build_rapid_volt_plan(
            ui, wt_config_dict={}, dc_iv_resolver=itech_resolver, per_dc_factor=factors
        )
    from utils.phase_jump_commands import build_phase_jump_plan

    return build_phase_jump_plan(
        ui, ac_brand="chroma", wt_config_dict={}, dc_iv_resolver=itech_resolver
    )


def _open(key):
    from PyQt5.QtWidgets import QDialog

    module_name, class_name = DIALOG[key]
    module = __import__(module_name, fromlist=[class_name])
    ui = getattr(module, class_name)()
    dialog = QDialog()
    ui.setupUi(dialog)
    ui._blockly_host = dialog
    return ui, dialog


def _code(classic, key, widgets):
    return classic.build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_blockly_name="solar_%s" % key,
        test_type=key,
        widgets=widgets,
    )


def _harvest(ui):
    found = {}
    for name in dir(ui):
        if name.startswith("_"):
            continue
        widget = getattr(ui, name, None)
        if isinstance(widget, (QTextEdit, QPlainTextEdit)):
            found[name] = widget.toPlainText()
        elif isinstance(widget, QLineEdit):
            found[name] = widget.text()
        elif isinstance(widget, QComboBox):
            found[name] = widget.currentText()
        elif isinstance(widget, (QCheckBox, QRadioButton)):
            found[name] = widget.isChecked()
        elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
            found[name] = widget.value()
        elif callable(getattr(widget, "toPlainText", None)):
            try:
                text = widget.toPlainText()
            except Exception:
                continue
            if isinstance(text, str):
                found[name] = text
    return found


def _store():
    store = CommandProfileStore(persist=False)
    store.replace(AC_PROFILE)
    store.replace(DC_PROFILE)
    return store


def _minute_boot(code: str) -> bool:
    return re.search(r"BootTime\^[^;]*\^min;", code or "") is not None


def _edit_sentence(key: str, code: str) -> str:
    if key == "staticmppt":
        return code.replace(
            "write^textEdit_PowerPoints^5,10,20,30,50,75,100^;",
            "write^textEdit_PowerPoints^5,100^;",
            1,
        ).replace("write^VOLT^230^;", "write^VOLT^210^;", 1)
    if key == "conversioneff":
        return code.replace(
            "write^textEdit_PowerPoints^5,10,20,25,30,50,75,100^;",
            "write^textEdit_PowerPoints^5,100^;",
            1,
        ).replace("write^VOLT^500^;", "write^VOLT^480^;", 1)
    if key == "dynamicmppt":
        return code.replace("write^VOLT^100^;", "write^VOLT^80^;", 1)
    if key == "testpu":
        edited = re.sub(r"write\^UList\^[^;]*;", "write^UList^100,110^;", code, count=1)
        return edited.replace("write^Un^230^;", "write^Un^210^;", 1)
    if key == "lvrt":
        edited = code.replace("write^VOLT^230^;", "write^VOLT^200^;")
        edited = edited.replace("write^VOLT_B^230^;", "write^VOLT_B^200^;")
        return edited.replace("write^VOLT_C^230^;", "write^VOLT_C^200^;")
    if key == "rapidvolt":
        return code.replace("write^VOLT^207^;", "write^VOLT^199^;", 1)
    return code.replace('"phase_deg":10', '"phase_deg":15', 1)


def _assert_override(key, ui, rows):
    if key == "staticmppt":
        assert ui.staticMpptPanel.textEdit_Static_measure_min.text().strip() == "15"
        assert ui.textEdit_S3_TOTAL_H.toPlainText().strip() == "9"
        assert _blockly_tenths(rows).count(1500) == 10
        assert _query_tenths(rows).count(1800) == 10
        assert _volt_numbers(rows)[0] == 210
    elif key == "conversioneff":
        assert ui.textEdit_S3_TOTAL_H.toPlainText().strip() == "2"
        assert ui.textEdit_S3_PER_M.toPlainText().strip() == "3"
        segs = [row for row in rows if str(row[3]).startswith("CONV_SEG|")]
        assert len(segs) == 10
        percents = {str(row[3]).split("|")[-1] for row in segs}
        assert percents == {"5", "100"}
        assert any(abs(item - 480) < 0.2 for item in _curve_vmps(rows))
    elif key == "dynamicmppt":
        assert any(abs(item - 80) < 0.2 for item in _curve_vmps(rows))
    elif key == "testpu":
        powers = [
            item
            for item in ui.textEdit_PowerLadder.toPlainText().replace("，", ",").split(",")
            if item.strip()
        ]
        assert _blockly_tenths(rows).count(600) == 2 * (len(powers) or 1)
        volts = _volt_numbers(rows)
        assert any(abs(item - 231) < 0.2 for item in volts)
        assert not any(abs(item - 253) < 0.2 for item in volts)
    elif key == "lvrt":
        volts = _volt_numbers(rows)
        assert any(abs(item - 40) < 0.2 for item in volts)
        assert not any(abs(item - 46) < 0.2 for item in volts)
    elif key == "rapidvolt":
        volts = _volt_numbers(rows)
        assert any(abs(item - 199) < 0.2 for item in volts)
        assert not any(abs(item - 207) < 0.2 for item in volts)
        for target in (253, 184, 276):
            assert any(abs(item - target) < 0.2 for item in volts)
    else:
        commands = [str(row[2]) for row in rows if row[1] == "write"]
        assert "PHASe:P12 135" in commands
        assert "PHASe:P12 130" not in commands


def _curve_vmps(rows):
    found = []
    for row in rows:
        text = str(row[2] or "")
        if "VMP" not in text.upper():
            continue
        parts = text.split()
        if len(parts) < 2:
            continue
        try:
            found.append(float(parts[-1]))
        except ValueError:
            continue
    return found


def _boot(ui):
    return int(
        SetTimeFunction(
            float(ui.textEdit_S1_TIME.toPlainText() or "0"),
            ui.comboBox_S1_TIME.currentText(),
        )
    )


def _blockly_tenths(rows):
    found = []
    for row in rows:
        if row[0] == "BLOCKLY" and row[1] == "wait":
            found.append(int(float(row[3] or 0)))
    return found


def _query_tenths(rows):
    found = []
    for row in rows:
        if row[0] != "AC" or row[1] != "query" or str(row[2]).strip().upper() != "*IDN?":
            continue
        if str(row[6] or "").strip().upper() in ("ASYNC_START", "WAIT_END"):
            continue
        if str(row[3] or "").startswith("CONV_SEG"):
            continue
        for index in (9, 6):
            raw = row[index] if len(row) > index else ""
            if raw in ("", None):
                continue
            try:
                found.append(int(float(raw)))
            except (TypeError, ValueError):
                continue
            break
    return found


def _volt_numbers(rows):
    found = []
    for row in rows:
        text = str(row[2] or "")
        if row[0] != "AC" or row[1] != "write" or not text.startswith("VOLT "):
            continue
        parts = text.split()
        if len(parts) < 2:
            continue
        try:
            found.append(float(parts[1]))
        except ValueError:
            continue
    return found


def _wt_pair(rows):
    for row in rows:
        if row[0] == "Upper_WT_Config" and isinstance(row[4], dict):
            return row[4].get("wt_pair") or {}
    return {}


def _has_power(names, pct):
    token = "_P%s" % pct
    return any(str(name).endswith(token) or (token + "_") in str(name) for name in names)


def _fingerprint(row):
    data = list(row) + [""] * 10
    cells = []
    for index in (0, 1, 2, 3, 6, 8, 9):
        cells.append(_norm_cell(data[index]))
    extra = ""
    if isinstance(data[4], dict):
        pair = data[4].get("wt_pair") or {}
        meters = tuple(
            (
                meter.get("slot"),
                tuple(meter.get("ac_elements") or ()),
                tuple(meter.get("dc_elements") or ()),
            )
            for meter in pair.get("meters") or []
        )
        extra = (
            data[4].get("textEdit_FileNameList"),
            data[4].get("textEdit_StopTime"),
            meters,
        )
    return tuple(cells), extra


def _norm_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return int(value) if float(value) == int(value) else float(value)
    text = str(value)
    if text.strip() == "":
        return ""
    try:
        number = float(text)
    except ValueError:
        return text
    if number == int(number):
        return int(number)
    return number


def _stub_iot_db():
    def ensure(name, path=None):
        if name in sys.modules:
            return sys.modules[name]
        module = types.ModuleType(name)
        if path is not None:
            module.__path__ = [path]
            module.__package__ = name
        sys.modules[name] = module
        return module

    class _Type:
        def __init__(self, *args, **kwargs):
            return None

        def __call__(self, *args, **kwargs):
            return None

    sqlalchemy = ensure("sqlalchemy")
    sqlalchemy.select = lambda *args, **kwargs: None
    sqlalchemy.Column = _Type()
    for name in ("BigInteger", "Integer", "String", "DateTime", "Text", "ForeignKey"):
        setattr(sqlalchemy, name, _Type())
    exc = ensure("sqlalchemy.exc")
    exc.OperationalError = Exception
    sqlalchemy.exc = exc
    ext = ensure("sqlalchemy.ext", path="sqlalchemy/ext")
    asyncio_mod = ensure("sqlalchemy.ext.asyncio")
    asyncio_mod.AsyncSession = object
    asyncio_mod.create_async_engine = lambda *args, **kwargs: None
    ext.asyncio = asyncio_mod
    orm = ensure("sqlalchemy.orm")
    orm.sessionmaker = lambda *args, **kwargs: None
    orm.declarative_base = lambda: type("Base", (), {})
    sqlalchemy.orm = orm
    database = ensure("app.database")

    class Base:
        pass

    database.Base = Base
    ensure("app.models", path=str(IOT_ROOT / "app" / "models"))
