# -*- coding: utf-8 -*-
"""独立进程主循环：心跳 → 领任务 → 互斥 → 执行 → 回传。"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import socket
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Optional

from agent.client import IotSolarClient
from agent.config import load_config
from agent.instruments_snapshot import collect_instruments_snapshot
from agent.local_endpoints import collect_local_endpoints
from agent.mutex import LocalMutex
from agent.runners import get_runner

logger = logging.getLogger("solar.agent")

# 当前执行中的任务；进程退出时尽量结案，避免云端永久 running
_current_job_id: Optional[int] = None
_client_ref: Optional[IotSolarClient] = None

# 云端试连：心跳领取后探测，下一轮心跳回传
_pending_probe_request_id: str = ""
_pending_probe_results: Optional[list] = None
_probe_lock = threading.Lock()

# 仪器控制结果回传
_pending_control_request_id: str = ""
_pending_control_result: Optional[dict] = None
_control_lock = threading.Lock()

# 网页浏览/新建保存目录
_pending_fs_request_id: str = ""
_pending_fs_result: Optional[dict] = None
_fs_lock = threading.Lock()


def _consume_probe_payload() -> tuple:
    """取出待上报的试连结果（只发一次）。"""
    global _pending_probe_request_id, _pending_probe_results
    with _probe_lock:
        rid = _pending_probe_request_id
        results = _pending_probe_results
        _pending_probe_request_id = ""
        _pending_probe_results = None
    return rid, results


def _consume_control_payload() -> tuple:
    global _pending_control_request_id, _pending_control_result
    with _control_lock:
        rid = _pending_control_request_id
        result = _pending_control_result
        _pending_control_request_id = ""
        _pending_control_result = None
    return rid, result


def _consume_fs_payload() -> tuple:
    global _pending_fs_request_id, _pending_fs_result
    with _fs_lock:
        rid = _pending_fs_request_id
        result = _pending_fs_result
        _pending_fs_request_id = ""
        _pending_fs_result = None
    return rid, result


def _run_fetch_logs(action: dict) -> None:
    try:
        from agent.log_fetch import handle_fetch_logs

        handle_fetch_logs(action if isinstance(action, dict) else {})
    except Exception as exc:
        logger.warning("取日志任务失败: %s", exc)


def _handle_pending_actions(data_hb: dict) -> None:
    """处理心跳回包里的 pendingActions（probe / control_instrument）。"""
    global _pending_probe_request_id, _pending_probe_results
    global _pending_control_request_id, _pending_control_result
    if not isinstance(data_hb, dict):
        return
    actions = data_hb.get("pendingActions") or data_hb.get("pending_actions") or []
    if not isinstance(actions, list):
        return
    for action in actions:
        if not isinstance(action, dict):
            continue
        atype = str(action.get("type") or "")
        if atype == "probe_instruments":
            request_id = str(action.get("requestId") or action.get("request_id") or "")
            instruments = action.get("instruments") or []
            logger.info("收到试连任务 requestId=%s count=%s", request_id, len(instruments or []))
            try:
                from agent.instrument_probe import probe_instruments

                results = probe_instruments(instruments if isinstance(instruments, list) else [])
            except Exception as exc:
                logger.warning("试连执行失败: %s", exc)
                results = [
                    {
                        "resource": str((x or {}).get("resource") or ""),
                        "slot": str((x or {}).get("slot") or ""),
                        "connected": False,
                        "error": str(exc)[:255],
                    }
                    for x in (instruments or [])
                    if isinstance(x, dict)
                ]
            with _probe_lock:
                _pending_probe_request_id = request_id
                _pending_probe_results = results
            ok_n = sum(1 for r in results if r.get("connected"))
            logger.info("试连完成 requestId=%s ok=%s/%s", request_id, ok_n, len(results))
            continue

        if atype == "control_instrument":
            request_id = str(action.get("requestId") or action.get("request_id") or "")
            logger.info(
                "收到仪器控制 requestId=%s action=%s",
                request_id,
                action.get("action"),
            )

            def _run_ctrl(act=action, rid=request_id):
                global _pending_control_request_id, _pending_control_result
                try:
                    from agent.device_control import run_control_via_desktop

                    result = run_control_via_desktop(act)
                except Exception as exc:
                    logger.warning("仪器控制失败: %s", exc)
                    result = {"ok": False, "message": str(exc)[:500], "requestId": rid}
                with _control_lock:
                    _pending_control_request_id = rid
                    _pending_control_result = result

            threading.Thread(target=_run_ctrl, name="iot-device-ctrl", daemon=True).start()
            continue

        if atype == "fetch_logs":
            threading.Thread(
                target=_run_fetch_logs,
                args=(action,),
                name="iot-fetch-logs",
                daemon=True,
            ).start()
            continue

        if atype in ("list_bench_dirs", "mkdir_bench_dir"):
            request_id = str(action.get("requestId") or action.get("request_id") or "")

            def _run_fs(act=action, rid=request_id):
                global _pending_fs_request_id, _pending_fs_result
                try:
                    from agent.bench_fs import handle_fs_action

                    result = handle_fs_action(act)
                except Exception as exc:
                    logger.warning("目录操作失败: %s", exc)
                    result = {"ok": False, "message": str(exc)[:300], "requestId": rid, "detail": {}}
                with _fs_lock:
                    _pending_fs_request_id = rid
                    _pending_fs_result = result

            threading.Thread(target=_run_fs, name="iot-bench-fs", daemon=True).start()
            continue


def _do_heartbeat(
    client: IotSolarClient,
    *,
    agent_version: str,
    host_name: str,
    busy: bool,
    status_json_path: str,
    mutex_owner: str = "",
    allow_stale_coerce: bool = True,
    settle_terminal: bool = True,
    active_job_id: int = 0,
) -> Optional[dict]:
    rid, probe_results = _consume_probe_payload()
    ctrl_rid, ctrl_result = _consume_control_payload()
    fs_rid, fs_result = _consume_fs_payload()
    run_snapshot = None
    try:
        from utils.iot_run_snapshot import build_run_snapshot_from_status

        run_snapshot = build_run_snapshot_from_status(status_json_path)
        # 锁空着且进度久未更新，才把陈旧「进行中」收成已中止。
        # 原先在这里调用 mutex 模块上不存在的 _read()，异常后当成无人占用，
        # 桌面还在跑也会被收成已中止。锁的主人由主循环传入。
        owner_now = str(mutex_owner or "").strip().lower()
        file_mtime = None
        try:
            file_mtime = Path(status_json_path).stat().st_mtime
        except OSError:
            file_mtime = None
        before_st = str((run_snapshot or {}).get("status") or "")
        from utils.iot_run_snapshot import (
            apply_unlocked_stale_policy,
            persist_coerced_terminal,
            snapshot_implies_busy,
        )

        # 交接等待期间结案只认 UI 写回的 results。
        # 这里若把进行中收成已中止，client.done 会先把云端打成已中止，
        # 后面的成功回传会被丢掉（任务 58 进度停在 2%）。
        if allow_stale_coerce:
            run_snapshot, busy = apply_unlocked_stale_policy(
                run_snapshot,
                busy=busy,
                owner=owner_now,
                file_mtime=file_mtime,
            )
            if (
                isinstance(run_snapshot, dict)
                and before_st in ("进行中", "暂停")
                and str(run_snapshot.get("status") or "") == "已中止"
            ):
                try:
                    persist_coerced_terminal(status_json_path, run_snapshot)
                except Exception as exc:
                    logger.debug("收口状态写回 status.json 失败: %s", exc)
        elif snapshot_implies_busy(run_snapshot):
            busy = True
        try:
            from agent.process_control import gui_has_exited
            from utils.iot_run_snapshot import (
                snapshot_after_desktop_closed,
                snapshot_without_stale_open_queue,
            )

            if gui_has_exited():
                from utils.status_json_devices import persist_queue_cleared_for_closed_app

                persist_queue_cleared_for_closed_app(status_json_path)
                run_snapshot = snapshot_after_desktop_closed(run_snapshot)
                busy = False
            else:
                run_snapshot, _queue_dropped = snapshot_without_stale_open_queue(run_snapshot)
        except Exception as exc:
            logger.debug("关闭后清本机队列跳过: %s", exc)
    except Exception:
        run_snapshot = None
    error_logs = []
    try:
        from utils.iot_error_journal import peek_unsent

        error_logs = peek_unsent(Path(status_json_path).resolve().parent)
    except Exception:
        error_logs = []
    instruments = collect_instruments_snapshot(status_json_path=status_json_path)

    def _mqtt_status_once() -> None:
        # 学箱体周期在线：与 HTTPS 心跳并行走 /EquMessage，HTTPS 挂了 EMQX 仍有流量
        try:
            from agent.mqtt_publish import publish_equipment_status

            pid = str(getattr(client, "pythonid", "") or "").strip()
            if not pid:
                return
            publish_equipment_status(
                pythonid=pid,
                busy=bool(busy),
                instruments=instruments,
                agent_version=agent_version,
                host_name=host_name,
            )
        except Exception as exc:
            logger.debug("MQTT 周期状态跳过: %s", exc)

    try:
        hb = client.heartbeat(
            agent_version=agent_version,
            host_name=host_name,
            busy=busy,
            instruments=instruments,
            local_resources=collect_local_endpoints(),
            probe_results=probe_results,
            probe_request_id=rid,
            control_result=ctrl_result,
            control_request_id=ctrl_rid,
            fs_result=fs_result,
            fs_request_id=fs_rid,
            run_snapshot=run_snapshot,
            error_logs=error_logs or None,
        )
    except Exception:
        # 回传失败时把结果塞回去，下一轮再试；仍发 MQTT 在线态
        _mqtt_status_once()
        if probe_results is not None:
            with _probe_lock:
                if _pending_probe_results is None:
                    _pending_probe_request_id = rid
                    _pending_probe_results = probe_results
        if ctrl_result is not None:
            with _control_lock:
                if _pending_control_result is None:
                    _pending_control_request_id = ctrl_rid
                    _pending_control_result = ctrl_result
        if fs_result is not None:
            with _fs_lock:
                if _pending_fs_result is None:
                    _pending_fs_request_id = fs_rid
                    _pending_fs_result = fs_result
        raise
    data_hb = hb.get("data") if isinstance(hb, dict) else None
    if isinstance(data_hb, dict):
        if data_hb.get("pythonid"):
            client.pythonid = str(data_hb.get("pythonid") or "")
        accepted = data_hb.get("acceptedErrorIds") or data_hb.get("accepted_error_ids") or []
        if accepted:
            try:
                from utils.iot_error_journal import mark_uploaded

                mark_uploaded(Path(status_json_path).resolve().parent, list(accepted))
            except Exception:
                logger.debug("报错回执落盘失败", exc_info=True)
        _handle_pending_actions(data_hb)
        profiles = data_hb.get("commandProfiles") or data_hb.get("command_profiles") or []
        if profiles:
            try:
                from utils.blockly_command_profile import store_reported_profiles

                store_reported_profiles(profiles)
            except Exception:
                logger.debug("心跳配置档落盘失败", exc_info=True)
    _mqtt_status_once()
    # 二期：本机开测 / UI 占用时也能收到网页远程中止 → stop_request → 关电源
    try:
        from agent.remote_abort import sync_cloud_abort_to_stop_inbox

        sync_cloud_abort_to_stop_inbox(
            client=client,
            repo_root=Path(status_json_path).resolve().parent,
            run_snapshot=run_snapshot,
            active_job_id=active_job_id,
        )
    except Exception as exc:
        logger.debug("远程中止轮询跳过: %s", exc)
    # 有关联 job 时额外打一枪 progress（任务详情页即时性更好）
    try:
        jid = int((run_snapshot or {}).get("jobId") or 0)
        if jid <= 0 and active_job_id and run_snapshot:
            from agent.heartbeat_settle import LOCAL_TERMINAL, shared_settle_state as _shared_settle

            aid = int(active_job_id)
            st_file = str(run_snapshot.get("status") or "").strip()
            if st_file in LOCAL_TERMINAL and aid in _shared_settle().seen_running:
                jid = aid
                run_snapshot = dict(run_snapshot)
                run_snapshot["jobId"] = aid
        if jid > 0 and run_snapshot:
            from utils.iot_run_snapshot import heartbeat_should_push_progress

            st_now = str(run_snapshot.get("status") or "").strip()
            if heartbeat_should_push_progress(st_now):
                client.progress(
                    jid,
                    progress_percent=int(run_snapshot.get("progress") or 0),
                    progress_text=str(
                        run_snapshot.get("remain_text")
                        or run_snapshot.get("current_detail")
                        or ""
                    )[:255],
                    current_step=str(
                        run_snapshot.get("current_detail")
                        or run_snapshot.get("current_test")
                        or ""
                    )[:128],
                )
            # 本地开测结案兜底：桌面已写终态但未调 done 时补一次。
            # 确认结案（done 成功或云端已是终态）后不再重复。
            st = st_now
            from agent.heartbeat_settle import (
                apply_heartbeat_terminal_settle,
                note_job_status,
                shared_settle_state,
            )

            state_hb = shared_settle_state()
            note_job_status(state_hb, jid, st)
            from agent.heartbeat_settle import heartbeat_should_settle_terminal

            if heartbeat_should_settle_terminal(
                status=st,
                settle_terminal=settle_terminal,
                seen_running=jid in state_hb.seen_running,
            ):
                if not settle_terminal:
                    try:
                        from agent.heartbeat_settle import publish_terminal_result_if_missing

                        publish_terminal_result_if_missing(
                            Path(status_json_path).resolve().parent,
                            jid,
                            st,
                        )
                    except Exception as exc:
                        logger.debug("交接终态写回 results 跳过 job=%s: %s", jid, exc)
                apply_heartbeat_terminal_settle(
                    client,
                    repo_root=Path(status_json_path).resolve().parent,
                    job_id=jid,
                    run_snapshot=run_snapshot,
                )
    except Exception:
        pass
    # HTTPS 心跳成功后顺便经 WS 推一帧串口/仪器，供网页即时刷新
    try:
        from agent import ws_gateway

        ws_gateway.push_instrument_status()
    except Exception:
        pass
    return data_hb if isinstance(data_hb, dict) else None


def _setup_log() -> None:
    """控制台/重定向日志统一 UTF-8，避免中文 Windows 按 GBK 落盘后被 UI 读成乱码。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _abort_current_on_exit(reason: str) -> None:
    global _current_job_id
    job_id = _current_job_id
    client = _client_ref
    if not job_id or not client:
        return
    fail = str(reason or "")[:500]
    from agent.job_dedupe import claim_uplink, job_end_already_sent

    # 正常结案已完成时，禁止再用 aborted 盖掉 OK/FAIL
    if job_end_already_sent(int(job_id)):
        logger.info("退出前结案跳过（本单已结案）job=%s", job_id)
        _current_job_id = None
        return
    if not claim_uplink("end:{0}:abort".format(job_id)):
        logger.info("退出前结案跳过（已 aborted）job=%s", job_id)
        _current_job_id = None
        return
    mqtt_ok = False
    try:
        from agent.mqtt_publish import publish_exper_auto_end

        mqtt_ok = bool(
            publish_exper_auto_end(
                pythonid=str(getattr(client, "pythonid", "") or ""),
                job_id=int(job_id),
                status="NG",
                fail_reason=fail,
            )
        )
    except Exception as exc:
        logger.debug("退出前 MQTT 结案跳过: %s", exc)
    try:
        client.done(job_id, status="aborted", fail_reason=fail)
        logger.info("退出前已结案任务 %s mqtt=%s: %s", job_id, mqtt_ok, reason)
    except Exception as exc:
        logger.warning("退出前结案失败 job=%s: %s", job_id, exc)
    _current_job_id = None


