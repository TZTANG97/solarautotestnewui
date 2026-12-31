# -*- coding: utf-8 -*-
"""按型号保存一整套命令配置档，再用 Blockly 原句查映射。

终端不区分温湿度箱或光伏设备。型号只决定取哪一套档。
配置档整份覆盖。开测句子里不再夹带配置档。

拉成功的档写在 config_files/pulled_device_config.json。
关掉再开、当时没网，仍用这份。空档和 matched=false 不覆盖。
"""
from __future__ import annotations

import hashlib
import os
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
        "if",
        "while",
    }
)
_LEVEL_RE = re.compile(r"^[$*]{3}\^")
_STRUCT_WORD_RE = re.compile(
    r"^\$?(?:do_yes|do_no|doloop|endcond|endwhilec|whilec|cond|do)\^",
    re.I,
)
# 积木出码把这些结构词直接贴在下一条 EQID 前面，没有分号。
_FLOW_MARKERS = (
    "$$$do$**",
    "$*$do$**",
    "$$*if$**",
    "$$*while$**",
    "$*$then$**",
    "$*$else$**",
    "$$*",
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
    "dc1": "DC1",
    "dc2": "DC2",
    "dc3": "DC3",
    "dc4": "DC4",
    "wt": "WT1",
    "bench": "B1",
    "dew": "DEWETRON",
    "dewetron": "DEWETRON",
    "dl850": "DL850",
    "scope": "DL850",
}

# 台上品牌写法不统一。取配置档前收成命令库里的厂商名。
_FIRM_ALIAS = {
    "chroma": "CHROMA",
    "chroma_ip": "CHROMA",
    "致茂": "CHROMA",
    "itech": "ITECH",
    "爱科": "ITECH",
    "yokogawa": "YOKOGAWA",
    "横河": "YOKOGAWA",
    "bluesight": "Bluesight",
    "蓝点": "Bluesight",
    "keysight": "Keysight",
    "是德": "Keysight",
    "dewetron": "DEWETRON",
}


_ROLE_EQU = {
    "ac": "SolarAC",
    "dc": "SolarDC",
    "dc1": "SolarDC",
    "wt": "SolarWT",
    "dew": "SolarDewesoft",
    "dewetron": "SolarDewesoft",
    "scope": "SolarScope",
    "dl850": "SolarScope",
}


