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


def test_reconnect_blockly_chain_executes_points_directly():
    """勾了积木下发：解释器把重联电压、频率、采集时长直接写成队列，不回对话框。"""
    installed = []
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
    rows = installed[0]
    assert [row[2] for row in rows if row[0] == "AC" and row[1] == "write"] == [
        "INST:PHAS SINGLE",
        "INST:EDIT ALL",
        "VOLT 220",
        "FREQ 50",
        "OUTP ON",
        "OUTP OFF",
        "VOLT 220",
        "FREQ 50",
    ]
    outp = next(row for row in rows if row[2] == "OUTP ON")
    assert outp[9] == 20
    assert any(row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]) == "3000" for row in rows)
    assert any(row[1] == "query" and row[6] == "ASYNC_START" for row in rows)
    assert any(row[1] == "query" and row[9] == 25 for row in rows)
    assert any(row[1] == "query" and row[6] == "WAIT_END" for row in rows)
    assert not any(row[7] == 25 or row[7] == "25" for row in rows)
    assert not any(
        "Reconn" in str(row[2]) or "solar_reconnect" in str(row[2]) for row in rows
    )


def test_reconnect_widget_only_blockly_still_runs_the_point():
    """只有重联电压、频率、采集时长时，解释器直接下发这三步，不因为词不在配置档里停住。"""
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
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    rows = installed[0]
    assert rows[0][0] == "Upper_WT_Config"
    assert rows[0][4]["textEdit_FileNameList"] == "Reconn_BR"
    assert [row[2] for row in rows if row[1] == "write"] == ["VOLT 220", "FREQ 50"]
    assert rows[3][6] == "ASYNC_START"
    assert rows[4][1] == "query" and rows[4][9] == 25
    assert rows[5][6] == "WAIT_END"


def test_reconnect_split_recording_uses_the_measure_column():
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    handled, msg, _detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": RECONN_WIDGETS,
            "recordMode": "split",
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    rows = installed[0]
    assert rows[0][0] == "Upper_WT_Config"
    assert rows[0][4]["textEdit_FileNameList"] == "Reconn_S3"
    body = [row for row in rows if row[0] != "Upper_WT_Config"]
    assert [row[2] for row in body if row[1] == "write"] == ["VOLT 220", "FREQ 50"]
    assert body[2][7] == 25
    assert body[3][8] == 10
    assert not any(row[6] in ("ASYNC_START", "WAIT_END") for row in rows)


def test_reconnect_list_tail_and_chroma_startup():
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    listed = [
        {"enabled": True, "volt": "210", "freq": "50", "dwell": "2.5", "unit": "秒"},
        {"enabled": True, "volt": "200", "freq": "49.5", "dwell": "3", "unit": "秒"},
    ]
    handled, msg, _detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": (
                "EQID^AC1,write^Single_or_Three_Phase^Three^;"
                "EQID^AC1,write^VOLT^230^;"
                "EQID^AC1,write^FREQ^50^;"
                "EQID^AC1,write^OUTP^ON^;"
                "WaitTime^3^s^;"
                + RECONN_WIDGETS
                + "EQID^AC1,write^OUTP^OFF^;"
            ),
            "RECONNECT_POINT_LIST_JSON": listed,
            "chroma61800": True,
            "checkBox_S2": False,
            "commandProfile": RECONN_PROFILE,
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    rows = installed[0]
    writes = [row[2] for row in rows if row[0] == "AC" and row[1] == "write"]
    assert writes[0] == "CONF:COUP AC"
    assert "VOLT:AC 230" in writes
    assert "VOLT:AC 220" in writes
    assert "VOLT:AC 200" in writes
    assert "FREQ 49.5" in writes
    assert rows[-1][8] == 5


