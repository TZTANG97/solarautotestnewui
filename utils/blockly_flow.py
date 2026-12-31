# -*- coding: utf-8 -*-
"""把带 if / while 的积木句子收成可跳转的流程。

级号记号和云端出码一致。条件先读回，再决定走 then、else 或是否继续循环。
写命令仍收成原来的仪器行，由试验环确认。没有 if / while 的句子不走这里。
"""
from __future__ import annotations

import re
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

from utils.blockly_command_profile import CommandProfileStore, resolve_script

_TOKENS = (
    ("if", "$$*if$**"),
    ("while", "$$*while$**"),
    ("do", "$$$do$**"),
    ("then", "$*$then$**"),
    ("else", "$*$else$**"),
    ("inner_do", "$*$do$**"),
    ("end", "$$*"),
)
_OPEN = re.compile(r"\$\$\$do\$\*\*|\$\$\*if\$\*\*|\$\$\*while\$\*\*|\$\*\$do\$\*\*")
_BRANCH_OPS = frozenset(
    {
        "write",
        "query",
        "wait",
        "compare",
        "struct",
        "unmapped",
    }
)


def has_branch_flow(code: str) -> bool:
    text = re.sub(r"\s+", "", str(code or ""))
    return "$$*if$**" in text or "$$*while$**" in text


def _token_at(text: str, index: int) -> Tuple[str, str]:
    for name, token in _TOKENS:
        if text.startswith(token, index):
            return name, token
    return "", ""


def _parse_if(text: str, index: int) -> Tuple[Dict[str, Any], int]:
    index += len("$$*if$**")
    semi = text.find(";", index)
    if semi < 0:
        semi = len(text)
    cond = text[index:semi]
    index = semi + 1 if semi < len(text) else semi
    yes: List[Dict[str, Any]] = []
    no: List[Dict[str, Any]] = []
    name, token = _token_at(text, index)
    if name == "then":
        yes, index = _parse_seq(text, index + len(token), frozenset(("else", "end")))
    name, token = _token_at(text, index)
    if name == "else":
        no, index = _parse_seq(text, index + len(token), frozenset(("end",)))
    name, token = _token_at(text, index)
    if name == "end":
        index += len(token)
    return {"op": "if", "cond": cond, "yes": yes, "no": no}, index


def _parse_while(text: str, index: int) -> Tuple[Dict[str, Any], int]:
    index += len("$$*while$**")
    semi = text.find(";", index)
    if semi < 0:
        semi = len(text)
    cond = text[index:semi]
    index = semi + 1 if semi < len(text) else semi
    name, token = _token_at(text, index)
    if name == "inner_do":
        index += len(token)
    body, index = _parse_seq(text, index, frozenset(("end",)))
    name, token = _token_at(text, index)
    if name == "end":
        index += len(token)
    return {"op": "while", "cond": cond, "body": body}, index


def _parse_seq(
    text: str,
    index: int,
    stops: FrozenSet[str],
) -> Tuple[List[Dict[str, Any]], int]:
    nodes: List[Dict[str, Any]] = []
    while index < len(text):
        lower = text[index:].lower()
        if lower.startswith("ldw^control^stop"):
            break
        if lower.startswith("ldw^control^start"):
            index += len("ldw^control^start")
            if index < len(text) and text[index] == ";":
                index += 1
            continue
        name, token = _token_at(text, index)
        if name in stops or name in ("then", "else", "end"):
            break
        if name == "do":
            body, index = _parse_seq(text, index + len(token), frozenset())
            nodes.append({"op": "do", "yes": body})
            continue
        if name == "inner_do":
            body, index = _parse_seq(text, index + len(token), stops)
            nodes.append({"op": "do", "yes": body})
            continue
        if name == "if":
            node, index = _parse_if(text, index)
            nodes.append(node)
            continue
        if name == "while":
            node, index = _parse_while(text, index)
            nodes.append(node)
            continue
        nxt = index
        while nxt < len(text):
            if _token_at(text, nxt)[0] or text[nxt:].lower().startswith("ldw^control^"):
                break
            nxt += 1
            if text[nxt - 1] == ";":
                break
        piece = text[index:nxt].strip()
        if piece and not piece.lower().startswith("ldw^"):
            if not piece.endswith(";"):
                piece += ";"
            nodes.append({"op": "cmd", "text": piece})
        index = nxt if nxt > index else index + 1
    return nodes, index


def split_level_segments(code: str) -> Optional[List[Dict[str, Any]]]:
    text = re.sub(r"\s+", "", str(code or ""))
    if _OPEN.search(text) is None:
        return None
    nodes, _index = _parse_seq(text, 0, frozenset())
    return nodes


def plan_flow_rows(
    code: str,
    store: Optional[CommandProfileStore],
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[List[str]], List[str], List[str]]:
    """有 if / while 时收成带跳转的队列。context 留给和通用规划同一调用形状。"""
    del context
    from utils.blockly_dispatch import _blockly_row, plan_generic_rows

    tree = split_level_segments(code)
    rows: List[List[str]] = [_blockly_row("flow_begin")]
    skipped: List[str] = []
    errors: List[str] = []
    if not tree:
        errors.append("积木流程拆不开，未开始")
        return [], skipped, errors
    _emit_seq(tree, rows, store, skipped, errors, plan_generic_rows)
    if errors:
        return [], skipped, errors
    if len(rows) <= 1:
        errors.append("积木流程里没有能执行的步骤，未开始")
        return [], skipped, errors
    return rows, skipped, errors