def business_equ_ids(
    *,
    kind: str,
    python_id: str = "",
    resource: str = "",
    machine_id: str = "",
) -> List[str]:
    """积木里的设备号。SolarInst 跟这一路资源走，SolarACStyle 这类只挂在第一路上。"""
    found: List[str] = []
    pid = _text(python_id)
    res = _text(resource)
    if pid and res and not res.lower().startswith("pending:"):
        digest = hashlib.sha1(("%s|%s" % (pid, res)).encode("utf-8")).hexdigest()[:16].upper()
        found.append("SolarInst%s" % digest)
    slot = _text(kind).lower()
    role = _ROLE_EQU.get(slot, "")
    if slot.startswith("dc") and slot not in ("dc", "dc1"):
        role = ""
    hx = re.sub(r"[^0-9a-fA-F]", "", machine_id or "").upper()
    if role and len(hx) >= 12:
        found.append("%sStyle%s" % (role, hx[:12]))
    return found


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
    """配置档。同一厂商、型号和槽位整份替换，成功的一份写到本机文件。"""

    def __init__(self, *, persist: Optional[bool] = None, path: Optional[Any] = None) -> None:
        self._persist = persist
        self._path = path
        self._loading = False
        self._by_model: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        self._by_equ: Dict[str, Dict[str, Any]] = {}
        self.last_errors: List[str] = []
        if self._wants_persist():
            try:
                self.load()
            except Exception:
                self.last_errors.append("本机配置档读取失败")

    def _wants_persist(self) -> bool:
        if self._persist is False:
            return False
        if self._persist is True:
            return True
        return not os.environ.get("PYTEST_CURRENT_TEST")

    def load(self, path: Optional[Any] = None) -> int:
        """从本机文件装回。装的过程中不再写回。"""
        from utils.local_pulled_config import read_profiles

        rows = read_profiles(path if path is not None else self._path)
        self._loading = True
        loaded = 0
        try:
            for row in rows:
                extras = row.get("_localEquIds") if isinstance(row, dict) else None
                if self.replace(row, equ_ids=extras if isinstance(extras, list) else None):
                    loaded += 1
        finally:
            self._loading = False
        return loaded

    def replace(self, profile: Dict[str, Any], equ_ids: Optional[Iterable[str]] = None) -> bool:
        if not isinstance(profile, dict):
            return False
        if profile.get("matched") is False:
            return False
        commands = profile.get("commands")
        if not isinstance(commands, list) or not commands:
            return False
        firm, model = profile_model_key(profile)
        channel = _text(profile.get("deviceType") or profile.get("slot")).lower()
        equ_id = _text(profile.get("equId"))
        if not equ_id and not (firm and model):
            return False
        if firm and model:
            self._by_model[(firm, model, channel)] = profile
        if equ_id:
            self._by_equ[equ_id] = profile
        extras: List[str] = []
        for extra in equ_ids or []:
            name = _text(extra)
            if name:
                self._by_equ[name] = profile
                if name not in extras:
                    extras.append(name)
        slot = _text(profile.get("deviceType") or profile.get("slot")).lower()
        slot_equ = _SLOT_EQU.get(slot)
        if slot_equ:
            self._by_equ[slot_equ] = profile
        if self._wants_persist() and not self._loading:
            blob = dict(profile)
            if extras:
                blob["_localEquIds"] = extras
            try:
                from utils.local_pulled_config import upsert_profile

                upsert_profile(blob, self._path)
            except Exception:
                self.last_errors.append("本机配置档写入失败")
        return True

    def profile_for(self, equ_id: str) -> Optional[Dict[str, Any]]:
        found = self._by_equ.get(_text(equ_id))
        if found is not None:
            return found
        profiles = list(self._by_model.values())
        want = _equ_family(equ_id)
        if want:
            matched = [item for item in profiles if _profile_family(item) == want]
            if len(matched) == 1:
                return matched[0]
            return None
        # SolarInst 看不出种类，没在连接时挂上就不能拿唯一一份档去猜。
        if len(profiles) == 1 and not _text(equ_id).upper().startswith("SOLARINST"):
            return profiles[0]
        return None

    def iter_profiles(self) -> List[Dict[str, Any]]:
        seen = set()
        found: List[Dict[str, Any]] = []
        for profile in list(self._by_model.values()) + list(self._by_equ.values()):
            if not isinstance(profile, dict):
                continue
            mark = id(profile)
            if mark in seen:
                continue
            seen.add(mark)
            found.append(profile)
        return found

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
    values = [str(item) for item in params if str(item) != ""]
    out = str(template or "")
    used = False
    for index, value in enumerate(values, start=1):
        token = "{" + str(index) + "}"
        if token in out:
            out = out.replace(token, value)
            used = True
    if used or not values:
        return out
    return (out + " " + " ".join(values)).strip()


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


def canonical_firm_name(name: str) -> str:
    text = _text(name)
    if not text:
        return ""
    return _FIRM_ALIAS.get(text.lower(), text)


def device_identity(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "equId": _text(item.get("equId") or item.get("equ_id") or item.get("id")),
        "equFirmId": item.get("equFirmId", item.get("equ_firm_id", item.get("firmId"))),
        "equFirmName": canonical_firm_name(
            item.get("equFirmName") or item.get("firm") or item.get("firmName") or item.get("brand")
        ),
        "equNum": _text(item.get("equNum") or item.get("equ_num") or item.get("model")),
        "deviceType": _text(item.get("deviceType") or item.get("device_type") or item.get("slot")),
    }


_DIALOG_KEYS = frozenset(
    {
        "single_or_three_phase",
        "vmp",
        "imp",
        "voc",
        "isc",
        "pf",
        "un",
        "pufreq",
        "ulist",
        "voltspan",
        "dwell",
        "ovufvolt",
        "ovuffreq",
        "ovufstep",
        "ovufphase",
        "rocofrate",
    }
)
_DIALOG_PREFIXES = (
    "textedit_",
    "checkbox_",
    "combobox_",
    "lineedit_",
    "spinbox_",
    "radio_",
    "radiobutton_",
)


def _equ_family(equ_id: str) -> str:
    """槽位或业务号里的设备种类。SolarInst 这种看不出种类的号返回空。"""
    raw = _text(equ_id)
    equ = raw.upper()
    if equ in ("AC", "AC1"):
        return "ac"
    if equ == "DC" or (equ.startswith("DC") and equ[2:].isdigit()):
        return "dc"
    if equ in ("WT", "WT1", "WT3000"):
        return "wt"
    if equ in ("DEW", "DEWETRON"):
        return "dew"
    if equ in ("DL850", "SCOPE"):
        return "dl850"
    compact = re.sub(r"[^A-Z0-9]", "", equ)
    if compact.startswith("SOLARAC") or re.search(r"(^|[-_])AC([-_]|$)", equ):
        return "ac"
    if compact.startswith("SOLARDC") or re.search(r"(^|[-_])DC([-_]|$)", equ):
        return "dc"
    if compact.startswith("SOLARWT") or re.search(r"(^|[-_])WT([-_]|$)", equ):
        return "wt"
    if compact.startswith("SOLARDEW") or "DEWETRON" in compact or "DEWESOFT" in compact:
        return "dew"
    if compact.startswith("SOLARSCOPE") or compact.startswith("DL850"):
        return "dl850"
    return ""


