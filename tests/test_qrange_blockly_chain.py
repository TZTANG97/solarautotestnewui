# -*- coding: utf-8 -*-
"""无功能力范围、无功注入、无功精度、定无功：积木下发与对话框同一套上电、阶梯和关机。"""
from __future__ import annotations

import importlib.util
import os
import sys
import types
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5 import QtWidgets

from dialogs.Dialog_thaifixedQ import Ui_Dialog_thaifixedQ
from dialogs.Dialog_thaireactiveQacc import Ui_Dialog_thaireactiveQacc
from dialogs.Dialog_thaireactiveQcap import Ui_Dialog_thaireactiveQcap
from dialogs.Dialog_thaireactiveQin import Ui_Dialog_thaireactiveQin
from utils.blockly_bench_rows import local_iv_commands
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import execute_blockly_row, try_dispatch_blockly
from utils.fixed_q_commands import build_fixed_q_plan
from utils.reactive_qacc_commands import build_reactive_qacc_plan
from utils.reactive_qcap_commands import build_reactive_qcap_plan
from utils.reactive_qin_commands import build_reactive_qin_plan

# 阶梯用表单里的英文逗号。句子解析会把列表逗号留在同一条 write 里。
WIDGETS = {
    "comboBox_S1_AC_2": "三相",
    "comboBox_S1_AC": "开启",
    "textEdit_S1_AC_VOLT": "230",
    "textEdit_S1_AC_VOLT_2": "220",
    "textEdit_S1_AC_VOLT_3": "210",
    "textEdit_S1_AC_FR": "50",
    "textEdit_S1_ACWaitTIME": "3",
    "comboBox_S1_ACWaitTIME": "秒",
    "textEdit_S1_TIME": "1",
    "comboBox_S1_TIME": "分钟",
    "checkBox_S1": True,
    "checkBox_S1_DC1": True,
    "comboBox_S1_DC1": "开启",
    "textEdit_S1_DC1_VOLT": "400",
    "textEdit_S1_DC1_CURR": "10",
    "textEdit_S1_DC1_Voc": "450",
    "textEdit_S1_DC1_Isc": "12",
    "textEdit_S1_DC1_PF": "80",
    "checkBox_S2": True,
    "checkBox_S3": True,
    "textEdit_PowerLadder": "50,100",
    "textEdit_QLadder": "-50,50",
    "textEdit_S3_TIME_2": "2",
    "comboBox_S3_TIME_2": "秒",
    "checkBox_cos_pos09": True,
    "checkBox_cos_neg09": True,
    "checkBox_cos_1": False,
    "checkBox_S3_DC1": True,
    "checkBox_S_END": True,
    "comboBox_S_END_AC": "关闭",
    "checkBox_S_END_DC1": True,
    "comboBox_S_END_DC1": "关闭",
    "comboBox_S3_record_mode": "一条线连续录（单文件）",
    "radio_wt": True,
    "radio_dewetron": False,
}

SPECS = (
    ("reactiveqcap", "solar_reactiveqcap", Ui_Dialog_thaireactiveQcap, build_reactive_qcap_plan, True),
    ("reactiveqin", "solar_reactiveqin", Ui_Dialog_thaireactiveQin, build_reactive_qin_plan, False),
    ("reactiveqacc", "solar_reactiveqacc", Ui_Dialog_thaireactiveQacc, build_reactive_qacc_plan, False),
    ("fixedq", "solar_fixedq", Ui_Dialog_thaifixedQ, build_fixed_q_plan, False),
)


def _stub_iot_imports() -> None:
    if "sqlalchemy" in sys.modules and "app.models.command" in sys.modules:
        return

    def _mod(name: str) -> types.ModuleType:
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
    asy = _mod("sqlalchemy.ext.asyncio")
    asy.AsyncSession = object
    models = _mod("app.models")
    models.__path__ = []
    command = _mod("app.models.command")
    command.Command = object
    command.CommandClass = object
    equ = _mod("app.models.equ_command")
    equ.EquCommand = object


def _classic():
    _stub_iot_imports()
    root = r"E:\IOT\iot"
    if root not in sys.path:
        sys.path.insert(0, root)
    path = Path(root) / "app" / "services" / "solar_blockly_classic.py"
    spec = importlib.util.spec_from_file_location("_iot_classic_qrange", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CLASSIC = _classic()


def _store() -> CommandProfileStore:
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


def _itech_resolver(vmp, imp, voc, isc, pf, dc_num):
    _ = dc_num
    commands = local_iv_commands("Itech", vmp, imp, voc, isc, pf)
    if commands is None:
        return "err_brand", None
    if not commands:
        return "err1", None
    return "ok", list(commands)


def _code(test_type: str, block_name: str) -> str:
    return CLASSIC.build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_blockly_name=block_name,
        test_type=test_type,
        widgets=WIDGETS,
    )


