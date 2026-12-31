# -*- coding: utf-8 -*-
"""TCP 握手成功但没有 Modbus 应答时，不能算设备已连接。"""
from __future__ import annotations

import socket
import threading

from modbus_visa import ModbusVISA


def _serve(handler):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def _run():
        try:
            conn, _addr = srv.accept()
        except OSError:
            return
        try:
            handler(conn)
        finally:
            try:
                conn.close()
            except OSError:
                pass
            srv.close()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return port, thread


def _connect(port: int) -> ModbusVISA:
    client = ModbusVISA("127.0.0.1", port=port, use_plain_socket=True)
    client.connect(timeout=800, quiet=True)
    return client


def test_tcp_only_is_not_connected():
    def handler(conn):
        conn.settimeout(1.0)
        try:
            conn.recv(64)
        except OSError:
            pass
        # 只接受 TCP，不回 Modbus

    port, _thread = _serve(handler)
    client = _connect(port)
    try:
        assert client.is_connected() is False
    finally:
        client.disconnect(quiet=True)


def test_modbus_read_reply_is_connected():
    def handler(conn):
        conn.settimeout(1.0)
        req = conn.recv(64)
        assert req[:8] == bytes.fromhex("0000000000060103")
        # MBAP + unit + FC03 + byte count + 2 data bytes
        conn.sendall(bytes.fromhex("0000000000050103020001"))

    port, _thread = _serve(handler)
    client = _connect(port)
    try:
        assert client.is_connected() is True
    finally:
        client.disconnect(quiet=True)


def test_modbus_exception_reply_still_means_device_answered():
    def handler(conn):
        conn.settimeout(1.0)
        conn.recv(64)
        conn.sendall(bytes.fromhex("000000000003018302"))

    port, _thread = _serve(handler)
    client = _connect(port)
    try:
        assert client.is_connected() is True
    finally:
        client.disconnect(quiet=True)


def test_garbage_reply_is_not_connected():
    def handler(conn):
        conn.settimeout(1.0)
        conn.recv(64)
        conn.sendall(b"not-modbus")

    port, _thread = _serve(handler)
    client = _connect(port)
    try:
        assert client.is_connected() is False
    finally:
        client.disconnect(quiet=True)