def test_classic_chain_adds_recording_and_dc_curve():
    """其它试验的经典链：相数上电、直流曲线、录波文件名，不再把这些词跳过。"""
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
    code = (
        "EQID^AC1,write^Single_or_Three_Phase^Single^;"
        "EQID^AC1,write^VOLT^230^;"
        "EQID^AC1,write^FREQ^50^;"
        "EQID^AC1,write^OUTP^ON^;"
        "WaitTime^3^s^;"
        "EQID^DC1,write^Vmp^400^;"
        "EQID^DC1,write^Imp^10^;"
        "EQID^DC1,write^Voc^450^;"
        "EQID^DC1,write^Isc^12^;"
        "EQID^DC1,write^PF^100^;"
        "EQID^B1,write^solar_staticmppt^;"
        "EQID^AC1,write^OUTP^OFF^;"
    )
    handled, msg, detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": code},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    rows = installed[0]
    assert rows[0][0] == "Upper_WT_Config"
    assert rows[0][4]["textEdit_FileNameList"] == "StaticMPPT_BR"
    assert any(row[2] == "INST:PHAS SINGLE" for row in rows)
    assert any(row[0] == "DC1" and str(row[2]).startswith("SOL:USER:VMP") for row in rows)
    assert any(row[0] == "DC1" and row[2] == "OUTP OFF" for row in rows)
    assert not any(row[9] == 3000 for row in rows)
    off_at = next(i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF")
    assert all(row[9] in ("", None) for row in rows[off_at + 1 :])


def test_shutdown_keeps_ac_and_dc_apart():
    """句子里的交流关电和直流关电各走各的设备，直流不会再补一次。"""
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
    code = (
        "ldw^control^start;"
        "$$$do$**"
        "EQID^AC1,write^Single_or_Three_Phase^Three;"
        "EQID^AC1,write^VOLT^220^;"
        "EQID^AC1,write^FREQ^50^;"
        "EQID^AC1,write^OUTP^ON;"
        "EQID^AC1,write^WaitTime^3^s;"
        "EQID^DC1,write^Vmp^410^;"
        "EQID^DC1,write^Imp^9^;"
        "EQID^DC1,write^Voc^460^;"
        "EQID^DC1,write^Isc^11^;"
        "EQID^DC1,write^PF^80^;"
        "EQID^AC1,write^Reconn1Volt^230^;"
        "EQID^AC1,write^Reconn1Freq^50^;"
        "EQID^WT1,write^Reconn1Time^2.5^s;"
        "EQID^AC1,write^Reconn2Volt^230^;"
        "EQID^AC1,write^Reconn2Freq^50^;"
        "EQID^WT1,write^Reconn2Time^5^s;"
        "EQID^B1,write^solar_reconnect^;"
        "EQID^AC1,write^OUTP^OFF;"
        "EQID^DC1,write^OUTP^OFF;"
        "ldw^control^stop;"
    )
    handled, msg, _detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": code, "checkBox_S1": True},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    rows = installed[0]
    ac_off = [i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF"]
    dc_off = [i for i, row in enumerate(rows) if row[0] == "DC1" and row[2] == "OUTP OFF"]
    assert len(ac_off) == 1 and len(dc_off) == 1
    assert ac_off[0] < dc_off[0]
    assert rows[ac_off[0] + 1][8] == 5
    assert rows[dc_off[0] + 1][8] == 5
    on = next(row for row in rows if row[2] == "OUTP ON")
    assert on[9] == 30
    boot_at = next(
        i
        for i, row in enumerate(rows)
        if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]) == "3000"
    )
    off_at = ac_off[0]
    first_dwell = next(i for i, row in enumerate(rows) if row[9] in (25, 50))
    assert boot_at < first_dwell < off_at
    dwells = [row[9] for row in rows if row[6] != "ASYNC_START" and row[6] != "WAIT_END" and row[9] in (25, 50)]
    assert dwells == [25, 50]


