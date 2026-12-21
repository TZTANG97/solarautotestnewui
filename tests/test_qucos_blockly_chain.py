# -*- coding: utf-8 -*-
"""静态/动态 QU、静态/动态 Cos(φ)、巴西 Cos(φ) 的按积木下发链路。

不连仪器。同一份 widgets 种出 IOT 经典句，再跟对话框用的命令函数对上电、步进、驻留和关机。
"""
import importlib
import importlib.util
import os
import sys
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from utils.ac_scpi_commands import (
    append_ac_startup_from_ui,
    append_freq_set,
    append_legacy_three_phase_setpoints,
    append_volt_set,
)
from utils.ac_voltage_guard import make_volt_check_row
from utils.blockly_bench_rows import iv_commands_for
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import execute_blockly_row, try_dispatch_blockly
from utils.dynamic_cosphi_commands import build_dynamic_cosphi_plan, parse_power_ladder
from utils.dynamic_qu_commands import (
    build_dynamic_qu_plan,
    parse_voltage_ladder,
    step1_dc_pf_matches,
)
from utils.time_helpers import SetTimeFunction

IOT_ROOT = r"E:\IOT\iot"
CLASSIC_PATH = os.path.join(IOT_ROOT, "app", "services", "solar_blockly_classic.py")

KEYS = ("staticqu", "dynamicqu", "staticcosphi", "dynamiccosphi", "cosphibrazil")

_DIALOGS = {
    "staticqu": ("dialogs.Dialog_thaistaticQU", "Ui_Dialog_thaiStaticQU"),
    "dynamicqu": ("dialogs.Dialog_thaidynamicQU", "Ui_Dialog_thaidynamicQU"),
    "staticcosphi": ("dialogs.Dialog_thaistaticcosPhi", "Ui_Dialog_thaistaticcosPhi"),
    "dynamiccosphi": ("dialogs.Dialog_thaidynamiccosPhi", "Ui_Dialog_thaidynamiccosPhi"),
    "cosphibrazil": ("dialogs.Dialog_thaicosPhi_Brazil", "Ui_Dialog_thaicosPhi_Brazil"),
}


def _as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on", "开启")


def _base_widgets():
    data = {
        "comboBox_S1_AC_2": "三相",
        "comboBox_S1_AC": "开启",
        "textEdit_S1_AC_VOLT": "230",
        "textEdit_S1_AC_VOLT_2": "230",
        "textEdit_S1_AC_VOLT_3": "230",
        "textEdit_S1_AC_FR": "50",
        "textEdit_S1_ACWaitTIME": "3",
        "comboBox_S1_ACWaitTIME": "秒",
        "textEdit_S1_TIME": "5",
        "comboBox_S1_TIME": "分钟",
        "checkBox_S1": True,
        "checkBox_S1_DC1": True,
        "comboBox_S1_DC1": "开启",
        "textEdit_S1_DC1_VOLT": "400",
        "textEdit_S1_DC1_CURR": "10",
        "textEdit_S1_DC1_Voc": "450",
        "textEdit_S1_DC1_Isc": "12",
        "textEdit_S1_DC1_PF": "100",
        "checkBox_S2": True,
        "radio_wt": True,
        "radio_dewetron": False,
        "checkBox_S_End": True,
        "checkBox_S_END": True,
        "comboBox_S_End_AC": "关闭",
        "comboBox_S_END_AC": "关闭",
        "checkBox_S_End_DC1": True,
        "checkBox_S_END_DC1": True,
        "comboBox_S_End_DC1": "关闭",
        "comboBox_S_END_DC1": "关闭",
    }
    for number in (2, 3, 4):
        data["checkBox_S1_DC%d" % number] = False
        data["checkBox_S_End_DC%d" % number] = False
        data["checkBox_S_END_DC%d" % number] = False
        data["comboBox_S_End_DC%d" % number] = "关闭"
        data["comboBox_S_END_DC%d" % number] = "关闭"
    return data