def run_once_job(
    client: IotSolarClient,
    mutex: LocalMutex,
    job: dict,
    dry_run: bool = True,
    execution_mode: str = "",
    repo_root=None,
    *,
    agent_version: str = "",
    host_name: str = "",
    heartbeat_interval_sec: float = 15.0,
) -> None:
    global _current_job_id
    # HTTPS 任务主键用 id；协议 experid 可为 experiments.id（与 id 不同）
    raw_id = job.get("id")
    if raw_id is None:
        raw_id = job.get("experid")
    job_id = int(raw_id)
    test_type = job.get("testType") or ""
    if job.get("pythonid"):
        client.pythonid = str(job.get("pythonid") or client.pythonid)
    holder = mutex.is_held_by_other("agent")
    if holder:
        logger.warning("本机锁被 %s 占用，拒绝任务 %s", holder, job_id)
        client.reject(job_id, reason="本机试验进行中，已拒收云端任务")
        return
    if not mutex.acquire("agent", meta=f"job:{job_id}"):
        client.reject(job_id, reason="本机试验进行中，已拒收云端任务")
        return
    released_early = {"ok": False}
    _current_job_id = job_id

    def _release_for_ui() -> None:
        if not released_early["ok"]:
            mutex.release("agent")
            released_early["ok"] = True
            logger.info("handoff：已提前释放 agent 锁，供 UI 执行")

    # handoff 等待期间主循环被堵住，单独线程续心跳，避免云端误判离线又卡住任务
    stop_hb = threading.Event()

    def _hb_while_job() -> None:
        while not stop_hb.wait(max(5.0, float(heartbeat_interval_sec))):
            try:
                from agent.config import _repo_root as _agent_repo_root

                root = Path(repo_root) if repo_root else _agent_repo_root()
                owner_hb = ""
                try:
                    owner_hb = str((mutex._read() or {}).get("owner") or "")
                except Exception:
                    owner_hb = ""
                _do_heartbeat(
                    client,
                    agent_version=agent_version,
                    host_name=host_name,
                    busy=True,
                    status_json_path=str(root / "status.json"),
                    mutex_owner=owner_hb,
                    allow_stale_coerce=False,
                    settle_terminal=False,
                    active_job_id=int(job_id or 0),
                )
            except Exception as exc:
                logger.warning("任务中心跳失败: %s", exc)

    hb_thread = threading.Thread(target=_hb_while_job, name="solar-agent-hb", daemon=True)
    hb_thread.start()

    try:
        runner = get_runner(
            test_type,
            dry_run=dry_run,
            execution_mode=execution_mode,
            repo_root=repo_root,
        )
        if hasattr(runner, "set_release_for_ui"):
            runner.set_release_for_ui(_release_for_ui)

        if hasattr(runner, "set_abort_check"):

            def _cloud_abort_check() -> Optional[str]:
                try:
                    info = client.get_job(job_id)
                except Exception as exc:
                    logger.debug("abort 轮询失败: %s", exc)
                    return None
                st = str((info or {}).get("status") or "").strip().lower()
                if st != "aborted":
                    return None
                return str(
                    (info or {}).get("fail_reason")
                    or (info or {}).get("failReason")
                    or "运维网页手动中止"
                )

            runner.set_abort_check(_cloud_abort_check)

        def on_progress(percent: int, text: str, step: str) -> None:
            # 中间状态学箱体：MQTT 优先 → HTTPS 兜底（WS 仅开测/控制交互）
            measures = None
            try:
                from utils.wt_scpi_session import latest_cloud_measures

                measures = latest_cloud_measures()
            except Exception:
                measures = None
            params = job.get("params") if isinstance(job.get("params"), dict) else {}
            exper_ref = ""
            if isinstance(params, dict):
                exper_ref = str(params.get("experId") or params.get("experid") or "")
            from agent.job_dedupe import claim_uplink, release_uplink

            progress_mark = "progress:{0}:{1}:{2}:{3}".format(
                job_id, int(percent), step, text
            )
            if isinstance(measures, dict) and measures:
                progress_mark += ":" + str(sorted(measures.keys()))
            if not claim_uplink(progress_mark):
                return
            mqtt_ok = False
            try:
                from agent.mqtt_publish import publish_experdata

                mqtt_ok = bool(
                    publish_experdata(
                        pythonid=str(client.pythonid or job.get("pythonid") or ""),
                        job_id=job_id,
                        progress_percent=percent,
                        progress_text=text,
                        current_step=step,
                        exper_id=exper_ref,
                        measures=measures,
                    )
                )
            except Exception as exc:
                logger.warning("MQTT progress 失败: %s", exc)
            # HTTPS 始终补一枪：MQTT 本地入队假成功时任务页仍能更新
            https_ok = False
            try:
                client.progress(
                    job_id,
                    progress_percent=percent,
                    progress_text=text,
                    current_step=step,
                    measures=measures,
                )
                https_ok = True
            except Exception as exc:
                if not mqtt_ok:
                    logger.warning("HTTPS progress 兜底失败: %s", exc)
                else:
                    logger.debug("HTTPS progress 跳过: %s", exc)
            if not mqtt_ok and not https_ok:
                release_uplink(progress_mark)

        from pathlib import Path as _Path

        from agent.config import _repo_root as _agent_repo_root

        root = _Path(repo_root) if repo_root else _agent_repo_root()
        result = runner.run(job, on_progress)
        # 结案学箱体：MQTT 优先 → HTTPS 兜底；HTTPS 仍幂等补报告元数据
        proto_status = {
            "success": "OK",
            "aborted": "NG",
            "failed": "FAIL",
        }.get(str(result.get("status") or "").lower(), "FAIL")
        from agent.job_dedupe import claim_uplink, release_uplink

        end_mark = "end:{0}:{1}".format(job_id, proto_status)
        end_claimed = claim_uplink(end_mark)
        mqtt_end_ok = False
        https_end_ok = False
        if not end_claimed:
            logger.info("结案已上报过，跳过重复通道 job=%s status=%s", job_id, proto_status)
        else:
            try:
                from agent.mqtt_publish import publish_exper_auto_end

                mqtt_end_ok = bool(
                    publish_exper_auto_end(
                        pythonid=str(client.pythonid or job.get("pythonid") or ""),
                        job_id=job_id,
                        status=proto_status,
                        fail_reason=str(result.get("fail_reason") or ""),
                        result_summary=result.get("result_summary")
                        if isinstance(result.get("result_summary"), dict)
                        else None,
                    )
                )
            except Exception as exc:
                logger.debug("MQTT auto_end 跳过: %s", exc)
            try:
                client.done(
                    job_id,
                    status=result.get("status") or "failed",
                    fail_reason=result.get("fail_reason") or "",
                    result_summary=result.get("result_summary"),
                    report_meta=None,
                )
                https_end_ok = True
            except Exception as exc:
                if not mqtt_end_ok:
                    logger.warning("HTTPS done 兜底失败: %s", exc)
                else:
                    logger.debug("HTTPS done 跳过: %s", exc)
            if not mqtt_end_ok and not https_end_ok:
                release_uplink(end_mark)
            elif mqtt_end_ok or https_end_ok:
                # 终态已落库：清当前 job，避免分析/上传期间信号再发 aborted 盖写
                _current_job_id = None
        # 结案通道已认领过：后续报告上传仍走 HTTPS，不再重复 done
        # 先收集原始产出，再跑结案分析，最后统一上传（收集失败不阻断分析）
        try:
            from agent.reports import collect_report_files
            from utils.iot_data_analysis_bridge import (
                remember_analysis_input_dir,
                run_analysis_after_job,
            )

            summary = result.get("result_summary")
            if not isinstance(summary, dict):
                summary = {}
                result["result_summary"] = summary
            try:
                pre = collect_report_files(root, job_id, result)
                listed = list(summary.get("report_files") or [])
                have = {
                    str(x.get("path") if isinstance(x, dict) else x)
                    for x in listed
                }
                for p in pre:
                    s = str(p)
                    if s not in have:
                        listed.append({"path": s, "name": p.name})
                        have.add(s)
                summary["report_files"] = listed
            except Exception as exc:
                logger.warning("预收集报告失败（继续分析）: %s", exc)
            remember_analysis_input_dir(result, root)
            run_analysis_after_job(repo_root=root, job=job, result=result)
            da = (result.get("result_summary") or {}).get("data_analysis") or {}
            if da.get("skipped"):
                logger.warning("结案分析跳过: %s", da.get("reason") or "")
            elif da.get("ran") and not da.get("success"):
                logger.warning("结案分析失败: %s", da.get("reason") or "")
            elif da.get("success"):
                logger.info(
                    "结案分析成功 files=%s",
                    len(da.get("output_files") or []),
                )
            try:
                from agent.job_inbox import write_result

                write_result(root, int(job_id), result)
            except Exception:
                pass
        except Exception as exc:
            logger.warning("结案数据处理跳过: %s", exc)
        try:
            from agent.reports import collect_report_files

            for path in collect_report_files(root, job_id, result):
                try:
                    size_mb = path.stat().st_size / (1024 * 1024)
                    client.upload_report(job_id, str(path))
                    logger.info("已上传报告 %s (%.2f MB)", path.name, size_mb)
                except Exception as exc:
                    msg = str(exc)
                    if "413" in msg:
                        logger.warning(
                            "上传报告失败 %s (%.2f MB)：网关 413 体积超限，请调大 nginx client_max_body_size",
                            path.name,
                            path.stat().st_size / (1024 * 1024),
                        )
                    else:
                        logger.warning("上传报告失败 %s: %s", path.name, exc)
        except Exception as exc:
            logger.warning("收集报告失败: %s", exc)
        logger.info("任务 %s 结案: %s mqtt_end=%s", job_id, result.get("status"), mqtt_end_ok)
    except Exception as exc:
        logger.error("任务 %s 异常: %s\n%s", job_id, exc, traceback.format_exc())
        fail = str(exc)[:500]
        try:
            from agent.mqtt_publish import publish_exper_auto_end

            publish_exper_auto_end(
                pythonid=str(client.pythonid or job.get("pythonid") or ""),
                job_id=job_id,
                status="FAIL",
                fail_reason=fail,
            )
        except Exception:
            pass
        try:
            client.done(job_id, status="failed", fail_reason=fail)
        except Exception:
            pass
    finally:
        stop_hb.set()
        _current_job_id = None
        if not released_early["ok"]:
            mutex.release("agent")


