# -*- coding: utf-8 -*-
"""台架本地开测 → IOT 登记。"""
from __future__ import annotations

from types import SimpleNamespace

from utils.iot_local_run import (
    adopt_cloud_job,
    bench_is_running,
    current_local_job_id,
    handoff_has_awaiting_job,
    notify_local_run_finished,
    notify_local_run_started,
)


def test_active_awaiting_skips_local_register(monkeypatch):
    """云端仍在等本局结束时，禁止再登记 local_ui（否则会秒成功云单并双开）。"""
    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting={"job_id": 42}, _job_ctx=None)
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setitem(
        __import__("sys").modules,
        "__main__",
        SimpleNamespace(_iot_ui_handoff_svc=None),
    )
    assert handoff_has_awaiting_job() is True


def test_handoff_visible_when_running_as_main(monkeypatch):
    """python SCPITestWave.py 时 svc 在 __main__；空壳 SCPITestWave 不得掩盖。"""
    import utils.iot_local_run as mod

    live = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting={"job_id": 111}, _job_ctx=None),
        ui=object(),
        strArrayTest=[],
    )
    shell = SimpleNamespace(_iot_ui_handoff_svc=None)
    monkeypatch.setitem(__import__("sys").modules, "__main__", live)
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", shell)
    assert mod._scpi_mod() is live
    assert handoff_has_awaiting_job() is True

    class _ImmediateThread:
        def __init__(self, target=None, args=(), kwargs=None, daemon=None, name=None):
            self._target = target
            self._args = args or ()
            self._kwargs = kwargs or {}

        def start(self):
            if self._target:
                self._target(*self._args, **self._kwargs)

    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    called = []
    released = []
    monkeypatch.setattr(mod, "_do_start", lambda *_a, **_k: called.append(1))
    monkeypatch.setattr(
        mod, "release_previous_cloud_job_for_new_round", lambda: released.append(42) or 42
    )
    # release 没清掉 _awaiting 时，旧云任务不能再吞掉本机新开
    with mod._lock:
        mod._state["job_id"] = None
        mod._state["exper_id"] = None
    notify_local_run_started("过欠压_过欠频")
    assert released == [42]
    assert called == [1]
    assert live._iot_ui_handoff_svc._awaiting is None

    called = []
    released = []
    live._iot_ui_handoff_svc._awaiting = {"job_id": 111}
    monkeypatch.setattr(mod, "_do_start", lambda *_a, **_k: called.append(1))
    monkeypatch.setattr(
        mod, "release_previous_cloud_job_for_new_round", lambda: released.append(42) or 42
    )
    notify_local_run_started("过载能力测试")
    assert released == [42]
    assert called == [1]


def test_handoff_job_ctx_skips_during_start_test(monkeypatch):
    """start_test 调用瞬间 _awaiting 还没写，靠 _job_ctx 防重复登记。"""
    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting=None, _job_ctx={"job_id": 7})
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    assert handoff_has_awaiting_job() is True
    called = []
    monkeypatch.setattr(mod, "_do_start", lambda *_a, **_k: called.append(1))
    notify_local_run_started("过载能力测试")
    assert called == []


def test_handoff_no_awaiting_allows_start(monkeypatch):
    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting=None, _job_ctx=None)
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    assert handoff_has_awaiting_job() is False

    called = []

    def _capture(name, widgets=None, *args, **kwargs):
        called.append(name)

    monkeypatch.setattr(mod, "_do_start", _capture)

    class _ImmediateThread:
        def __init__(self, target=None, args=(), kwargs=None, daemon=None, name=None):
            self._target = target
            self._args = args or ()
            self._kwargs = kwargs or {}

        def start(self):
            if self._target:
                self._target(*self._args, **self._kwargs)

    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    notify_local_run_started("过载能力测试")
    assert called == ["过载能力测试"]


def test_notify_finished_noop_without_job(monkeypatch):
    import utils.iot_local_run as mod

    with mod._lock:
        mod._state["job_id"] = None
        mod._state["exper_id"] = None
    called = []

    def _boom(*_a, **_k):
        called.append(1)

    monkeypatch.setattr(mod, "_do_done", _boom)
    monkeypatch.setattr(mod, "_job_id_from_status_json", lambda: None)
    notify_local_run_finished(aborted=False)
    assert called == []
    assert current_local_job_id() is None


