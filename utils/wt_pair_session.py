# -*- coding: utf-8 -*-
"""两台功率计同时采数，拼成一个 CSV。不发送主从命令。"""
from __future__ import annotations

import time
from typing import Any, Mapping, Optional

from devices.wt_data_collector import WtScpiCollector
from utils.wt_acquire_mode import resolve_csv_path
from utils.wt_pair_efficiency import (
    auto_range_commands,
    build_paired_table,
    integration_start_commands,
    integration_stop_commands,
    write_meter_commands,
    write_paired_csv,
)

_last_csv = ""
_last_error = ""


def last_csv() -> str:
    return _last_csv


def last_error() -> str:
    return _last_error


def _side(config: Mapping, role: str) -> dict:
    pair = config.get("wt_pair") if isinstance(config, Mapping) else None
    if not isinstance(pair, dict):
        return {}
    side = pair.get(role)
    return side if isinstance(side, dict) else {}


def _connected(controller) -> bool:
    return controller is not None and bool(getattr(controller, "connected", False))


def run_pair_blocking(
    config: Mapping,
    *,
    ac_controller,
    dc_controller,
    file_index: int = 0,
    stop_event_check=None,
    async_stop_check=None,
    on_stopped=None,
    logger=None,
) -> bool:
    """两台都 prepare 后一起采，停表后左右拼表并写入 Eta。"""
    global _last_csv, _last_error
    _last_csv = ""
    _last_error = ""
    if not _connected(ac_controller) or not _connected(dc_controller):
        _last_error = "转换效率需要两台功率计都已连接"
        return False

    pair = config.get("wt_pair") if isinstance(config, Mapping) else None
    if not isinstance(pair, dict):
        _last_error = "缺少两台功率计配置"
        return False
    rate = str(pair.get("rate") or "250ms")
    ac_side = _side(config, "ac")
    dc_side = _side(config, "dc")
    ac_items = list(ac_side.get("items") or [])
    dc_items = list(dc_side.get("items") or [])
    if not ac_items or not dc_items:
        _last_error = "交流或直流测量项为空"
        return False

    csv_path = resolve_csv_path(config, file_index)
    ac = WtScpiCollector(ac_controller, logger)
    dc = WtScpiCollector(dc_controller, logger)
    ac.start()
    dc.start()
    integ_started = False
    try:
        arm_warnings = []
        ac_ok, ac_got, ac_warn = ac.prepare(items=ac_items, rate_text=rate, save_path="")
        dc_ok, dc_got, dc_warn = dc.prepare(items=dc_items, rate_text=rate, save_path="")
        if not ac_ok or not dc_ok:
            _last_error = ac.last_error() or dc.last_error() or "两台功率计准备失败"
            return False
        ac_items = list(ac_got or [])
        dc_items = list(dc_got or [])
        if not ac_items or not dc_items:
            _last_error = "仪器没有接受测量项"
            return False
        arm_warnings.extend(
            write_meter_commands(
                ac_controller, auto_range_commands(ac_side.get("model"), ac_items)
            )
        )
        arm_warnings.extend(
            write_meter_commands(
                dc_controller, auto_range_commands(dc_side.get("model"), dc_items)
            )
        )
        if arm_warnings or ac_warn or dc_warn:
            print("[wt_pair] warnings arm=%s ac=%s dc=%s" % (arm_warnings, ac_warn, dc_warn))
        integ_warnings = []
        integ_warnings.extend(
            write_meter_commands(ac_controller, integration_start_commands())
        )
        integ_warnings.extend(
            write_meter_commands(dc_controller, integration_start_commands())
        )
        if integ_warnings:
            _last_error = "积分未能开始：" + "；".join(integ_warnings)
            return False
        integ_started = True
        if not ac.start_gathering() or not dc.start_gathering():
            _last_error = ac.last_error() or dc.last_error() or "两台功率计未能开始采集"
            return False

        deadline = time.time() + _stop_seconds(config)
        while True:
            if callable(stop_event_check) and stop_event_check():
                break
            if callable(async_stop_check) and async_stop_check():
                break
            if time.time() >= deadline:
                break
            time.sleep(0.05)
        ac.stop_gathering()
        dc.stop_gathering()
        if callable(on_stopped):
            try:
                on_stopped()
            except Exception as exc:
                print("[wt_pair] on_stopped failed: %s" % exc)

        ac_rows = ac.get_rows()
        dc_rows = dc.get_rows()
        header, table, eta = build_paired_table(
            ac_rows,
            dc_rows,
            int(ac_side.get("elements") or len(ac_items)),
            int(dc_side.get("elements") or len(dc_items)),
            ac_items=ac_items,
            dc_items=dc_items,
        )
        if len(table) < 2 or not csv_path:
            _last_error = "两台功率计采点不足，未生成 CSV"
            return False
        _last_csv = write_paired_csv(csv_path, header, table)
        print("[wt_pair] rows=%d eta=%s csv=%s" % (len(table), eta, _last_csv))
        return True
    finally:
        if integ_started:
            write_meter_commands(ac_controller, integration_stop_commands())
            write_meter_commands(dc_controller, integration_stop_commands())
        try:
            ac.stop()
            dc.stop()
        except Exception:
            pass


def _stop_seconds(config: Mapping) -> float:
    raw = str(config.get("textEdit_StopTime") or "").strip()
    if not raw:
        return 1.0
    parts = raw.replace("：", ":").split(":")
    try:
        nums = [int(float(p)) for p in parts]
    except ValueError:
        return 1.0
    while len(nums) < 3:
        nums.insert(0, 0)
    hours, minutes, seconds = nums[-3], nums[-2], nums[-1]
    return max(0.5, hours * 3600 + minutes * 60 + seconds)