def _widgets_for(key):
    data = _base_widgets()
    if key in ("staticqu", "dynamicqu"):
        data.update(
            {
                "checkBox_S3": True,
                "textEdit_VoltageLadder": "100,110,90",
                "textEdit_PowerLadder": "100,80,60",
                "textEdit_VoltageLadder_Un": "230",
                "textEdit_VoltageLadder_FR": "50",
                "textEdit_VoltageLadder_TIME": "2",
                "comboBox_VoltageLadder_TIME": "秒",
            }
        )
        return data
    if key == "staticcosphi":
        data.update(
            {
                "textEdit_PowerLadder": "100,50",
                "textEdit_S3_TIME_2": "4",
                "comboBox_S3_TIME_2": "秒",
            }
        )
        return data
    if key == "dynamiccosphi":
        data.update(
            {
                "checkBox_S3": True,
                "textEdit_PowerLadder": "100,50",
                "textEdit_S3_DC_PF": "80",
                "textEdit_S3_TIME_2": "5",
                "comboBox_S3_TIME_2": "秒",
                "checkBox_S3_DC1": True,
            }
        )
        for number in (2, 3, 4):
            data["checkBox_S3_DC%d" % number] = False
        return data
    data.update(
        {
            "textEdit_S3_TIME_2": "2",
            "comboBox_S3_TIME_2": "秒",
            "textEdit_S3_DC_PF": "10",
            "textEdit_S4_DC_PF": "20",
            "textEdit_S9_DC_PF": "100",
            "checkBox_S9_AC_Check": True,
            "textEdit_S9_AC_Volt": "217.8",
        }
    )
    for step in range(3, 10):
        on = step in (3, 4, 9)
        data["checkBox_S%d" % step] = on
        data["checkBox_S%d_DC1" % step] = on
        for number in (2, 3, 4):
            data["checkBox_S%d_DC%d" % (step, number)] = False
    return data


def _stub_iot_imports():
    """工控机解释器没有 IOT 的 SQLAlchemy。种句子只走到目录函数，模型换成空壳。"""
    if "sqlalchemy" in sys.modules and "app.models.command" in sys.modules:
        return

    def _mod(name):
        mod = sys.modules.get(name)
        if mod is None:
            mod = types.ModuleType(name)
            sys.modules[name] = mod
        return mod

    sql = _mod("sqlalchemy")
    sql.select = lambda *args, **kwargs: None
    ext = _mod("sqlalchemy.ext")
    ext.__path__ = []
    sql.ext = ext
    async_mod = _mod("sqlalchemy.ext.asyncio")
    async_mod.AsyncSession = object
    models = _mod("app.models")
    models.__path__ = []
    command = _mod("app.models.command")
    command.Command = object
    command.CommandClass = object
    equ = _mod("app.models.equ_command")
    equ.EquCommand = object


def _classic():
    _stub_iot_imports()
    if IOT_ROOT not in sys.path:
        sys.path.insert(0, IOT_ROOT)
    name = "_iot_classic_qucos"
    cached = sys.modules.get(name)
    if cached is not None:
        return cached
    spec = importlib.util.spec_from_file_location(name, CLASSIC_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _sentence(key, widgets):
    return _classic().build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_blockly_name="solar_%s" % key,
        test_type=key,
        widgets=widgets,
    )