def test_notify_finished_falls_back_to_status_json(monkeypatch):
    import utils.iot_local_run as mod

    with mod._lock:
        mod._state["job_id"] = None
        mod._state["exper_id"] = None
    called = []

    def _capture(job_id, aborted):
        called.append((job_id, aborted))

    class _ImmediateThread:
        def __init__(self, target=None, args=(), kwargs=None, daemon=None, name=None):
            self._target = target
            self._args = args or ()

        def start(self):
            if self._target:
                self._target(*self._args)

    monkeypatch.setattr(mod, "_do_done", _capture)
    monkeypatch.setattr(mod, "_job_id_from_status_json", lambda: 26)
    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    notify_local_run_finished(aborted=False)
    assert called == [(26, False)]
    assert current_local_job_id() == 26


def test_release_closes_awaiting_and_drops_status_job_id(monkeypatch, tmp_path):
    import json

    import utils.iot_local_run as mod

    closed = []

    class _Svc:
        _job_ctx = None
        _awaiting = {"job_id": 69}

        def finish_awaiting_as_new_round(self):
            closed.append(69)
            self._awaiting = None
            return 69

    fake_sw = SimpleNamespace(_iot_ui_handoff_svc=_Svc(), strTestStatusFlag="")
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    # 仍显示进行中：不能强结（避免追加开测误杀上一单）
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 69, "status": "进行中"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    assert mod.release_previous_cloud_job_for_new_round() is None
    assert closed == []

    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 69, "status": "已结束"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    assert mod.release_previous_cloud_job_for_new_round() == 69
    saved = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert "jobId" not in saved["project"]
    assert closed == [69]

    fake_sw.strTestStatusFlag = "运行"
    assert mod.release_previous_cloud_job_for_new_round() is None