def _body(code: str, mode: str) -> dict:
    body = {"executionMode": mode, "blocklyCode": code}
    body.update(WIDGETS)
    return body


@pytest.fixture(scope="module")
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _fill(ui, *, with_cos: bool) -> None:
    ui.checkBox_S1.setChecked(True)
    ui.comboBox_S1_AC.setCurrentText("开启")
    ui.comboBox_S1_AC_2.setCurrentText(WIDGETS["comboBox_S1_AC_2"])
    ui.textEdit_S1_AC_VOLT.setPlainText(WIDGETS["textEdit_S1_AC_VOLT"])
    ui.textEdit_S1_AC_VOLT_2.setPlainText(WIDGETS["textEdit_S1_AC_VOLT_2"])
    ui.textEdit_S1_AC_VOLT_3.setPlainText(WIDGETS["textEdit_S1_AC_VOLT_3"])
    ui.textEdit_S1_AC_FR.setPlainText(WIDGETS["textEdit_S1_AC_FR"])
    ui.textEdit_S1_ACWaitTIME.setPlainText(WIDGETS["textEdit_S1_ACWaitTIME"])
    ui.comboBox_S1_ACWaitTIME.setCurrentText(WIDGETS["comboBox_S1_ACWaitTIME"])
    ui.textEdit_S1_TIME.setPlainText(WIDGETS["textEdit_S1_TIME"])
    ui.comboBox_S1_TIME.setCurrentText(WIDGETS["comboBox_S1_TIME"])
    for channel in range(1, 5):
        getattr(ui, "checkBox_S1_DC%d" % channel).setChecked(channel == 1)
    ui.checkBox_S1_DC1.setChecked(True)
    ui.comboBox_S1_DC1.setCurrentText("开启")
    ui.textEdit_S1_DC1_VOLT.setPlainText(WIDGETS["textEdit_S1_DC1_VOLT"])
    ui.textEdit_S1_DC1_CURR.setPlainText(WIDGETS["textEdit_S1_DC1_CURR"])
    ui.textEdit_S1_DC1_Voc.setPlainText(WIDGETS["textEdit_S1_DC1_Voc"])
    ui.textEdit_S1_DC1_Isc.setPlainText(WIDGETS["textEdit_S1_DC1_Isc"])
    ui.textEdit_S1_DC1_PF.setPlainText(WIDGETS["textEdit_S1_DC1_PF"])
    ui.checkBox_S2.setChecked(True)
    ui.radioButton_S2_WT3000.setChecked(True)
    ui.checkBox_S3.setChecked(True)
    ui.textEdit_PowerLadder.setPlainText(WIDGETS["textEdit_PowerLadder"])
    ui.textEdit_S3_TIME_2.setPlainText(WIDGETS["textEdit_S3_TIME_2"])
    ui.comboBox_S3_TIME_2.setCurrentText(WIDGETS["comboBox_S3_TIME_2"])
    ui.comboBox_S3_record_mode.setCurrentIndex(0)
    ui.checkBox_S3_DC1.setChecked(True)
    for channel in range(2, 5):
        getattr(ui, "checkBox_S3_DC%d" % channel).setChecked(False)
    if with_cos:
        ui.checkBox_cos_pos09.setChecked(True)
        ui.checkBox_cos_neg09.setChecked(True)
        ui.checkBox_cos_1.setChecked(False)
    else:
        ui.textEdit_QLadder.setPlainText(WIDGETS["textEdit_QLadder"])
    ui.checkBox_S_END.setChecked(True)
    ui.comboBox_S_END_AC.setCurrentText("关闭")
    ui.checkBox_S_END_DC1.setChecked(True)
    ui.comboBox_S_END_DC1.setCurrentText("关闭")


def _ac_until_on(rows):
    found = []
    wait = None
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            found.append(row[2])
            if row[2] == "OUTP ON":
                wait = row[9]
                break
    return found, wait


def _dc_writes(rows):
    return [row[2] for row in rows if str(row[0]).startswith("DC") and row[1] == "write"]


