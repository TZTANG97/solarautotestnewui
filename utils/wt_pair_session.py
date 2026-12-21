# -*- coding: utf-8 -*-
"""功率计采数后拼成一个 CSV。不发送主从命令。

每台自己一条连接。交流和直流按元件分，同一台可以两种都接。
只接了一台时只读这一台，不另开一条空连接。"""
from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Mapping, Optional, TypeVar

from devices.wt_data_collector import WtScpiCollector
from utils.wt_acquire_mode import resolve_csv_path
from utils.wt_pair_efficiency import (
    auto_range_commands,
    build_paired_table,
    build_wired_table,
    current_item_tokens,
    current_range_queries,
    integration_stop_commands,
    measurement_in_range,
    meter_has_work,
    pair_connection_problems,
    write_meter_commands,
    write_paired_csv,
)

_last_csv = ""
_last_error = ""
_segment_lock = threading.Lock()
_segment_marks: list = []


def _query_meter(controller, command: str) -> Optional[str]:
    for owner in (controller, getattr(controller, "handle", None)):
        query = getattr(owner, "query", None)
        if not callable(query):
            continue
        try:
            return str(query(command))
        except Exception:
            return None
    return None


def _send_auto_range(controller, model, items) -> list:
    """按这台真正认识的语法打开自动量程。命令写进日志，下一份工况日志能对上。"""
    commands = auto_range_commands(model, items)
    if commands:
        print("[wt_pair] auto range %s" % " | ".join(commands))
    return write_meter_commands(controller, commands)


def _range_wait_timeout() -> float:
    raw = os.environ.get("SOLARAUTOTEST_RANGE_WAIT", "")
    if not str(raw).strip():
        return 20.0
    try:
        return max(0.0, float(raw))
    except ValueError:
        return 20.0


def _meter_error_text(controller) -> str:
    reply = _query_meter(controller, ":STATUS:ERROR?")
    if reply is None:
        return ""
    text = str(reply).strip().strip('"')
    head = text.split(",", 1)[0].strip().lstrip("+")
    if head in {"", "0", "0.0"}:
        return ""
    return text


def _wait_until_currents_in_range(collector, controller, model, items) -> list:
    """复位之后打开自动量程，电流不再超量程才允许开积分。

    开积分会把当时的电流档锁死，之后自动量程改不动。
    档位数字连续两次一样不能当真：小档也会连续读到同一个数。
    """
    notes = list(_send_auto_range(controller, model, items) or [])
    rejected = _meter_error_text(controller)
    if rejected:
        print("[wt_pair] auto range rejected %s" % rejected)
        notes.append(rejected)
    tokens = current_item_tokens(items)
    if not tokens or collector is None:
        return notes
    deadline = time.time() + _range_wait_timeout()
    next_send = time.time() + 1.0
    while True:
        mapped = {}
        peek = getattr(collector, "peek_item_map", None)
        if callable(peek):
            try:
                mapped = peek() or {}
            except Exception as exc:
                print("[wt_pair] current read failed %s" % exc)
                mapped = {}
        bad = [
            token for token in tokens
            if not measurement_in_range(mapped.get(token))
        ]
        if not bad:
            print("[wt_pair] current in range")
            return notes
        if time.time() >= deadline:
            ranges = [
                _query_meter(controller, command) or ""
                for command in current_range_queries(model, items)
            ]
            print(
                "[wt_pair] current still overrange %s range=%s"
                % (",".join(bad), ranges)
            )
            return notes
        if time.time() >= next_send:
            notes.extend(_send_auto_range(controller, model, items) or [])
            next_send = time.time() + 1.0
        time.sleep(0.2)


def clear_power_segments() -> None:
    """新开一局前清掉上一局的功率段，避免旧时间戳套到这次录波上。"""
    with _segment_lock:
        _segment_marks.clear()


def note_power_segment_row(row) -> Optional[int]:
    """驻留开始时记下这一功率段。不是转换效率的段标记则不动。"""
    if not row or len(row) < 4:
        return None
    token = str(row[3] or "")
    if not token.startswith("CONV_SEG|"):
        return None
    parts = token.split("|")
    band = parts[1] if len(parts) > 1 else ""
    pn = parts[2] if len(parts) > 2 else ""
    dwell_s = 0.0
    if len(row) > 9 and row[9] not in ("", None):
        try:
            dwell_s = float(row[9]) / 10.0
        except (TypeError, ValueError):
            dwell_s = 0.0
    mark = {
        "t0": time.time(),
        "t1": None,
        "dwell_s": dwell_s,
        "band": band,
        "pn": pn,
        "label": ("%s %s%%" % (band, pn)).strip(),
    }
    with _segment_lock:
        _segment_marks.append(mark)
        return len(_segment_marks) - 1


