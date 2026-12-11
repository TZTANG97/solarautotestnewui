# -*- coding: utf-8 -*-
"""运维日志：打包本机日志，或上传到 IOT 光伏台架报错。"""
from __future__ import annotations

import json
import re
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

MAX_ZIP_BYTES = 20 * 1024 * 1024
_SENSITIVE = ("agent_token", "password", "accesskey", "secret", "authorization")


def repo_root() -> Path:
    from agent.process_control import repo_root as _root

    return _root()


def ops_log_path(root: Path | None = None) -> Path:
    return (root or repo_root()) / "update.log"


def _decode(raw: bytes) -> str:
    if not raw:
        return ""
    raw = raw.lstrip(b"\r\n")
    for enc in ("utf-8-sig", "utf-8", "gbk", "cp936"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def normalize_log_text(text: str) -> str:
    """Windows 日志是 \\r\\n。直接塞进日志框时，\\r 会再变出一行空白。"""
    return str(text or "").replace("\r\n", "\n").replace("\r", "\n")


def tail_ops_log(root: Path | None = None, *, max_bytes: int = 80_000) -> str:
    path = ops_log_path(root)
    if not path.is_file():
        return "（还没有运维日志。检查更新和启动过程会写在这里。）"
    try:
        size = path.stat().st_size
        with open(path, "rb") as handle:
            if size > max_bytes:
                handle.seek(-max_bytes, 2)
            raw = handle.read()
        text = normalize_log_text(_decode(raw))
        if size > max_bytes:
            text = "…（仅显示末尾）\n" + text
        return text
    except OSError as exc:
        return f"（读取运维日志失败: {exc}）"


def redact_text(text: str) -> str:
    lines = []
    for line in str(text or "").splitlines():
        low = line.lower()
        if any(key in low for key in _SENSITIVE):
            lines.append("[已省略敏感字段]")
        else:
            lines.append(line)
    return "\n".join(lines)


_DAY_FILE_RE = re.compile(r"^auto_test_(\d{4}-\d{2}-\d{2})\.log$")
_TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2})[ T]\d{2}:\d{2}:\d{2}")


def parse_log_day(value: str):
    return datetime.strptime(str(value or "").strip()[:10], "%Y-%m-%d").date()


def slice_dated_text(text: str, start, end) -> str:
    """留下日期落在区间里的行。没有时间的行跟着相邻有时间的那一段。"""
    lines = str(text or "").splitlines(keepends=True)
    chunks = []
    buf: List[str] = []
    buf_day = None
    for line in lines:
        day = None
        match = _TS_RE.search(line)
        if match:
            try:
                day = datetime.strptime(match.group(1), "%Y-%m-%d").date()
            except ValueError:
                day = None
        if day is not None and buf and buf_day is not None and buf_day != day:
            chunks.append((buf_day, buf))
            buf = []
        if day is not None:
            buf_day = day
        buf.append(line)
    if buf:
        chunks.append((buf_day, buf))
    kept: List[str] = []
    for day, block in chunks:
        if day is not None and start <= day <= end:
            kept.extend(block)
    return "".join(kept)


def _journal_in_range(path: Path, start, end) -> str:
    lines = []
    try:
        raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in raw_lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        day_text = str((row or {}).get("at") or "")[:10]
        try:
            day = parse_log_day(day_text)
        except ValueError:
            continue
        if start <= day <= end:
            lines.append(redact_text(line))
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def build_zip_for_range(dest: Path, root: Path, date_from: str, date_to: str) -> Path:
    """只打包这一天或这一段日期里的运行日志、Agent 日志和报错流水。"""
    start = parse_log_day(date_from)
    end = parse_log_day(date_to or date_from)
    if end < start:
        start, end = end, start
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    base = Path(root)
    files: List[Tuple[str, bytes]] = []
    logs = base / "data_logs"
    if logs.is_dir():
        for path in sorted(logs.glob("auto_test_*.log")):
            match = _DAY_FILE_RE.match(path.name)
            if not match:
                continue
            try:
                day = parse_log_day(match.group(1))
            except ValueError:
                continue
            if start <= day <= end:
                files.append((f"data_logs/{path.name}", _safe_arc_text(path)))
        journal = _journal_in_range(logs / "error_journal.jsonl", start, end)
        if journal.strip():
            files.append(("data_logs/error_journal.jsonl", journal.encode("utf-8")))
    for name in (".solar_agent.log", ".solar_agent.log.1"):
        path = base / name
        if not path.is_file():
            continue
        body = slice_dated_text(_decode(path.read_bytes()), start, end)
        if body.strip():
            files.append((name, redact_text(body).encode("utf-8")))
    update = base / "update.log"
    if update.is_file():
        body = slice_dated_text(_decode(update.read_bytes()), start, end)
        if body.strip():
            files.append(("update.log", redact_text(body).encode("utf-8")))
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if not files:
            zf.writestr("README.txt", f"{start.isoformat()} 至 {end.isoformat()} 没有日志。\n")
        for arc, payload in files:
            zf.writestr(arc, payload)
    if dest.stat().st_size > MAX_ZIP_BYTES:
        dest.unlink(missing_ok=True)
        raise RuntimeError("日志包超过 20MB，请把日期缩短后再要")
    return dest


