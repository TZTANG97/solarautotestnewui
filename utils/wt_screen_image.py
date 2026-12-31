# -*- coding: utf-8 -*-
"""把功率分析仪当前画面读回工控机。

只发 IMAGE:EXEC 时，图留在仪器存储上；路径没配好就是空文件。
这里改问 :IMAGE:SEND?，空图不保存。
"""
from __future__ import annotations

import os
import time
from typing import Any, Optional, Tuple

from utils.screen_capture import load_usable_bytes, save_usable_image
from utils.wt_save_path import ensure_wt_save_dir

_SEND_QUERIES = (":IMAGE:SEND?", "IMAGE:SEND?")
_FORMAT_CMDS = (":IMAGE:FORMAT PNG", ":IMAGE:FORMAT BMP")
_MAX_IMAGE = 16 * 1024 * 1024
# 这台工控机是 IVI VISA。query_binary_values 按整图长度一次 viRead，画面一大就 access violation。
# 旧工控机能一次读完，所以 10 月 30 日之后试过是好的。这里每次最多要 32KB，再按块头长度拼回整图。
_READ_CHUNK = 32 * 1024
_HEADER_PEEK = 64

SAVE_TO_LOCAL = "保存至本地"
SAVE_TO_USB = "保存至USB"
SAVE_NONE = "不保存图片"
CMD_SAVE_LOCAL = "IMAGE:SAVE:LOCAL"
CMD_SAVE_USB = "IMAGE:EXEC"


def flicker_screen_save_command(save_where: str = "", save_enabled: str = "保存图片") -> str:
    """闪变判定步的截图命令。

    保存至本地：工控机用 IMAGE:SEND? 把画面存到本机。
    保存至USB：发 IMAGE:EXEC 写仪器 U 盘；执行层还会再拉一份到工控机供 IOT 上传。
    不保存图片：返回空，调用方不要入队。
    未识别的位置按保存至本地。
    """
    enabled = str(save_enabled or "").strip()
    where = str(save_where or "").strip()
    if enabled == SAVE_NONE or where == SAVE_NONE:
        return ""
    if where == SAVE_TO_USB:
        return CMD_SAVE_USB
    return CMD_SAVE_LOCAL


def next_wt_screen_path(folder: str = "") -> str:
    """生成本机截图路径。带毫秒，同秒连拍三张也不会互相覆盖。"""
    dest_dir = (folder or "").strip() or ensure_wt_save_dir()
    now = time.time()
    stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(now))
    millis = int((now % 1) * 1000)
    base = f"wt_screen_{stamp}_{millis:03d}"
    path = os.path.join(dest_dir, base + ".png")
    seq = 1
    while os.path.exists(path):
        path = os.path.join(dest_dir, f"{base}_{seq}.png")
        seq += 1
    return path


def flicker_screen_save_command_from_ui(ui: Any) -> str:
    """读闪变对话框「是否保存图片 / 图片保存位置」。缺控件时按保存至本地。"""
    enabled = "保存图片"
    where = SAVE_TO_LOCAL
    try:
        box_enable = getattr(ui, "comboBox_S4_WT3000_2", None)
        if box_enable is not None and hasattr(box_enable, "currentText"):
            enabled = str(box_enable.currentText() or enabled)
        box_where = getattr(ui, "comboBox_S4_WT3000_3", None)
        if box_where is not None and hasattr(box_where, "currentText"):
            where = str(box_where.currentText() or where)
    except Exception:
        return CMD_SAVE_LOCAL
    return flicker_screen_save_command(where, enabled)


def save_wt_screen(ctrl: Any, save_path: str = "") -> Tuple[bool, str]:
    handle = getattr(ctrl, "handle", None) if ctrl is not None else None
    if handle is None:
        return False, "WT 未连接，无法截屏"
    path = (save_path or "").strip()
    if not path:
        path = next_wt_screen_path()
    raw, err = _read_screen_bytes(handle)
    if raw is None:
        return False, err or "没有读到画面数据"
    img, msg = load_usable_bytes(raw)
    if img is None:
        return False, msg
    return save_usable_image(img, path)


def save_usb_then_local_for_iot(ctrl: Any, save_path: str = "") -> Tuple[bool, str, str]:
    """先 IMAGE:EXEC 写 U 盘，再拉画面到工控机。

    返回 (local_ok, message, local_path)。U 盘失败不阻断本机存图。
    """
    usb_msg = ""
    handle = getattr(ctrl, "handle", None) if ctrl is not None else None
    if handle is None:
        return False, "WT 未连接，无法截屏", ""
    try:
        handle.write("IMAGE:EXEC")
        usb_msg = "已发给功率分析仪，保存到仪器 U 盘"
    except Exception as exc:
        usb_msg = f"U 盘保存失败: {exc}"
    # IMAGE:EXEC 后稍等再 SEND，避免仪器忙
    time.sleep(0.8)
    path = (save_path or "").strip()
    if not path:
        path = next_wt_screen_path()
    ok, msg = save_wt_screen(ctrl, path)
    if ok:
        combined = f"{usb_msg}；本机已存供 IOT: {path}"
        return True, combined, path
    return False, f"{usb_msg}；本机未保存: {msg}", ""