def close_power_segment(index) -> None:
    """驻留结束时封口。暂停会把实际时长拉长，不能只用计划秒数。"""
    if index is None:
        return
    try:
        slot = int(index)
    except (TypeError, ValueError):
        return
    with _segment_lock:
        if 0 <= slot < len(_segment_marks) and _segment_marks[slot].get("t1") is None:
            _segment_marks[slot]["t1"] = time.time()


def power_segment_windows() -> list:
    with _segment_lock:
        return [dict(item) for item in _segment_marks]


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


def _release_collectors(collectors) -> bool:
    """两台同时停采。先后停会让还在采的那台多记一段积分。"""
    items = [collector for collector in collectors if collector is not None]
    if not items:
        return True
    if len(items) == 1:
        return bool(items[0].release_for_setup())
    if len(items) == 2:
        left, right = run_side_by_side(items[0].release_for_setup, items[1].release_for_setup)
        return bool(left) and bool(right)
    return all(collector.release_for_setup() for collector in items)


def _freeze_integration(jobs) -> list:
    """读线程退出后，两台一起停积分，把 WP 冻在同一时刻。"""
    pending = [job for job in jobs if job.get("integrated")]
    if not pending:
        return []

    def _stop(job):
        notes = write_meter_commands(job["controller"], integration_stop_commands())
        if not notes:
            job["integrated"] = False
        return notes

    if len(pending) == 1:
        return list(_stop(pending[0]) or [])
    if len(pending) == 2:
        left, right = run_side_by_side(lambda: _stop(pending[0]), lambda: _stop(pending[1]))
        return list(left or []) + list(right or [])
    notes = []
    for job in pending:
        notes.extend(_stop(job) or [])
    return notes


