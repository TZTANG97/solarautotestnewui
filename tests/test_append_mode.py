# -*- coding: utf-8 -*-
"""同项重复追加 / 跨项追加。"""
from __future__ import annotations

from utils.append_mode import (
    apply_append_mode,
    begin_append_attempt,
    clear_append_session,
    commit_append_if_success,
    ensure_queue_end_marker,
    finalize_successful_append,
    resolve_append_mode,
    should_refresh_progress_on_project_switch,
)
from utils.test_queue_markers import is_queue_end_row, parse_queue_segments


def test_empty_queue_always_overwrite_even_if_count_high():
    """跑完后队列空、计数仍>0：必须覆盖重建，不能误走同项追加。"""
    flag, change, label = resolve_append_mode(
        project_name="谐波电流",
        local_count=3,
        queue=[],
        project_now="谐波电流",
    )
    assert flag == "0"
    assert change == "0"
    assert label == "覆盖"


def test_first_append_overwrites_when_queue_empty():
    flag, change, label = resolve_append_mode(
        project_name="谐波电流", local_count=0, queue=[], project_now=""
    )
    assert (flag, change, label) == ("0", "0", "覆盖")


def test_reset_same_project_overwrites_leftover_queue():
    """重置后计数为 0、队列还在：必须覆盖，不能停在第 1 次跨项追加。"""
    flag, change, label = resolve_append_mode(
        project_name="静态QU",
        local_count=0,
        queue=[["AC", "write", "OUTP ON"]],
        project_now="静态QU",
    )
    assert (flag, change, label) == ("0", "0", "覆盖")


def test_clear_append_session_drops_queue_and_project():
    g = {
        "strArrayTest": [["AC", "write", "OUTP ON"]],
        "strArrayTestStep": [[]],
        "strAddTestFlag": "1",
        "project_change": "1",
        "project_now": "静态QU",
        "test_program": [["12", "WT3000"]],
        "total_save_file": 2,
        "wt_config_nums": 3,
    }
    clear_append_session(g)
    assert g["strArrayTest"] == []
    assert g["project_now"] == ""
    assert g["strAddTestFlag"] == "0"
    assert g["wt_config_nums"] == 0
    flag, change, _label = resolve_append_mode(
        project_name="动态QU",
        local_count=0,
        queue=g["strArrayTest"],
        project_now=g["project_now"],
    )
    assert (flag, change) == ("0", "0")


def test_same_project_second_round_keeps_queue():
    flag, change, label = resolve_append_mode(
        project_name="谐波电流",
        local_count=1,
        queue=[["AC", "write", "OUTP ON"]],
        project_now="谐波电流",
    )
    assert flag == "1"
    assert change == "0"
    assert label == "追加"


def test_cross_project_does_not_wipe():
    flag, change, label = resolve_append_mode(
        project_name="电压闪变",
        local_count=0,
        queue=[["AC", "write", "OUTP ON"]],
        project_now="谐波电流",
    )
    assert flag == "1"
    assert change == "1"
    assert label == "跨项追加"


def test_open_other_dialog_must_not_rewrite_project_now():
    """回归：开「过欠压」页不得把 project_now 改成过欠压，否则下一追加覆盖谐波队列。"""
    g = {
        "strArrayTest": [
            ["AC", "write", "OUTP ON"],
            ["QUEUE", "end_test", "谐波电流", "0", "", "", "", "", "", ""],
        ],
        "project_now": "谐波电流",
        "strAddTestFlag": "1",
    }
    # 模拟旧 bug：chooseDetailDialog 把 project_now 写成当前下拉
    poisoned = dict(g)
    poisoned["project_now"] = "过欠压_过欠频"
    poisoned["strAddTestFlag"] = "0"
    bad = resolve_append_mode(
        project_name="过欠压_过欠频",
        local_count=0,
        queue=poisoned["strArrayTest"],
        project_now=poisoned["project_now"],
    )
    assert bad[2] == "覆盖"

    # 正确：开页不改 project_now
    good = resolve_append_mode(
        project_name="过欠压_过欠频",
        local_count=0,
        queue=g["strArrayTest"],
        project_now=g["project_now"],
    )
    assert good == ("1", "1", "跨项追加")


def test_switch_project_keeps_queue_progress_action():
    assert (
        should_refresh_progress_on_project_switch(
            current_count=0, queue=[["AC"]], running=False
        )
        == "keep_queue"
    )
    assert (
        should_refresh_progress_on_project_switch(
            current_count=0, queue=[], running=False
        )
        == "clear"
    )
    assert (
        should_refresh_progress_on_project_switch(
            current_count=2, queue=[["AC"]], running=False
        )
        == "rebuild"
    )


