# -*- coding: utf-8 -*-
"""过载、防逆流、过频降载、欠频升载、有功调度：积木下发和对话框同一套计数。"""
import importlib.util
import sys
import types
from pathlib import Path

from utils.ac_scpi_commands import append_ac_startup_setpoints
from utils.blockly_command_profile import CommandProfileStore
from utils.blockly_dispatch import execute_blockly_row, try_dispatch_blockly
from utils.time_helpers import SetTimeFunction

_CLASSIC = None


def _load_classic():
    global _CLASSIC
    if _CLASSIC is not None:
        return _CLASSIC
    iot = r"E:\IOT\iot"
    if iot not in sys.path:
        sys.path.insert(0, iot)
    try:
        import sqlalchemy  # noqa: F401
    except ImportError:
        sa = types.ModuleType("sqlalchemy")
        sa.select = lambda *args, **kwargs: None
        sys.modules["sqlalchemy"] = sa
        ext = types.ModuleType("sqlalchemy.ext")
        sys.modules["sqlalchemy.ext"] = ext
        async_mod = types.ModuleType("sqlalchemy.ext.asyncio")

        class AsyncSession:
            pass

        async_mod.AsyncSession = AsyncSession
        sys.modules["sqlalchemy.ext.asyncio"] = async_mod
    try:
        from app.models.command import Command  # noqa: F401
    except Exception:
        import app  # noqa: F401

        models = types.ModuleType("app.models")
        models.__path__ = []
        sys.modules["app.models"] = models
        command_mod = types.ModuleType("app.models.command")

        class Command:
            pass

        class CommandClass:
            pass

        command_mod.Command = Command
        command_mod.CommandClass = CommandClass
        sys.modules["app.models.command"] = command_mod
        equ_mod = types.ModuleType("app.models.equ_command")

        class EquCommand:
            pass

        equ_mod.EquCommand = EquCommand
        sys.modules["app.models.equ_command"] = equ_mod
    path = Path(r"E:\IOT\iot\app\services\solar_blockly_classic.py")
    spec = importlib.util.spec_from_file_location("_iot_classic_power", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _CLASSIC = module
    return module


def _store():
    store = CommandProfileStore(persist=False)
    store.replace(
        {
            "equId": "AC1",
            "equFirmName": "ITECH",
            "equNum": "IT7800",
            "deviceType": "ac",
            "matched": True,
            "commands": [
                {"key": "VOLT", "comContent": "VOLT {1}", "mode": "write"},
                {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
                {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
            ],
        }
    )
    store.replace(
        {
            "equId": "DC1",
            "equFirmName": "ITECH",
            "equNum": "IT6000",
            "deviceType": "dc",
            "matched": True,
            "commands": [
                {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
            ],
        }
    )
    return store


def _base(**extra):
    data = {
        "comboBox_S1_AC_2": "三相",
        "comboBox_S1_AC": "开启",
        "textEdit_S1_AC_VOLT": "230",
        "textEdit_S1_AC_VOLT_2": "230",
        "textEdit_S1_AC_VOLT_3": "230",
        "textEdit_S1_AC_FR": "50",
        "textEdit_S1_ACWaitTIME": "3",
        "comboBox_S1_ACWaitTIME": "秒",
        "textEdit_S1_TIME": "1",
        "comboBox_S1_TIME": "分钟",
        "checkBox_S1": True,
        "checkBox_S1_DC1": True,
        "comboBox_S1_DC1": "开启",
        "textEdit_S1_DC1_VOLT": "400",
        "textEdit_S1_DC1_CURR": "10",
        "textEdit_S1_DC1_Voc": "450",
        "textEdit_S1_DC1_Isc": "12",
        "textEdit_S1_DC1_PF": "80",
        "checkBox_S2": True,
        "radio_wt": True,
        "radio_dewetron": False,
        "radioButton_S2_WT3000": True,
        "radioButton_S2_WT1800": False,
        "radioButton_S2_WT1806E": False,
        "radioButton_S2_WT5000": False,
        "checkBox_S_End": True,
        "checkBox_S_End_DC1": True,
        "comboBox_S_End_AC": "关闭",
        "comboBox_S_End_DC1": "关闭",
        "checkBox_S_END": True,
        "checkBox_S_END_DC1": True,
        "comboBox_S_END_AC": "关闭",
        "checkBox_S5": True,
        "comboBox_S5_AC": "关闭",
        "checkBox_S5_DC1": True,
        "comboBox_S5_DC1": "关闭",
    }
    data.update(extra)
    return data


def _code(test_type, widgets):
    return _load_classic().build_classic_workspace_code(
        ac_equ_id="AC1",
        bench_equ_id="B1",
        dc_equ_id="DC1",
        wt_equ_id="WT1",
        test_blockly_name="solar_%s" % test_type,
        test_type=test_type,
        widgets=widgets,
    )


def _dispatch(code, widgets, mode):
    body = {"executionMode": mode, "blocklyCode": code}
    body.update(widgets)
    installed = []
    handled, msg, detail = try_dispatch_blockly(
        body,
        log=lambda _line: None,
        install_rows=installed.append,
        store=_store(),
    )
    rows = installed[0] if installed else []
    return handled, msg, detail, rows


def _startup(widgets):
    rows = []
    append_ac_startup_setpoints(
        rows,
        widgets["comboBox_S1_AC_2"],
        widgets["textEdit_S1_AC_VOLT"],
        widgets["textEdit_S1_AC_VOLT_2"],
        widgets["textEdit_S1_AC_VOLT_3"],
        widgets["textEdit_S1_AC_FR"],
        chroma_61800=False,
    )
    return [row[2] for row in rows] + ["OUTP ON"]


def _until_outp_on(rows):
    found = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write":
            found.append(row[2])
            if row[2] == "OUTP ON":
                break
    return found


def _outp_dwell(rows):
    for row in rows:
        if row[0] == "AC" and row[1] == "write" and row[2] == "OUTP ON":
            return row[9]
    return None


def _walk(rows):
    total = 0
    for row in rows:
        assert len(row) >= 10, row
        if row[1] == "write":
            assert str(row[2]).strip(), row
        if row[0] == "BLOCKLY" and row[1] == "wait":
            assert row[3] == str(int(float(row[3])))
            assert execute_blockly_row(row, sleep_fn=lambda _sec: None) == "ok"
            total += int(row[3])
            assert row[0] != "AC"
        for col in (8, 9):
            raw = row[col]
            if raw in ("", None):
                continue
            total += int(float(raw))
    return total


def _offs(rows):
    ac_at = dc_at = None
    for index, row in enumerate(rows):
        if row[1] != "write" or str(row[2]).strip() != "OUTP OFF":
            continue
        if row[0] == "AC" and ac_at is None:
            ac_at = index
        if str(row[0]).startswith("DC") and dc_at is None:
            dc_at = index
    return ac_at, dc_at


def _boot_tenths(widgets):
    return int(SetTimeFunction(float(widgets["textEdit_S1_TIME"]), widgets["comboBox_S1_TIME"]))


def _blockly_waits(rows):
    return [int(row[3]) for row in rows if row[0] == "BLOCKLY" and row[1] == "wait"]


def _query_dwell(rows, col):
    found = []
    for row in rows:
        if row[1] != "query" or row[2] != "*IDN?":
            continue
        raw = row[col]
        if raw in ("", None):
            continue
        found.append(int(float(raw)))
    return found


def _assert_common(widgets, rows, *, outp_dwell):
    assert _until_outp_on(rows) == _startup(widgets)
    assert _outp_dwell(rows) == outp_dwell
    waits = _blockly_waits(rows)
    assert waits[0] == _boot_tenths(widgets)
    ac_at, dc_at = _offs(rows)
    assert ac_at is not None and dc_at is not None and ac_at < dc_at
    assert any("SOL:USER:VMP" in str(row[2]) for row in rows)
    assert _walk(rows) > 0


def test_dialog_append_does_not_dispatch():
    cases = {
        "overload": _base(
            checkBox_S3=True,
            textEdit_S3_TIME_2="30",
            comboBox_S3_TIME_2="秒",
            comboBox_S3_record_mode="一条线连续录（单文件）",
        ),
        "antibackflow": _base(checkBox_S3=True, textEdit_PowerLadder="100,40"),
        "guopinjiangzai": _base(
            checkBox_S3=True,
            textEdit_FrequencyLadder="50.2,50.5",
            textEdit_FrequencyLadder_VOLT="220",
            textEdit_FrequencyLadder_TIME="20",
            comboBox_FrequencyLadder_TIME="秒",
        ),
        "qianpinshengzai": _base(
            textEdit_FrequencyLadder="49.5@8@30,49@12@60",
            textEdit_FrequencyLadder_TIME="20",
            comboBox_FrequencyLadder_TIME="秒",
        ),
        "activep": _base(checkBox_S3=True, textEdit_PowerLadder="100,60"),
    }
    for key, widgets in cases.items():
        code = _code(key, widgets)
        handled, _msg, detail, rows = _dispatch(code, widgets, "dialog_append")
        assert handled is False
        assert detail == {}
        assert rows == []


def test_overload_matches_dialog_measure():
    widgets = _base(
        checkBox_S3=True,
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    handled, msg, detail, rows = _dispatch(_code("overload", widgets), widgets, "blockly_interpret")
    assert handled is True
    assert msg == "ok_blockly_dispatch"
    assert detail.get("appended") is True
    assert not detail.get("errors")
    _assert_common(widgets, rows, outp_dwell="")
    assert _query_dwell(rows, 9) == [300]
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)


def test_overload_split_measure_uses_column_7():
    widgets = _base(
        checkBox_S3=True,
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        comboBox_S3_record_mode="分开录（多文件/逐点存盘）",
    )
    handled, msg, _detail, rows = _dispatch(_code("overload", widgets), widgets, "blockly_interpret")
    assert handled is True and msg == "ok_blockly_dispatch"
    assert _query_dwell(rows, 7) == [300]
    assert not any(row[6] == "ASYNC_START" for row in rows)


def test_guopin_comma_list_keeps_shared_dwell():
    widgets = _base(
        checkBox_S3=True,
        textEdit_FrequencyLadder="50.2,50.5",
        textEdit_FrequencyLadder_VOLT="220",
        textEdit_FrequencyLadder_TIME="20",
        comboBox_FrequencyLadder_TIME="秒",
    )
    handled, msg, detail, rows = _dispatch(
        _code("guopinjiangzai", widgets), widgets, "blockly_interpret"
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail.get("appended") is True
    _assert_common(widgets, rows, outp_dwell=30)
    assert _freq_dwells(rows) == [("50.2", 200), ("50.5", 200)]
    assert _record_marks(rows) == ["ASYNC_START", "WAIT_END"]
    assert sum(1 for row in rows if str(row[2]).startswith("VOLT 220")) == 1
    assert sum(1 for row in rows if "SOL:USER:IMP" in str(row[2])) == 1
    # 连续录 StopTime = 2 点 × 20 秒 + 15 秒缓冲
    wt = next(row for row in rows if row and row[0] == "Upper_WT_Config")
    assert wt[4]["textEdit_StopTime"] == "00:00:55"


def test_guopin_each_point_dwells_three_minutes():
    """积木「采集/驻留 3 min」是每个频率点各驻留 3 分钟，不是整段只采一次。"""
    widgets = _base(
        checkBox_S3=True,
        checkBox_S2=True,
        comboBox_S3_record_mode="一条线连续录（单文件）",
        textEdit_FrequencyLadder="50,50.25,50.7,51.15,50.7,50.25,50",
        textEdit_FrequencyLadder_VOLT="230",
        textEdit_FrequencyLadder_TIME="3",
        comboBox_FrequencyLadder_TIME="分钟",
    )
    handled, msg, detail, rows = _dispatch(
        _code("guopinjiangzai", widgets), widgets, "blockly_interpret"
    )
    assert handled is True, msg
    assert detail.get("appended") is True
    dwells = _freq_dwells(rows)
    assert len(dwells) == 7
    assert all(dwell == 1800 for _freq, dwell in dwells)
    wt = next(row for row in rows if row and row[0] == "Upper_WT_Config")
    # 7 × 180 秒 + 15 秒 = 1275 秒 = 00:21:15
    assert wt[4]["textEdit_StopTime"] == "00:21:15"


def test_qianpin_at_power_splits_points():
    widgets = _base(
        comboBox_S1_AC_2="单相",
        checkBox_S3=True,
        textEdit_FrequencyLadder="49.5@8@30,49@12@60",
        textEdit_FrequencyLadder_VOLT="220",
        textEdit_FrequencyLadder_TIME="20",
        comboBox_FrequencyLadder_TIME="秒",
    )
    handled, msg, detail, rows = _dispatch(
        _code("qianpinshengzai", widgets), widgets, "blockly_interpret"
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail.get("appended") is True
    _assert_common(widgets, rows, outp_dwell=30)
    assert _freq_dwells(rows) == [("49.5", 80), ("49", 120)]
    assert _record_marks(rows) == ["ASYNC_START", "WAIT_END"]
    assert sum(1 for row in rows if str(row[2]) == "VOLT 220") == 2
    # 起始功率没有另写直流曲线，仍只有上电那一条。
    assert sum(1 for row in rows if "SOL:USER:IMP" in str(row[2])) == 1


def test_activep_power_steps():
    widgets = _base(
        checkBox_S3=True,
        checkBox_S3_DC1=True,
        textEdit_PowerLadder="100,60",
        textEdit_DcPowerPct="100",
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    handled, msg, detail, rows = _dispatch(_code("activep", widgets), widgets, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail.get("appended") is True
    _assert_common(widgets, rows, outp_dwell=30)
    imps = [str(row[2]) for row in rows if "SOL:USER:IMP" in str(row[2])]
    assert imps == ["SOL:USER:IMP 8", "SOL:USER:IMP 10", "SOL:USER:IMP 6"]
    assert _query_dwell(rows, 9) == [300, 300]
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)


def test_activep_without_step1_keeps_the_only_power_step():
    widgets = _base(
        checkBox_S1=False,
        checkBox_S3=True,
        checkBox_S3_DC1=True,
        textEdit_PowerLadder="100",
        textEdit_DcPowerPct="100",
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    handled, msg, detail, rows = _dispatch(_code("activep", widgets), widgets, "blockly_interpret")
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert not detail.get("errors")
    imps = [str(row[2]) for row in rows if "SOL:USER:IMP" in str(row[2])]
    assert "SOL:USER:IMP 10" in imps
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)
    assert _query_dwell(rows, 9) == [300]


def test_antibackflow_steps_and_operator_wait():
    widgets = _base(
        comboBox_S1_AC_2="单相",
        checkBox_S3=True,
        checkBox_S3_DC1=True,
        textEdit_PowerLadder="100,40",
        checkBox_S5_1=True,
        checkBox_S5_2=False,
        checkBox_S5_3=False,
        checkBox_S5_4=True,
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        textEdit_OpWait="10",
        comboBox_OpWait="秒",
        textEdit_DcPowerPct="100",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    handled, msg, detail, rows = _dispatch(
        _code("antibackflow", widgets), widgets, "blockly_interpret"
    )
    assert handled is True, msg
    assert msg == "ok_blockly_dispatch"
    assert detail.get("appended") is True
    _assert_common(widgets, rows, outp_dwell=30)
    assert _blockly_waits(rows) == [600, 100]
    imps = [str(row[2]) for row in rows if "SOL:USER:IMP" in str(row[2])]
    assert "SOL:USER:IMP 8" in imps
    assert "SOL:USER:IMP 10" in imps
    assert "SOL:USER:IMP 4" in imps
    assert _query_dwell(rows, 9).count(300) == 2
    assert 100 in _query_dwell(rows, 9)
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)


def _replace_last(code, old, new):
    index = code.rfind(old)
    assert index >= 0, old
    return code[:index] + new + code[index + len(old) :]


def test_overload_sentence_overrides_stale_form():
    widgets = _base(
        checkBox_S3=True,
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    code = _replace_last(_code("overload", widgets), "write^VOLT^230^;", "write^VOLT^241^;")
    code = _replace_last(code, "write^FREQ^50^;", "write^FREQ^49^;")
    code = _replace_last(code, "write^MeasTime^30^s;", "write^MeasTime^12^s;")
    handled, msg, detail, rows = _dispatch(code, widgets, "blockly_interpret")
    assert handled is True, msg
    assert not detail.get("errors")
    assert widgets["textEdit_S1_AC_VOLT"] == "230"
    assert widgets["textEdit_S1_AC_FR"] == "50"
    assert widgets["textEdit_S3_TIME_2"] == "30"
    changed = dict(widgets)
    changed["textEdit_S1_AC_VOLT"] = "241"
    changed["textEdit_S1_AC_FR"] = "49"
    assert _until_outp_on(rows) == _startup(changed)
    assert _until_outp_on(rows) != _startup(widgets)
    assert _query_dwell(rows, 9) == [120]
    assert _outp_dwell(rows) == ""
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)


def test_guopin_sentence_overrides_stale_form():
    widgets = _base(
        checkBox_S3=True,
        textEdit_FrequencyLadder="50.2,50.5",
        textEdit_FrequencyLadder_VOLT="220",
        textEdit_FrequencyLadder_TIME="20",
        comboBox_FrequencyLadder_TIME="秒",
    )
    code = _replace_last(_code("guopinjiangzai", widgets), "50.2,50.5", "51.2,51.5")
    code = _replace_last(code, "write^VOLT^220^;", "write^VOLT^210^;")
    code = _replace_last(code, "write^MeasTime^20^s;", "write^MeasTime^8^s;")
    code = _replace_last(code, "write^FREQ^50^;", "write^FREQ^49^;")
    handled, msg, detail, rows = _dispatch(code, widgets, "blockly_interpret")
    assert handled is True, msg
    assert not detail.get("errors")
    assert widgets["textEdit_FrequencyLadder"] == "50.2,50.5"
    assert widgets["textEdit_FrequencyLadder_VOLT"] == "220"
    changed = dict(widgets)
    changed["textEdit_S1_AC_FR"] = "49"
    assert _until_outp_on(rows) == _startup(changed)
    assert _freq_dwells(rows) == [("51.2", 80), ("51.5", 80)]
    assert _record_marks(rows) == ["ASYNC_START", "WAIT_END"]
    assert sum(1 for row in rows if str(row[2]).startswith("VOLT 210")) == 1
    assert sum(1 for row in rows if str(row[2]).startswith("VOLT 220")) == 0


def test_qianpin_sentence_overrides_stale_form():
    widgets = _base(
        comboBox_S1_AC_2="单相",
        checkBox_S3=True,
        textEdit_FrequencyLadder="49.5@8@30,49@12@60",
        textEdit_FrequencyLadder_VOLT="220",
        textEdit_FrequencyLadder_TIME="20",
        comboBox_FrequencyLadder_TIME="秒",
    )
    code = _replace_last(
        _code("qianpinshengzai", widgets),
        "49.5@8@30,49@12@60",
        "48@5@20,47.5@6@40",
    )
    code = _replace_last(code, "write^VOLT^220^;", "write^VOLT^215^;")
    code = _replace_last(code, "write^MeasTime^20^s;", "write^MeasTime^99^s;")
    handled, msg, detail, rows = _dispatch(code, widgets, "blockly_interpret")
    assert handled is True, msg
    assert not detail.get("errors")
    assert widgets["textEdit_FrequencyLadder"] == "49.5@8@30,49@12@60"
    assert _freq_dwells(rows) == [("48", 50), ("47.5", 60)]
    assert _record_marks(rows) == ["ASYNC_START", "WAIT_END"]
    assert sum(1 for row in rows if str(row[2]) == "VOLT 215") == 2
    assert sum(1 for row in rows if "SOL:USER:IMP" in str(row[2])) == 1


def test_activep_sentence_overrides_stale_form():
    widgets = _base(
        checkBox_S3=True,
        checkBox_S3_DC1=True,
        textEdit_PowerLadder="100,60",
        textEdit_DcPowerPct="100",
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    code = _replace_last(_code("activep", widgets), "100,60", "50,25")
    code = _replace_last(code, "write^MeasTime^30^s;", "write^MeasTime^15^s;")
    code = _replace_last(code, "write^VOLT^230^;", "write^VOLT^241^;")
    handled, msg, detail, rows = _dispatch(code, widgets, "blockly_interpret")
    assert handled is True, msg
    assert not detail.get("errors")
    assert widgets["textEdit_PowerLadder"] == "100,60"
    changed = dict(widgets)
    changed["textEdit_S1_AC_VOLT"] = "241"
    assert _until_outp_on(rows) == _startup(changed)
    imps = [str(row[2]) for row in rows if "SOL:USER:IMP" in str(row[2])]
    assert imps == ["SOL:USER:IMP 8", "SOL:USER:IMP 5", "SOL:USER:IMP 2.5"]
    assert _query_dwell(rows, 9) == [150, 150]
    assert any(row[6] == "ASYNC_START" for row in rows)
    assert any(row[6] == "WAIT_END" for row in rows)


def test_antibackflow_sentence_overrides_stale_form():
    widgets = _base(
        comboBox_S1_AC_2="单相",
        checkBox_S3=True,
        checkBox_S3_DC1=True,
        textEdit_PowerLadder="100,40",
        checkBox_S5_1=True,
        checkBox_S5_2=False,
        checkBox_S5_3=False,
        checkBox_S5_4=False,
        textEdit_S3_TIME_2="30",
        comboBox_S3_TIME_2="秒",
        textEdit_OpWait="10",
        comboBox_OpWait="秒",
        textEdit_DcPowerPct="100",
        comboBox_S3_record_mode="一条线连续录（单文件）",
    )
    code = _replace_last(_code("antibackflow", widgets), "100,40", "80,20")
    code = _replace_last(code, "write^VOLT^230^;", "write^VOLT^241^;")
    handled, msg, detail, rows = _dispatch(code, widgets, "blockly_interpret")
    assert handled is True, msg
    assert not detail.get("errors")
    assert widgets["textEdit_PowerLadder"] == "100,40"
    changed = dict(widgets)
    changed["textEdit_S1_AC_VOLT"] = "241"
    assert _until_outp_on(rows) == _startup(changed)
    imps = [str(row[2]) for row in rows if "SOL:USER:IMP" in str(row[2])]
    assert imps == ["SOL:USER:IMP 8", "SOL:USER:IMP 8", "SOL:USER:IMP 2"]
    assert _query_dwell(rows, 9).count(300) == 2


def _freq_dwells(rows):
    last = None
    found = []
    for row in rows:
        if row[0] == "AC" and row[1] == "write" and str(row[2]).startswith("FREQ "):
            last = str(row[2]).split()[1]
            continue
        if last and row[0] == "AC" and row[1] == "query" and row[9] not in ("", None):
            found.append((last, int(float(row[9]))))
            last = None
    return found


def _record_marks(rows):
    return [
        row[6]
        for row in rows
        if row[1] == "query" and row[6] in ("ASYNC_START", "WAIT_END")
    ]
