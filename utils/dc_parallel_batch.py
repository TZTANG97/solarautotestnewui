# -*- coding: utf-8 -*-
"""多路直流同时写。每一路自己的连接上仍按顺序写，路与路之间并行。

停留、交流、功率计不进这批。同一路不会边写边读：这一路的命令在自己的线程里排完。
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional, Sequence, Tuple

from utils.dc_channels import parse_dc_token

# (通道, [(在本批里的序号, 命令), ...])
ChannelGroup = Tuple[int, List[Tuple[int, str]]]
WriteResult = Tuple[int, int, str, bool, str]


def bare_dc_write(row) -> int:
    """没有自带等待的直流 write 返回路号，其余返回 0。"""
    if not isinstance(row, (list, tuple)) or len(row) < 3:
        return 0
    channel = parse_dc_token(row[0])
    if channel <= 0:
        return 0
    if str(row[1] or "").strip().lower() != "write":
        return 0
    if not str(row[2] or "").strip():
        return 0
    for index in (8, 9):
        if index < len(row) and str(row[index] or "").strip():
            return 0
    return channel


def take_parallel_dc_writes(rows: Sequence) -> Optional[Tuple[List[ChannelGroup], int]]:
    """从队头取出连续的直流写。不足两路时返回 None，调用方仍逐条写。"""
    taken: List[Tuple[int, int, str]] = []
    for offset, row in enumerate(rows):
        channel = bare_dc_write(row)
        if channel <= 0:
            break
        taken.append((offset, channel, str(row[2]).strip()))
    order: List[int] = []
    grouped: dict = {}
    for offset, channel, command in taken:
        if channel not in grouped:
            order.append(channel)
            grouped[channel] = []
        grouped[channel].append((offset, command))
    if len(order) < 2:
        return None
    return [(channel, grouped[channel]) for channel in order], len(taken)


def run_dc_write_groups(
    groups: Sequence[ChannelGroup],
    write_one: Callable[[int, str], bool],
    stopped: Optional[Callable[[], bool]] = None,
) -> List[WriteResult]:
    """每路一个线程，路内按原顺序写。返回按原序号排好的结果。"""
    total = 0
    for _channel, items in groups:
        total += len(items)
    results: List[Optional[WriteResult]] = [None] * total

    def _work(channel: int, items: Sequence[Tuple[int, str]]) -> List[WriteResult]:
        out: List[WriteResult] = []
        commands = list(items)
        for index, (offset, command) in enumerate(commands):
            if stopped is not None and stopped():
                for later_offset, later_command in commands[index:]:
                    out.append((later_offset, channel, later_command, False, "结束"))
                break
            try:
                ok = bool(write_one(channel, command))
            except Exception as exc:
                out.append((offset, channel, command, False, str(exc)))
                for later_offset, later_command in commands[index + 1 :]:
                    out.append((later_offset, channel, later_command, False, "未写"))
                break
            out.append((offset, channel, command, ok, "" if ok else "写失败"))
            if not ok:
                for later_offset, later_command in commands[index + 1 :]:
                    out.append((later_offset, channel, later_command, False, "未写"))
                break
        return out

    workers = max(1, len(groups))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_work, channel, items) for channel, items in groups]
        for future in futures:
            for item in future.result():
                results[item[0]] = item
    return [item for item in results if item is not None]


def recover_channel_order(
    results: Sequence[WriteResult],
    retry_one: Callable[[int, str], bool],
    stopped: Optional[Callable[[], bool]] = None,
) -> List[WriteResult]:
    """某一路没写成功时，先补这一条，再按原顺序写后面还没发出的命令。

    补写仍然失败就停在这一路，不能把后面的曲线先发出去。别的路不受影响。
    """
    blocked = set()
    recovered: List[WriteResult] = []
    for offset, channel, command, ok, error in results:
        if error == "结束" or (stopped is not None and stopped() and not ok):
            blocked.add(channel)
            recovered.append((offset, channel, command, False, "结束"))
            continue
        if channel in blocked:
            recovered.append((offset, channel, command, False, "未写"))
            continue
        if ok:
            recovered.append((offset, channel, command, True, ""))
            continue
        try:
            ok = bool(retry_one(channel, command))
            error = "" if ok else (error or "写失败")
        except Exception as exc:
            ok = False
            error = str(exc)
        if not ok:
            blocked.add(channel)
        recovered.append((offset, channel, command, ok, "" if ok else error))
    return recovered
