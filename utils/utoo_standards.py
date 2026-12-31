# -*- coding: utf-8 -*-
"""从试验标准库读取光伏国家标准，与 IOT solar_utoo_standards 同一来源。

公开接口：https://utootesting.com/api/adminExperiment/standard/listOpen.ajax
只收一级「电网性能保护」、二级「光伏并/离网逆变器」。
联网拉到的名单写入 config_files/utoo_pv_standards.json，没网时读这份配置档。
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

LIST_URL = (
    "https://utootesting.com/api/adminExperiment/standard/listOpen.ajax"
    "?length=100&start=0&draw=1"
)
PV_FIRST_ID = 31
PV_SEC_ID = 32
PV_FIRST_NAME = "电网性能保护"
PV_SEC_NAME = "光伏并/离网逆变器"
CACHE_TTL_SEC = 600
FETCH_TIMEOUT_SEC = 5
PAGE_SIZE = 100
CONFIG_CACHE_NAME = "utoo_pv_standards.json"
LEGACY_DISK_CACHE = os.path.join(tempfile.gettempdir(), "solar_utoo_pv_standards.json")
PROFILE_IDS = (
    "thai",
    "de_vde",
    "br_ord140",
    "en50549",
    "as_nzs",
    "it_cei",
    "uk_g99",
    "iec61727",
)

_SNAPSHOT_PV: List[Dict[str, Any]] = [
    {"id": 1, "standardName": "VDE AR-N 4105:2018"},
    {"id": 2, "standardName": "CEI 0-21:2022"},
    {"id": 3, "standardName": "CEI 0-16:2022"},
    {"id": 4, "standardName": "PEA:2016"},
    {"id": 5, "standardName": "MEA:2015"},
    {"id": 6, "standardName": "UNE 217001:2020"},
    {"id": 7, "standardName": "UNE 217002:2020"},
    {"id": 8, "standardName": "NTS"},
    {"id": 9, "standardName": "Ordinance NO 140:2022"},
    {"id": 10, "standardName": "AS/NZS 4777.2:2020"},
    {"id": 11, "standardName": "EN 50549-10:2022"},
    {"id": 12, "standardName": "IEC 61727:2004"},
    {"id": 13, "standardName": "G99"},
    {"id": 14, "standardName": "G98"},
    {"id": 15, "standardName": "G100"},
    {"id": 16, "standardName": "Tor Erzeuger Typ A & OVE-Richtlinie R25:2020-03-01"},
    {"id": 17, "standardName": "IEC 63027:2023"},
    {"id": 18, "standardName": "EN 50530:2010+A1:2013"},
    {"id": 19, "standardName": "IEC 61683:1999"},
    {"id": 20, "standardName": "IEC 62116:2014"},
    {"id": 21, "standardName": "EN IEC 62109-1:2010"},
    {"id": 22, "standardName": "EN IEC 62109-2:2011"},
    {"id": 23, "standardName": "法国差异（基于EN 50549-10）"},
    {"id": 24, "standardName": "波兰差异（基于EN 50549-10）"},
    {"id": 25, "standardName": "丹麦差异（基于EN 50549-10）"},
    {"id": 26, "standardName": "瑞士差异（基于EN 50549-10）"},
    {"id": 27, "standardName": "挪威差异（基于EN 50549-10）"},
    {"id": 28, "standardName": "瑞典差异（基于EN 50549-10）"},
    {"id": 29, "standardName": "捷克差异（基于EN 50549-10）"},
    {"id": 30, "standardName": "芬兰差异（基于EN 50549-10）"},
    {"id": 31, "standardName": "比利时差异（基于EN 50549-10）"},
    {"id": 32, "standardName": "迪拜"},
    {"id": 33, "standardName": "NRS 097"},
]
for _row in _SNAPSHOT_PV:
    _row["firstId"] = PV_FIRST_ID
    _row["secId"] = PV_SEC_ID
    _row["firstName"] = PV_FIRST_NAME
    _row["secName"] = PV_SEC_NAME

_lock = threading.Lock()
_cache_at = 0.0
_cache_rows: List[Dict[str, Any]] = []


def catalog_enabled() -> bool:
    raw = str(os.environ.get("SOLAR_UTOO_STANDARDS") or "").strip().lower()
    return raw not in ("0", "false", "off", "no")


def is_catalog_id(raw: Optional[str]) -> bool:
    sid = str(raw or "").strip().lower()
    return sid.startswith("utoo_") and sid[5:].isdigit()


def accept_catalog_id(raw: Optional[str]) -> str:
    text = str(raw or "").strip().lower()
    return text if is_catalog_id(text) else ""


def profile_for_standard_name(name: str) -> str:
    text = str(name or "").strip()
    low = text.lower()
    if not low:
        return ""
    if "pea" in low or low.startswith("mea"):
        return "thai"
    if "vde" in low or "ove-richtlinie" in low or "tor erzeuger" in low:
        return "de_vde"
    if "ordinance" in low or "no 140" in low:
        return "br_ord140"
    if "50549" in low:
        return "en50549"
    if "4777" in low:
        return "as_nzs"
    if "cei 0-21" in low or "cei 0-16" in low or text == "迪拜":
        return "it_cei"
    if low in ("g98", "g99") or low.startswith("g98") or low.startswith("g99"):
        return "uk_g99"
    if "61727" in low:
        return "iec61727"
    return ""


def _is_pv_row(row: Dict[str, Any]) -> bool:
    try:
        first_id = int(row.get("firstId") or 0)
        sec_id = int(row.get("secId") or 0)
    except (TypeError, ValueError):
        first_id = 0
        sec_id = 0
    if first_id == PV_FIRST_ID and sec_id == PV_SEC_ID:
        return True
    first_name = str(row.get("firstName") or "")
    sec_name = str(row.get("secName") or "")
    return PV_FIRST_NAME in first_name and PV_SEC_NAME in sec_name


def _page_url(start: int) -> str:
    return (
        "https://utootesting.com/api/adminExperiment/standard/listOpen.ajax"
        "?length=%s&start=%s&draw=1" % (PAGE_SIZE, start)
    )


def _fetch_page(start: int) -> Dict[str, Any]:
    req = urllib.request.Request(_page_url(start), headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_SEC) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("标准库返回格式不对")
    return payload


def _fetch_rows() -> List[Dict[str, Any]]:
    start = 0
    collected: List[Dict[str, Any]] = []
    total = None
    while True:
        payload = _fetch_page(start)
        batch = payload.get("data") or []
        collected.extend(row for row in batch if isinstance(row, dict))
        try:
            total = int(payload.get("recordsTotal") or 0)
        except (TypeError, ValueError):
            total = 0
        start += PAGE_SIZE
        if not batch or (total and start >= total) or start > 1000:
            break
    return [row for row in collected if _is_pv_row(row)]


def _snapshot_rows() -> List[Dict[str, Any]]:
    return [dict(row) for row in _SNAPSHOT_PV]


def config_cache_path() -> str:
    """标准名单配置档：安装目录或仓库根下的 config_files。"""
    try:
        from utils.app_paths import _repo_or_install_root

        root = _repo_or_install_root()
    except Exception:
        root = Path(__file__).resolve().parents[1]
    folder = Path(root) / "config_files"
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return str(folder / CONFIG_CACHE_NAME)


def _catalog_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """配置档只保留下拉和工况映射要用的字段。"""
    out = {
        "id": row.get("id"),
        "standardName": row.get("standardName"),
        "firstId": row.get("firstId"),
        "secId": row.get("secId"),
        "firstName": row.get("firstName"),
        "secName": row.get("secName"),
    }
    return out


def _payload_rows(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, dict):
        payload = payload.get("rows")
    if not isinstance(payload, list):
        return []
    return [_catalog_row(row) for row in payload if isinstance(row, dict) and _is_pv_row(row)]


def _read_json_rows(path: str) -> List[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
    except Exception:
        return []
    return _payload_rows(payload)


def _read_disk_rows() -> List[Dict[str, Any]]:
    rows = _read_json_rows(config_cache_path())
    if rows:
        return rows
    return _read_json_rows(LEGACY_DISK_CACHE)


def _write_disk_rows(rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    path = config_cache_path()
    compact = [_catalog_row(row) for row in rows if isinstance(row, dict) and _is_pv_row(row)]
    if not compact:
        return
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(compact, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except Exception:
        try:
            with open(LEGACY_DISK_CACHE, "w", encoding="utf-8") as fh:
                json.dump(rows, fh, ensure_ascii=False)
        except Exception:
            pass


def _fallback_rows() -> List[Dict[str, Any]]:
    disk = _read_disk_rows()
    if disk:
        return disk
    return _snapshot_rows()


def mapping_rows() -> List[Dict[str, Any]]:
    with _lock:
        if _cache_rows:
            return list(_cache_rows)
    if catalog_enabled():
        try:
            return load_pv_standards()
        except Exception:
            pass
    return _fallback_rows()


def load_pv_standards(*, force: bool = False) -> List[Dict[str, Any]]:
    global _cache_at, _cache_rows
    if not catalog_enabled():
        return []
    now = time.time()
    with _lock:
        if not force and _cache_rows and now - _cache_at < CACHE_TTL_SEC:
            return list(_cache_rows)
    try:
        rows = _fetch_rows()
    except Exception:
        with _lock:
            if _cache_rows:
                return list(_cache_rows)
        rows = _fallback_rows()
        with _lock:
            _cache_rows = rows
            _cache_at = time.time()
        if rows and not os.path.isfile(config_cache_path()):
            _write_disk_rows(rows)
        return list(rows)
    if not rows:
        rows = _fallback_rows()
    with _lock:
        _cache_rows = rows
        _cache_at = time.time()
    _write_disk_rows(rows)
    return list(rows)


def reset_cache() -> None:
    global _cache_at, _cache_rows
    with _lock:
        _cache_at = 0.0
        _cache_rows = []


def _ordered_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    pea: List[Dict[str, Any]] = []
    mea: List[Dict[str, Any]] = []
    rest: List[Dict[str, Any]] = []
    for row in rows:
        name = str(row.get("standardName") or "").strip().lower()
        if name.startswith("pea"):
            pea.append(row)
        elif name.startswith("mea"):
            mea.append(row)
        else:
            rest.append(row)
    return pea + mea + rest


def catalog_options_for_test(
    test_type: str,
    standards: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, str]]:
    del test_type
    rows = standards if standards is not None else load_pv_standards()
    rows = [row for row in rows if isinstance(row, dict) and _is_pv_row(row)]
    out: List[Dict[str, str]] = []
    for row in _ordered_rows(rows):
        try:
            raw_id = int(row.get("id"))
        except (TypeError, ValueError):
            continue
        name = str(row.get("standardName") or "").strip()
        if not name:
            continue
        out.append(
            {
                "id": "utoo_%s" % raw_id,
                "label": name,
                "profileId": profile_for_standard_name(name),
            }
        )
    return out


def profile_id_for_catalog_id(raw: Optional[str]) -> str:
    if not is_catalog_id(raw):
        return ""
    want = str(raw or "").strip().lower()
    try:
        rows = mapping_rows()
    except Exception:
        rows = _fallback_rows()
    for row in rows:
        try:
            raw_id = int(row.get("id"))
        except (TypeError, ValueError):
            continue
        if "utoo_%s" % raw_id == want:
            return profile_for_standard_name(str(row.get("standardName") or ""))
    return ""


def profile_for_execution(raw: Optional[str], default: str = "thai") -> str:
    """工况档查找用的 id。标准库 id 映射不到时回退该试验默认档。"""
    text = str(raw or "").strip().lower()
    if not is_catalog_id(text):
        return text or default
    return profile_id_for_catalog_id(text) or default


def catalog_or_fallback(test_type: str, fallback_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """接口可用时用标准库名单，并保留本地测试应力档；失败时退回原下拉。"""
    fallback = [dict(row) for row in (fallback_rows or [])]
    if not catalog_enabled():
        return fallback
    try:
        catalog = catalog_options_for_test(test_type)
    except Exception:
        return fallback
    if not catalog:
        return fallback
    seen = {str(row.get("id") or "") for row in catalog}
    profile_ids = set(PROFILE_IDS)
    for row in fallback:
        sid = str(row.get("id") or "")
        if not sid or sid in seen or sid in profile_ids:
            continue
        catalog.append(row)
        seen.add(sid)
    return catalog
