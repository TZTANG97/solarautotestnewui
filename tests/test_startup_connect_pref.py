# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from pathlib import Path

from utils.startup_connect_pref import startup_auto_connect_enabled


def test_default_enabled_when_prefs_missing(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("SOLARAUTOTEST_STARTUP_AUTO_CONNECT", raising=False)
    assert startup_auto_connect_enabled(root=tmp_path) is True


def test_local_prefs_can_disable(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("SOLARAUTOTEST_STARTUP_AUTO_CONNECT", raising=False)
    cfg = tmp_path / "config_files"
    cfg.mkdir()
    (cfg / "local_prefs.json").write_text(
        json.dumps({"startup_auto_connect": False}),
        encoding="utf-8",
    )
    assert startup_auto_connect_enabled(root=tmp_path) is False


def test_env_overrides_file(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "config_files"
    cfg.mkdir()
    (cfg / "local_prefs.json").write_text(
        json.dumps({"startup_auto_connect": False}),
        encoding="utf-8",
    )
    monkeypatch.setenv("SOLARAUTOTEST_STARTUP_AUTO_CONNECT", "1")
    assert startup_auto_connect_enabled(root=tmp_path) is True
    monkeypatch.setenv("SOLARAUTOTEST_STARTUP_AUTO_CONNECT", "0")
    assert startup_auto_connect_enabled(root=tmp_path) is False