def test_fresh_start_drops_previous_job_and_its_stop(monkeypatch, tmp_path):
    import json

    import utils.iot_local_run as mod
    from agent.job_inbox import is_superseded_job, list_stop_requests, write_stop_request

    fake_sw = SimpleNamespace(
        strTestStatusFlag="",
        strArrayTest=[],
        _iot_ui_handoff_svc=None,
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 80, "status": "进行中"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    write_stop_request(tmp_path, 80, reason="台架本地中止")
    with mod._lock:
        mod._state["job_id"] = 80
    assert mod.detach_previous_job_for_fresh_start() == 80
    saved = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert "jobId" not in saved["project"]
    assert list_stop_requests(tmp_path) == []
    assert mod.current_local_job_id() is None
    assert is_superseded_job(tmp_path, 80)


def test_fresh_start_keeps_current_handoff_job(monkeypatch, tmp_path):
    """云任务开跑时 status 已是本单：不可记进 superseded，否则 IOT 中止无效。"""
    import json

    import utils.iot_local_run as mod
    from agent.job_inbox import (
        is_superseded_job,
        list_stop_requests,
        remember_superseded_job,
        write_stop_request,
    )

    fake_sw = SimpleNamespace(
        strTestStatusFlag="",
        strArrayTest=[],
        _iot_ui_handoff_svc=SimpleNamespace(
            _awaiting={"job_id": 106},
            _job_ctx=None,
            _current_handoff_job_id=lambda: 106,
        ),
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 106, "status": "进行中"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    remember_superseded_job(tmp_path, 106)  # 模拟历史误标
    write_stop_request(tmp_path, 106, reason="IOT中止")
    with mod._lock:
        mod._state["job_id"] = 106
    assert mod.detach_previous_job_for_fresh_start() == 106
    saved = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert saved["project"]["jobId"] == 106
    assert not is_superseded_job(tmp_path, 106)
    # 本单停机单必须保留给 handoff
    assert [r.get("job_id") for r in list_stop_requests(tmp_path)] == [106]
    assert mod.current_local_job_id() == 106


def test_notify_started_skips_while_desktop_running(monkeypatch):
    """中途追加后再点开始：本机还在跑时不得新开 IOT 任务。"""
    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting=None, _job_ctx=None),
        strTestStatusFlag="运行",
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    called = []
    monkeypatch.setattr(mod, "_do_start", lambda *_a, **_k: called.append(1))
    monkeypatch.setattr(mod, "release_previous_cloud_job_for_new_round", lambda: called.append("rel"))
    with mod._lock:
        mod._state["job_id"] = 75
    notify_local_run_started("Test_PU")
    assert called == []
    assert current_local_job_id() == 75


def test_adopt_cloud_job_drops_previous_local_id(monkeypatch):
    import utils.iot_local_run as mod

    written = {}

    def _persist(job_id, exper_id=None):
        written["job"] = job_id
        written["exper"] = exper_id

    monkeypatch.setattr(mod, "_persist_local_job_ids", _persist)
    with mod._lock:
        mod._state["job_id"] = 67
        mod._state["exper_id"] = 1
    adopt_cloud_job(69, 3)
    assert written == {"job": 69, "exper": 3}
    assert current_local_job_id() is None


class _ImmediateThread:
    def __init__(self, target=None, args=(), kwargs=None, daemon=None, name=None):
        self._target = target
        self._args = args or ()
        self._kwargs = kwargs or {}

    def start(self):
        if self._target:
            self._target(*self._args, **self._kwargs)


def _reset_local_job_state():
    import utils.iot_local_run as mod

    with mod._lock:
        mod._state["job_id"] = None
        mod._state["exper_id"] = None
        mod._state["registering"] = False


def test_stale_cloud_job_not_running_calls_local_run_start(monkeypatch, tmp_path):
    """旧云任务已不在跑，但 release 因 status=进行中 不结案，_awaiting 仍在。

    本机新开必须调用 local_run_start。不连真实 IOT。
    """
    import json

    import utils.iot_local_run as mod

    class _Svc:
        def __init__(self):
            self._job_ctx = None
            self._awaiting = {"job_id": 88}
            self.finished = []

        def finish_awaiting_as_new_round(self):
            aw = self._awaiting if isinstance(self._awaiting, dict) else {}
            jid = int(aw.get("job_id") or 0)
            self.finished.append(jid)
            self._awaiting = None
            return jid or None

    svc = _Svc()
    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=svc,
        strTestStatusFlag="",
        strArrayTest=[],
        _run_progress_state={"status": "已结束", "started_at": 0},
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setitem(
        __import__("sys").modules,
        "__main__",
        SimpleNamespace(_iot_ui_handoff_svc=None),
    )
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 88, "status": "进行中"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    calls = []

    class FakeClient:
        def local_run_start(self, **kwargs):
            calls.append(kwargs)
            return {"jobId": 321, "experimentId": 12}

    monkeypatch.setattr(mod, "_build_client", lambda: FakeClient())
    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    _reset_local_job_state()
    notify_local_run_started("转换效率")
    assert svc.finished == [88]
    assert svc._awaiting is None
    assert len(calls) == 1
    assert calls[0]["test_type"] == "转换效率"
    assert current_local_job_id() == 321


def test_new_round_running_flag_without_job_still_registers(monkeypatch, tmp_path):
    """本局执行线程已把标志写成运行，但还没有本局任务号。

    release/detach 都会因「运行」提前返回，旧 _awaiting 仍在。不能当成上一轮还在跑。
    """
    import json

    import utils.iot_local_run as mod

    class _Svc:
        def __init__(self):
            self._job_ctx = None
            self._awaiting = {"job_id": 90}
            self.finished = []

        def finish_awaiting_as_new_round(self):
            jid = int((self._awaiting or {}).get("job_id") or 0)
            self.finished.append(jid)
            self._awaiting = None
            return jid or None

    svc = _Svc()
    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=svc,
        strTestStatusFlag="运行",
        strArrayTest=[],
        _run_progress_state={"status": "进行中", "started_at": 1},
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 90, "status": "进行中"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    calls = []

    class FakeClient:
        def local_run_start(self, **kwargs):
            calls.append(dict(kwargs))
            return {"jobId": 322, "experimentId": 13}

    monkeypatch.setattr(mod, "_build_client", lambda: FakeClient())
    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    _reset_local_job_state()
    notify_local_run_started("转换效率")
    assert svc.finished == [90]
    assert len(calls) == 1
    assert calls[0]["test_type"] == "转换效率"


def test_same_round_still_running_does_not_call_local_run_start_again(monkeypatch):
    """本局已有任务号且仍在执行：不再调用 local_run_start。"""
    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting=None, _job_ctx=None),
        strTestStatusFlag="运行",
        strArrayTest=[],
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    calls = []

    class FakeClient:
        def local_run_start(self, **kwargs):
            calls.append(kwargs)
            return {"jobId": 999}

    monkeypatch.setattr(mod, "_build_client", lambda: FakeClient())
    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    with mod._lock:
        mod._state["job_id"] = 75
        mod._state["exper_id"] = 3
    notify_local_run_started("转换效率")
    assert calls == []
    assert current_local_job_id() == 75
    _reset_local_job_state()


