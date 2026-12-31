# -*- coding: utf-8 -*-
"""积木下发：拆开 blocklyCode，用本机配置档换成仪器命令，再写入试验队列。

连上设备时已经按厂商和型号把配置档存到本机。这里只在开测勾了积木下发时使用。
对不上的仪器命令不开始。试验块名和界面控件不是仪器命令，拆的时候跳过。
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from utils.blockly_command_profile import (
    CommandProfileStore,
    bind_blockly,
    bind_report,
    solar_profile_fetch,
)
from utils.iot_blockly_interpreter import (
    EXECUTION_BLOCKLY_INTERPRET,
    normalize_execution_mode,
)

_NUMBER_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def wait_to_tenths(amount: Any, unit: Any) -> int:
    """等待换成运行环使用的 0.1 秒计数。认不出的单位按秒。"""
    text = str(amount or "").strip()
    if not text:
        return 0
    try:
        value = float(text)
    except ValueError:
        return 0
    if value <= 0:
        return 0
    unit_text = str(unit or "").strip().lower()
    if unit_text in ("ms", "msec", "毫秒"):
        tenths = int(round(value / 100.0))
    elif unit_text in ("min", "m", "分", "分钟"):
        tenths = int(round(value * 600.0))
    elif unit_text in ("h", "hr", "hour", "时", "小时"):
        tenths = int(round(value * 36000.0))
    else:
        tenths = int(round(value * 10.0))
    return tenths if tenths > 0 else 0


def _column_from_token(token: str) -> str:
    equ = str(token or "").strip().upper()
    kind = str(token or "").strip().lower()
    if equ in ("AC", "AC1") or kind == "ac":
        return "AC"
    if equ in ("WT", "WT1", "WT3000") or kind in ("wt", "wt3000", "power"):
        return "WT3000"
    if equ in ("DEW", "DEWETRON") or kind in ("dew", "dewetron"):
        return "DEWETRON"
    if equ == "DL850" or kind == "dl850":
        return "DL850"
    if equ == "DC" or kind == "dc":
        return "DC1"
    if equ.startswith("DC") and equ[2:].isdigit():
        return "DC%s" % int(equ[2:])
    if kind.startswith("dc") and kind[2:].isdigit():
        return "DC%s" % int(kind[2:])
    return ""


def device_column(equ_id: str, store: Optional[CommandProfileStore]) -> str:
    """句子里的槽位优先。业务号按种类找到那一份配置档后再决定列。"""
    from utils.blockly_command_profile import _equ_family

    slot = _column_from_token(equ_id)
    if slot:
        return slot
    profile = store.profile_for(equ_id) if store is not None else None
    if isinstance(profile, dict):
        column = _column_from_token(str(profile.get("deviceType") or profile.get("slot") or ""))
        if column:
            return column
    family = _equ_family(equ_id)
    if family == "ac":
        return "AC"
    if family == "wt":
        return "WT3000"
    if family == "dew":
        return "DEWETRON"
    if family == "dl850":
        return "DL850"
    if family == "dc":
        return "DC1"
    return ""


def _empty_row() -> List[str]:
    return ["" for _ in range(10)]


def _device_row(column: str, op: str, command: str, dwell: int = 0) -> List[str]:
    row = _empty_row()
    row[0] = column
    row[1] = op
    row[2] = command
    if dwell > 0:
        row[9] = str(dwell)
    return row


def _blockly_row(op: str, column: str = "", command: str = "", extra_a: str = "", extra_b: str = "") -> List[str]:
    """读、等待、比较都走 BLOCKLY 行。跑环里功率计 query 和直流 query 不是这条 SCPI。"""
    row = _empty_row()
    row[0] = "BLOCKLY"
    row[1] = op
    row[2] = column
    row[3] = command
    row[4] = extra_a
    row[5] = extra_b
    return row


def plan_queue_rows(
    actions: Sequence[Dict[str, Any]],
    store: Optional[CommandProfileStore],
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[str]], List[str], List[str]]:
    """把已经替换好的操作收成试验队列。返回 (行, 跳过说明, 错误)。有错误就不该开始。"""
    from utils.blockly_experiment_registry import try_plan_experiment
    from utils.reconnect_blockly import _has_bench_program, _is_reconnect_program, plan_reconnect_rows

    planned = try_plan_experiment(actions, store, context)
    if planned is not None:
        return planned
    if _is_reconnect_program(actions) or _has_bench_program(actions):
        return plan_reconnect_rows(actions, store, context)
    return plan_generic_rows(actions, store)


def plan_generic_rows(
    actions: Sequence[Dict[str, Any]],
    store: Optional[CommandProfileStore],
) -> Tuple[List[List[str]], List[str], List[str]]:
    """不走试验专用规划。流程里的 then / else / 循环体也用这一段。"""
    rows: List[List[str]] = []
    skipped: List[str] = []
    errors: List[str] = []

    for item in actions or []:
        if not isinstance(item, dict):
            continue
        op = str(item.get("op") or "")
        if op in ("struct",):
            continue
        if op == "unmapped":
            key = str(item.get("key") or "")
            equ_id = str(item.get("equId") or "")
            if item.get("role") == "not_instrument":
                skipped.append("%s %s" % (equ_id, key))
                continue
            errors.append("缺命令 %s %s" % (equ_id, key))
            continue
        if op == "reconnect_dwell":
            tenths = wait_to_tenths(item.get("amount"), item.get("unit"))
            if tenths <= 0:
                errors.append("重联%s采集时长无效" % (item.get("point") or ""))
                continue
            # 采集时长走运行环的 query 第 7 列，功率计就绪时会测完这一点再往下。
            collect = _empty_row()
            collect[0] = "AC"
            collect[1] = "query"
            collect[2] = "*IDN?"
            collect[7] = str(tenths)
            gap = _empty_row()
            gap[0] = "AC"
            gap[1] = "query"
            gap[2] = "*IDN?"
            gap[8] = "10"
            rows.append(collect)
            rows.append(gap)
            continue
        if op == "wait":
            dwell = wait_to_tenths(item.get("amount"), item.get("unit"))
            if dwell <= 0:
                continue
            rows.append(_blockly_row("wait", command=str(dwell)))
            continue
        if op == "compare":
            equ_id = str(item.get("equId") or "")
            column = device_column(equ_id, store)
            key = str(item.get("key") or "")
            command = ""
            if store is not None and key:
                found = store.lookup(equ_id, key)
                if found:
                    command = str(found.get("comContent") or "")
            if not column or not command:
                errors.append("比较对不上设备或命令 %s %s" % (equ_id, key))
                continue
            rows.append(
                _blockly_row(
                    "compare",
                    column,
                    command,
                    str(item.get("cmp") or ""),
                    str(item.get("value") or ""),
                )
            )
            continue
        if op not in ("write", "query"):
            continue
        equ_id = str(item.get("equId") or "")
        column = device_column(equ_id, store)
        command = str(item.get("command") or item.get("comContent") or "").strip()
        if not column or not command:
            errors.append("命令对不上设备 %s %s" % (equ_id, item.get("key") or ""))
            continue
        if op == "query":
            rows.append(_blockly_row("query", column, command))
            continue
        rows.append(_device_row(column, "write", command))
    return rows, skipped, errors


_FLOW = {"cond": None, "loops": {}}
_LOOP_CAP = 10000


def reset_flow_state() -> None:
    _FLOW["cond"] = None
    _FLOW["loops"] = {}


def compare_values(actual: str, cmp: str, expected: str) -> bool:
    """读数和积木里的比较。两边都能当数字时按数字，否则按整段文字。"""
    op = str(cmp or "").strip()
    left = str(actual or "").strip()
    right = str(expected or "").strip()
    left_num = _NUMBER_RE.search(left)
    right_num = _NUMBER_RE.search(right)
    if left_num and right_num:
        a = float(left_num.group(0))
        b = float(right_num.group(0))
        if op in ("<",):
            return a < b
        if op in ("<=", "≤"):
            return a <= b
        if op in (">",):
            return a > b
        if op in (">=", "≥"):
            return a >= b
        if op in ("!=", "<>", "≠"):
            return a != b
        return a == b
    if op in ("!=", "<>", "≠"):
        return left != right
    if op in ("<", "<=", ">", ">=", "≤", "≥"):
        return False
    return left == right


def execute_blockly_row(
    row: Sequence[Any],
    query_fn: Optional[Callable[[str, str], str]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
    flag_fn: Optional[Callable[[], str]] = None,
) -> str:
    """运行环里的积木行。

    单独的比较不成立或读失败返回 end。
    if / while 的条件读回后只记下成立与否，跳转行返回相对步数。
    """
    if not row or str(row[0]) != "BLOCKLY":
        return "ok"
    kind = str(row[1] or "")
    column = str(row[2] or "")
    command = str(row[3] or "")
    if kind == "flow_begin":
        reset_flow_state()
        return "ok"
    if kind == "goto":
        return _jump_delta(row)
    if kind == "branch_false":
        if _FLOW["cond"] is None:
            _note("积木流程没有条件结果，试验已中止")
            return "end"
        if _FLOW["cond"]:
            return "ok"
        return _jump_delta(row)
    if kind == "if_cond":
        return _execute_if_cond(row, query_fn)
    if kind == "wait":
        try:
            tenths = int(float(command or "0"))
        except ValueError:
            tenths = 0
        step = sleep_fn or _sleep_tenth
        flag = flag_fn or _run_flag
        for index in range(max(tenths, 0)):
            while flag() == "暂停":
                step(0.01)
                if flag() == "结束":
                    return "end"
            if flag() == "结束":
                return "end"
            step(0.1)
            if index % 100 == 0:
                _touch_activity()
        return "ok"
    if kind == "query":
        ask = query_fn or _query_connected
        try:
            actual = _reading_text(ask(column, command))
        except Exception as exc:
            _note("积木读数失败 %s %s：%s" % (column, command, exc))
            return "end"
        _note("积木读数 %s %s → %s" % (column, command, actual))
        return "ok"
    if kind != "compare":
        return "ok"
    cmp = str(row[4] or "")
    expected = str(row[5] or "")
    ask = query_fn or _query_connected
    try:
        actual = _reading_text(ask(column, command))
    except Exception as exc:
        _note("积木比较读取失败 %s %s：%s" % (column, command, exc))
        return "end"
    if compare_values(actual, cmp, expected):
        _note("积木比较通过 %s %s 读数 %s %s %s" % (column, command, actual, cmp, expected))
        return "ok"
    _note("积木比较不成立 %s %s 读数 %s %s %s" % (column, command, actual, cmp, expected))
    return "end"


def _jump_delta(row: Sequence[Any]):
    try:
        delta = int(str(row[4] if len(row) > 4 else "0") or "0")
    except ValueError:
        _note("积木流程跳转无效，试验已中止")
        return "end"
    if delta == 0:
        _note("积木流程跳转无效，试验已中止")
        return "end"
    return delta


def _execute_if_cond(
    row: Sequence[Any],
    query_fn: Optional[Callable[[str, str], str]],
):
    column = str(row[2] or "")
    command = str(row[3] or "")
    cmp = str(row[4] or "")
    expected = str(row[5] or "")
    loop_id = str(row[6] or "") if len(row) > 6 else ""
    if loop_id:
        loops = _FLOW["loops"]
        loops[loop_id] = int(loops.get(loop_id) or 0) + 1
        if loops[loop_id] > _LOOP_CAP:
            _note("积木循环超过 %s 次，试验已中止" % _LOOP_CAP)
            return "end"
    ask = query_fn or _query_connected
    try:
        actual = _reading_text(ask(column, command))
    except Exception as exc:
        _note("积木条件读取失败 %s %s：%s" % (column, command, exc))
        return "end"
    held = compare_values(actual, cmp, expected)
    _FLOW["cond"] = held
    _note(
        "积木条件 %s %s 读数 %s %s %s → %s"
        % (column, command, actual, cmp, expected, "成立" if held else "不成立")
    )
    return "ok"


def _sleep_tenth(seconds: float) -> None:
    import time

    time.sleep(seconds)


def _reading_text(value: Any) -> str:
    """空返回和无连接都是失败。空白不能拿去和 != 比成通过。"""
    if value is None:
        raise RuntimeError("查询无返回")
    text = str(value).strip()
    if not text:
        raise RuntimeError("查询无返回")
    return text


def _run_flag() -> str:
    try:
        from utils.iot_local_run import _scpi_mod

        mod = _scpi_mod()
        if mod is None:
            return ""
        return str(getattr(mod, "strTestStatusFlag", "") or "")
    except Exception:
        return ""


def _touch_activity() -> None:
    try:
        from utils.iot_run_snapshot import touch_project_activity

        touch_project_activity()
    except Exception:
        return


def _note(text: str) -> None:
    print(text, flush=True)
    try:
        from utils.iot_local_run import _scpi_mod

        mod = _scpi_mod()
        writer = getattr(mod, "_append_return_message", None) if mod is not None else None
        if callable(writer):
            writer(text)
    except Exception:
        return


def _query_connected(column: str, command: str) -> str:
    from utils.iot_local_run import _scpi_mod

    mod = _scpi_mod()
    if mod is None:
        raise RuntimeError("试验程序未加载")
    name = str(column or "").strip().upper()
    if name == "AC":
        controller = getattr(mod, "ac_controller", None)
        handle = getattr(controller, "handle", None)
        if handle is None:
            raise RuntimeError("AC未连接")
        query = getattr(mod, "_safe_ac_handle_query", None)
        if callable(query):
            return _reading_text(query(handle, command))
        return _reading_text(handle.query(command))
    if name.startswith("DC") and name[2:].isdigit():
        getter = getattr(mod, "_dc_controller_for", None)
        controller = getter(int(name[2:])) if callable(getter) else None
        return dc_query_text(controller, command, name)
    if name == "WT3000":
        controller = getattr(mod, "wt3000_controller", None)
        handle = getattr(controller, "handle", None)
        if handle is None:
            raise RuntimeError("功率计未连接")
        return _reading_text(handle.query(command))
    if name == "DEWETRON":
        controller = getattr(mod, "dewetron_controller", None)
        if controller is None or not hasattr(controller, "query_command"):
            raise RuntimeError("DEWETRON未连接")
        return _reading_text(controller.query_command(command))
    if name == "DL850":
        controller = getattr(mod, "dl850_controller", None)
        handle = getattr(controller, "handle", None)
        if handle is None or not hasattr(handle, "query"):
            raise RuntimeError("DL850未连接")
        return _reading_text(handle.query(command))
    raise RuntimeError("没有这种仪器 %s" % name)


def dc_query_text(controller: Any, command: str, label: str = "DC") -> str:
    """直流读数。SCPI 走 query；蓝点走 Modbus 翻译，没有读数就失败，不报成未连接。"""
    client = getattr(controller, "client", None)
    if client is not None and hasattr(client, "is_connected"):
        try:
            linked = bool(client.is_connected())
        except Exception:
            linked = False
        if linked:
            from scpi_to_modbustcp import BluesightTranslator

            ok, msg = BluesightTranslator(client, device_id=1).translate(command)
            if not ok:
                raise RuntimeError("%s查询失败: %s" % (label, msg))
            text = str(msg or "")
            if text.startswith("成功:") or not text:
                raise RuntimeError("%s没有这条读数: %s" % (label, command))
            return text
    handle = getattr(controller, "handle", None)
    if handle is not None and hasattr(handle, "query"):
        return _reading_text(handle.query(command))
    raise RuntimeError("%s未连接" % label)


def try_dispatch_blockly(
    params: Optional[Dict[str, Any]],
    log: Optional[Callable[[str], None]] = None,
    install_rows: Optional[Callable[[Sequence[Sequence[str]]], None]] = None,
    store: Optional[CommandProfileStore] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    """勾了积木下发才处理。成功时命令已经在队列里，交给原来的开始。失败不改走对话框。"""
    write_log = log or (lambda _msg: None)
    body = params if isinstance(params, dict) else {}
    mode = normalize_execution_mode(body.get("executionMode") or body.get("execution_mode"))
    if mode != EXECUTION_BLOCKLY_INTERPRET:
        return False, "executionMode!=blockly_interpret", {}
    code = str(body.get("blocklyCode") or body.get("blockly_code") or "")
    if not code.strip():
        return True, "积木句子是空的，不能下发", {"appended": False}
    profile_store = store if store is not None else CommandProfileStore()
    actions = bind_blockly(
        code,
        body,
        fetch=solar_profile_fetch(),
        store=profile_store,
    )
    report = bind_report(actions)
    if not report["ready"]:
        missing = report["missing"]
        write_log("积木下发停住，缺 %s 条仪器命令" % len(missing))
        for item in missing[:8]:
            write_log("  缺命令 %s %s" % (item.get("equId"), item.get("key")))
        return True, "积木里有仪器命令在配置档对不上，未开始", {
            "appended": False,
            "missing": missing,
        }
    from utils.blockly_flow import has_branch_flow, plan_flow_rows

    if has_branch_flow(code):
        rows, skipped, errors = plan_flow_rows(code, profile_store, body)
    else:
        rows, skipped, errors = plan_queue_rows(actions, profile_store, body)
    for item in skipped[:8]:
        write_log("  跳过非仪器 %s" % item)
    if errors:
        for item in errors[:8]:
            write_log("  %s" % item)
        return True, errors[0], {"appended": False, "errors": errors}
    if not rows:
        return True, "积木里没有能替换成仪器命令的步骤，未开始", {
            "appended": False,
            "skipped": skipped,
        }
    if install_rows is None:
        install_rows = install_rows_on_running_app
    install_rows(rows)
    write_log("积木下发 %s 条，等待原试验开始" % len(rows))
    for row in rows[:12]:
        write_log("  %s %s %s" % (row[0], row[1], row[2] if row[0] != "BLOCKLY" else row[3]))
    return True, "ok_blockly_dispatch", {
        "appended": True,
        "rowCount": len(rows),
        "skipped": skipped,
    }


def install_rows_on_running_app(rows: Sequence[Sequence[str]]) -> None:
    """写进正在跑的试验队列。覆盖清空已经在交接里做过。"""
    from utils.iot_local_run import _scpi_mod

    mod = _scpi_mod()
    if mod is None:
        raise RuntimeError("试验程序未加载，无法写入命令队列")
    queue = getattr(mod, "strArrayTest", None)
    if not isinstance(queue, list):
        queue = []
        setattr(mod, "strArrayTest", queue)
    for row in rows:
        queue.append(list(row))