def upload_logs_for_range(date_from: str, date_to: str, root: Path | None = None) -> str:
    base = Path(root) if root is not None else repo_root()
    start = parse_log_day(date_from)
    end = parse_log_day(date_to or date_from)
    dest = base / "data_logs" / f"logs_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}.zip"
    build_zip_for_range(dest, base, date_from, date_to)
    try:
        return upload_ops_zip(dest)
    finally:
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass


def log_entries(root: Path | None = None) -> List[Tuple[str, Path]]:
    base = root or repo_root()
    found: List[Tuple[str, Path]] = []
    agent = base / ".solar_agent.log"
    if agent.is_file():
        found.append((".solar_agent.log", agent))
    update = base / "update.log"
    if update.is_file():
        found.append(("update.log", update))
    logs = base / "data_logs"
    journal = logs / "error_journal.jsonl"
    if journal.is_file():
        found.append(("data_logs/error_journal.jsonl", journal))
    if logs.is_dir():
        autos = sorted(logs.glob("auto_test_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)[:3]
        for path in autos:
            found.append((f"data_logs/{path.name}", path))
    return found


def _safe_arc_text(path: Path) -> bytes:
    raw = path.read_bytes()
    try:
        text = _decode(raw)
    except Exception:
        return raw
    return redact_text(text).encode("utf-8")


def build_zip(dest: Path, root: Path | None = None) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    entries = log_entries(root)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if not entries:
            zf.writestr("README.txt", "没有可打包的日志。\n")
        for arc, path in entries:
            zf.writestr(arc, _safe_arc_text(path))
    if dest.stat().st_size > MAX_ZIP_BYTES:
        dest.unlink(missing_ok=True)
        raise RuntimeError("日志包超过 20MB，请先清理 data_logs 里较旧的文件")
    return dest


def agent_endpoint() -> Tuple[str, str]:
    path = repo_root() / "config" / "solar_agent.json"
    if not path.is_file():
        raise RuntimeError("还没有 config/solar_agent.json，本机还没连上 IOT")
    data = json.loads(path.read_text(encoding="utf-8"))
    base = str(data.get("iot_base") or "").strip().rstrip("/")
    token = str(data.get("agent_token") or "").strip()
    if not base or not token:
        raise RuntimeError("还没有 IOT 地址或令牌")
    return base, token


def _multipart(filename: str, payload: bytes) -> Tuple[bytes, str]:
    boundary = "satops" + uuid.uuid4().hex
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: application/zip\r\n\r\n"
    ).encode("utf-8")
    body = head + payload + f"\r\n--{boundary}--\r\n".encode("utf-8")
    return body, boundary


def upload_ops_zip(zip_path: Path) -> str:
    path = Path(zip_path)
    payload = path.read_bytes()
    if not payload:
        raise RuntimeError("日志包是空的")
    if len(payload) > MAX_ZIP_BYTES:
        raise RuntimeError("日志包超过 20MB")
    base, token = agent_endpoint()
    body, boundary = _multipart(path.name, payload)
    from agent.http_tls import http_exchange

    status, raw = http_exchange(
        "POST",
        f"{base}/api/solar-autotest/agent/ops-log",
        data=body,
        headers={
            "X-Solar-Agent-Token": token,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        timeout=60.0,
    )
    text = raw.decode("utf-8", errors="replace")
    if status == 404:
        raise RuntimeError("IOT 还不能收运维日志包，需要先更新线上服务")
    if status >= 400:
        raise RuntimeError(f"上传失败 HTTP {status}: {text[:240]}")
    data = json.loads(text) if text else {}
    url = ""
    if isinstance(data, dict):
        inner = data.get("data") if isinstance(data.get("data"), dict) else data
        url = str((inner or {}).get("url") or "")
    if not url.startswith("http"):
        raise RuntimeError("IOT 没有返回日志地址")
    return url


def default_zip_name() -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    safe = re.sub(r"[^0-9A-Za-z._-]", "", stamp)
    return f"SolarAutoTest-logs-{safe}.zip"
