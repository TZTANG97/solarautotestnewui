# -*- coding: utf-8 -*-
"""转换效率发版前整段模拟。不连仪器。

按追加、开测、停录、写 CSV 的同一套规则走一遍：
每个功率段一个文件，停机时间跟这一段走，短段先关文件再发下一段曲线。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt5 import QtWidgets

from dialogs.Dialog_thaiconversioneff import Ui_Dialog_thaiconversioneff
from utils.conversion_efficiency import (
    SEGMENT_STOP_MARGIN_SEC,
    apply_segment_stop,
    build_conversion_efficiency_plan,
)
from utils.dc_parallel_batch import take_parallel_dc_writes
from utils.guochan_sim_matrix import DC_MODE_PREAMBLE
from utils.static_mppt_commands import make_static_mppt_iv_resolver
from utils.wt_pair_efficiency import apply_user_save_target, build_wired_table, rate_mismatch
from utils.wt_pair_session import _stop_seconds
from utils.wt_recording_mode import finalize_append_file_names, patch_last_upper_wt_config

# 录波线程停了之后，命令环最多再等这么久。超过就会先发下一段曲线。
WRAP_UP_SEC = 180.0
failures = []


def check(ok, message):
    print(("OK  " if ok else "FAIL") + "  " + message)
    if not ok:
        failures.append(message)


def _resolver():
    return make_static_mppt_iv_resolver(
        get_iv_fn=lambda *_args: ["BLUESIGHT:STC 1 111 0.8"],
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
        command_list_dc={brand: list(cmds) for brand, cmds in DC_MODE_PREAMBLE.items()},
    )


def _ui():
    dialog = QtWidgets.QDialog()
    ui = Ui_Dialog_thaiconversioneff()
    ui.setupUi(dialog)
    ui._apply_meter_idn("ac", "YOKOGAWA,WT1806E,1,1.0")
    ui._apply_meter_idn("dc", "YOKOGAWA,WT5000,1,1.0")
    ui.radioButton_ConvTwoMeters.setChecked(True)
    ui.checkBox_ConvM1_Ac1.setChecked(True)
    ui.checkBox_ConvM2_Dc1.setChecked(True)
    ac_page = ui._wtStacked.widget(2)
    dc_page = ui._convDcStack.widget(3)
    for name in ("checkBox_SetP", "checkBox_SetWP", "checkBox_SetElement1"):
        box = ac_page.findChild(QtWidgets.QCheckBox, name)
        if box is not None:
            box.setChecked(True)
        box = dc_page.findChild(QtWidgets.QCheckBox, name)
        if box is not None:
            box.setChecked(True)
    ac_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    dc_page.findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("100ms")
    ui.textEdit_ConvFileName.setPlainText("ConvEff")
    ui.textEdit_ConvSavePath.setPlainText(r"D:\EnergyTest\conv")
    return dialog, ui


def _plan(ui, **kwargs):
    from utils.Open_Save_ThaiWT1806E_Config import WT1806E_params_config
    from utils.Open_Save_ThaiXieBoDianLiu import _PageWidgetFinder

    page = _PageWidgetFinder(ui._wtStacked.widget(2))
    return build_conversion_efficiency_plan(
        ui,
        wt_config_dict=WT1806E_params_config(page),
        str_add_flag="0",
        project_change="0",
        dc_iv_resolver=_resolver(),
        per_dc_factor={"0": "Bluesight", "1": "Bluesight", "2": "Bluesight"},
        **kwargs,
    )


def _append_like_send(ui, plan, run_tag):
    """跟 thaiconversioneffSend 一样：名单加时分秒，再只改目录。"""
    commands = plan["commands"]
    names = finalize_append_file_names(plan.get("file_names") or [], run_tag=run_tag)
    patch_last_upper_wt_config(commands, file_list_text=",".join(names))
    apply_user_save_target(commands, ui, keep_file_names=True)
    stored = ""
    for row in commands:
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict):
            stored = str(row[4].get("textEdit_FileNameList") or "")
    return names, stored


def _walk(commands):
    """虚拟时钟。直流一批瞬间写完。功率段开录前改停机时间，录完才走下一条。"""
    config = None
    for row in commands:
        if row and row[0] == "Upper_WT_Config" and isinstance(row[4], dict):
            config = row[4]
    clock = 0.0
    index = 0
    files = []
    while index < len(commands):
        batch = take_parallel_dc_writes(commands[index:])
        if batch is not None:
            _groups, count = batch
            if files and clock < files[-1]["closed"]:
                files[-1]["leaked_dc"] = True
            index += count
            continue
        row = commands[index]
        token = str(row[3] if row and len(row) > 3 else "")
        col6 = row[6] if row and len(row) > 6 else ""
        if token.startswith("CONV_SEG|") and str(col6).strip():
            dwell = int(float(col6)) / 10.0
            apply_segment_stop(config, col6)
            stop = _stop_seconds(config)
            opened = clock
            record_end = opened + stop
            if stop > dwell + WRAP_UP_SEC:
                released = opened + dwell + WRAP_UP_SEC
            else:
                released = max(opened + dwell, record_end)
            files.append({
                "token": token,
                "dwell": dwell,
                "stop": stop,
                "opened": opened,
                "closed": record_end,
                "released": released,
                "leaked_dc": record_end > released + 1e-6,
            })
            clock = released
        else:
            wait = 0.0
            for slot in (6, 8, 9):
                if row and slot < len(row) and str(row[slot] or "").strip().lstrip("-").replace(".", "", 1).isdigit():
                    wait = max(wait, float(row[slot]) * 0.1)
            clock += wait
        index += 1
    return files


def _shared_stop_would_mix(files):
    """旧做法：所有段共用最长停机时间。短段的收尾等不及，下一段曲线会写进这个文件。"""
    if not files:
        return False
    longest = max(item["stop"] for item in files)
    for item in files:
        if longest > item["dwell"] + WRAP_UP_SEC:
            return True
    return False


def main():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    print("-- 默认整段：三电压八个功率点，每点 3 分钟 --")
    dialog, ui = _ui()
    plan = _plan(ui)
    check(plan.get("ok") is True, "两台更新率相同，可以追加")
    check(plan.get("wt_continuous") is False, "按功率段分文件，不是合成一个")
    check(len(plan.get("file_names") or []) == 24, "24 个文件")
    check(plan["file_names"][0] == "ConvEff_Vmin_P5", "第一个文件是 ConvEff_Vmin_P5")
    check(plan["file_names"][-1] == "ConvEff_Vmax_P100", "最后一个文件是 ConvEff_Vmax_P100")
    names, stored = _append_like_send(ui, plan, "104800")
    check(stored == ",".join(names), "追加后的名单还是这 24 个带时分秒的名字")
    check(all(name.endswith("_104800") for name in names), "每个文件名都带这一轮的时分秒")
    check("ConvEff," not in stored and not stored.endswith(",ConvEff"), "没有被收成前缀 ConvEff")
    segments = [
        row for row in plan["commands"]
        if row and str(row[3] if len(row) > 3 else "").startswith("CONV_SEG|")
    ]
    check(len(segments) == 24, "只有 24 条驻留会新开文件")
    check(
        all(str(row[6]).strip() for row in segments),
        "功率段驻留在测量列，段间等待不占这一列",
    )
    files = _walk(plan["commands"])
    check(len(files) == 24, "开测走出 24 个录波")
    check(all(abs(item["stop"] - (180 + SEGMENT_STOP_MARGIN_SEC)) < 1e-6 for item in files), "每段录 3 分 05 秒")
    check(all(not item["leaked_dc"] for item in files), "下一段直流曲线在这一段文件关掉之后")
    check(all(files[i]["closed"] <= files[i + 1]["opened"] + 1e-6 for i in range(len(files) - 1)), "文件时间不重叠")
    dialog.close()

    print("-- 只勾一个功率段，连追加两次 --")
    dialog, ui = _ui()
    for pct in (100, 75, 50, 30, 25, 20, 10):
        ui.staticMpptPanel.findChild(QtWidgets.QCheckBox, "checkBox_StaticPower_%s" % pct).setChecked(False)
    for band in ("Vnom", "Vmax"):
        getattr(ui, "checkBox_S1_DC1_%s" % band).setChecked(False)
    one = _plan(ui)
    check(one.get("ok") is True and one.get("file_names") == ["ConvEff_Vmin_P5"], "只剩 Vmin 5%")
    first_names, first_stored = _append_like_send(ui, one, "104800")
    second = _plan(ui)
    second_names, second_stored = _append_like_send(ui, second, "104812")
    check(first_stored == "ConvEff_Vmin_P5_104800", "第一次单点文件名留着时分秒")
    check(second_stored == "ConvEff_Vmin_P5_104812", "第二次单点是另一个文件")
    check(first_names != second_names, "两次单点不会写进同一个 ConvEff.csv")
    dialog.close()

    print("-- 1 分钟和 15 分钟放在同一次里 --")
    dialog, ui = _ui()
    for pct in (75, 50, 30, 25, 20, 10):
        ui.staticMpptPanel.findChild(QtWidgets.QCheckBox, "checkBox_StaticPower_%s" % pct).setChecked(False)
    for band in ("Vnom", "Vmax"):
        getattr(ui, "checkBox_S1_DC1_%s" % band).setChecked(False)
    power = ui.staticMpptPanel.tableWidget_StaticPower
    # 表序是 100、75、50、30、25、20、10、5。只留 100% 和 5%。
    power.item(0, 3).setText("15")
    power.item(7, 3).setText("1")
    mixed = _plan(ui)
    check(mixed.get("ok") is True, "长短段可以追加")
    check(
        [meta["pn_pct"] for meta in mixed["point_metas"]] == [5, 100],
        "先走 5%，再走 100%",
    )
    walked = _walk(mixed["commands"])
    check(len(walked) == 2, "两个功率段两个文件")
    check(abs(walked[0]["dwell"] - 60) < 1e-6 and abs(walked[0]["stop"] - 65) < 1e-6, "1 分钟的点录到 1 分 05 秒")
    check(abs(walked[1]["dwell"] - 900) < 1e-6 and abs(walked[1]["stop"] - 905) < 1e-6, "15 分钟的点录到 15 分 05 秒")
    check(walked[0]["stop"] != walked[1]["stop"], "两段停机时间不一样")
    check(not walked[0]["leaked_dc"] and not walked[1]["leaked_dc"], "短段文件先关，再发长段曲线")
    check(walked[1]["opened"] + 1e-6 >= walked[0]["closed"], "长段曲线不落在短段的录波里")
    check(_shared_stop_would_mix(walked), "若仍共用最长停机时间，这次短段会被下一段混进去")
    dialog.close()

    print("-- 更新率 --")
    dialog, ui = _ui()
    ui._convDcStack.widget(3).findChild(QtWidgets.QComboBox, "comboBox_ReplaceRate").setCurrentText("1s")
    blocked = _plan(ui)
    check(blocked.get("ok") is False and blocked.get("error") == rate_mismatch(ui), "两台更新率不同，追加被拦住")
    ui.radioButton_ConvOneMeter.setChecked(True)
    alone = _plan(ui)
    check(alone.get("ok") is True and rate_mismatch(ui) == "", "只用功率计 1 时不查功率计 2")
    dialog.close()

    print("-- 这一段的 CSV --")
    header, table, eta = build_wired_table(
        [
            {
                "label": "功率计1",
                "items": ["P,1", "WH,1"],
                "ac_elements": [1],
                "dc_elements": [],
                "gather_start": 1_700_000_000.0,
                "rows": [
                    (0.1, [float("nan"), float("nan")]),
                    (1.0, [100.0, 1.0]),
                    (2.0, [100.0, 11.0]),
                ],
            },
            {
                "label": "功率计2",
                "items": ["P,1", "WH,1"],
                "ac_elements": [],
                "dc_elements": [1],
                "gather_start": 1_700_000_000.0,
                "rows": [
                    (0.0, [float("nan"), float("nan")]),
                    (1.0, [50.0, 2.0]),
                    (2.0, [50.0, 42.0]),
                ],
            },
        ]
    )
    check(header[0] == "Abs Time" and header[1] == "Time [s]", "第一列是绝对时间")
    check(table[0][1] == "1.000", "开头空行去掉了，时间没有被改成从 0 开始")
    check("/" in table[0][0] and ":" in table[0][0], "绝对时间是日期加时分秒")
    check(abs(float(eta) - 0.25) < 1e-9, "效率用积分增量，10/40 = 0.25")
    check(table[0][-1] == table[-1][-1], "这一段每一行是同一个效率")

    print("")
    if failures:
        print("模拟未通过：%d 项" % len(failures))
        return 1
    print("模拟通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