def _read_screen_bytes(handle: Any) -> Tuple[Optional[bytes], str]:
    old_timeout = getattr(handle, "timeout", None)
    try:
        if old_timeout is not None:
            handle.timeout = max(int(old_timeout or 0), 20000)
    except Exception:
        old_timeout = None
    last = "IMAGE:SEND? 无应答"
    try:
        # 刚切完闪变画面时仪器还在刷新，先等一下再要图。
        time.sleep(0.6)
        for attempt in (1, 2):
            for fmt in _FORMAT_CMDS:
                try:
                    handle.write(fmt)
                except Exception:
                    continue
                for query in _SEND_QUERIES:
                    try:
                        raw = _query_bytes(handle, query)
                    except Exception as exc:
                        last = str(exc)
                        continue
                    if raw:
                        return raw, ""
                    last = "IMAGE:SEND? 返回空"
            if attempt == 1:
                time.sleep(0.8)
        return None, last
    finally:
        if old_timeout is not None:
            try:
                handle.timeout = old_timeout
            except Exception:
                pass


def _query_bytes(handle: Any, query: str) -> bytes:
    """读整幅画面。两台工控机都走这条，不再调用 query_binary_values。"""
    if hasattr(handle, "write") and hasattr(handle, "read_raw"):
        return _read_raw_block(handle, query)
    if hasattr(handle, "query"):
        text = handle.query(query)
        if isinstance(text, bytes):
            return text
        return str(text or "").encode("latin1", errors="ignore")
    raise RuntimeError("WT 会话不能读二进制画面")


def _read_piece(handle: Any, size: int) -> bytes:
    """一次只向 VISA 要这么多字节。不传长度时，有的 IVI 会按整图去读然后崩溃。"""
    size = max(1, min(int(size), _READ_CHUNK))
    try:
        chunk = handle.read_raw(size)
    except TypeError:
        chunk = handle.read_raw()
    return bytes(chunk or b"")


def _read_raw_block(handle: Any, query: str) -> bytes:
    old_term = getattr(handle, "read_termination", None)
    old_chunk = getattr(handle, "chunk_size", None)
    try:
        # 结束符留着的话，PNG 里的换行会被当成收完，后面的长度就被读坏。
        if hasattr(handle, "read_termination"):
            handle.read_termination = None
        if hasattr(handle, "chunk_size"):
            handle.chunk_size = _READ_CHUNK
        _drain_pending(handle)
        handle.write(query)
        data = bytearray()
        # 先看块头，后面只补声明还缺的字节，避免最后一包空等到超时。
        for _ in range(600):
            pending = _bytes_still_needed(data)
            if pending == 0 or len(data) >= _MAX_IMAGE:
                break
            if not data:
                want = _HEADER_PEEK
            elif pending is None:
                want = _READ_CHUNK
            else:
                want = pending
            try:
                chunk = _read_piece(handle, want)
            except Exception:
                if data:
                    break
                raise
            if not chunk:
                break
            data.extend(chunk)
            if len(data) >= _HEADER_PEEK:
                try:
                    handle.timeout = 1000
                except Exception:
                    pass
        return bytes(data)
    finally:
        if hasattr(handle, "read_termination"):
            try:
                handle.read_termination = old_term
            except Exception:
                pass
        if old_chunk is not None and hasattr(handle, "chunk_size"):
            try:
                handle.chunk_size = old_chunk
            except Exception:
                pass


def _drain_pending(handle: Any) -> None:
    old = getattr(handle, "timeout", None)
    try:
        if old is not None:
            handle.timeout = 200
        if hasattr(handle, "read_raw"):
            _read_piece(handle, 256)
    except Exception:
        pass
    finally:
        if old is not None:
            try:
                handle.timeout = old
            except Exception:
                pass


def _bytes_still_needed(data: bytes) -> Optional[int]:
    """还缺多少字节。0 表示已经是完整图；None 表示还看不出长度。"""
    raw = bytes(data or b"").lstrip(b"\r\n\x00")
    if not raw:
        return None
    ready = _ieee_block_ready(raw)
    if ready is True:
        return 0
    if ready is False:
        ndigits = raw[1] - ord("0")
        if 1 <= ndigits <= 9 and len(raw) >= 2 + ndigits:
            digits = raw[2 : 2 + ndigits]
            if digits.isdigit():
                nbytes = int(digits)
                if 0 < nbytes <= _MAX_IMAGE:
                    return max(0, 2 + ndigits + nbytes - len(raw))
        return None
    if _image_complete(raw):
        return 0
    return None


def _ieee_block_ready(raw: bytes) -> Optional[bool]:
    """True 收齐，False 认得出块头但正文还没到，None 不是块头。"""
    if not raw.startswith(b"#") or len(raw) < 2:
        return None
    ndigits = raw[1] - ord("0")
    if ndigits < 1 or ndigits > 9:
        return None
    if len(raw) < 2 + ndigits:
        return False
    digits = raw[2 : 2 + ndigits]
    if not digits.isdigit():
        return None
    nbytes = int(digits)
    if nbytes <= 0 or nbytes > _MAX_IMAGE:
        return None
    return len(raw) >= 2 + ndigits + nbytes


def _image_complete(raw: bytes) -> bool:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        pos = 8
        while pos + 8 <= len(raw):
            length = int.from_bytes(raw[pos : pos + 4], "big")
            if length < 0 or length > _MAX_IMAGE:
                return False
            kind = raw[pos + 4 : pos + 8]
            nxt = pos + 12 + length
            if nxt > len(raw):
                return False
            if kind == b"IEND":
                return True
            pos = nxt
        return False
    if raw.startswith(b"BM") and len(raw) >= 6:
        size = int.from_bytes(raw[2:6], "little")
        return 32 <= size <= _MAX_IMAGE and len(raw) >= size
    if raw.startswith(b"\xff\xd8\xff"):
        return len(raw) > 4 and raw.endswith(b"\xff\xd9")
    return False