def _profile_family(profile: Dict[str, Any]) -> str:
    kind = _text(profile.get("deviceType") or profile.get("slot")).lower()
    if kind in ("wt3000", "power"):
        return "wt"
    if kind.startswith("dc"):
        return "dc"
    if kind in ("dew", "dewetron"):
        return "dew"
    if kind in ("dl850", "scope"):
        return "dl850"
    if kind in ("ac", "wt"):
        return kind
    return ""


def _not_instrument_key(key: str, equ_id: str = "") -> bool:
    """试验块和对话框字段不是发给仪器的命令。配置档里真有这条词时仍按仪器命令发。"""
    name = _text(key)
    low = name.lower()
    # 转换效率三档直流电压写在直流源上，配置档没有 VOLT 时按对话框字段用，不能把开测停住。
    if _equ_family(equ_id) == "dc" and low == "volt":
        return True
    if low.startswith("solar_") or low.startswith(_DIALOG_PREFIXES) or low in _DIALOG_KEYS:
        return True
    return False


def _condition_action(
    equ_id: str,
    params: List[str],
    store: Optional[CommandProfileStore],
) -> Dict[str, Any]:
    """if / while 后面是读取词、比较符和值。对上配置档后按读回比较。"""
    key = params[0] if params else ""
    if not key:
        return {
            "op": "unmapped",
            "equId": equ_id,
            "key": "",
            "args": [],
            "role": "missing",
        }
    row = store.lookup(equ_id, key) if store is not None else None
    if not row:
        return {
            "op": "unmapped",
            "equId": equ_id,
            "key": key,
            "args": params[1:],
            "role": "not_instrument" if _not_instrument_key(key, equ_id) else "missing",
        }
    command = fill_template(_text(row.get("comContent")), [])
    return {
        "op": "compare",
        "equId": equ_id,
        "key": key,
        "cmp": params[1] if len(params) > 1 else "",
        "value": params[2] if len(params) > 2 else "",
        "command": command,
    }


def _parse_meas(stmt: str) -> Dict[str, Any]:
    """MEAS^{箱}.{项},{比较符},{值} → compare。结构词不留在操作里。"""
    body = stmt.split("^", 1)[1] if "^" in stmt else ""
    bits = [part for part in body.split(",") if part != ""]
    target = bits[0] if bits else ""
    equ_id, key = "", target
    if "." in target:
        equ_id, key = target.split(".", 1)
    return {
        "op": "compare",
        "equId": equ_id,
        "key": key,
        "cmp": bits[1] if len(bits) > 1 else "",
        "value": bits[2] if len(bits) > 2 else "",
    }


def store_reported_profiles(
    profiles: Iterable[Dict[str, Any]],
    store: Optional[CommandProfileStore] = None,
) -> int:
    """心跳带回的配置档写入本机。matched 为假的不覆盖。"""
    target = store or STORE
    updated = 0
    for item in profiles or []:
        if isinstance(item, dict) and target.replace(item):
            updated += 1
    return updated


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
        firm_mark = ident["equFirmName"]
        if ident.get("equFirmId") is not None and str(ident.get("equFirmId")).strip() != "":
            firm_mark = str(ident.get("equFirmId"))
        mark = (firm_mark, ident["equNum"], ident["equId"])
        if not ident["equNum"] and not ident["equId"]:
            if ident["equFirmName"]:
                target.last_errors.append(f"{ident['equFirmName']} 没有型号，对不上配置档")
            continue
        if mark in seen:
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


def _drop_flow_markers(text: str) -> str:
    for marker in _FLOW_MARKERS:
        text = text.replace(marker, "")
    return text


def _fields_keeping_list_commas(stmt: str) -> List[str]:
    """功率、频率列表的逗号留在同一条 write 里。

    句子用逗号隔开 EQID 和 write。列表值里的 50.2,50.5 没有 write/EQID 头，
    拼回上一格，避免被当成缺命令。
    """
    joined: List[str] = []
    for field in stmt.split(","):
        if not field:
            continue
        head = field.split("^", 1)[0].lower()
        if joined and head not in ("eqid", "write", "query", "waittime", "meas", "if", "while"):
            joined[-1] = joined[-1] + "," + field
            continue
        joined.append(field)
    return joined


