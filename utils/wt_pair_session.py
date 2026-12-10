# -*- coding: utf-8 -*-
"""功率计采数后拼成一个 CSV。不发送主从命令。

每台自己一条连接。交流和直流按元件分，同一台可以两种都接。
只接了一台时只读这一台，不另开一条空连接。"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Mapping, Optional, TypeVar

from devices.wt_data_collector import WtScpiCollector
from utils.wt_acquire_mode import resolve_csv_path
from utils.wt_pair_efficiency import (
    auto_range_commands,
    build_paired_table,
    build_wired_table,
    integration_start_commands,
    integration_stop_commands,
    pair_connection_problems,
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


_T = TypeVar("_T")


def run_side_by_side(left: Callable[[], _T], right: Callable[[], _T]) -> tuple:
    """两台各用自己的连接同时做。同一台内部仍由调用方按顺序写。"""
    with ThreadPoolExecutor(max_workers=2) as pool:
        left_done = pool.submit(left)
        right_done = pool.submit(right)
        return left_done.result(), right_done.result()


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
    pair = config.get("wt_pair") if isinstance(config, Mapping) else None
    if not isinstance(pair, dict):
        _last_error = "缺少功率计配置"
        return False
    by_slot = {"wt1": ac_controller, "wt2": dc_controller}
    if isinstance(pair.get("meters"), list):
        return _run_wired_blocking(
            config,
            pair,
            by_slot,
            file_index=file_index,
            stop_event_check=stop_event_check,
            async_stop_check=async_stop_check,
            on_stopped=on_stopped,
            logger=logger,
        )
    problem = pair_connection_problems(pair, by_slot)
    if problem:
        _last_error = problem
        return False
    ac_slot = str(_side(config, "ac").get("slot") or "wt1")
    dc_slot = str(_side(config, "dc").get("slot") or "wt2")
    ac_controller = by_slot.get(ac_slot)
    dc_controller = by_slot.get(dc_slot)
    if not _connected(ac_controller) or not _connected(dc_controller):
        _last_error = "选中的交流侧或直流侧还没连接"
        return False
    ac_side = _side(config, "ac")
    dc_side = _side(config, "dc")
    ac_items = list(ac_side.get("items") or [])
    dc_items = list(dc_side.get("items") or [])
    if not ac_items or not dc_items:
        _last_error = "交流或直流测量项为空"
        return False
    ac_rate = str(ac_side.get("rate") or "").strip()
    dc_rate = str(dc_side.get("rate") or "").strip()
    if not ac_rate or not dc_rate:
        _last_error = "请在交流和直流的测量项目页各自选择更新率"
        return False

    csv_path = resolve_csv_path(config, file_index)
    ac = WtScpiCollector(ac_controller, logger)
    dc = WtScpiCollector(dc_controller, logger)
    ac.start()
    dc.start()
    ac_integrated = False
    dc_integrated = False
    try:
        arm_warnings = []
        (ac_ok, ac_got, ac_warn), (dc_ok, dc_got, dc_warn) = run_side_by_side(
            lambda: ac.prepare(items=ac_items, rate_text=ac_rate, save_path=""),
            lambda: dc.prepare(items=dc_items, rate_text=dc_rate, save_path=""),
        )
        if not ac_ok or not dc_ok:
            _last_error = ac.last_error() or dc.last_error() or "两台功率计准备失败"
            return False
        ac_items = list(ac_got or [])
        dc_items = list(dc_got or [])
        if not ac_items or not dc_items:
            _last_error = "仪器没有接受测量项"
            return False
        if pair.get("auto_range"):
            ac_range, dc_range = run_side_by_side(
                lambda: write_meter_commands(
                    ac_controller, auto_range_commands(ac_side.get("model"), ac_items)
                ),
                lambda: write_meter_commands(
                    dc_controller, auto_range_commands(dc_side.get("model"), dc_items)
                ),
            )
            arm_warnings.extend(ac_range)
            arm_warnings.extend(dc_range)
        if arm_warnings or ac_warn or dc_warn:
            print("[wt_pair] warnings arm=%s ac=%s dc=%s" % (arm_warnings, ac_warn, dc_warn))
        def _start_ac():
            nonlocal ac_integrated
            ac_integrated = True
            return write_meter_commands(ac_controller, integration_start_commands())

        def _start_dc():
            nonlocal dc_integrated
            dc_integrated = True
            return write_meter_commands(dc_controller, integration_start_commands())

        ac_integ, dc_integ = run_side_by_side(_start_ac, _start_dc)
        integ_warnings = list(ac_integ) + list(dc_integ)
        if integ_warnings:
            _last_error = "积分未能开始：" + "；".join(integ_warnings)
            return False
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
        if callable(on_stopped):
            try:
                on_stopped()
            except Exception as exc:
                print("[wt_pair] on_stopped failed: %s" % exc)

        if not ac.release_for_setup() or not dc.release_for_setup():
            _last_error = "功率计读线程没有退出"
            return False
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
        ac_idle = dc_idle = False
        try:
            ac_idle = ac.release_for_setup()
            dc_idle = dc.release_for_setup()
        except Exception as exc:
            print("[wt_pair] 读线程没有退出: %s" % exc)
        stops = []
        if ac_integrated and ac_idle:
            stops.append(lambda: write_meter_commands(ac_controller, integration_stop_commands()))
        elif ac_integrated:
            print("[wt_pair] 交流侧还在读数，不发送 INTEGRATE:STOP")
        if dc_integrated and dc_idle:
            stops.append(lambda: write_meter_commands(dc_controller, integration_stop_commands()))
        elif dc_integrated:
            print("[wt_pair] 直流侧还在读数，不发送 INTEGRATE:STOP")
        if len(stops) == 2:
            run_side_by_side(stops[0], stops[1])
        elif stops:
            stops[0]()
        try:
            ac.stop()
            dc.stop()
        except Exception:
            pass


def _run_wired_blocking(
    config,
    pair,
    by_slot,
    *,
    file_index,
    stop_event_check,
    async_stop_check,
    on_stopped,
    logger,
) -> bool:
    """按元件接线采数。一台里既有交流又有直流时，只读这一条连接。"""
    global _last_csv, _last_error
    problem = pair_connection_problems(pair, by_slot)
    if problem:
        _last_error = problem
        return False
    active = [
        meter for meter in pair.get("meters") or []
        if list(meter.get("ac_elements") or []) or list(meter.get("dc_elements") or [])
    ]
    jobs = []
    for meter in active:
        controller = by_slot.get(meter.get("slot"))
        jobs.append({
            "meter": meter,
            "controller": controller,
            "collector": WtScpiCollector(controller, logger),
            "integrated": False,
        })
    for job in jobs:
        job["collector"].start()
    try:
        def _prepare(job):
            collector = job["collector"]
            meter = job["meter"]
            ok, got, warn = collector.prepare(
                items=list(meter.get("items") or []),
                rate_text=str(meter.get("rate") or ""),
                save_path="",
            )
            return ok, list(got or []), list(warn or [])

        if len(jobs) == 1:
            prepared = [_prepare(jobs[0])]
        else:
            prepared = list(run_side_by_side(lambda: _prepare(jobs[0]), lambda: _prepare(jobs[1])))
        warnings = []
        for job, (ok, got, warn) in zip(jobs, prepared):
            warnings.extend(warn)
            if not ok or not got:
                _last_error = job["collector"].last_error() or "功率计准备失败"
                return False
            job["items"] = got
        if pair.get("auto_range"):
            def _range(job):
                return write_meter_commands(
                    job["controller"],
                    auto_range_commands(job["meter"].get("model"), job["items"]),
                )

            if len(jobs) == 1:
                warnings.extend(_range(jobs[0]))
            else:
                for notes in run_side_by_side(lambda: _range(jobs[0]), lambda: _range(jobs[1])):
                    warnings.extend(notes)
        if warnings:
            print("[wt_pair] warnings %s" % warnings)

        def _start(job):
            job["integrated"] = True
            return write_meter_commands(job["controller"], integration_start_commands())

        if len(jobs) == 1:
            integ_notes = _start(jobs[0])
        else:
            integ_notes = []
            for notes in run_side_by_side(lambda: _start(jobs[0]), lambda: _start(jobs[1])):
                integ_notes.extend(notes)
        if integ_notes:
            _last_error = "积分未能开始：" + "；".join(integ_notes)
            return False
        for job in jobs:
            if not job["collector"].start_gathering():
                _last_error = job["collector"].last_error() or "功率计未能开始采集"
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
        if callable(on_stopped):
            try:
                on_stopped()
            except Exception as exc:
                print("[wt_pair] on_stopped failed: %s" % exc)
        for job in jobs:
            if not job["collector"].release_for_setup():
                _last_error = "功率计读线程没有退出"
                return False
        recordings = []
        for job in jobs:
            slot = str(job["meter"].get("slot") or "")
            recordings.append({
                "label": "功率计1" if slot == "wt1" else "功率计2",
                "slot": slot,
                "rows": job["collector"].get_rows(),
                "items": job["items"],
                "ac_elements": list(job["meter"].get("ac_elements") or []),
                "dc_elements": list(job["meter"].get("dc_elements") or []),
            })
        header, table, eta = build_wired_table(recordings)
        csv_path = resolve_csv_path(config, file_index)
        if len(table) < 2 or not csv_path:
            _last_error = "功率计采点不足，未生成 CSV"
            return False
        if eta is None:
            _last_error = "没有同时采到交流有功和直流有功，未生成效率"
            return False
        _last_csv = write_paired_csv(csv_path, header, table)
        print("[wt_pair] rows=%d eta=%s csv=%s" % (len(table), eta, _last_csv))
        return True
    finally:
        stops = []
        for job in jobs:
            try:
                idle = job["collector"].release_for_setup()
            except Exception as exc:
                print("[wt_pair] 读线程没有退出: %s" % exc)
                idle = False
            if job["integrated"] and idle:
                stops.append(job)
            elif job["integrated"]:
                print("[wt_pair] %s还在读数，不发送 INTEGRATE:STOP" % job["meter"].get("slot"))
        def _stop(job):
            return write_meter_commands(job["controller"], integration_stop_commands())

        if len(stops) == 2:
            run_side_by_side(lambda: _stop(stops[0]), lambda: _stop(stops[1]))
        elif len(stops) == 1:
            _stop(stops[0])
        for job in jobs:
            try:
                job["collector"].stop()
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