def _sample_frozen(collectors) -> None:
    """积分停住后再各读一拍。这时的 WP 才是共同结束值。"""
    items = [collector for collector in collectors if collector is not None]

    def _once(collector):
        try:
            collector.sample_once()
        except Exception as exc:
            print("[wt_pair] 停积分后补读失败: %s" % exc)
        return True

    if len(items) == 1:
        _once(items[0])
    elif len(items) == 2:
        run_side_by_side(lambda: _once(items[0]), lambda: _once(items[1]))
    else:
        for collector in items:
            _once(collector)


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
        if arm_warnings or ac_warn or dc_warn:
            print("[wt_pair] warnings arm=%s ac=%s dc=%s" % (arm_warnings, ac_warn, dc_warn))

        def _reset_ac():
            nonlocal ac_integrated
            ac_integrated = True
            return write_meter_commands(ac_controller, [":INTEGRATE:RESET"])

        def _reset_dc():
            nonlocal dc_integrated
            dc_integrated = True
            return write_meter_commands(dc_controller, [":INTEGRATE:RESET"])

        ac_reset, dc_reset = run_side_by_side(_reset_ac, _reset_dc)
        reset_warnings = list(ac_reset) + list(dc_reset)
        if reset_warnings:
            _last_error = "积分未能复位：" + "；".join(reset_warnings)
            return False
        # 停着的积分改不了自动量程。先复位，再打开，电流进档之后才开始。
        # 一开始就锁档的话，后面整段电流和功率都是超量程。
        ac_wait, dc_wait = run_side_by_side(
            lambda: _wait_until_currents_in_range(
                ac, ac_controller, ac_side.get("model"), ac_items
            ),
            lambda: _wait_until_currents_in_range(
                dc, dc_controller, dc_side.get("model"), dc_items
            ),
        )
        for notes in (ac_wait, dc_wait):
            arm_warnings.extend(notes or [])
        if arm_warnings:
            print("[wt_pair] auto range notes %s" % arm_warnings)
        ac_integ, dc_integ = run_side_by_side(
            lambda: write_meter_commands(ac_controller, [":INTEGRATE:START"]),
            lambda: write_meter_commands(dc_controller, [":INTEGRATE:START"]),
        )
        integ_warnings = list(ac_integ) + list(dc_integ)
        if integ_warnings:
            _last_error = "积分未能开始：" + "；".join(integ_warnings)
            return False
        ac_started, dc_started = run_side_by_side(ac.start_gathering, dc.start_gathering)
        if not ac_started or not dc_started:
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

        if not _release_collectors((ac, dc)):
            _last_error = "功率计读线程没有退出"
            return False
        freeze_notes = []
        if ac_integrated or dc_integrated:
            freeze_jobs = []
            if ac_integrated:
                freeze_jobs.append({"integrated": True, "controller": ac_controller, "flag": "ac"})
            if dc_integrated:
                freeze_jobs.append({"integrated": True, "controller": dc_controller, "flag": "dc"})
            freeze_notes = _freeze_integration(freeze_jobs)
            for job in freeze_jobs:
                if job.get("flag") == "ac" and not job.get("integrated"):
                    ac_integrated = False
                if job.get("flag") == "dc" and not job.get("integrated"):
                    dc_integrated = False
        if freeze_notes:
            print("[wt_pair] 积分停止未完成: %s" % "；".join(freeze_notes))
        _sample_frozen((ac, dc))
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
        if isinstance(meter, Mapping) and meter_has_work(meter)
    ]
    if not active:
        _last_error = "功率计没有勾选测量项"
        return False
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

        def _reset(job):
            job["integrated"] = True
            return write_meter_commands(job["controller"], [":INTEGRATE:RESET"])

        if len(jobs) == 1:
            reset_notes = _reset(jobs[0])
        else:
            reset_notes = []
            for notes in run_side_by_side(lambda: _reset(jobs[0]), lambda: _reset(jobs[1])):
                reset_notes.extend(notes)
        if reset_notes:
            _last_error = "积分未能复位：" + "；".join(reset_notes)
            return False

        def _arm(job):
            return _wait_until_currents_in_range(
                job["collector"],
                job["controller"],
                job["meter"].get("model"),
                job["items"],
            )

        if len(jobs) == 1:
            warnings.extend(_arm(jobs[0]))
        else:
            for notes in run_side_by_side(lambda: _arm(jobs[0]), lambda: _arm(jobs[1])):
                warnings.extend(notes or [])
        if warnings:
            print("[wt_pair] warnings %s" % warnings)

        def _start(job):
            return write_meter_commands(job["controller"], [":INTEGRATE:START"])

        if len(jobs) == 1:
            integ_notes = _start(jobs[0])
        else:
            integ_notes = []
            for notes in run_side_by_side(lambda: _start(jobs[0]), lambda: _start(jobs[1])):
                integ_notes.extend(notes)
        if integ_notes:
            _last_error = "积分未能开始：" + "；".join(integ_notes)
            return False
        started = []
        if len(jobs) == 1:
            started = [jobs[0]["collector"].start_gathering()]
        elif len(jobs) == 2:
            started = list(run_side_by_side(
                jobs[0]["collector"].start_gathering,
                jobs[1]["collector"].start_gathering,
            ))
        else:
            started = [job["collector"].start_gathering() for job in jobs]
        if not all(started):
            _last_error = "功率计未能开始采集"
            for job, ok in zip(jobs, started):
                if not ok:
                    _last_error = job["collector"].last_error() or _last_error
                    break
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
        if not _release_collectors([job["collector"] for job in jobs]):
            _last_error = "功率计读线程没有退出"
            return False
        freeze_notes = _freeze_integration(jobs)
        if freeze_notes:
            print("[wt_pair] 积分停止未完成: %s" % "；".join(freeze_notes))
        _sample_frozen([job["collector"] for job in jobs])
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
                "gather_start": float(getattr(job["collector"], "_gather_start", 0.0) or 0.0),
            })
        header, table, eta = build_wired_table(recordings, segments=power_segment_windows())
        from utils.wt_pair_efficiency import as_viewer_csv

        header, table = as_viewer_csv(header, table)
        csv_path = resolve_csv_path(config, file_index)
        if len(table) < 2 or not csv_path:
            _last_error = "功率计采点不足，未生成 CSV"
            return False
        _last_csv = write_paired_csv(csv_path, header, table)
        if isinstance(eta, list):
            parts = []
            for label, value in eta:
                if value is None:
                    parts.append("%s 空" % label)
                else:
                    parts.append("%s %.6f" % (label, value))
            print("[wt_pair] rows=%d 分段效率 %s csv=%s" % (len(table), "；".join(parts), _last_csv))
        elif eta is None:
            print("[wt_pair] rows=%d 效率列为空 csv=%s" % (len(table), _last_csv))
        else:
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
