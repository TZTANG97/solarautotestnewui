# -*- coding: utf-8 -*-
"""把连上设备后拉到的配置档和命令库写到本机。

关软件、下次没网，仍用上次拉成功的那一份。空结果不覆盖文件。
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

_FILE_NAME = "pulled_device_config.json"
_restore_lock = threading.Lock()
_restored_once = False


def cache_path(path: Optional[Path] = None) -> Path:
    if path is not None:
        return Path(path)
    return Path(__file__).resolve().parents[1] / "config_files" / _FILE_NAME


def _empty() -> Dict[str, Any]:
    return {"profiles": [], "catalogs": {"wt": {}, "ac": {}, "dc": {}, "dew": {}}}


def _read(path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    target = cache_path(path)
    if not target.is_file():
        return _empty()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("本机配置档读不出来，这次不覆盖 %s", target.name)
        return None
    if not isinstance(data, dict):
        logger.warning("本机配置档格式不对，这次不覆盖 %s", target.name)
        return None
    data.setdefault("profiles", [])
    cats = data.get("catalogs")
    if not isinstance(cats, dict):
        data["catalogs"] = {"wt": {}, "ac": {}, "dc": {}, "dew": {}}
    return data


def _write(data: Dict[str, Any], path: Optional[Path] = None) -> None:
    target = cache_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, target)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            handle = kernel32.OpenProcess(0x1000, 0, int(pid))
            if handle:
                kernel32.CloseHandle(handle)
                return True
            return False
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _lock_is_abandoned(lock: Path) -> bool:
    """崩溃留下的锁可以清。还活着的进程占着时不能删，否则两边会一起写。"""
    try:
        text = lock.read_text(encoding="ascii", errors="replace")
        age = time.time() - lock.stat().st_mtime
    except OSError:
        return True
    head = text.split(":", 1)[0].strip()
    if head.isdigit() and _pid_alive(int(head)):
        return False
    if head.isdigit():
        return True
    return age >= 30.0


def _acquire_lock(lock: Path, wait: float) -> Optional[Tuple[int, str]]:
    """拿到锁才写。拿不到就放弃，避免没锁把另一份刚写入的整份盖掉。"""
    deadline = time.time() + max(0.0, wait)
    stole = False
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_RDWR)
        except FileExistsError:
            if time.time() >= deadline:
                if stole or not _lock_is_abandoned(lock):
                    return None
                try:
                    os.remove(lock)
                except OSError:
                    return None
                stole = True
                continue
            time.sleep(0.05)
            continue
        token = "%s:%s" % (os.getpid(), time.time_ns())
        try:
            os.write(fd, token.encode("ascii"))
        except OSError:
            os.close(fd)
            try:
                os.remove(lock)
            except OSError:
                pass
            return None
        return fd, token


def _release_lock(lock: Path, fd: int, token: str) -> None:
    os.close(fd)
    try:
        current = lock.read_text(encoding="ascii", errors="replace")
    except OSError:
        return
    if token and token in current:
        try:
            os.remove(lock)
        except OSError:
            pass


def _update(mutator, path: Optional[Path] = None, *, lock_wait: float = 2.0) -> bool:
    target = cache_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.with_suffix(".lock")
    held = _acquire_lock(lock, lock_wait)
    if held is None:
        logger.warning("本机配置档正在写入，这次没有落盘")
        return False
    fd, token = held
    try:
        data = _read(target)
        if data is None:
            return False
        mutator(data)
        _write(data, target)
        return True
    finally:
        _release_lock(lock, fd, token)


def _profile_parts(profile: Dict[str, Any]) -> Tuple[str, str, str]:
    firm_raw = profile.get("equFirmId")
    if firm_raw is None or str(firm_raw).strip() == "":
        firm_raw = profile.get("equFirmName")
    firm = str(firm_raw or "").strip()
    model = str(profile.get("equNum") or profile.get("model") or "").strip()
    channel = str(profile.get("deviceType") or profile.get("slot") or "").strip().lower()
    return firm, model, channel


def _profile_slot(profile: Dict[str, Any]) -> str:
    firm, model, channel = _profile_parts(profile)
    if firm and model and channel:
        return "model:%s|%s|%s" % (firm, model, channel)
    if firm and model:
        return "model:%s|%s" % (firm, model)
    equ_id = str(profile.get("equId") or "").strip()
    return "equ:%s" % equ_id if equ_id else ""


def _legacy_model_slot(profile: Dict[str, Any]) -> str:
    """旧文件只按厂商和型号留一行。写入带槽位的档时把那一行换掉。"""
    firm, model, channel = _profile_parts(profile)
    if firm and model and channel:
        return "model:%s|%s" % (firm, model)
    return ""


def read_profiles(path: Optional[Path] = None) -> list:
    data = _read(path)
    if not data:
        return []
    rows = data.get("profiles")
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def upsert_profile(
    profile: Dict[str, Any],
    path: Optional[Path] = None,
    *,
    lock_wait: float = 2.0,
) -> bool:
    """整份写入。commands 为空的不调用这里。"""
    if not isinstance(profile, dict):
        return False
    commands = profile.get("commands")
    if not isinstance(commands, list) or not commands:
        return False
    slot = _profile_slot(profile)
    if not slot:
        return False
    legacy = _legacy_model_slot(profile)

    def mutate(data: Dict[str, Any]) -> None:
        rows = data.get("profiles")
        if not isinstance(rows, list):
            rows = []
        kept = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            mark = _profile_slot(row)
            if mark == slot or (legacy and mark == legacy):
                continue
            kept.append(row)
        kept.append(dict(profile))
        data["profiles"] = kept

    return _update(mutate, path, lock_wait=lock_wait)


def persist_catalog_slice(
    kind: str,
    key: str,
    mapping: Dict[str, str],
    *,
    path: Optional[Path] = None,
) -> bool:
    if not mapping:
        return False
    clean = {
        str(k): str(v).strip()
        for k, v in mapping.items()
        if str(k).strip() and str(v).strip()
    }
    if not clean:
        return False

    def mutate(data: Dict[str, Any]) -> None:
        cats = data.get("catalogs")
        if not isinstance(cats, dict):
            cats = {}
            data["catalogs"] = cats
        if kind == "dew":
            cats["dew"] = clean
            return
        bucket = cats.get(kind)
        if not isinstance(bucket, dict):
            bucket = {}
            cats[kind] = bucket
        bucket[str(key)] = clean

    return _update(mutate, path)


def _skip_disk() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def apply_catalogs_from_disk(path: Optional[Path] = None) -> int:
    """把文件里的命令库覆盖进当前进程。没有的型号不动。"""
    data = _read(path)
    if not data:
        return 0
    cats = data.get("catalogs") if isinstance(data.get("catalogs"), dict) else {}
    applied = 0
    wt = cats.get("wt") if isinstance(cats.get("wt"), dict) else {}
    if wt:
        from utils.wt_scpi_items import set_catalog_token_overrides
        from utils.wt_setup_catalog_overrides import set_rate_scpi_prefix

        for model, mapping in wt.items():
            if not isinstance(mapping, dict) or not mapping:
                continue
            set_catalog_token_overrides(str(model), mapping)
            rate = mapping.get("comboBox_ReplaceRate")
            if rate is not None and str(rate).strip():
                set_rate_scpi_prefix(str(rate).strip())
            applied += 1
    ac = cats.get("ac") if isinstance(cats.get("ac"), dict) else {}
    if ac:
        from utils.ac_source_catalog_sync import set_ac_source_overrides

        for family, mapping in ac.items():
            if isinstance(mapping, dict) and mapping:
                set_ac_source_overrides(mapping, family=str(family))
                applied += 1
    dc = cats.get("dc") if isinstance(cats.get("dc"), dict) else {}
    if dc:
        from utils.dc_source_catalog_sync import set_dc_source_overrides

        for brand, mapping in dc.items():
            if isinstance(mapping, dict) and mapping:
                set_dc_source_overrides(str(brand), mapping)
                applied += 1
    dew = cats.get("dew") if isinstance(cats.get("dew"), dict) else {}
    if dew:
        from utils.dew_catalog_sync import set_dew_overrides

        set_dew_overrides(dew)
        applied += 1
    return applied


def _load_pulled_config(path: Optional[Path]) -> Dict[str, int]:
    from utils.blockly_command_profile import STORE

    profiles = 0
    try:
        profiles = int(STORE.load(path) or 0)
    except Exception:
        logger.debug("读本机配置档失败", exc_info=True)
    catalogs = 0
    try:
        catalogs = apply_catalogs_from_disk(path)
    except Exception:
        logger.debug("读本机命令库失败", exc_info=True)
    if profiles or catalogs:
        logger.info("已载入本机配置档 profiles=%s catalogs=%s", profiles, catalogs)
    return {"profiles": profiles, "catalogs": catalogs}


def restore_pulled_config(*, path: Optional[Path] = None, force: bool = False) -> Dict[str, int]:
    """进程起来时读本机文件。同一进程只读一次，避免后连的设备把刚拉到的档盖掉。"""
    global _restored_once
    if _skip_disk() and not force:
        return {"profiles": 0, "catalogs": 0}
    if force:
        return _load_pulled_config(path)
    with _restore_lock:
        if _restored_once:
            return {"profiles": 0, "catalogs": 0}
        loaded = _load_pulled_config(path)
        _restored_once = True
        return loaded


def persist_catalog_from_summary(
    summary: Dict[str, Any],
    *,
    path: Optional[Path] = None,
    force: bool = False,
) -> None:
    """只把这次拉成功的那一台写进文件。数量是 0 的不写，也不删旧的。"""
    if _skip_disk() and not force:
        return
    if not isinstance(summary, dict):
        return
    wt = summary.get("wt")
    if isinstance(wt, dict):
        from utils.wt_scpi_items import get_catalog_token_overrides

        for model, count in wt.items():
            if not count:
                continue
            mapping = (get_catalog_token_overrides(str(model)) or {}).get(str(model)) or {}
            if mapping:
                persist_catalog_slice("wt", str(model), mapping, path=path)
    ac = summary.get("ac")
    if isinstance(ac, dict):
        from utils.ac_source_catalog_sync import get_ac_source_overrides

        for family, count in ac.items():
            if not count:
                continue
            mapping = get_ac_source_overrides(str(family))
            if mapping:
                persist_catalog_slice("ac", str(family), mapping, path=path)
    dc = summary.get("dc")
    if isinstance(dc, dict):
        from utils.dc_source_catalog_sync import get_dc_source_override_map

        for brand, count in dc.items():
            if not count:
                continue
            mapping = get_dc_source_override_map(str(brand))
            if mapping:
                persist_catalog_slice("dc", str(brand), mapping, path=path)
    dew = summary.get("dew")
    if isinstance(dew, int) and dew > 0:
        from utils.dew_catalog_sync import get_dew_overrides

        mapping = get_dew_overrides()
        if mapping:
            persist_catalog_slice("dew", "", mapping, path=path)