def _marks(rows):
    found = []
    for row in rows:
        if row[1] != "query" or row[2] != "*IDN?":
            continue
        if row[6] in ("ASYNC_START", "WAIT_END"):
            found.append(("mark", row[6]))
        elif row[9] not in ("", None):
            found.append(("c9", row[9]))
        elif row[6] not in ("", None):
            found.append(("c6", row[6]))
        elif row[8] not in ("", None):
            found.append(("c8", row[8]))
    return found


def _walk(rows) -> int:
    waited = 0
    for row in rows:
        assert len(row) >= 10
        if row[1] == "write":
            assert str(row[2]).strip()
        if row[0] == "BLOCKLY" and row[1] == "wait":
            assert execute_blockly_row(row, sleep_fn=lambda _sec: None) == "ok"
            assert row[2] in ("", None)
            waited += int(float(row[3]))
        for col in (8, 9):
            raw = row[col]
            if raw in ("", None):
                continue
            waited += int(float(raw))
    return waited


@pytest.mark.parametrize(
    ("test_type", "block_name", "dialog_cls", "builder", "with_cos"),
    SPECS,
    ids=[item[0] for item in SPECS],
)
def test_dialog_append_does_not_enter_interpreter(test_type, block_name, dialog_cls, builder, with_cos):
    _ = dialog_cls, builder, with_cos
    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        _body(_code(test_type, block_name), "dialog_append"),
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is False
    assert detail == {}
    assert installed == []