def _store():
    store = CommandProfileStore(persist=False)
    store.replace(
        {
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
    )
    store.replace(
        {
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
    )
    return store


def _apply(ui, widgets):
    for name, value in widgets.items():
        widget = getattr(ui, name, None)
        if widget is None:
            continue
        if hasattr(widget, "isChecked") and hasattr(widget, "setChecked"):
            widget.setChecked(_as_bool(value))
        elif hasattr(widget, "setCurrentText"):
            widget.setCurrentText(str(value))
        elif hasattr(widget, "setPlainText"):
            widget.setPlainText(str(value))
        elif hasattr(widget, "setText"):
            widget.setText(str(value))


def _plain(widget):
    if hasattr(widget, "toPlainText"):
        return widget.toPlainText()
    if hasattr(widget, "text"):
        return widget.text()
    return ""


def _curve(store, pf):
    commands, err, _column = iv_commands_for(
        store,
        "DC1",
        {"vmp": "400", "imp": "10", "voc": "450", "isc": "12", "pf": pf},
    )
    assert not err and commands, err or "直流曲线为空"
    return list(commands)


def _itech_resolver(store):
    def resolver(vmp, imp, voc, isc, pf, dc_num):
        equ = "DC%d" % (int(dc_num) + 1)
        commands, err, _column = iv_commands_for(
            store,
            equ,
            {"vmp": vmp, "imp": imp, "voc": voc, "isc": isc, "pf": pf},
        )
        if err or not commands:
            return "err1", None
        return "ok", list(commands)

    return resolver


def _pair_powers(levels, count):
    if not levels:
        return [None] * count
    if len(levels) == 1:
        return [levels[0]] * count
    if len(levels) == count:
        return list(levels)
    paired = []
    for index in range(count):
        paired.append(levels[index] if index < len(levels) else 100.0)
    return paired


def _point_writes(phase, v1, v2, v3, freq):
    rows = []
    if phase == "单相":
        append_volt_set(rows, "单相", v1)
        append_freq_set(rows, "单相", freq)
    elif abs(v1 - v2) < 1e-9 and abs(v1 - v3) < 1e-9:
        append_volt_set(rows, "三相", v1, edit_all=True)
        append_freq_set(rows, "三相", freq, edit_all=True)
    else:
        append_legacy_three_phase_setpoints(rows, v1, v2, v3, freq)
    return [row[2] for row in rows]


def _startup_writes(ui):
    rows = []
    append_ac_startup_from_ui(ui, rows, [])
    return [row[2] for row in rows] + ["OUTP ON"]


def _ac_until_on(rows):
    found = []
    on_row = None
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            found.append(row[2])
            if row[2] == "OUTP ON":
                on_row = row
                break
    assert on_row is not None, "没有交流 OUTP ON"
    return found, on_row


def _ac_between(rows):
    seen = False
    found = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write" and row[2] == "OUTP ON":
            seen = True
            continue
        if not seen:
            continue
        if row[0] == "AC" and row[1] == "write" and row[2] == "OUTP OFF":
            break
        if row[0] == "AC" and row[1] == "write":
            found.append(row[2])
    return found


def _dc_curves(rows):
    return [
        row[2]
        for row in rows
        if str(row[0]).startswith("DC")
        and row[1] == "write"
        and not str(row[2]).startswith("OUTP")
    ]


def _blockly_waits(rows):
    return [
        row[3]
        for row in rows
        if row[0] == "BLOCKLY" and row[1] == "wait"
    ]


def _markers(rows):
    return [row[6] for row in rows if row[6] in ("ASYNC_START", "WAIT_END")]


def _walk(rows):
    for row in rows:
        assert len(row) >= 10, row
        if row[1] == "write":
            assert str(row[2]).strip(), row
        assert not (row[0] == "AC" and row[1] == "wait"), row
        if row[0] == "BLOCKLY" and row[1] == "wait":
            assert isinstance(row[3], str)
            assert execute_blockly_row(row, sleep_fn=lambda _sec: None) == "ok"


def _dispatch(code, widgets, store):
    installed = []
    body = {
        "executionMode": "blockly_interpret",
        "blocklyCode": code,
        "widgets": widgets,
    }
    handled, msg, detail = try_dispatch_blockly(
        body,
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    return handled, msg, detail, (installed[0] if installed else []), installed


def _qu_expected(ui, store, project):
    phase = ui.comboBox_S1_AC_2.currentText()
    percents = parse_voltage_ladder(_plain(ui.textEdit_VoltageLadder))
    powers = _pair_powers(
        parse_voltage_ladder(_plain(ui.textEdit_PowerLadder)),
        len(percents),
    )
    base = float(_plain(ui.textEdit_VoltageLadder_Un) or _plain(ui.textEdit_S1_AC_VOLT) or "230")
    base_b = float(_plain(ui.textEdit_S1_AC_VOLT_2) or base)
    base_c = float(_plain(ui.textEdit_S1_AC_VOLT_3) or base)
    freq = _plain(ui.textEdit_VoltageLadder_FR).strip() or _plain(ui.textEdit_S1_AC_FR).strip()
    dwell = SetTimeFunction(
        float(_plain(ui.textEdit_VoltageLadder_TIME)),
        ui.comboBox_VoltageLadder_TIME.currentText(),
    )
    dc = _curve(store, _plain(ui.textEdit_S1_DC1_PF))
    ac = []
    checks = []
    prev = object()
    full_done = False
    for index, (power, pct) in enumerate(zip(powers, percents)):
        if power is not None and power != prev:
            if index == 0 and step1_dc_pf_matches(ui, power):
                prev = power
            else:
                cmds = _curve(store, power)
                if full_done:
                    cmds = [
                        cmd
                        for cmd in cmds
                        if "MODE" not in cmd and "SELect" not in cmd and "SAS:MODE" not in cmd
                    ]
                dc.extend(cmds)
                full_done = True
                prev = power
        v1 = round(base * pct / 100.0, 2)
        v2 = round(base_b * pct / 100.0, 2)
        v3 = round(base_c * pct / 100.0, 2)
        ac.extend(_point_writes(phase, v1, v2, v3, freq))
        if ui.checkBox_S2.isChecked():
            targets = {1: v1} if phase == "单相" else {1: v1, 2: v2, 3: v3}
            checks.append(make_volt_check_row(project, power, pct, phase, freq, targets)[2])
    return {
        "startup": _startup_writes(ui),
        "ac_wait": SetTimeFunction(
            float(_plain(ui.textEdit_S1_ACWaitTIME)),
            ui.comboBox_S1_ACWaitTIME.currentText(),
        ),
        "steps": ac,
        "dc": dc,
        "dwells": [dwell] * len(percents),
        "checks": checks,
        "async": True,
    }


def _cosphi_expected(ui, store, scale):
    levels = parse_power_ladder(_plain(ui.textEdit_PowerLadder))
    base = float((_plain(ui.textEdit_S3_DC_PF) or "100").strip().rstrip("%") or "100") if scale else None
    dwell = SetTimeFunction(
        float(_plain(ui.textEdit_S3_TIME_2)),
        ui.comboBox_S3_TIME_2.currentText(),
    )
    dc = _curve(store, _plain(ui.textEdit_S1_DC1_PF))
    for index, pct in enumerate(levels):
        point = pct * base / 100.0 if scale else pct
        cmds = _curve(store, point)
        if scale and index > 0:
            cmds = [
                cmd
                for cmd in cmds
                if "MODE" not in cmd and "SELect" not in cmd and "SAS:MODE" not in cmd
            ]
        dc.extend(cmds)
    return {
        "startup": _startup_writes(ui),
        "ac_wait": SetTimeFunction(
            float(_plain(ui.textEdit_S1_ACWaitTIME)),
            ui.comboBox_S1_ACWaitTIME.currentText(),
        ),
        "steps": [],
        "dc": dc,
        "dwells": [dwell] * len(levels),
        "checks": [],
        "async": bool(ui.checkBox_S2.isChecked()),
    }


def _brazil_expected(ui, store):
    dwell = SetTimeFunction(
        float(_plain(ui.textEdit_S3_TIME_2)),
        ui.comboBox_S3_TIME_2.currentText(),
    )
    steps = []
    dc = _curve(store, _plain(ui.textEdit_S1_DC1_PF))
    ac = []
    phase = ui.comboBox_S1_AC_2.currentText()
    for step in range(3, 10):
        box = getattr(ui, "checkBox_S%d" % step, None)
        if box is None or not box.isChecked():
            continue
        pf = _plain(getattr(ui, "textEdit_S%d_DC_PF" % step)).strip()
        s1_on = ui.checkBox_S1_DC1.isChecked()
        step_box = getattr(ui, "checkBox_S%d_DC1" % step, None)
        step_on = step_box.isChecked() if step_box is not None else False
        if not (step == 3 and pf == "100") and s1_on and step_on:
            dc.extend(_curve(store, pf))
        if step == 9 and ui.checkBox_S9_AC_Check.isChecked():
            rows = []
            append_volt_set(rows, phase, _plain(ui.textEdit_S9_AC_Volt))
            ac.extend(row[2] for row in rows)
        steps.append(step)
    return {
        "startup": _startup_writes(ui),
        "ac_wait": SetTimeFunction(
            float(_plain(ui.textEdit_S1_ACWaitTIME)),
            ui.comboBox_S1_ACWaitTIME.currentText(),
        ),
        "steps": ac,
        "dc": dc,
        "dwells": [dwell] * len(steps),
        "checks": [],
        "async": bool(ui.checkBox_S2.isChecked()),
    }


def _from_dialog_plan(plan):
    commands = plan["commands"]
    startup, on_row = _ac_until_on(commands)
    if "u_pct_list" in plan:
        dwells = [row[9] for row in commands if row[1] == "wait"]
    else:
        dwells = [
            row[9]
            for row in commands
            if row[2] == "*IDN?" and row[9] == plan["dwell_01s"]
        ]
    return {
        "startup": startup,
        "ac_wait": on_row[9],
        "steps": _ac_between(commands),
        "dc": _dc_curves(commands),
        "dwells": dwells,
        "checks": [row[2] for row in commands if row[1] == "volt_check"],
        "async": "ASYNC_START" in _markers(commands),
    }


@pytest.fixture(scope="module")
def qapp():
    from PyQt5 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(scope="module")
def prepared(qapp):
    from PyQt5 import QtWidgets

    ready = {}
    for key in KEYS:
        widgets = _widgets_for(key)
        code = _sentence(key, widgets)
        module_name, class_name = _DIALOGS[key]
        ui_cls = getattr(importlib.import_module(module_name), class_name)
        dialog = QtWidgets.QDialog()
        ui = ui_cls()
        ui.setupUi(dialog)
        _apply(ui, widgets)
        ready[key] = {"widgets": widgets, "code": code, "ui": ui, "dialog": dialog}
    return ready


@pytest.mark.parametrize("key", KEYS)
def test_dialog_append_does_not_enter_interpreter(prepared, key):
    item = prepared[key]
    store = _store()
    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "dialog_append",
            "blocklyCode": item["code"],
            "widgets": item["widgets"],
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is False
    assert detail == {}
    assert installed == []


@pytest.mark.parametrize("key", KEYS)
def test_blockly_chain_matches_dialog(prepared, key):
    item = prepared[key]
    code = item["code"]
    widgets = item["widgets"]
    ui = item["ui"]
    store = _store()
    compact = code.replace(" ", "").replace("\n", "")
    assert "solar_%s" % key in compact
    assert "mid_textedit_" not in compact.lower()
    assert "mid_checkbox_" not in compact.lower()
    assert "mid_combobox_" not in compact.lower()
    if key in ("staticqu", "dynamicqu"):
        assert "100,110,90" in compact
        assert "100,80,60" in compact
        assert "write^BootTime^2^s" in compact
        assert "write^BootTime^5^" not in compact
    elif key in ("staticcosphi", "dynamiccosphi"):
        assert "100,50" in compact
        assert "write^BootTime^" in compact
        assert "write^BootTime^5^min" not in compact
    else:
        assert "3:10,4:20,9:100" in compact
        assert "write^MeasTime^2^s" in compact

    handled, msg, detail, rows, installed = _dispatch(code, widgets, store)
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch", msg
    assert detail.get("appended") is True
    assert not detail.get("errors")
    assert installed and installed[0] is rows

    if key in ("staticqu", "dynamicqu"):
        project = "静态QU" if key == "staticqu" else "动态QU"
        expect = _qu_expected(ui, store, project)
        if key == "dynamicqu":
            plan = build_dynamic_qu_plan(ui, dc_iv_resolver=_itech_resolver(store))
            assert plan["ok"], plan.get("error")
            assert not plan["dc_errors"], plan["dc_errors"]
            dialog = _from_dialog_plan(plan)
            assert dialog["startup"] == expect["startup"]
            assert dialog["ac_wait"] == expect["ac_wait"]
            assert dialog["steps"] == expect["steps"]
            assert dialog["dc"] == expect["dc"]
            assert dialog["dwells"] == expect["dwells"]
            assert dialog["checks"] == expect["checks"]
    elif key == "dynamiccosphi":
        expect = _cosphi_expected(ui, store, scale=True)
        plan = build_dynamic_cosphi_plan(ui, dc_iv_resolver=_itech_resolver(store))
        assert plan["ok"], plan.get("error")
        assert not plan["dc_errors"], plan["dc_errors"]
        dialog = _from_dialog_plan(plan)
        assert dialog["startup"] == expect["startup"]
        assert dialog["ac_wait"] == expect["ac_wait"]
        assert dialog["dc"] == expect["dc"]
        assert dialog["dwells"] == expect["dwells"]
    elif key == "staticcosphi":
        expect = _cosphi_expected(ui, store, scale=False)
    else:
        expect = _brazil_expected(ui, store)

    startup, on_row = _ac_until_on(rows)
    assert startup == expect["startup"]
    assert startup == ["INST:PHAS THREE", "INST:EDIT ALL", "VOLT 230", "FREQ 50", "OUTP ON"]
    assert on_row[9] == expect["ac_wait"] == 30
    assert _ac_between(rows) == expect["steps"]
    assert _dc_curves(rows) == expect["dc"]
    assert "SOL:USER:VMP" in "".join(expect["dc"])
    waits = _blockly_waits(rows)
    assert all(isinstance(item, str) for item in waits)
    assert [int(item) for item in waits] == expect["dwells"]
    assert 3000 not in [int(item) for item in waits]
    checks = [row[2] for row in rows if row[1] == "volt_check"]
    assert checks == expect["checks"]
    markers = _markers(rows)
    if expect["async"]:
        assert markers[0] == "ASYNC_START"
        assert markers[-1] == "WAIT_END"
        first_wait = next(i for i, row in enumerate(rows) if row[0] == "BLOCKLY" and row[1] == "wait")
        last_wait = max(i for i, row in enumerate(rows) if row[0] == "BLOCKLY" and row[1] == "wait")
        async_at = next(i for i, row in enumerate(rows) if row[6] == "ASYNC_START")
        end_at = next(i for i, row in enumerate(rows) if row[6] == "WAIT_END")
        assert async_at < first_wait < last_wait < end_at
    ac_off = [i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF"]
    dc_off = [i for i, row in enumerate(rows) if row[0] == "DC1" and row[2] == "OUTP OFF"]
    assert ac_off and dc_off and ac_off[0] < dc_off[0]
    assert len(ac_off) == 1
    dc_out = [
        row[2]
        for row in rows
        if row[0] == "DC1" and row[1] == "write" and str(row[2]).startswith("OUTP")
    ]
    assert dc_out == ["OUTP ON", "OUTP OFF"]
    assert not any(row[0] == "DC2" for row in rows)
    assert not any(str(row[2]).startswith("solar_") or str(row[2]).startswith("textEdit_") for row in rows)
    _walk(rows)

    if key in ("staticqu", "dynamicqu"):
        assert expect["dwells"] == [20, 20, 20]
        assert "VOLT 253" in expect["steps"] and "VOLT 207" in expect["steps"]
    elif key == "staticcosphi":
        assert expect["dwells"] == [40, 40]
        assert expect["steps"] == []
    elif key == "dynamiccosphi":
        assert expect["dwells"] == [50, 50]
        assert "SOL:USER:IMP 8" in expect["dc"]
        assert "SOL:USER:IMP 4" in expect["dc"]
    else:
        assert expect["dwells"] == [20, 20, 20]
        assert expect["steps"] == ["INST:EDIT ALL", "VOLT 217.8"]
        assert "SOL:USER:IMP 1" in expect["dc"]
        assert "SOL:USER:IMP 2" in expect["dc"]


def _replace_last(text, old, new):
    at = text.rfind(old)
    assert at >= 0, old
    return text[:at] + new + text[at + len(old) :]


@pytest.mark.parametrize("key", ("staticqu", "dynamicqu"))
def test_qu_sentence_overrides_stale_form(prepared, key):
    item = prepared[key]
    code = item["code"].replace("100,110,90", "100,120,90").replace("100,80,60", "100,40,60")
    handled, msg, detail, rows, _installed = _dispatch(code, item["widgets"], _store())
    assert handled is True, msg
    assert not detail.get("errors"), detail.get("errors")
    startup, _on = _ac_until_on(rows)
    assert startup == ["INST:PHAS THREE", "INST:EDIT ALL", "VOLT 230", "FREQ 50", "OUTP ON"]
    steps = _ac_between(rows)
    assert "VOLT 276" in steps
    assert "VOLT 253" not in steps
    dc = _dc_curves(rows)
    assert "SOL:USER:IMP 4" in dc
    assert "SOL:USER:IMP 8" not in dc
    un_code = _replace_last(item["code"], "write^VOLT^230^;", "write^VOLT^220^;")
    handled, msg, detail, un_rows, _installed = _dispatch(un_code, item["widgets"], _store())
    assert handled is True, msg
    assert not detail.get("errors"), detail.get("errors")
    un_startup, _on = _ac_until_on(un_rows)
    assert un_startup == ["INST:PHAS THREE", "INST:EDIT ALL", "VOLT 230", "FREQ 50", "OUTP ON"]
    # 句子基准 220，表单 Un 仍是 230。A 相 110% 写成 242.0。
    assert "VOLT 242.0" in _ac_between(un_rows)
    assert 3000 not in [int(wait) for wait in _blockly_waits(rows)]
    _walk(rows)
    _walk(un_rows)


def test_staticcosphi_sentence_overrides_stale_form(prepared):
    item = prepared["staticcosphi"]
    code = item["code"].replace(
        "write^textEdit_PowerLadder^100,50^;",
        "write^textEdit_PowerLadder^100,25^;",
    )
    handled, msg, detail, rows, _installed = _dispatch(code, item["widgets"], _store())
    assert handled is True, msg
    assert not detail.get("errors"), detail.get("errors")
    dc = _dc_curves(rows)
    assert "SOL:USER:IMP 2.5" in dc
    assert "SOL:USER:IMP 5" not in dc
    _walk(rows)


def test_dynamiccosphi_sentence_overrides_stale_form(prepared):
    item = prepared["dynamiccosphi"]
    code = item["code"].replace(
        "write^textEdit_PowerLadder^100,50^;",
        "write^textEdit_PowerLadder^100,25^;",
    ).replace("write^textEdit_S3_DC_PF^80^;", "write^textEdit_S3_DC_PF^40^;")
    handled, msg, detail, rows, _installed = _dispatch(code, item["widgets"], _store())
    assert handled is True, msg
    assert not detail.get("errors"), detail.get("errors")
    dc = _dc_curves(rows)
    assert "SOL:USER:IMP 8" not in dc
    assert "SOL:USER:IMP 1" in dc
    _walk(rows)


def test_brazil_sentence_overrides_stale_form(prepared):
    item = prepared["cosphibrazil"]
    code = item["code"].replace("3:10,4:20,9:100", "3:10,4:50,9:100")
    code = code.replace("write^VOLT^217.8^;", "write^VOLT^210^;")
    handled, msg, detail, rows, _installed = _dispatch(code, item["widgets"], _store())
    assert handled is True, msg
    assert not detail.get("errors"), detail.get("errors")
    startup, _on = _ac_until_on(rows)
    assert "VOLT 230" in startup
    steps = _ac_between(rows)
    assert "VOLT 210" in steps
    assert "VOLT 217.8" not in steps
    dc = _dc_curves(rows)
    assert "SOL:USER:IMP 5" in dc
    assert "SOL:USER:IMP 2" not in dc
    _walk(rows)
