# -*- coding: utf-8 -*-
"""闪变截图：默认存工控机，选 USB 才发 IMAGE:EXEC。"""
from __future__ import annotations

from utils.wt_screen_image import (
    CMD_SAVE_LOCAL,
    CMD_SAVE_USB,
    _query_bytes,
    flicker_screen_save_command,
    flicker_screen_save_command_from_ui,
)


class _Combo:
    def __init__(self, text: str) -> None:
        self._text = text

    def currentText(self) -> str:
        return self._text


def test_default_and_blank_save_on_pc():
    assert flicker_screen_save_command("", "保存图片") == CMD_SAVE_LOCAL
    assert flicker_screen_save_command("保存至本地", "保存图片") == CMD_SAVE_LOCAL


def test_usb_sends_instrument_exec():
    assert flicker_screen_save_command("保存至USB", "保存图片") == CMD_SAVE_USB


def test_usb_then_local_still_saves_pc_copy(tmp_path, monkeypatch):
    """选 USB 时仍拉本机图，供 IOT 上传。"""
    from utils import wt_screen_image as mod

    class _Ctrl:
        handle = object()

    writes = []

    class _H:
        def write(self, cmd):
            writes.append(cmd)

    ctrl = _Ctrl()
    ctrl.handle = _H()
    local = tmp_path / "wt_screen_usb.png"
    monkeypatch.setattr(mod, "save_wt_screen", lambda c, p="": (True, f"已保存截图: {p or local}"))
    monkeypatch.setattr(mod.time, "sleep", lambda *_a, **_k: None)
    ok, msg, path = mod.save_usb_then_local_for_iot(ctrl, str(local))
    assert ok is True
    assert writes == ["IMAGE:EXEC"]
    assert path == str(local)
    assert "U 盘" in msg or "IOT" in msg


def test_either_combo_can_skip_save():
    assert flicker_screen_save_command("保存至本地", "不保存图片") == ""
    assert flicker_screen_save_command("不保存图片", "保存图片") == ""
    assert flicker_screen_save_command("保存至USB", "不保存图片") == ""


class _Handle:
    """query_binary_values 会访问无效内存。读图必须走 read_raw，并在读完后恢复结束符。"""

    def __init__(self) -> None:
        self.timeout = 1000
        self.read_termination = "\n"
        self.chunk_size = 20
        self.binary_calls = 0
        self._reads = 0

    def query_binary_values(self, *_args, **_kwargs):
        self.binary_calls += 1
        raise OSError("exception: access violation reading 0x000000074346B0000")

    def write(self, _cmd: str) -> None:
        return None

    def read_raw(self, _size=None) -> bytes:
        self._reads += 1
        if self._reads == 1:
            raise TimeoutError("timeout")
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        return b"#240" + png


def test_screen_read_skips_binary_values_that_crash():
    handle = _Handle()
    raw = _query_bytes(handle, "IMAGE:SEND?")
    assert handle.binary_calls == 0
    assert b"\x89PNG" in raw
    assert handle.read_termination == "\n"
    assert handle.chunk_size == 20


def test_split_png_is_not_saved_until_iend():
    """第一包只有 PNG 文件头时不能停，否则存下来的是半截画面。"""
    import struct
    import zlib

    def chunk(tag: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(tag + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", crc)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IEND", b"")
    )
    handle = _SplitHandle([png[:12], png[12:]])
    raw = _query_bytes(handle, "IMAGE:SEND?")
    assert raw == png
    assert handle.binary_calls == 0
    assert handle.read_termination == "\n"


def test_split_ieee_block_waits_for_declared_length():
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    block = b"#240" + png
    handle = _SplitHandle([block[:8], block[8:]])
    raw = _query_bytes(handle, "IMAGE:SEND?")
    assert raw == block
    assert handle.binary_calls == 0


class _SplitHandle(_Handle):
    def __init__(self, parts: list) -> None:
        super().__init__()
        self._parts = list(parts)

    def read_raw(self, _size=None) -> bytes:
        self._reads += 1
        if self._reads == 1:
            raise TimeoutError("timeout")
        if not self._parts:
            return b""
        return self._parts.pop(0)


def test_ivi_visa_reads_screen_in_small_pieces():
    """新工控机的 IVI 一次读整图会 access violation。32KB 以内要能把整幅拼回来。"""
    body = b"\x89PNG\r\n\x1a\n" + b"\x11" * 40000
    block = b"#5" + b"40008" + body
    handle = _IviHandle(block)
    raw = _query_bytes(handle, "IMAGE:SEND?")
    assert raw == block
    assert handle.asked
    assert max(handle.asked) <= 32 * 1024
    assert handle.binary_calls == 0


def test_small_reads_still_open_as_image():
    import struct
    import zlib

    from utils.screen_capture import load_usable_bytes

    def chunk(tag: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(tag + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", crc)

    raw_rows = bytearray()
    for y in range(8):
        raw_rows.append(0)
        for x in range(8):
            raw_rows.extend(b"\xff\x00\x00" if (x + y) % 2 else b"\x00\x00\xff")
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw_rows)))
        + chunk(b"IEND", b"")
    )
    block = ("#%d" % len(str(len(png)))).encode() + str(len(png)).encode() + png
    raw = _query_bytes(_IviHandle(block, piece=16), "IMAGE:SEND?")
    img, msg = load_usable_bytes(raw)
    assert img is not None, msg
    assert img.size == (8, 8)


class _IviHandle(_Handle):
    """一次要超过 32KB 就复现这台工控机的 access violation。"""

    def __init__(self, payload: bytes, piece: int = 0) -> None:
        super().__init__()
        self.payload = payload
        self.offset = 0
        self.asked: list = []
        self.piece = piece

    def read_raw(self, size=None) -> bytes:
        self._reads += 1
        if self._reads == 1:
            raise TimeoutError("timeout")
        if size is None or int(size) > 32 * 1024:
            raise OSError("exception: access violation reading 0x0000001A87BC0000")
        self.asked.append(int(size))
        if self.offset >= len(self.payload):
            return b""
        step = self.piece or int(size)
        take = min(step, int(size), len(self.payload) - self.offset)
        part = self.payload[self.offset : self.offset + take]
        self.offset += take
        return part


def test_ui_reads_both_combos():
    ui = type("Ui", (), {})()
    ui.comboBox_S4_WT3000_2 = _Combo("保存图片")
    ui.comboBox_S4_WT3000_3 = _Combo("保存至USB")
    assert flicker_screen_save_command_from_ui(ui) == CMD_SAVE_USB
    ui.comboBox_S4_WT3000_3 = _Combo("保存至本地")
    assert flicker_screen_save_command_from_ui(ui) == CMD_SAVE_LOCAL
