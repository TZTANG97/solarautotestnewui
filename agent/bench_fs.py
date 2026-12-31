# -*- coding: utf-8 -*-
"""工控机目录浏览：只列文件夹，供网页选取或新建保存目录。"""
from __future__ import annotations

import os
import string
from pathlib import Path
from typing import Any, Dict, List

_BAD_NAME_CHARS = set('\\/:*?"<>|')
_MAX_DIRS = 400


def _drives() -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            root = Path(f"{letter}:\\")
            try:
                if root.exists():
                    out.append({"name": f"{letter}:", "path": str(root)})
            except OSError:
                continue
        return out
    return [{"name": "/", "path": "/"}]


def _normalize_existing_dir(raw: str) -> Path:
    text = str(raw or "").strip().strip('"')
    if not text:
        raise ValueError("请先选择一个目录")
    if len(text) == 2 and text[1] == ":":
        text = text + "\\"
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise ValueError("请使用工控机上的完整路径")
    try:
        resolved = path.resolve()
    except OSError as exc:
        raise ValueError("目录无法打开") from exc
    if not resolved.exists():
        raise ValueError("目录不存在")
    if not resolved.is_dir():
        raise ValueError("这不是文件夹")
    return resolved


def list_dirs(path: str = "") -> Dict[str, Any]:
    raw = str(path or "").strip()
    if not raw:
        return {"path": "", "parent": "", "dirs": _drives()}
    current = _normalize_existing_dir(raw)
    parent = current.parent
    parent_text = "" if parent == current else str(parent)
    dirs: List[Dict[str, str]] = []
    try:
        children = sorted(current.iterdir(), key=lambda item: item.name.lower())
    except PermissionError as exc:
        raise ValueError("没有权限读取这个目录") from exc
    except OSError as exc:
        raise ValueError("目录无法打开") from exc
    for child in children:
        try:
            if not child.is_dir():
                continue
        except OSError:
            continue
        dirs.append({"name": child.name, "path": str(child)})
        if len(dirs) >= _MAX_DIRS:
            break
    return {"path": str(current), "parent": parent_text, "dirs": dirs}


def make_dir(parent: str, name: str) -> Dict[str, Any]:
    folder = str(name or "").strip()
    if not folder or folder in (".", ".."):
        raise ValueError("请填写新文件夹名")
    if any(ch in _BAD_NAME_CHARS or ord(ch) < 32 for ch in folder):
        raise ValueError("文件夹名不能包含 \\ / : * ? \" < > |")
    base = _normalize_existing_dir(parent)
    dest = (base / folder).resolve()
    if dest.parent != base:
        raise ValueError("文件夹名不合法")
    try:
        dest.mkdir(parents=False, exist_ok=True)
    except OSError as exc:
        raise ValueError("新建目录失败") from exc
    if not dest.is_dir():
        raise ValueError("新建目录失败")
    return list_dirs(str(dest))


def handle_fs_action(action: Dict[str, Any]) -> Dict[str, Any]:
    request_id = str((action or {}).get("requestId") or (action or {}).get("request_id") or "").strip()
    kind = str((action or {}).get("type") or (action or {}).get("action") or "").strip().lower()
    path = str((action or {}).get("path") or "")
    name = str((action or {}).get("name") or "")
    try:
        if kind in ("mkdir_bench_dir", "mkdir"):
            detail = make_dir(path, name)
        else:
            detail = list_dirs(path)
        return {
            "ok": True,
            "requestId": request_id,
            "message": "ok",
            "detail": detail,
        }
    except Exception as exc:
        return {
            "ok": False,
            "requestId": request_id,
            "message": str(exc)[:300],
            "detail": {"path": path, "parent": "", "dirs": []},
        }
