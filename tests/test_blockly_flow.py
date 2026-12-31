# -*- coding: utf-8 -*-
from utils.blockly_command_profile import CommandProfileStore, bind_blockly, bind_report
from utils.blockly_dispatch import execute_blockly_row, reset_flow_state, try_dispatch_blockly
from utils.blockly_flow import has_branch_flow, plan_flow_rows, split_level_segments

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

IF_ELSE = (
    "ldw^control^start;"
    "$$$do$**"
    "$$*if$**EQID^AC1,if^MEAS_VOLT^<^230;"
    "$*$then$**EQID^AC1,write^VOLT^100^;"
    "$*$else$**EQID^AC1,write^VOLT^200^;"
    "$$*"
    "ldw^control^stop;"
)

WHILE = (
    "ldw^control^start;"
    "$$$do$**"
    "$$*while$**EQID^AC1,while^MEAS_VOLT^<^20;"
    "$*$do$**EQID^AC1,write^VOLT^10^;"
    "$$*"
    "ldw^control^stop;"
)

NESTED = (
    "ldw^control^start;"
    "$$$do$**"
    "$$*if$**EQID^AC1,if^MEAS_VOLT^<^230;"
    "$*$then$**"
    "$$*if$**EQID^AC1,if^MEAS_VOLT^>^100;"
    "$*$then$**EQID^AC1,write^VOLT^110^;"
    "$$*"
    "EQID^AC1,write^VOLT^120^;"
    "$$*"
    "ldw^control^stop;"
)


def _store():
    store = CommandProfileStore(persist=False)
    store.replace(PROFILE)
    return store


def _walk(rows, query_fn):
    reset_flow_state()
    writes = []
    index = 0
    steps = 0
    while index < len(rows) and steps < 200:
        steps += 1
        row = rows[index]
        if row[0] != "BLOCKLY":
            writes.append(row[2])
            index += 1
            continue
        outcome = execute_blockly_row(
            row,
            query_fn=query_fn,
            sleep_fn=lambda _sec: None,
            flag_fn=lambda: "",
        )
        if outcome == "end":
            return writes, "end"
        if isinstance(outcome, int):
            index += outcome
            continue
        index += 1
    return writes, "ok"


def test_linear_script_is_not_branch_flow():
    assert has_branch_flow("$$$do$**EQID^AC1,write^VOLT^230^;") is False
    assert has_branch_flow(IF_ELSE) is True


def test_nested_if_keeps_the_outer_then():
    tree = split_level_segments(NESTED)
    outer = tree[0]["yes"][0]
    assert outer["op"] == "if"
    assert outer["yes"][0]["op"] == "if"
    assert outer["yes"][1]["text"] == "EQID^AC1,write^VOLT^120^;"


def test_if_condition_reads_the_profile_command():
    actions = bind_blockly(IF_ELSE, store=_store())
    compare = next(item for item in actions if item.get("op") == "compare")
    assert compare["key"] == "MEAS_VOLT"
    assert compare["command"] == "MEAS:VOLT?"
    assert bind_report(actions)["ready"] is True


def test_true_condition_runs_then_and_skips_else():
    rows, _skipped, errors = plan_flow_rows(IF_ELSE, _store())
    assert errors == []
    assert any(row[0] == "BLOCKLY" and row[1] == "if_cond" for row in rows)
    writes, status = _walk(rows, lambda _col, _cmd: "200")
    assert status == "ok"
    assert writes == ["VOLT 100"]


def test_false_condition_runs_else():
    rows, _skipped, errors = plan_flow_rows(IF_ELSE, _store())
    assert errors == []
    writes, status = _walk(rows, lambda _col, _cmd: "240")
    assert status == "ok"
    assert writes == ["VOLT 200"]


def test_condition_read_failure_stops():
    rows, _skipped, errors = plan_flow_rows(IF_ELSE, _store())
    assert errors == []
    writes, status = _walk(rows, lambda _col, _cmd: "")
    assert status == "end"
    assert writes == []


def test_while_repeats_until_the_reading_leaves():
    rows, _skipped, errors = plan_flow_rows(WHILE, _store())
    assert errors == []
    readings = iter(["10", "10", "30"])
    writes, status = _walk(rows, lambda _col, _cmd: next(readings))
    assert status == "ok"
    assert writes == ["VOLT 10", "VOLT 10"]


def test_nested_false_inner_if_still_runs_the_outer_then():
    rows, _skipped, errors = plan_flow_rows(NESTED, _store())
    assert errors == []
    writes, status = _walk(rows, lambda _col, _cmd: "80")
    assert status == "ok"
    assert writes == ["VOLT 120"]


def test_dispatch_keeps_if_as_flow_rows():
    installed = []
    handled, msg, detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": IF_ELSE},
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    assert detail["appended"] is True
    rows = installed[0]
    assert rows[0][1] == "flow_begin"
    assert any(row[1] == "branch_false" for row in rows if row[0] == "BLOCKLY")
    writes = [row[2] for row in rows if row[0] == "AC"]
    assert writes == ["VOLT 100", "VOLT 200"]


def test_missing_condition_command_does_not_start():
    store = CommandProfileStore(persist=False)
    store.replace(
        {
            "equId": "AC1",
            "equFirmName": "CHROMA",
            "equNum": "61800",
            "deviceType": "AC",
            "matched": True,
            "commands": [
                {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
            ],
        }
    )
    installed = []
    handled, msg, detail = try_dispatch_blockly(
        {"executionMode": "blockly_interpret", "blocklyCode": IF_ELSE},
        log=lambda _line: None,
        install_rows=installed.append,
        store=store,
    )
    assert handled is True
    assert detail["appended"] is False
    assert installed == []
    assert "对不上" in msg


def test_linear_dispatch_still_writes_one_row():
    installed = []
    handled, msg, _detail = try_dispatch_blockly(
        {
            "executionMode": "blockly_interpret",
            "blocklyCode": "EQID^AC1,write^VOLT^230^;WaitTime^1^s^;",
        },
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    rows = installed[0]
    assert rows[0][0] == "AC"
    assert rows[0][2] == "VOLT 230"
    assert rows[1][1] == "wait"
