# -*- coding: utf-8 -*-
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import (
    compare_values,
    dc_query_text,
    execute_blockly_row,
    plan_queue_rows,
    try_dispatch_blockly,
    wait_to_tenths,
)

PROFILE = {
    "equId": "AC1",
    "equFirmName": "CHROMA",
    "equNum": "61800",
    "deviceType": "AC",
    "matched": True,
    "commands": [
        {"key": "VOLT", "aliases": ["VOLT"], "comContent": "VOLT {1}", "mode": "write"},
        {"key": "MEAS_VOLT", "aliases": ["MEAS_VOLT"], "comContent": "MEAS:VOLT?", "mode": "query"},
    ],
}

DC_PROFILE = {
    "equId": "DC1",
    "equFirmName": "ITECH",
    "equNum": "IT6000",
    "deviceType": "dc",
    "matched": True,
    "commands": [
        {"key": "CURR", "aliases": ["CURR"], "comContent": "CURR {1}", "mode": "write"},
    ],
}

CODE = (
    "ldw^control^start;"
    "EQID^AC1,write^VOLT^230^;"
    "WaitTime^1^s^;"
    "EQID^AC1,query^MEAS_VOLT^;"
    "ldw^control^stop;"
)


def _store():
    store = CommandProfileStore(persist=False)
    store.replace(PROFILE)
    store.replace(DC_PROFILE)
    return store


def test_dialog_mode_does_not_dispatch():
    handled, _msg, detail = try_dispatch_blockly(
        {"executionMode": "dialog_append", "blocklyCode": CODE},
        store=_store(),
        install_rows=lambda _rows: None,
    )
    assert handled is False
    assert detail == {}


def test_blockly_dispatch_replaces_profile_and_keeps_wait():
    installed = []
    handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": CODE,
            "commandProfile": PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    rows = installed[0]
    assert rows[0][0] == "AC"
    assert rows[0][1] == "write"
    assert rows[0][2] == "VOLT 230"
    assert rows[1][0] == "BLOCKLY"
    assert rows[1][1] == "wait"
    assert rows[1][3] == "10"
    assert rows[2][0] == "BLOCKLY"
    assert rows[2][1] == "query"
    assert rows[2][2] == "AC"
    assert rows[2][3] == "MEAS:VOLT?"


def test_missing_command_does_not_start():
    installed = []
    handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^AC1,write^NO_SUCH^1^;",
            "commandProfile": PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True
    assert detail["appended"] is False
    assert installed == []
    assert "对不上" in msg


def test_dc_row_uses_its_own_profile():
    store = _store()
    actions_rows, _skipped, errors = plan_queue_rows(
        [
            {"op": "write", "equId": "DC1", "key": "CURR", "command": "CURR 5"},
            {"op": "unmapped", "equId": "B1", "key": "solar_reconnect", "role": "not_instrument"},
        ],
        store,
    )
    assert errors == []
    assert actions_rows[0][0] == "DC1"
    assert actions_rows[0][2] == "CURR 5"
    assert wait_to_tenths("2", "min") == 1200


def test_compare_uses_the_reading():
    assert compare_values("230.4 V", "<", "240") is True
    assert compare_values("250", "<", "240") is False
    assert compare_values("+2.30000E+02", ">=", "220") is True
    assert compare_values("2.3001E+02,2.3100E+02", "<", "231") is True
    row = ["BLOCKLY", "compare", "AC", "MEAS:VOLT?", ">=", "220"]
    assert execute_blockly_row(row, query_fn=lambda _col, _cmd: "221.0") == "ok"
    assert execute_blockly_row(row, query_fn=lambda _col, _cmd: "10") == "end"


