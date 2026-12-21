# -*- coding: utf-8 -*-
"""设备地址：手填的 IP:端口不要在刷新下拉时被扫到的另一台盖掉。"""
from __future__ import annotations

from typing import Iterable, List, Tuple


def endpoint_host_port(addr: str) -> Tuple[str, str]:
    """收成 (host, port)。

    纯 IPv4 按 Modbus 默认 502。TCPIP0::host::INSTR 没有数字端口，不能当成 502，
    否则致茂的 SCPI 会话会被看成已经连上蓝电。
    """
    text = str(addr or "").strip()
    if not text:
        return "", ""
    upper = text.upper()
    if upper.startswith("TCPIP"):
        parts = text.split("::")
        host = parts[1].strip() if len(parts) > 1 else ""
        port = ""
        if len(parts) > 2 and str(parts[2]).isdigit():
            port = str(parts[2])
        return host, port
    if ":" in text:
        host, port = text.rsplit(":", 1)
        host = host.strip()
        port = port.strip()
        if port.isdigit():
            return host, port
        return text, ""
    return text, "502"


def _ipv4(host: str) -> bool:
    parts = str(host or "").split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        if not part.isdigit():
            return False
        number = int(part)
        if number < 0 or number > 255:
            return False
    return True


def same_endpoint(left: str, right: str) -> bool:
    a = endpoint_host_port(left)
    b = endpoint_host_port(right)
    if not a[0] or not b[0] or a[0] != b[0]:
        return False
    # 一边没有端口（VISA INSTR）一边是 502，不是同一个会话。
    return a[1] == b[1]


def keep_manual_tcp(resources: Iterable[str], previous: str) -> List[str]:
    """VISA 扫描列表里没有手填的 Modbus IP 时，仍保留这一条，避免刷新后落到另一台。"""
    ordered = [str(item) for item in resources if str(item or "").strip()]
    prev = str(previous or "").strip()
    if not prev or prev in ordered:
        return ordered
    host, _port = endpoint_host_port(prev)
    if not _ipv4(host):
        return ordered
    # 保留原字符串。改成 host:502 后，下拉按原文查找会落到「请选择设备」。
    if prev not in ordered:
        ordered.append(prev)
    return ordered