def _emit_seq(
    nodes: Sequence[Dict[str, Any]],
    rows: List[List[str]],
    store: Optional[CommandProfileStore],
    skipped: List[str],
    errors: List[str],
    plan_generic_rows,
) -> None:
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        op = str(node.get("op") or "")
        if op == "do":
            _emit_seq(node.get("yes") or [], rows, store, skipped, errors, plan_generic_rows)
            continue
        if op == "cmd":
            _emit_cmd(str(node.get("text") or ""), rows, store, skipped, errors, plan_generic_rows)
            continue
        if op == "if":
            _emit_if(node, rows, store, skipped, errors, plan_generic_rows)
            continue
        if op == "while":
            _emit_while(node, rows, store, skipped, errors, plan_generic_rows)
            continue
        errors.append("积木流程里有认不出的节点")


def _emit_cmd(
    text: str,
    rows: List[List[str]],
    store: Optional[CommandProfileStore],
    skipped: List[str],
    errors: List[str],
    plan_generic_rows,
) -> None:
    actions = resolve_script(text, store)
    for item in actions:
        op = str(item.get("op") or "")
        if op and op not in _BRANCH_OPS:
            errors.append("流程分支里不能夹试验步骤 %s" % (item.get("key") or op))
            return
    planned, skip, err = plan_generic_rows(actions, store)
    skipped.extend(skip)
    errors.extend(err)
    rows.extend(planned)


def _cond_row(
    cond: str,
    store: Optional[CommandProfileStore],
    errors: List[str],
    loop_id: str = "",
) -> Optional[List[str]]:
    from utils.blockly_dispatch import _blockly_row, device_column

    text = str(cond or "").strip()
    if not text:
        errors.append("流程条件是空的")
        return None
    if not text.endswith(";"):
        text += ";"
    actions = resolve_script(text, store)
    compare = next((item for item in actions if item.get("op") == "compare"), None)
    missing = next(
        (
            item
            for item in actions
            if item.get("op") == "unmapped" and item.get("role") == "missing"
        ),
        None,
    )
    if missing is not None:
        errors.append("条件缺命令 %s %s" % (missing.get("equId") or "", missing.get("key") or ""))
        return None
    if compare is None:
        errors.append("流程条件读不出来")
        return None
    equ_id = str(compare.get("equId") or "")
    column = device_column(equ_id, store)
    command = str(compare.get("command") or "").strip()
    if not command and store is not None:
        found = store.lookup(equ_id, str(compare.get("key") or ""))
        if found:
            command = str(found.get("comContent") or "").strip()
    if not column or not command:
        errors.append(
            "条件对不上设备或命令 %s %s" % (equ_id, compare.get("key") or "")
        )
        return None
    row = _blockly_row(
        "if_cond",
        column,
        command,
        str(compare.get("cmp") or ""),
        str(compare.get("value") or ""),
    )
    if loop_id:
        row[6] = loop_id
    return row


def _emit_if(
    node: Dict[str, Any],
    rows: List[List[str]],
    store: Optional[CommandProfileStore],
    skipped: List[str],
    errors: List[str],
    plan_generic_rows,
) -> None:
    from utils.blockly_dispatch import _blockly_row

    cond = _cond_row(str(node.get("cond") or ""), store, errors)
    if cond is None:
        return
    rows.append(cond)
    branch_at = len(rows)
    rows.append(_blockly_row("branch_false", extra_a="0"))
    _emit_seq(node.get("yes") or [], rows, store, skipped, errors, plan_generic_rows)
    no = node.get("no") or []
    jmp_at = -1
    if no:
        jmp_at = len(rows)
        rows.append(_blockly_row("goto", extra_a="0"))
    else_at = len(rows)
    if no:
        _emit_seq(no, rows, store, skipped, errors, plan_generic_rows)
    end_at = len(rows)
    rows[branch_at][4] = str(else_at - branch_at)
    if jmp_at >= 0:
        rows[jmp_at][4] = str(end_at - jmp_at)


def _emit_while(
    node: Dict[str, Any],
    rows: List[List[str]],
    store: Optional[CommandProfileStore],
    skipped: List[str],
    errors: List[str],
    plan_generic_rows,
) -> None:
    from utils.blockly_dispatch import _blockly_row

    cond_at = len(rows)
    cond = _cond_row(str(node.get("cond") or ""), store, errors, loop_id=str(cond_at))
    if cond is None:
        return
    rows.append(cond)
    branch_at = len(rows)
    rows.append(_blockly_row("branch_false", extra_a="0"))
    _emit_seq(node.get("body") or [], rows, store, skipped, errors, plan_generic_rows)
    goto_at = len(rows)
    rows.append(_blockly_row("goto", extra_a="0"))
    end_at = len(rows)
    rows[branch_at][4] = str(end_at - branch_at)
    rows[goto_at][4] = str(cond_at - goto_at)