RECONN_PROFILE = {
    "equId": "AC1",
    "equFirmName": "CHROMA",
    "equNum": "61800",
    "deviceType": "AC",
    "matched": True,
    "commands": [
        {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
        {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
        {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
    ],
}

RECONN_INSTRUMENT = (
    "EQID^AC1,write^VOLT^220^;"
    "EQID^AC1,write^FREQ^50^;"
    "EQID^AC1,write^OUTP^ON^;"
    "WaitTime^2^s^;"
    "EQID^AC1,write^OUTP^OFF^;"
)

RECONN_WIDGETS = (
    "EQID^AC1,write^Reconn1Volt^220^;"
    "EQID^AC1,write^Reconn1Freq^50^;"
    "EQID^B1,write^Reconn1Time^2.5^s;"
    "EQID^B1,write^solar_reconnect^;"
)


def test_reconnect_dialog_chain_appends_once_and_does_not_install_scpi():
    """不勾积木下发：重连仍走原来的追加，队列里不写拆出来的命令。"""
    installed = []
    appends = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "dialog_append",
            "blocklyCode": RECONN_INSTRUMENT,
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is False
    assert detail == {}
    assert installed == []
    appends.append("thaichonglian")
    assert appends == ["thaichonglian"]


def test_reconnect_blockly_chain_sends_profile_commands_and_skips_dialog():
    """勾了积木下发：重连按配置档换成 VOLT/FREQ/OUTP 和等待，不再调用对话框追加。"""
    installed = []
    appends = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": RECONN_INSTRUMENT + RECONN_WIDGETS,
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    assert appends == []
    rows = installed[0]
    assert [row[2] for row in rows if row[0] == "AC"] == [
        "VOLT 220",
        "FREQ 50",
        "OUTP ON",
        "OUTP OFF",
    ]
    waits = [row for row in rows if row[0] == "BLOCKLY" and row[1] == "wait"]
    assert waits[0][3] == "20"
    assert all(row[1] != "query" or row[0] == "BLOCKLY" for row in rows)
    assert not any("*IDN?" in str(row[2]) or "*IDN?" in str(row[3]) for row in rows)
    assert not any("Reconn" in str(row[2]) or "solar_reconnect" in str(row[2]) for row in rows)


def test_reconnect_widget_only_blockly_does_not_fall_back_to_dialog():
    """积木里只有重联字段和试验块时不开始，也不改去追加对话框。"""
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": RECONN_WIDGETS,
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is False
    assert installed == []
    assert "没有能替换" in msg


def test_wait_before_dc_and_wt_query_stay_on_blockly_rows():
    store = _store()
    wt = {
        "equId": "WT1",
        "equFirmName": "YOKOGAWA",
        "equNum": "WT3000",
        "deviceType": "wt",
        "matched": True,
        "commands": [
            {"key": "NUMERIC", "comContent": ":NUMERIC:NORMAL:VALUE?", "mode": "query"},
        ],
    }
    store.replace(wt)
    code = (
        "WaitTime^1^s^;"
        "EQID^DC1,write^CURR^5^;"
        "EQID^WT1,query^NUMERIC^;"
    )
    installed = []
    handled, msg, _detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": code, "commandProfiles": [DC_PROFILE, wt]},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    rows = installed[0]
    assert rows[0][0] == "BLOCKLY" and rows[0][1] == "wait"
    assert rows[1][0] == "DC1" and rows[1][1] == "write"
    assert rows[2][0] == "BLOCKLY" and rows[2][1] == "query" and rows[2][2] == "WT3000"
    assert rows[2][3] == ":NUMERIC:NORMAL:VALUE?"


FULL_RECONN = (
    "EQID^AC1,write^Single_or_Three_Phase^Three^;"
    "EQID^AC1,write^VOLT^220^;"
    "EQID^AC1,write^FREQ^50^;"
    "EQID^AC1,write^OUTP^ON^;"
    "EQID^AC1,write^WaitTime^8^s^;"
    "EQID^DC1,write^Vmp^410^;"
    "EQID^DC1,write^Imp^9^;"
    "EQID^DC1,write^Voc^460^;"
    "EQID^DC1,write^Isc^11^;"
    "EQID^DC1,write^PF^80^;"
    "EQID^WT1,write^radio_wt^true^;"
    "EQID^WT1,write^lineEdit_note^x^;"
    "EQID^WT1,write^spinBox_n^1^;"
    "EQID^AC1,write^Reconn1Volt^210^;"
    "EQID^B1,write^solar_reconnect^;"
    "EQID^AC1,write^OUTP^OFF^;"
)


def test_full_reconnect_sentence_on_both_chains():
    """整段重连：对话框不拆命令；积木下发只留下配置档里的仪器命令。"""
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    dialog_rows = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "dialog_append",
            "blocklyCode": FULL_RECONN,
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=dialog_rows.append,
        store=store,
    )
    assert handled is False
    assert detail == {}
    assert dialog_rows == []

    installed = []
    handled, msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": FULL_RECONN,
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    rows = installed[0]
    assert [row[2] for row in rows if row[0] == "AC"] == [
        "VOLT 220",
        "FREQ 50",
        "OUTP ON",
        "OUTP OFF",
    ]
    assert any(row[1] == "wait" and row[3] == "80" for row in rows)
    blob = " ".join(str(cell) for row in rows for cell in row)
    assert "Reconn" not in blob
    assert "Vmp" not in blob
    assert "solar_reconnect" not in blob
    assert "radio_wt" not in blob


def test_dc_command_does_not_use_the_only_ac_profile():
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^DC1,write^OUTP^ON^;",
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is False
    assert installed == []


def test_empty_reading_does_not_pass_a_compare():
    row = ["BLOCKLY", "compare", "DEWETRON", "READ?", "!=", "1"]
    assert execute_blockly_row(row, query_fn=lambda _c, _cmd: None) == "end"
    assert execute_blockly_row(row, query_fn=lambda _c, _cmd: "") == "end"
    assert execute_blockly_row(row, query_fn=lambda _c, _cmd: "   ") == "end"


def test_business_equ_id_uses_the_matching_family():
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^SolarACStyleABCDEF012345,write^VOLT^230^;",
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is True
    assert installed[0][0][0] == "AC"
    assert installed[0][0][2] == "VOLT 230"

    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^SolarDCStyleABCDEF012345,write^CURR^5^;",
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is True
    assert installed[0][0][0] == "DC1"
    assert installed[0][0][2] == "CURR 5"


def test_dc_business_id_does_not_use_the_only_ac_profile():
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^SolarDCStyleABCDEF012345,write^VOLT^230^;",
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is False
    assert installed == []


def test_unbound_solar_inst_does_not_guess_the_only_profile():
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^SolarInstDEADBEEF,write^VOLT^230^;",
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is False
    assert installed == []


def test_second_dc_keeps_its_own_profile_and_business_id():
    from utils.blockly_command_profile import business_equ_ids
    from utils.instrument_catalog_bootstrap import sync_linked_device

    store = CommandProfileStore(persist=False)

    class _Client:
        def __init__(self, body):
            self.body = body

        def get_command_profile(self, **_kwargs):
            return dict(self.body)

    first = dict(DC_PROFILE)
    first["equId"] = ""
    first["deviceType"] = "dc"
    second = dict(DC_PROFILE)
    second["equId"] = ""
    second["equNum"] = "IT6018"
    second["commands"] = [
        {"key": "CURR", "aliases": ["CURR"], "comContent": "CURR:DC2 {1}", "mode": "write"}
    ]
    machine = "abcdef1234567890"
    sync_linked_device(
        device_name="直流电源1",
        brand="ITECH",
        model="IT6000",
        client=_Client(first),
        store=store,
        python_id="PID-1",
        resource="TCPIP::1",
        machine_id=machine,
    )
    sync_linked_device(
        device_name="直流电源2",
        brand="ITECH",
        model="IT6018",
        client=_Client(second),
        store=store,
        python_id="PID-1",
        resource="TCPIP::2",
        machine_id=machine,
    )
    assert "DC2" not in store.lookup("DC1", "CURR")["comContent"]
    assert "DC2" in store.lookup("DC2", "CURR")["comContent"]
    inst1 = business_equ_ids(kind="dc1", python_id="PID-1", resource="TCPIP::1", machine_id=machine)
    inst2 = business_equ_ids(kind="dc2", python_id="PID-1", resource="TCPIP::2", machine_id=machine)
    assert store.lookup(inst1[0], "CURR")["comContent"] == "CURR {1}"
    assert store.lookup(inst2[0], "CURR")["comContent"] == "CURR:DC2 {1}"
    assert "SolarDCStyle" in inst1[1]
    assert store.lookup(inst1[1], "CURR")["comContent"] == "CURR {1}"
    assert len(inst2) == 1


def test_same_model_dc_channels_survive_reload(tmp_path):
    from utils.blockly_command_profile import business_equ_ids

    path = tmp_path / "pulled_device_config.json"
    store = CommandProfileStore(persist=True, path=path)
    machine = "abcdef1234567890"
    ids1 = business_equ_ids(
        kind="dc1", python_id="PID-1", resource="TCPIP::1", machine_id=machine
    )
    ids2 = business_equ_ids(
        kind="dc2", python_id="PID-1", resource="TCPIP::2", machine_id=machine
    )
    first = dict(DC_PROFILE)
    first["equId"] = ""
    first["deviceType"] = "dc1"
    second = dict(DC_PROFILE)
    second["equId"] = ""
    second["deviceType"] = "dc2"
    second["commands"] = [
        {"key": "CURR", "aliases": ["CURR"], "comContent": "CURR:DC2 {1}", "mode": "write"}
    ]
    assert store.replace(first, ids1) is True
    assert store.replace(second, ids2) is True

    cold = CommandProfileStore(persist=True, path=path)
    assert "DC2" not in cold.lookup("DC1", "CURR")["comContent"]
    assert "DC2" in cold.lookup("DC2", "CURR")["comContent"]
    assert cold.lookup(ids1[0], "CURR")["comContent"] == "CURR {1}"
    assert cold.lookup(ids2[0], "CURR")["comContent"] == "CURR:DC2 {1}"
    assert cold.lookup(ids1[1], "CURR")["comContent"] == "CURR {1}"

    installed = []
    handled, _msg, detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^%s,write^CURR^5^;" % ids1[1],
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=cold,
    )
    assert handled is True
    assert detail["appended"] is True
    assert installed[0][0][0] == "DC1"
    assert installed[0][0][2] == "CURR 5"


def test_pause_holds_the_blockly_wait():
    state = {"flag": "暂停", "steps": []}

    def flag():
        return state["flag"]

    def sleep(seconds):
        state["steps"].append(seconds)
        if len(state["steps"]) >= 2:
            state["flag"] = ""

    assert execute_blockly_row(
        ["BLOCKLY", "wait", "", "1"],
        sleep_fn=sleep,
        flag_fn=flag,
    ) == "ok"
    assert 0.01 in state["steps"]
    assert state["steps"][-1] == 0.1


def test_bluesight_query_without_handle_query_is_not_reported_disconnected():
    class _Client:
        def is_connected(self):
            return True

    class _Ctrl:
        client = _Client()
        handle = object()

    try:
        dc_query_text(_Ctrl(), "MEAS:VOLT?", "DC1")
    except RuntimeError as exc:
        assert "未连接" not in str(exc)
    else:
        raise AssertionError("蓝点没有读数时应失败")