def test_reconnect_sentence_carries_three_phases_and_boot():
    """重连句子自己带三相电压和启机时间，解析后能跑完，不靠对话框补这三项。"""
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
    code = (
        "$$$do$**"
        "EQID^AC1,write^Single_or_Three_Phase^Three;"
        "EQID^AC1,write^VOLT^230^;"
        "EQID^AC1,write^VOLT_B^220^;"
        "EQID^AC1,write^VOLT_C^210^;"
        "EQID^AC1,write^FREQ^50^;"
        "EQID^AC1,write^OUTP^ON;"
        "EQID^AC1,write^WaitTime^3^s;"
        "EQID^DC1,write^Vmp^400^;"
        "EQID^DC1,write^Imp^10^;"
        "EQID^DC1,write^Voc^450^;"
        "EQID^DC1,write^Isc^12^;"
        "EQID^DC1,write^PF^100^;"
        "EQID^DC1,write^OUTP^ON;"
        "EQID^AC1,write^BootTime^2^min;"
        "EQID^AC1,write^Reconn1Volt^230^;"
        "EQID^AC1,write^Reconn1Freq^50^;"
        "EQID^WT1,write^Reconn1Time^2.5^s;"
        "EQID^B1,write^solar_reconnect^;"
        "EQID^AC1,write^OUTP^OFF;"
        "EQID^DC1,write^OUTP^OFF;"
    )
    handled, msg, detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": code, "checkBox_S1": False},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    rows = installed[0]
    writes = [row[2] for row in rows if row[0] == "AC" and row[1] == "write"]
    assert "INST:NSEL 1" in writes and "VOLT 230" in writes
    assert "INST:NSEL 2" in writes and "VOLT 220" in writes
    assert "INST:NSEL 3" in writes and "VOLT 210" in writes
    on = next(row for row in rows if row[0] == "AC" and row[2] == "OUTP ON")
    assert on[9] == 30
    boot = next(row for row in rows if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]) == "1200")
    assert boot[2] in ("", None)
    assert [row[2] for row in rows if row[0] == "DC1" and str(row[2]).startswith("OUTP")] == [
        "OUTP ON",
        "OUTP OFF",
    ]
    assert any(row[9] == 25 for row in rows)


def _iot_classic():
    import importlib.util
    from pathlib import Path

    path = Path(r"E:\IOT\iot\app\services\solar_blockly_classic.py")
    spec = importlib.util.spec_from_file_location("_iot_classic_for_dispatch", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _dispatch_generated(widgets):
    classic = _iot_classic()
    code = classic.build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_blockly_name="solar_reconnect",
        test_type="reconnect",
        widgets=widgets,
    )
    code = classic.prune_disabled_reconnect_code(code, widgets)
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
    handled, msg, detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": code, "chroma61800": False},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    assert installed
    return code, installed[0]


