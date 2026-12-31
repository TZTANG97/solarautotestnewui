# -*- coding: utf-8 -*-
"""本机是否在打开软件时自动连接上次仪器。

默认开启，保持其它工控机原行为。
本机可写 config_files/local_prefs.json：
  {"startup_auto_connect": false}
环境变量 SOLARAUTOTEST_STARTUP_AUTO_CONNECT=0/1 优先于文件。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

_ENV_KEY = "SOLARAUTOTEST_STARTUP_AUTO_CONNECT"
_PREFS_NAME = "local_prefs.json"


def _truthy(raw: str) -> Optional[bool]:
    text = str(raw or "").strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return None


def prefs_path(root: Optional[Path] = None) -> Path:
    if root is None:
        from utils.app_paths import _repo_or_install_root

        root = _repo_or_install_root()
    return Path(root) / "config_files" / _PREFS_NAME


def startup_auto_connect_enabled(*, root: Optional[Path] = None) -> bool:
    env = _truthy(os.environ.get(_ENV_KEY, ""))
    if env is not None:
        return env
    path = prefs_path(root)
    try:
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "startup_auto_connect" in data:
                flag = data.get("startup_auto_connect")
                if isinstance(flag, bool):
                    return flag
                parsed = _truthy(str(flag))
                if parsed is not None:
                    return parsed
    except Exception:
        pass
    return True