def test_cross_project_two_segments_then_run_order():
    """谐波 → 过欠压：两段 QUEUE 标记保留，命令顺序不断档。"""
    g = {"strArrayTest": [], "project_now": "", "strSettingTestFlag": "0"}
    g["strArrayTest"].extend([["AC", "write", "HARM1"], ["WT", "write", "h.csv"]])
    prev = begin_append_attempt(g)
    g["strSettingTestFlag"] = "1"
    assert commit_append_if_success(g, "谐波电流", prev)
    assert g["project_now"] == "谐波电流"

    flag, change, label = apply_append_mode(
        g, project_name="过欠压_过欠频", local_count=0
    )
    assert (flag, change, label) == ("1", "1", "跨项追加")
    before = len(g["strArrayTest"])
    g["strArrayTest"].extend([["AC", "write", "OVUF1"], ["WT", "write", "o.csv"]])
    prev2 = begin_append_attempt(g)
    g["strSettingTestFlag"] = "1"
    assert commit_append_if_success(g, "过欠压_过欠频", prev2)

    segs = parse_queue_segments(g["strArrayTest"])
    assert [s["name"] for s in segs] == ["谐波电流", "过欠压_过欠频"]
    assert before >= 2
    assert any(r[2] == "HARM1" for r in g["strArrayTest"])
    assert any(r[2] == "OVUF1" for r in g["strArrayTest"])
    # 谐波命令仍在过欠压之前
    i_h = next(i for i, r in enumerate(g["strArrayTest"]) if r[2] == "HARM1")
    i_o = next(i for i, r in enumerate(g["strArrayTest"]) if r[2] == "OVUF1")
    assert i_h < i_o


def test_cross_when_count_positive_but_switching():
    flag, change, label = resolve_append_mode(
        project_name="重连",
        local_count=2,
        queue=[["Upper_WT_Config"]],
        project_now="谐波电流",
    )
    assert (flag, change) == ("1", "1")


def test_finalize_writes_queue_marker_for_segments():
    g = {
        "strArrayTest": [["AC", "write", "OUTP ON"], ["WT", "write", "xxx"]],
        "project_now": "",
    }
    finalize_successful_append(g, "谐波电流", pause_after=False)
    assert g["project_now"] == "谐波电流"
    assert is_queue_end_row(g["strArrayTest"][-1])

    # 同项再追加一轮：新命令接在上一标记后，再打新标记 → 两段同名
    g["strArrayTest"].extend([["AC", "query", "*IDN?"]])
    ensure_queue_end_marker(g, "谐波电流", pause_after=True)
    ends = [r for r in g["strArrayTest"] if is_queue_end_row(r)]
    assert len(ends) == 2
    assert ends[-1][3] == "1"

    # 跨项：新试验命令后再打标记
    g["strArrayTest"].extend([["AC", "write", "OUTP OFF"]])
    finalize_successful_append(g, "电压闪变", pause_after=False)
    segs = parse_queue_segments(g["strArrayTest"])
    assert len(segs) >= 3
    assert segs[0]["name"] == "谐波电流"
    assert segs[-1]["name"] == "电压闪变"


def test_apply_append_mode_writes_globals():
    g = {"strArrayTest": [["x"]], "project_now": "谐波电流"}
    flag, change, label = apply_append_mode(
        g, project_name="电压闪变", local_count=0
    )
    assert flag == "1" and change == "1" and "跨项" in label
    assert g["strAddTestFlag"] == "1"
    assert g["project_change"] == "1"


def test_reconnect_validation_failure_drops_the_new_rows(monkeypatch):
    import SCPITestWave as sw

    class _Box:
        def append(self, _text):
            pass

        def setText(self, _text):
            self.text = _text

    class _Ui:
        textEdit_ReturnMessage = _Box()

    class _Dialog:
        label_append_count = _Box()

    sw.ui = _Ui()
    sw.uithaichonglian = _Dialog()
    sw.strArrayTest = [["KEEP"]]
    sw.strArrayTestStep = [[["STEP"]]]
    sw.test_program = [["PROG"]]
    sw.strSettingTestFlag = "1"
    sw.strAddTestFlag = "1"
    sw.project_now = "重连"
    sw.project_change = "0"
    sw.chonglian_append_count = 1
    monkeypatch.setattr(sw, "_sync_start_end_buttons", lambda: None)
    monkeypatch.setattr(sw, "_snapshot_dewetron_append", lambda _name: None)

    def _bad_send():
        sw.strArrayTest.append(["NEW"])
        sw.test_program.append(["NEWP"])
        sw.strArrayTestStep = []
        sw.strSettingTestFlag = "0"

    monkeypatch.setattr(sw, "thaichonglianSend", _bad_send)
    sw.thaichonglianAppend()
    assert sw.strArrayTest == [["KEEP"]]
    assert sw.test_program == [["PROG"]]
    assert sw.strArrayTestStep == [[["STEP"]]]
    assert sw.chonglian_append_count == 1
    assert sw.strSettingTestFlag == "1"