def resolve_script(code: str, store: Optional[CommandProfileStore] = None) -> List[Dict[str, Any]]:
    """从左到右拆原句，用已保存的配置档把命令词换成正文。"""
    target = store or STORE
    text = _drop_flow_markers(re.sub(r"\s+", "", str(code or "")))
    actions: List[Dict[str, Any]] = []
    equ_id = ""
    dwell_n = 0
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
            actions.append(_parse_meas(stmt))
            continue
        for field in _fields_keeping_list_commas(stmt):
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
            if key.lower() in ("if", "while"):
                actions.append(_condition_action(equ_id, parts[1:], target))
                continue
            if key.lower() == "waittime":
                actions.append(
                    {
                        "op": "wait",
                        "equId": equ_id,
                        "amount": params[0] if params else "",
                        "unit": params[1] if len(params) > 1 else "",
                    }
                )
                continue
            if key.upper() in ("VOLT_B", "VOLT_C"):
                actions.append(
                    {
                        "op": "ac_phase_volt",
                        "equId": equ_id,
                        "phase": "c" if key.upper() == "VOLT_C" else "b",
                        "value": params[0] if params else "",
                    }
                )
                continue
            if key.lower() == "meastime":
                dwell_n += 1
                actions.append(
                    {
                        "op": "reconnect_dwell",
                        "equId": equ_id,
                        "point": dwell_n,
                        "amount": params[0] if params else "",
                        "unit": params[1] if len(params) > 1 else "s",
                    }
                )
                continue
            if key.lower() == "boottime":
                actions.append(
                    {
                        "op": "boot_time",
                        "equId": equ_id,
                        "amount": params[0] if params else "",
                        "unit": params[1] if len(params) > 1 else "min",
                    }
                )
                continue
            if key.upper() == "OUTP":
                raw = params[0] if params else "OFF"
                if raw in ("开启", "ON", "on", "1"):
                    state = "ON"
                elif raw in ("关闭", "OFF", "off", "0"):
                    state = "OFF"
                else:
                    state = raw
                actions.append(
                    {
                        "op": "write",
                        "equId": equ_id,
                        "key": "OUTP",
                        "args": [state],
                        "command": "OUTP %s" % state,
                    }
                )
                continue
            if key.lower() in _STRUCTURAL:
                continue
            if key.lower() in ("vmp", "imp", "voc", "isc", "pf"):
                actions.append(
                    {
                        "op": "dc_iv_field",
                        "equId": equ_id,
                        "field": key.lower(),
                        "value": params[0] if params else "",
                    }
                )
                continue
            if key.lower().startswith("solar_"):
                actions.append({"op": "bench_test", "equId": equ_id, "key": key})
                continue
            if key.lower() == "single_or_three_phase":
                actions.append(
                    {
                        "op": "reconnect_phase",
                        "equId": equ_id,
                        "value": params[0] if params else "",
                    }
                )
                continue
            reconn = re.fullmatch(r"reconn(\d+)(volt|freq|time)", key, flags=re.I)
            if reconn:
                point = int(reconn.group(1))
                if point < 1:
                    continue
                kind = reconn.group(2).lower()
                if kind == "time":
                    actions.append(
                        {
                            "op": "reconnect_dwell",
                            "equId": equ_id,
                            "point": point,
                            "amount": params[0] if params else "",
                            "unit": params[1] if len(params) > 1 else "s",
                        }
                    )
                    continue
                actions.append(
                    {
                        "op": "reconnect_volt" if kind == "volt" else "reconnect_freq",
                        "equId": equ_id,
                        "point": point,
                        "value": params[0] if params else "",
                    }
                )
                continue
            row = target.lookup(equ_id, key)
            if not row:
                actions.append(
                    {
                        "op": "unmapped",
                        "equId": equ_id,
                        "key": key,
                        "args": params,
                        "role": "not_instrument" if _not_instrument_key(key, equ_id) else "missing",
                    }
                )
                continue
            command = fill_template(_text(row.get("comContent")), params)
            actions.append(
                {
                    "op": _text(row.get("mode")) or "write",
                    "equId": equ_id,
                    "key": key,
                    "args": params,
                    "command": command,
                    "comContent": command,
                }
            )
    return actions


def bind_report(actions: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """开跑前检查。缺仪器命令与试验块、界面控件分开。"""
    rows = [item for item in actions if isinstance(item, dict)]
    missing = [item for item in rows if item.get("op") == "unmapped" and item.get("role") == "missing"]
    skipped = [
        item for item in rows if item.get("op") == "unmapped" and item.get("role") == "not_instrument"
    ]
    return {"ready": not missing, "missing": missing, "notInstrument": skipped}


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