def main(argv: Optional[list] = None) -> int:
    global _client_ref
    _setup_log()
    try:
        from agent.config import _repo_root
        from utils.iot_error_journal import install_error_journal

        install_error_journal(logger, base_dir=str(_repo_root()), hook_message_box=False)
    except Exception:
        logger.debug("报错流水安装跳过", exc_info=True)
    parser = argparse.ArgumentParser(description="Solar AutoTest IOT Agent（独立进程）")
    parser.add_argument("--config", default="", help="配置文件路径，默认 config/solar_agent.json")
    args = parser.parse_args(argv)

    try:
        from agent.bootstrap import migrate_bench_mqtt
        from agent.config import default_config_path

        cfg_file = Path(args.config) if args.config else default_config_path()
        if migrate_bench_mqtt(cfg_file):
            logger.info("已把 MQTT 改为公网 %s:%s", "www.laidecloud.com", 11883)
    except Exception as exc:
        logger.warning("MQTT 公网地址迁移跳过: %s", exc)

    try:
        cfg = load_config(args.config or None)
    except Exception as exc:
        logger.error("%s", exc)
        return 2

    try:
        from agent.mqtt_publish import configure as configure_mqtt

        configure_mqtt(cfg.mqtt)
    except Exception as exc:
        logger.warning("MQTT 配置加载失败: %s", exc)

    host = socket.gethostname()
    pythonid = ""
    machine_id = ""
    try:
        import json
        from agent.config import default_config_path

        p = Path(args.config) if args.config else default_config_path()
        raw = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        pythonid = str(raw.get("pythonid") or "").strip()
        machine_id = str(raw.get("machine_id") or "").strip()
    except Exception:
        pass

    try:
        from agent.instruments_snapshot import set_identity

        set_identity(host_name=host, machine_id=machine_id, python_id=pythonid)
    except Exception:
        pass

    # 没网也先用上次拉成功的配置档和命令库
    try:
        from utils.local_pulled_config import restore_pulled_config

        restore_pulled_config()
    except Exception:
        logger.debug("本机配置档读取失败", exc_info=True)

    # 启动时拉取台架参数记忆（仪器/试验上次保存）
    try:
        from utils.iot_bench_prefs import pull_from_cloud

        pulled = pull_from_cloud()
        if pulled:
            logger.info(
                "已同步工控机参数记忆 instruments=%s testTypes=%s",
                len(pulled.get("instruments") or []),
                len(pulled.get("testParamsByType") or {}),
            )
    except Exception as exc:
        logger.debug("prefs pull skipped: %s", exc)

    # 无令牌也可先 WebSocket 上线，便于「添加设备」发现
    try:
        from agent.ws_gateway import start_presence

        if pythonid and cfg.iot_base:
            start_presence(
                iot_base=cfg.iot_base,
                pythonid=pythonid,
                machine_id=machine_id,
                host_name=host,
            )
            logger.info("WebSocket 上线 pythonid=%s", pythonid)
    except Exception as exc:
        logger.warning("WebSocket 上线失败: %s", exc)

    # MQTT 订阅开测命令（WS 离线时仍可收 startexper）
    try:
        from agent.mqtt_subscribe import start_subscriber

        if pythonid:
            start_subscriber(pythonid=pythonid, cfg=cfg.mqtt)
    except Exception as exc:
        logger.warning("MQTT 订阅启动失败: %s", exc)

    if not cfg.agent_token or cfg.agent_token.startswith("请填写"):
        logger.info("尚无 agent_token，进入等待「添加设备」领取令牌…")
        from agent.bootstrap import claim_once, config_has_token, resolve_iot_base, _is_local_iot

        while True:
            ok, msg, _ = claim_once()
            if ok and config_has_token():
                try:
                    cfg = load_config(args.config or None)
                except Exception as exc:
                    logger.warning("重新加载配置失败: %s", exc)
                if cfg.agent_token and not cfg.agent_token.startswith("请填写"):
                    if not _is_local_iot(cfg.iot_base):
                        logger.info("%s", msg)
                        break
            logger.info("%s", msg)
            time.sleep(5.0)

    client = IotSolarClient(cfg.iot_base, cfg.agent_token, pythonid=pythonid)
    _client_ref = client
    mutex = LocalMutex(cfg.mutex_file)
    try:
        from agent.config import _repo_root as _agent_repo_root

        repo_root = _agent_repo_root()
    except Exception:
        repo_root = Path(__file__).resolve().parents[1]

    def _on_signal(signum, _frame):
        logger.warning("收到信号 %s，准备退出并结案当前任务", signum)
        _abort_current_on_exit(f"Agent 进程收到信号 {signum} 退出")
        raise SystemExit(0)

    for sig in (getattr(signal, "SIGINT", None), getattr(signal, "SIGTERM", None)):
        if sig is None:
            continue
        try:
            signal.signal(sig, _on_signal)
        except Exception:
            pass

    report_version = cfg.agent_version
    try:
        from utils.app_version import read_app_version

        pkg = read_app_version()
        if pkg and pkg != "源码未打包":
            report_version = pkg
    except Exception:
        report_version = cfg.agent_version
    logger.info(
        "Solar Agent 启动 base=%s mode=%s version=%s host=%s pythonid=%s",
        cfg.iot_base,
        cfg.resolved_execution_mode,
        report_version,
        host,
        pythonid or client.pythonid,
    )

    # 启动时清掉「关软件残留」的死锁，否则会永久跳过领任务
    try:
        if mutex.clear_if_stale(ttl_sec=0):
            logger.info("已清理陈旧互斥锁（持有进程已退出）")
    except Exception:
        pass

    try:
        from agent.live_curve_uplink import start_uplink

        start_uplink(client, root=repo_root)
    except Exception as exc:
        logger.warning("曲线增量上行未启动: %s", exc)

    interval = max(3.0, float(cfg.poll_interval_sec))
    while True:
        try:
            mutex.clear_if_stale()
        except Exception:
            pass
        data = mutex._read()
        owner = str((data or {}).get("owner") or "")
        agent_busy = owner == "agent"
        try:
            _do_heartbeat(
                client,
                agent_version=report_version,
                host_name=host,
                busy=agent_busy,
                status_json_path=str(repo_root / "status.json"),
                mutex_owner=owner,
            )
        except Exception as exc:
            logger.warning("心跳失败: %s", exc)
            time.sleep(interval)
            continue

        if owner == "ui":
            # 追加/连接阶段 status 还不是「进行中」。锁的持有进程还活着就不要清，
            # 否则下一拍心跳会把刚开跑的试验收成「本机无试验占用」。
            local_st = ""
            try:
                from utils.iot_run_snapshot import build_run_snapshot_from_status

                snap_ui = build_run_snapshot_from_status(str(repo_root / "status.json"))
                local_st = str((snap_ui or {}).get("status") or "").strip()
            except Exception:
                local_st = ""
            logger.info("本机 UI 占用中，本轮不领任务（status=%s）", local_st or "-")
            time.sleep(interval)
            continue

        try:
            from utils.iot_run_snapshot import desktop_run_still_active

            if desktop_run_still_active(str(repo_root / "status.json")):
                logger.info("本机试验进度仍在更新，本轮不领任务")
                time.sleep(interval)
                continue
        except Exception:
            pass

        if agent_busy:
            time.sleep(interval)
            continue

        try:
            job = None
            via = ""
            try:
                from agent import ws_gateway

                job = ws_gateway.pop_pending_job()
                if job:
                    via = "ws"
            except Exception:
                job = None
            if not job:
                try:
                    from agent import mqtt_subscribe

                    job = mqtt_subscribe.pop_pending_job()
                    if job:
                        via = "mqtt"
                except Exception:
                    job = None
            # WS/MQTT 优先；仍应用 HTTPS claim 兜底。
            # 否则「实验开测只入队、推送丢失」时任务会永久停在排队中。
            if not job:
                job = client.claim_next()
                if job:
                    via = "http-fallback"
        except Exception as exc:
            logger.warning("领任务失败: %s", exc)
            time.sleep(interval)
            continue

        if job:
            logger.info(
                "领取任务 experid=%s type=%s title=%s via=%s",
                job.get("experid") or job.get("id"),
                job.get("testType"),
                job.get("title"),
                via or ("ws" if job.get("type") == "startexper" else "http"),
            )
            # WS/MQTT startexper：归一化 id/params（勿把 experiments.id 当 solar_jobs.id）
            try:
                from agent.job_normalize import normalize_startexper_job

                job = normalize_startexper_job(job)
            except Exception:
                pass
            if not int((job or {}).get("id") or 0):
                logger.warning("任务缺少 solar_jobs.id，跳过 via=%s", via)
                time.sleep(interval)
                continue
            # HTTPS 补领：若刚被 WS/MQTT 接手则跳过，避免双跑
            if via == "http-fallback":
                try:
                    from agent.job_dedupe import remember_job

                    if not remember_job(int(job.get("id") or 0)):
                        logger.info(
                            "HTTPS 补领跳过：任务 %s 已由 WS/MQTT 接手",
                            job.get("id"),
                        )
                        time.sleep(interval)
                        continue
                except Exception:
                    pass
            run_once_job(
                client,
                mutex,
                job,
                dry_run=cfg.dry_run,
                execution_mode=cfg.resolved_execution_mode,
                repo_root=repo_root,
                agent_version=report_version,
                host_name=host,
                heartbeat_interval_sec=float(cfg.heartbeat_interval_sec or 15),
            )

        time.sleep(interval)


if __name__ == "__main__":
    # 允许 python -m agent 与直接脚本
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    raise SystemExit(main())