@pytest.mark.parametrize(
    ("test_type", "block_name", "dialog_cls", "builder", "with_cos"),
    SPECS,
    ids=[item[0] for item in SPECS],
)
def test_blockly_chain_matches_dialog(test_type, block_name, dialog_cls, builder, with_cos, qapp, monkeypatch):
    _ = qapp
    monkeypatch.setattr("utils.ac_scpi_commands.resolve_chroma_61800", lambda ac_controller=None: False)
    code = _code(test_type, block_name)
    compact = code.replace(" ", "").replace("\n", "")
    assert compact.count("write^VOLT^230^;") >= 2
    assert "write^FREQ^50^;" in compact
    assert "write^MeasTime^2^s;" in compact
    assert "write^BootTime^1^min;" in compact
    assert "write^textEdit_PowerLadder^50,100^;" in compact
    assert "mid_textEdit_" not in code
    assert "mid_checkBox_" not in code
    assert "mid_comboBox_" not in code
    if with_cos:
        assert "write^checkBox_cos_pos09^true^;" in compact
        assert "write^checkBox_cos_neg09^true^;" in compact
    else:
        assert "write^textEdit_QLadder^-50,50^;" in compact
    dialog = QtWidgets.QDialog()
    ui = dialog_cls()
    ui.setupUi(dialog)
    _fill(ui, with_cos=with_cos)
    plan = builder(ui, wt_config_dict={}, str_add_flag="0", dc_iv_resolver=_itech_resolver)
    assert plan["ok"] is True
    assert plan["dc_errors"] == []
    dialog_rows = plan["commands"]

    installed = []
    handled, msg, detail = try_dispatch_blockly(
        _body(code, "blockly_interpret"),
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    assert detail.get("appended") is True
    assert "errors" not in detail
    rows = installed[0]

    d_start, d_wait = _ac_until_on(dialog_rows)
    b_start, b_wait = _ac_until_on(rows)
    assert b_start == d_start
    assert b_start[:4] == ["INST:PHAS THREE", "INST:EDIT EACH", "INST:NSEL 1", "VOLT 230"]
    assert "VOLT 220" in b_start and "VOLT 210" in b_start
    assert "FREQ 50" in b_start
    assert b_start[-1] == "OUTP ON"
    assert b_wait == d_wait == 30

    assert _dc_writes(rows) == _dc_writes(dialog_rows)
    assert any(cmd.startswith("SOL:USER:IMP 8") for cmd in _dc_writes(rows))
    assert any(cmd.startswith("SOL:USER:IMP 5") for cmd in _dc_writes(rows))
    assert any(cmd.startswith("SOL:USER:IMP 10") for cmd in _dc_writes(rows))

    d_marks = _marks(dialog_rows)
    b_marks = _marks(rows)
    boot = ("c9", 600)
    assert d_marks.count(boot) == 1
    assert boot not in b_marks
    assert [item for item in d_marks if item != boot] == b_marks
    dwells = [item for item in b_marks if item[0] == "c9"]
    assert dwells == [("c9", 20)] * 4
    assert ("mark", "ASYNC_START") in b_marks and ("mark", "WAIT_END") in b_marks
    boot_row = next(row for row in rows if row[0] == "BLOCKLY" and row[1] == "wait")
    assert boot_row[3] == "600"
    assert boot_row[2] in ("", None)

    ac_off = next(i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF")
    dc_off = next(i for i, row in enumerate(rows) if row[0] == "DC1" and row[2] == "OUTP OFF")
    assert ac_off < dc_off
    assert rows[ac_off + 1][8] == 5
    assert rows[dc_off + 1][8] == 5
    assert any(row[0] == "AC" and row[2] == "OUTP OFF" for row in dialog_rows)
    assert any(row[0] == "DC1" and row[2] == "OUTP OFF" for row in dialog_rows)
    assert rows[0][0] == "Upper_WT_Config"
    assert rows[0][4]["textEdit_FileNameList"] == ",".join(plan["file_names"])
    assert not any("textEdit_" in str(row[2]) or "solar_" in str(row[2]) for row in rows)
    assert _walk(rows) == _walk(dialog_rows)

    dialog.close()
    dialog.deleteLater()


def _replace_last(text: str, old: str, new: str) -> str:
    pos = text.rfind(old)
    assert pos >= 0, old
    return text[:pos] + new + text[pos + len(old) :]


@pytest.mark.parametrize(
    ("test_type", "block_name", "dialog_cls", "builder", "with_cos"),
    SPECS,
    ids=[item[0] for item in SPECS],
)
def test_sentence_ladder_and_voltage_override_stale_form(
    test_type, block_name, dialog_cls, builder, with_cos, qapp, monkeypatch
):
    """表单仍是 230 / 50,100 时，队列跟句子里后一档电压和改过的阶梯。"""
    _ = qapp
    monkeypatch.setattr("utils.ac_scpi_commands.resolve_chroma_61800", lambda ac_controller=None: False)
    code = _code(test_type, block_name)
    assert code.count("write^VOLT^230^;") >= 2
    changed = _replace_last(code, "write^VOLT^230^;", "write^VOLT^241^;")
    changed = changed.replace(
        "write^textEdit_PowerLadder^50,100^;",
        "write^textEdit_PowerLadder^20,80^;",
        1,
    )
    assert "write^VOLT^230^;" in changed
    assert "write^VOLT^241^;" in changed
    body = _body(changed, "blockly_interpret")
    assert body["textEdit_S1_AC_VOLT"] == "230"
    assert body["textEdit_PowerLadder"] == "50,100"

    installed = []
    handled, msg, detail = try_dispatch_blockly(
        body,
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch", msg
    assert detail.get("appended") is True
    assert "errors" not in detail
    rows = installed[0]

    fresh = QtWidgets.QDialog()
    ui = dialog_cls()
    ui.setupUi(fresh)
    _fill(ui, with_cos=with_cos)
    ui.textEdit_S1_AC_VOLT.setPlainText("241")
    ui.textEdit_PowerLadder.setPlainText("20,80")
    plan = builder(ui, wt_config_dict={}, str_add_flag="0", dc_iv_resolver=_itech_resolver)
    assert plan["ok"] is True, plan.get("error")
    assert plan["dc_errors"] == []
    dialog_rows = plan["commands"]

    b_start, b_wait = _ac_until_on(rows)
    d_start, d_wait = _ac_until_on(dialog_rows)
    assert b_start == d_start
    assert "VOLT 241" in b_start
    assert "VOLT 230" not in b_start
    assert b_wait == d_wait == 30
    assert _dc_writes(rows) == _dc_writes(dialog_rows)
    assert "SOL:USER:IMP 2" in _dc_writes(rows)
    assert "SOL:USER:IMP 5" not in _dc_writes(rows)
    assert "SOL:USER:IMP 10" not in _dc_writes(rows)

    stale = QtWidgets.QDialog()
    stale_ui = dialog_cls()
    stale_ui.setupUi(stale)
    _fill(stale_ui, with_cos=with_cos)
    stale_plan = builder(
        stale_ui, wt_config_dict={}, str_add_flag="0", dc_iv_resolver=_itech_resolver
    )
    assert _dc_writes(rows) != _dc_writes(stale_plan["commands"])
    assert _ac_until_on(stale_plan["commands"])[0] != b_start

    fresh.close()
    fresh.deleteLater()
    stale.close()
    stale.deleteLater()
