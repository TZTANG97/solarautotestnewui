# -*- coding: utf-8 -*-
"""试验中功率计采点落盘：每点带序号，确认前不删。"""
from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_lock = threading.Lock()


def curve_dir(root: Optional[Path] = None) -> Path:
    base = Path(root) if root is not None else Path(__file__).resolve().parent.parent
    if base.name == "live_curve" or base.name.startswith("job_"):
        base.mkdir(parents=True, exist_ok=True)
        return base
    path = base / "data_logs" / "live_curve"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _session_path(root: Optional[Path] = None) -> Path:
    return curve_dir(root) / "session.json"


def _points_path(root: Optional[Path] = None) -> Path:
    return curve_dir(root) / "points.jsonl"


def _ack_path(root: Optional[Path] = None) -> Path:
    return curve_dir(root) / "ack.json"


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _stash_unacked_locked(root: Optional[Path] = None) -> None:
    """新试验开始前，把上一局还没确认完的点留在单独文件里继续补传。"""
    session = _read_json(_session_path(root))
    try:
        old_job = int(session.get("job_id") or 0)
    except (TypeError, ValueError):
        old_job = 0
    acked = 0
    try:
        acked = int(_read_json(_ack_path(root)).get("acked_seq") or 0)
    except (TypeError, ValueError):
        acked = 0
    leftover = [row for row in _load_points(root) if int(row.get("seq") or 0) > acked]
    if old_job > 0 and leftover:
        folder = curve_dir(root) / ("job_%d" % old_job)
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "points.jsonl").open("w", encoding="utf-8") as fh:
            for row in leftover:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        _write_json(folder / "ack.json", {"acked_seq": acked, "job_id": old_job})
        _write_json(folder / "session.json", {"job_id": old_job, "active": False, "next_seq": acked + 1})


def start_session(job_id: int = 0, *, root: Optional[Path] = None) -> Dict[str, Any]:
    with _lock:
        _stash_unacked_locked(root)
        folder = curve_dir(root)
        for name in ("points.jsonl", "ack.json"):
            target = folder / name
            if target.exists():
                target.unlink()
        session = {
            "job_id": int(job_id or 0),
            "next_seq": 1,
            "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "active": True,
        }
        _write_json(_session_path(root), session)
        _write_json(_ack_path(root), {"acked_seq": 0, "job_id": int(job_id or 0)})
        return dict(session)


def bind_job_id(job_id: int, *, root: Optional[Path] = None) -> int:
    jid = int(job_id or 0)
    if jid <= 0:
        return 0
    with _lock:
        session = _read_json(_session_path(root))
        if not session:
            return 0
        session["job_id"] = jid
        _write_json(_session_path(root), session)
        ack = _read_json(_ack_path(root))
        ack["job_id"] = jid
        if "acked_seq" not in ack:
            ack["acked_seq"] = 0
        _write_json(_ack_path(root), ack)
        return jid


def stop_session(*, root: Optional[Path] = None) -> None:
    with _lock:
        session = _read_json(_session_path(root))
        if not session:
            return
        session["active"] = False
        _write_json(_session_path(root), session)


def session_state(*, root: Optional[Path] = None) -> Dict[str, Any]:
    with _lock:
        return _read_json(_session_path(root))


def append_sample(
    measures: Optional[Dict[str, Any]],
    *,
    sample_time: Optional[str] = None,
    root: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    if not isinstance(measures, dict) or not measures:
        return None
    with _lock:
        session = _read_json(_session_path(root))
        if not session.get("active"):
            return None
        seq = int(session.get("next_seq") or 1)
        point = {
            "seq": seq,
            "t": sample_time or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "u_rms": measures.get("u_rms"),
            "i_rms": measures.get("i_rms"),
            "p": measures.get("p"),
            "freq": measures.get("freq"),
        }
        with _points_path(root).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(point, ensure_ascii=False) + "\n")
        session["next_seq"] = seq + 1
        _write_json(_session_path(root), session)
        return point


def _load_points(root: Optional[Path] = None) -> List[Dict[str, Any]]:
    path = _points_path(root)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception:
            continue
        if isinstance(item, dict) and int(item.get("seq") or 0) > 0:
            rows.append(item)
    rows.sort(key=lambda item: int(item.get("seq") or 0))
    return rows


def acked_seq(*, root: Optional[Path] = None) -> int:
    with _lock:
        ack = _read_json(_ack_path(root))
        try:
            return max(0, int(ack.get("acked_seq") or 0))
        except (TypeError, ValueError):
            return 0


def mark_acked(seq: int, *, job_id: int = 0, root: Optional[Path] = None) -> int:
    value = max(0, int(seq or 0))
    with _lock:
        ack = _read_json(_ack_path(root))
        prev = 0
        try:
            prev = int(ack.get("acked_seq") or 0)
        except (TypeError, ValueError):
            prev = 0
        ack["acked_seq"] = max(prev, value)
        if job_id:
            ack["job_id"] = int(job_id)
        _write_json(_ack_path(root), ack)
        return int(ack["acked_seq"])


def unacked_points(*, limit: int = 40, root: Optional[Path] = None) -> List[Dict[str, Any]]:
    with _lock:
        acked = 0
        try:
            acked = int(_read_json(_ack_path(root)).get("acked_seq") or 0)
        except (TypeError, ValueError):
            acked = 0
        rows = [row for row in _load_points(root) if int(row.get("seq") or 0) > acked]
        if limit > 0:
            rows = rows[: int(limit)]
        return rows


def leftover_job_ids(*, root: Optional[Path] = None) -> List[int]:
    folder = curve_dir(root)
    ids = []
    for child in folder.glob("job_*"):
        if not child.is_dir():
            continue
        try:
            ids.append(int(child.name.split("_", 1)[1]))
        except (TypeError, ValueError, IndexError):
            continue
    return ids


def job_root(job_id: int, *, root: Optional[Path] = None) -> Path:
    return curve_dir(root) / ("job_%d" % int(job_id))


def current_job_id(*, root: Optional[Path] = None) -> int:
    with _lock:
        try:
            return int(_read_json(_session_path(root)).get("job_id") or 0)
        except (TypeError, ValueError):
            return 0