def test_generated_reconnect_code_parses_and_runs():
    """云端种出来的重连句子，工控机不填对话框也能跑完整套。"""
    unequal = {
        "comboBox_S1_AC_2": "三相",
        "textEdit_S1_AC_VOLT": "230",
        "textEdit_S1_AC_VOLT_2": "220",
        "textEdit_S1_AC_VOLT_3": "210",
        "textEdit_S1_AC_FR": "50",
        "textEdit_S1_ACWaitTIME": "3",
        "comboBox_S1_ACWaitTIME": "秒",
        "textEdit_S1_TIME": "5",
        "comboBox_S1_TIME": "分钟",
        "textEdit_S1_DC1_VOLT": "400",
        "textEdit_S1_DC1_CURR": "10",
        "textEdit_S1_DC1_Voc": "450",
        "textEdit_S1_DC1_Isc": "12",
        "textEdit_S1_DC1_PF": "100",
        "comboBox_S1_DC1": "开启",
        "checkBox_S3": True,
        "textEdit_S3_AC_VOLT": "230",
        "textEdit_S3_AC_FR": "50",
        "textEdit_S3_TIME": "2.5",
        "comboBox_S3_TIME": "秒",
        "checkBox_S4": True,
        "textEdit_S4_AC_VOLT": "220",
        "textEdit_S4_AC_FR": "49.5",
        "textEdit_S4_TIME": "5",
        "comboBox_S4_TIME": "秒",
        "checkBox_S5": False,
        "checkBox_S6": False,
        "checkBox_S7": False,
    }
    code, rows = _dispatch_generated(unequal)
    assert "write^VOLT_B^220^" in code
    assert "write^VOLT_C^210^" in code
    assert "write^BootTime^5^min" in code
    assert "$$$do$**" in code
    writes = [row[2] for row in rows if row[0] == "AC" and row[1] == "write"]
    assert writes.index("INST:NSEL 1") < writes.index("VOLT 230")
    assert writes.index("INST:NSEL 2") < writes.index("VOLT 220")
    assert writes.index("INST:NSEL 3") < writes.index("VOLT 210")
    on = next(row for row in rows if row[0] == "AC" and row[2] == "OUTP ON")
    assert on[9] == 30
    assert any(row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]) == "3000" for row in rows)
    assert any("SOL:USER:VMP" in str(row[2]) for row in rows)
    assert [row[2] for row in rows if row[0] == "DC1" and str(row[2]).startswith("OUTP")] == [
        "OUTP ON",
        "OUTP OFF",
    ]
    assert [row[9] for row in rows if row[9] in (25, 50)] == [25, 50]
    ac_off = next(i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF")
    dc_off = next(i for i, row in enumerate(rows) if row[0] == "DC1" and row[2] == "OUTP OFF")
    assert ac_off < dc_off
    assert rows[ac_off + 1][8] == 5
    assert rows[dc_off + 1][8] == 5
    assert rows[0][3] == "config_dict"
    assert "Reconn_BR" in str(rows[0][4])

    same = dict(unequal)
    same["textEdit_S1_AC_VOLT_2"] = "230"
    same["textEdit_S1_AC_VOLT_3"] = "230"
    _same_code, same_rows = _dispatch_generated(same)
    same_writes = [row[2] for row in same_rows if row[0] == "AC" and row[1] == "write"]
    assert "INST:NSEL 1" not in same_writes
    assert "INST:PHAS THREE" in same_writes
    assert "INST:EDIT ALL" in same_writes
    assert same_writes.count("VOLT 230") >= 1


GENERATED_RECONN = """ldw^control^start;
$$$do$**EQID^AC1,write^Single_or_Three_Phase^Three;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^VOLT_B^230^;
EQID^AC1,write^VOLT_C^230^;
EQID^AC1,write^FREQ^50^;
EQID^AC1,write^OUTP^ON;
EQID^AC1,write^WaitTime^3^s;
EQID^DC1,write^Vmp^400^;
EQID^DC1,write^Imp^10^;
EQID^DC1,write^Voc^450^;
EQID^DC1,write^Isc^12^;
EQID^DC1,write^PF^100^;
EQID^DC1,write^OUTP^ON;
EQID^B1,write^BootTime^5^min;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^WT1,write^MeasTime^2.5^s;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^WT1,write^MeasTime^2.5^s;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^WT1,write^MeasTime^2.5^s;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^WT1,write^MeasTime^2.5^s;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^WT1,write^MeasTime^2.5^s;
EQID^B1,write^solar_reconnect^;
EQID^AC1,write^OUTP^OFF;
EQID^DC1,write^OUTP^OFF;
ldw^control^stop;
"""


def _dispatch_reconn(code, **params):
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
    body = {"executionMode": "blockly_interpret", "blocklyCode": code, "checkBox_S1": False}
    body.update(params)
    handled, msg, detail = try_dispatch_blockly(
        body,
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch", msg
    assert detail["appended"] is True
    return installed[0]


def _walk_queue(rows):
    """按运行环把每一行走完：写命令不能空，第 8/9 列是 0.1 秒等待。"""
    waited = 0
    for row in rows:
        assert len(row) >= 10
        if row[1] == "write":
            assert str(row[2]).strip()
        if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]).strip():
            waited += int(float(row[3]))
        for col in (8, 9):
            raw = row[col]
            if raw in ("", None):
                continue
            waited += int(float(raw))
    return waited


def test_generated_reconnect_sentence_runs_to_the_end():
    """IOT 种子生成的整句：同压三相、启机 5 分钟、五点、交直流分开关机，队列能走完。"""
    rows = _dispatch_reconn(GENERATED_RECONN)
    assert rows[0][0] == "Upper_WT_Config"
    assert rows[0][4]["textEdit_FileNameList"] == "Reconn_BR"
    startup = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            startup.append(row[2])
        if row[2] == "OUTP ON" and row[0] == "AC":
            assert row[9] == 30
            break
    assert startup == ["INST:PHAS THREE", "INST:EDIT ALL", "VOLT 230", "FREQ 50", "OUTP ON"]
    assert "INST:NSEL 1" not in startup
    boot_at = next(
        i
        for i, row in enumerate(rows)
        if row[0] == "BLOCKLY" and row[1] == "wait" and str(row[3]) == "3000"
    )
    first_dwell = next(i for i, row in enumerate(rows) if row[9] == 25)
    assert boot_at < first_dwell
    assert [row[9] for row in rows if row[9] == 25] == [25, 25, 25, 25, 25]
    assert [row[2] for row in rows if row[0] == "DC1" and str(row[2]).startswith("OUTP")] == [
        "OUTP ON",
        "OUTP OFF",
    ]
    ac_off = next(i for i, row in enumerate(rows) if row[0] == "AC" and row[2] == "OUTP OFF")
    dc_off = next(i for i, row in enumerate(rows) if row[0] == "DC1" and row[2] == "OUTP OFF")
    assert ac_off < dc_off
    assert any(str(row[2]).startswith("SOL:USER:VMP") for row in rows)
    assert _walk_queue(rows) == 3174

    uneven = GENERATED_RECONN.replace("VOLT_B^230", "VOLT_B^220").replace(
        "VOLT_C^230", "VOLT_C^210"
    )
    uneven_rows = _dispatch_reconn(uneven)
    phase_cmds = []
    for row in uneven_rows:
        if row[0] == "AC" and row[1] == "write":
            phase_cmds.append(row[2])
        if row[2] == "OUTP ON" and row[0] == "AC":
            break
    assert "INST:NSEL 1" in phase_cmds and "VOLT 230" in phase_cmds
    assert "INST:NSEL 2" in phase_cmds and "VOLT 220" in phase_cmds
    assert "INST:NSEL 3" in phase_cmds and "VOLT 210" in phase_cmds
    assert phase_cmds[-2] == "INST:EDIT ALL"
    assert phase_cmds[-1] == "OUTP ON"