def test_failed_append_puts_the_previous_queue_back():
    from utils.append_mode import restore_append_lists, snapshot_append_lists

    g = {
        "strArrayTest": [["KEEP"]],
        "strArrayTestStep": [[["STEP"]]],
        "test_program": [["PROG"]],
    }
    saved = snapshot_append_lists(g)
    g["strArrayTest"] = [["KEEP"], ["NEW"]]
    g["test_program"] = [["PROG"], ["NEWP"]]
    g["strArrayTestStep"] = []
    restore_append_lists(g, saved)
    assert g["strArrayTest"] == [["KEEP"]]
    assert g["test_program"] == [["PROG"]]
    assert g["strArrayTestStep"] == [[["STEP"]]]
    g["strArrayTest"][0][0] = "TOUCHED"
    assert saved["strArrayTest"][0][0] == "KEEP"


def test_failed_send_does_not_finalize_on_stale_flag():
    """上次成功残留 flag=1 时，本轮失败不得再写 QUEUE 标记。"""
    g = {
        "strSettingTestFlag": "1",
        "strArrayTest": [["AC", "write", "OUTP ON"]],
        "project_now": "谐波电流",
    }
    prev = begin_append_attempt(g)
    assert prev == "1"
    assert g["strSettingTestFlag"] == "0"
    # 模拟 Send 校验失败：不置回 1
    ok = commit_append_if_success(g, "谐波电流", prev)
    assert ok is False
    assert g["strSettingTestFlag"] == "1"  # 恢复，开测按钮逻辑仍可用
    assert not is_queue_end_row(g["strArrayTest"][-1])


def test_success_send_finalizes_after_clear():
    g = {
        "strSettingTestFlag": "1",
        "strArrayTest": [["AC", "write", "OUTP ON"], ["WT", "write", "x"]],
        "project_now": "",
    }
    prev = begin_append_attempt(g)
    g["strSettingTestFlag"] = "1"  # Send 成功
    assert commit_append_if_success(g, "电压闪变", prev) is True
    assert g["project_now"] == "电压闪变"
    assert is_queue_end_row(g["strArrayTest"][-1])


class _FakeLazyDialog:
    """模拟 setup.main_setup.LazyDialog：未创建时 __getattr__ 会建页。"""

    def __init__(self, real_ui=None):
        self._real_dialog = None
        self._real_ui = real_ui
        self.create_calls = 0

    @property
    def is_created(self) -> bool:
        return self._real_dialog is not None

    def ensure(self):
        self.create_calls += 1
        self._real_dialog = object()
        if self._real_ui is None:
            self._real_ui = type("UI", (), {})()
        return self._real_dialog, self._real_ui

    def __getattr__(self, name):
        self.ensure()
        return getattr(self._real_ui, name)


def test_finalize_does_not_instantiate_lazy_dialogs():
    """回归：追加收尾扫 ui* 时不得触发未打开试验页的 LazyDialog 创建（否则主线程假死）。"""

    class _BoomUi:
        def __getattr__(self, name):
            raise AssertionError(f"must not touch ui attr {name}")

    lazy = _FakeLazyDialog(_BoomUi())
    other = _FakeLazyDialog(_BoomUi())
    g = {
        "strArrayTest": [["AC", "write", "OUTP ON"]],
        "project_now": "",
        "uiThaiBoom": lazy,
        "uiThaiOther": other,
    }
    finalize_successful_append(g, "电压闪变", pause_after=None)
    assert lazy.create_calls == 0 and lazy.is_created is False
    assert other.create_calls == 0 and other.is_created is False
    assert is_queue_end_row(g["strArrayTest"][-1])


def test_finalize_reads_pause_from_created_ui_only():
    class _FakeCb:
        def __init__(self, checked):
            self._checked = checked

        def isChecked(self):
            return self._checked

    ready_ui = type("UI", (), {"checkBox_PauseAfterNext": _FakeCb(True)})()
    ready = _FakeLazyDialog(ready_ui)
    ready.ensure()
    sleeping = _FakeLazyDialog()
    g = {
        "strArrayTest": [["AC", "write", "OUTP ON"]],
        "uiThaiReady": ready,
        "uiThaiSleeping": sleeping,
    }
    ensure_queue_end_marker(g, "电压闪变", pause_after=None)
    assert sleeping.create_calls == 0 and sleeping.is_created is False
    assert is_queue_end_row(g["strArrayTest"][-1])
    assert g["strArrayTest"][-1][3] == "1"