def test_register_failure_message_keeps_reason_hides_token(monkeypatch, tmp_path, capsys):
    import json

    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting=None, _job_ctx=None),
        strTestStatusFlag="",
        strArrayTest=[],
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"status": "已结束"}}, ensure_ascii=False),
        encoding="utf-8",
    )

    class FakeClient:
        def local_run_start(self, **kwargs):
            raise RuntimeError(
                "HTTP 503 /api/solar-autotest/agent/local-run/start: "
                "agent_token=SECRETTOKEN123 bench offline"
            )

    monkeypatch.setattr(mod, "_build_client", lambda: FakeClient())
    monkeypatch.setattr(mod.threading, "Thread", _ImmediateThread)
    _reset_local_job_state()
    notify_local_run_started("转换效率")
    out = capsys.readouterr().out
    assert "本地开测登记失败" in out
    assert "HTTP 503" in out
    assert "bench offline" in out
    assert "SECRETTOKEN123" not in out


def test_bench_running_if_either_signal_says_so(monkeypatch):
    """进度已是进行中、执行标志还没写成运行时，也算占用。"""
    fake_sw = SimpleNamespace(strTestStatusFlag="", strArrayTest=[])
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    assert bench_is_running("进行中") is True
    assert bench_is_running("人工等待") is True
    assert bench_is_running("待开始") is False
    fake_sw.strTestStatusFlag = "运行"
    assert bench_is_running("") is True
    assert bench_is_running("已结束") is True


def test_idle_bench_clears_stale_cloud_hold_when_status_json_still_running(monkeypatch, tmp_path):
    """status.json 仍是进行中、执行标志是空的：旧云任务要结掉，开始按钮不能被占用拦住。"""
    import json

    import utils.iot_local_run as mod
    from utils.iot_local_run import clear_stale_cloud_hold_for_idle_start

    class _Svc:
        def __init__(self):
            self._job_ctx = None
            self._awaiting = {"job_id": 88}

        def finish_awaiting_as_new_round(self):
            self._awaiting = None
            return 88

    svc = _Svc()
    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=svc,
        strTestStatusFlag="",
        strArrayTest=[],
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    monkeypatch.setitem(
        __import__("sys").modules,
        "__main__",
        SimpleNamespace(_iot_ui_handoff_svc=None),
    )
    monkeypatch.setattr(mod, "_repo_root", lambda: tmp_path)
    (tmp_path / "status.json").write_text(
        json.dumps({"project": {"jobId": 88, "status": "进行中"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    clear_stale_cloud_hold_for_idle_start()
    assert svc._awaiting is None
    assert handoff_has_awaiting_job() is False


def test_second_register_while_first_is_in_flight_does_not_open_another(monkeypatch):
    """登记线程还没写回任务号时，再进一次不能把这一单摘掉重开。"""
    import utils.iot_local_run as mod

    fake_sw = SimpleNamespace(
        _iot_ui_handoff_svc=SimpleNamespace(_awaiting=None, _job_ctx=None),
        strTestStatusFlag="",
        strArrayTest=[],
        _run_progress_state={"status": "进行中"},
    )
    monkeypatch.setitem(__import__("sys").modules, "SCPITestWave", fake_sw)
    calls = []

    class FakeClient:
        def local_run_start(self, **kwargs):
            calls.append(kwargs)
            return {"jobId": 75, "experimentId": 3}

    monkeypatch.setattr(mod, "_build_client", lambda: FakeClient())
    _reset_local_job_state()
    with mod._lock:
        mod._state["registering"] = True
        mod._state["job_id"] = 75
    notify_local_run_started("转换效率")
    assert calls == []
    assert current_local_job_id() == 75
    _reset_local_job_state()
