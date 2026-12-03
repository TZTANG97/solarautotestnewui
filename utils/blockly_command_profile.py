# -*- coding: utf-8 -*-
"""按型号保存一整套命令配置档，再用 Blockly 原句查映射。

终端不区分温湿度箱或光伏设备。型号只决定取哪一套档。
配置档整份覆盖。开测句子里不再夹带配置档。
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

_STRUCTURAL = frozenset(
    {
        "ldw",
        "waittime",
        "settime",
        "gettime",
        "meas",
        "eqid",
        "write",
        "query",
    }
)
_LEVEL_RE = re.compile(r"^[$*]{3}\^")
_STRUCT_WORD_RE = re.compile(
    r"^\$?(?:do_yes|do_no|doloop|endcond|endwhilec|whilec|cond|do)\^",
    re.I,
)


def _strip_markers(stmt: str) -> str:
    """级号和 $do^ 这类结构词只切开句子，后面的设备词继续解析。"""
    text = stmt
    while text:
        text = _LEVEL_RE.sub("", text)
        matched = _STRUCT_WORD_RE.match(text)
        if not matched:
            break
        text = text[matched.end() :]
    return text


def _text(raw: Any) -> str:
    return str(raw or "").strip()


_SLOT_EQU = {
    "ac": "AC1",
    "dc": "DC1",
    "dc1": "DC1",
    "dc2": "DC2",
    "dc3": "DC3",
    "wt": "WT1",
    "bench": "B1",
}


def blockly_equ_ids(item: Dict[str, Any]) -> List[str]:
    """仪器槽位和业务号都挂到同一套配置档上，Blockly 里的 EQID 才能查到。"""
    found: List[str] = []

    def add(raw: Any) -> None:
        text = _text(raw)
        if text and text not in found:
            found.append(text)

    add(item.get("equId") or item.get("equ_id"))
    slot = _text(item.get("slot") or item.get("deviceType") or item.get("device_type")).lower()
    add(_SLOT_EQU.get(slot))
    return found


def profile_model_key(profile: Dict[str, Any]) -> Tuple[str, str]:
    firm = _text(profile.get("equFirmId") if profile.get("equFirmId") is not None else profile.get("equFirmName"))
    model = _text(profile.get("equNum") or profile.get("model"))
    return firm, model


class CommandProfileStore:
    """进程内的配置档。同一厂商型号整份替换。"""

    def __init__(self) -> None:
        self._by_model: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self._by_equ: Dict[str, Dict[str, Any]] = {}
        self.last_errors: List[str] = []

    def replace(self, profile: Dict[str, Any], equ_ids: Optional[Iterable[str]] = None) -> bool:
        if not isinstance(profile, dict):
            return False
        if profile.get("matched") is False:
            return False
        firm, model = profile_model_key(profile)
        equ_id = _text(profile.get("equId"))
        if not equ_id and not (firm and model):
            return False
        if firm and model:
            self._by_model[(firm, model)] = profile
        if equ_id:
            self._by_equ[equ_id] = profile
        for extra in equ_ids or []:
            name = _text(extra)
            if name:
                self._by_equ[name] = profile
        slot = _text(profile.get("deviceType") or profile.get("slot")).lower()
        slot_equ = _SLOT_EQU.get(slot)
        if slot_equ:
            self._by_equ[slot_equ] = profile
        return True

    def profile_for(self, equ_id: str) -> Optional[Dict[str, Any]]:
        found = self._by_equ.get(_text(equ_id))
        if found is not None:
            return found
        profiles = list(self._by_model.values())
        if len(profiles) == 1:
            return profiles[0]
        return None

    def lookup(self, equ_id: str, key: str) -> Optional[Dict[str, Any]]:
        profile = self.profile_for(equ_id)
        if not profile:
            return None
        want = _text(key).lower()
        if not want:
            return None
        for row in profile.get("commands") or []:
            if not isinstance(row, dict):
                continue
            names = [_text(row.get("key"))]
            aliases = row.get("aliases")
            if isinstance(aliases, list):
                names.extend(_text(item) for item in aliases)
            if want in {name.lower() for name in names if name}:
                return row
        return None


STORE = CommandProfileStore()


def fill_template(template: str, params: Iterable[str]) -> str:
    out = str(template or "")
    for index, value in enumerate(params, start=1):
        out = out.replace("{" + str(index) + "}", str(value))
    return out


def _devices_from_params(params: Dict[str, Any]) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    for key in ("devices", "instruments", "equs"):
        raw = params.get(key)
        if isinstance(raw, list):
            found.extend(item for item in raw if isinstance(item, dict))
    one = params.get("commandProfile")
    if isinstance(one, dict):
        found.append(one)
    many = params.get("commandProfiles")
    if isinstance(many, list):
        found.extend(item for item in many if isinstance(item, dict))
    return found


def device_identity(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "equId": _text(item.get("equId") or item.get("equ_id") or item.get("id")),
        "equFirmId": item.get("equFirmId", item.get("equ_firm_id", item.get("firmId"))),
        "equFirmName": _text(
            item.get("equFirmName") or item.get("firm") or item.get("firmName") or item.get("brand")
        ),
        "equNum": _text(item.get("equNum") or item.get("equ_num") or item.get("model")),
        "deviceType": _text(item.get("deviceType") or item.get("device_type") or item.get("slot")),
    }


def refresh_profiles(
    params: Dict[str, Any],
    fetch: Optional[Callable[..., Optional[Dict[str, Any]]]] = None,
    store: Optional[CommandProfileStore] = None,
) -> int:
    """按参数里的设备取最新整套档并覆盖本地。matched 为假的不覆盖。"""
    target = store or STORE
    updated = 0
    seen = set()
    for item in _devices_from_params(params or {}):
        if isinstance(item.get("commands"), list) and item.get("equId"):
            if target.replace(item):
                updated += 1
            continue
        ident = device_identity(item)
        mark = (str(ident.get("equFirmId") or ident["equFirmName"]), ident["equNum"], ident["equId"])
        if mark in seen or not (ident["equNum"] or ident["equId"]):
            continue
        seen.add(mark)
        if fetch is None:
            continue
        try:
            profile = fetch(
                equ_firm_id=ident.get("equFirmId"),
                equ_firm_name=ident["equFirmName"],
                equ_num=ident["equNum"],
                equ_id=ident["equId"],
                device_type=ident["deviceType"] or _text(item.get("slot")),
            )
        except Exception as exc:
            target.last_errors.append(str(exc))
            profile = None
        if isinstance(profile, dict) and target.replace(profile, blockly_equ_ids(item)):
            updated += 1
    return updated


def resolve_script(code: str, store: Optional[CommandProfileStore] = None) -> List[Dict[str, Any]]:
    """从左到右拆原句，用已保存的配置档把命令词换成正文。"""
    target = store or STORE
    text = re.sub(r"\s+", "", str(code or ""))
    actions: List[Dict[str, Any]] = []
    equ_id = ""
    for raw_stmt in text.split(";"):
        stmt = _strip_markers(raw_stmt)
        if not stmt:
            continue
        low = stmt.lower()
        if low.startswith("ldw^") or _STRUCT_WORD_RE.match(stmt):
            actions.append({"op": "struct", "text": stmt})
            continue
        if low.startswith("waittime^"):
            parts = [part for part in stmt.split("^") if part != ""]
            actions.append(
                {
                    "op": "wait",
                    "amount": parts[1] if len(parts) > 1 else "",
                    "unit": parts[2] if len(parts) > 2 else "",
                }
            )
            continue
        if low.startswith("meas^"):
            actions.append({"op": "meas", "text": stmt})
            continue
        for field in stmt.split(","):
            if not field:
                continue
            if field.lower().startswith("eqid^"):
                equ_id = field.split("^", 1)[1]
                continue
            parts = [part for part in field.split("^") if part != ""]
            if not parts:
                continue
            head = parts[0]
            if head.lower() in ("write", "query"):
                if len(parts) < 2:
                    continue
                key = parts[1]
                params = parts[2:]
            else:
                key = head
                params = parts[1:]
            if key.lower() in _STRUCTURAL:
                continue
            row = target.lookup(equ_id, key)
            if not row:
                actions.append({"op": "unmapped", "equId": equ_id, "key": key, "params": params})
                continue
            actions.append(
                {
                    "op": _text(row.get("mode")) or "write",
                    "equId": equ_id,
                    "key": key,
                    "comContent": fill_template(_text(row.get("comContent")), params),
                    "params": params,
                }
            )
    return actions


def bind_blockly(
    code: str,
    params: Optional[Dict[str, Any]] = None,
    fetch: Optional[Callable[..., Optional[Dict[str, Any]]]] = None,
    store: Optional[CommandProfileStore] = None,
) -> List[Dict[str, Any]]:
    """先按型号更新整套档，再解析这次 Blockly。"""
    refresh_profiles(params or {}, fetch=fetch, store=store)
    return resolve_script(code, store)


def solar_profile_fetch() -> Optional[Callable[..., Optional[Dict[str, Any]]]]:
    """用本机台架令牌向 IOT 取配置档。没有令牌时返回空，调用方仍可用已经保存的档。"""
    try:
        from agent.client import IotSolarClient
        from agent.config import load_config

        cfg = load_config()
    except Exception:
        return None
    base = str(getattr(cfg, "iot_base", "") or "").strip()
    token = str(getattr(cfg, "agent_token", "") or "").strip()
    if not base or not token:
        return None
    client = IotSolarClient(base, token)

    def fetch(**kwargs: Any) -> Optional[Dict[str, Any]]:
        data = client.get_command_profile(**kwargs)
        return data if isinstance(data, dict) else None

    return fetch
