# -*- coding: utf-8 -*-
"""多路直流写：不足两路仍逐条；两路以上并行，同一路内部保持顺序。"""
from __future__ import annotations

import threading
import time

from utils.dc_parallel_batch import (
    recover_channel_order,
    run_dc_write_groups,
    take_parallel_dc_writes,
)


def _write(device, command):
    row = [""] * 10
    row[0] = device
    row[1] = "write"
    row[2] = command
    return row


def test_single_channel_stays_serial():
    rows = [_write("DC1", "SYST:MODE SAS"), _write("DC1", "BLUESIGHT:STC 1 500 0.8")]
    assert take_parallel_dc_writes(rows) is None


def test_batch_stops_before_wait_and_keeps_channel_order():
    rows = [
        _write("DC1", "MODE1"),
        _write("DC1", "STC1"),
        _write("DC2", "MODE2"),
        _write("DC2", "STC2"),
        _write("AC", "OUTP ON"),
    ]
    rows[3][8] = ""
    wait = _write("DC3", "LATE")
    wait[8] = "1500"
    rows.insert(4, wait)
    grouped, count = take_parallel_dc_writes(rows)
    assert count == 4
    assert grouped[0] == (1, [(0, "MODE1"), (1, "STC1")])
    assert grouped[1] == (2, [(2, "MODE2"), (3, "STC2")])


def test_channels_overlap_and_one_channel_stays_ordered():
    lock = threading.Lock()
    current = {}
    order = []

    def write_one(channel, command):
        with lock:
            current[channel] = current.get(channel, 0) + 1
            assert current[channel] == 1
        time.sleep(0.05)
        with lock:
            current[channel] -= 1
            order.append((channel, command))
        return True

    groups = [
        (1, [(0, "A"), (1, "B")]),
        (2, [(2, "C"), (3, "D")]),
    ]
    started = time.perf_counter()
    results = run_dc_write_groups(groups, write_one)
    elapsed = time.perf_counter() - started
    assert [item[0] for item in results] == [0, 1, 2, 3]
    assert all(item[3] for item in results)
    assert order.index((1, "A")) < order.index((1, "B"))
    assert order.index((2, "C")) < order.index((2, "D"))
    # 两路各两条若排队要 0.2s。并行应接近 0.1s。
    assert elapsed < 0.18


def test_failed_command_does_not_send_the_next_one_on_that_channel():
    calls = []

    def write_one(channel, command):
        calls.append((channel, command))
        return not (channel == 1 and command == "MODE")

    groups = [
        (1, [(0, "MODE"), (1, "STC")]),
        (2, [(2, "MODE2"), (3, "STC2")]),
    ]
    results = run_dc_write_groups(groups, write_one)
    assert (1, "STC") not in calls
    assert (2, "MODE2") in calls and (2, "STC2") in calls
    channel_one = [item for item in results if item[1] == 1]
    assert [item[4] for item in channel_one] == ["写失败", "未写"]

    retried = []

    def retry_one(channel, command):
        retried.append((channel, command))
        return channel != 1 or command != "MODE"

    stopped = recover_channel_order(results, retry_one)
    assert retried == [(1, "MODE")]
    assert stopped[1][2:] == ("STC", False, "未写")

    retried.clear()

    def retry_ok(channel, command):
        retried.append((channel, command))
        return True

    recovered = recover_channel_order(results, retry_ok)
    assert retried == [(1, "MODE"), (1, "STC")]
    assert all(item[3] for item in recovered)