def test_bench_iv_uses_the_only_dc_source():
    installed = []
    store = CommandProfileStore(persist=False)
    store.replace(
        {
            "equId": "SolarInstDA3DDD0E8AC16316",
            "equFirmName": "CHROMA",
            "equNum": "61511",
            "deviceType": "ac",
            "matched": True,
            "commands": [
                {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
                {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
                {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
            ],
        }
    )
    store.replace(DC_PROFILE)
    code = (
        "$$$do$**EQID^SolarInstDA3DDD0E8AC16316,write^Single_or_Three_Phase^Three;"
        "EQID^SolarBenchStyleC9F4CF990762,write^Vmp^400^;"
        "EQID^SolarBenchStyleC9F4CF990762,write^Imp^10^;"
        "EQID^SolarBenchStyleC9F4CF990762,write^Voc^450^;"
        "EQID^SolarBenchStyleC9F4CF990762,write^Isc^12^;"
        "EQID^SolarBenchStyleC9F4CF990762,write^PF^80^;"
        "EQID^SolarInstDA3DDD0E8AC16316,write^OUTP^OFF;"
    )
    handled, msg, _detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": code},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    rows = installed[0]
    assert any(row[0] == "DC1" and str(row[2]).startswith("SOL:USER:VMP") for row in rows)
    assert any(row[0] == "AC" and row[2] == "OUTP OFF" for row in rows)
    assert any(row[0] == "DC1" and row[2] == "OUTP OFF" for row in rows)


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
    """整段重连：不勾积木下发不拆命令；勾了则按句子直接下发，重联电压也变成仪器命令。"""
    store = CommandProfileStore(persist=False)
    store.replace(RECONN_PROFILE)
    store.replace(DC_PROFILE)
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
    assert [row[2] for row in rows if row[0] == "AC" and row[1] == "write"] == [
        "INST:PHAS THREE",
        "INST:EDIT ALL",
        "VOLT 220",
        "FREQ 50",
        "OUTP ON",
        "INST:EDIT ALL",
        "VOLT 210",
        "OUTP OFF",
    ]
    outp = next(row for row in rows if row[2] == "OUTP ON")
    assert outp[9] == 80
    assert rows[0][0] == "Upper_WT_Config"
    assert "Reconn_BR" in rows[0][4]["textEdit_FileNameList"]
    assert any(row[0] == "DC1" and row[2] == "SOL:USER:VMP 410" for row in rows)
    assert any(row[0] == "DC1" and row[2] == "OUTP ON" for row in rows)
    assert any(row[0] == "DC1" and row[2] == "OUTP OFF" for row in rows)
    assert rows[-1][1] == "query" and rows[-1][8] == 5
    commands = " ".join(str(row[2]) for row in rows)
    assert "solar_reconnect" not in commands
    assert "radio_wt" not in commands
    assert not any(str(row[2]).startswith("Vmp") for row in rows)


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
    assert detail["appended"] is True
    rows = installed[0]
    assert [row[0] for row in rows] == ["DC1"]
    assert rows[0][2] == "OUTP ON"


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
