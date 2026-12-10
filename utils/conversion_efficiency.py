# -*- coding: utf-8 -*-
"""转换效率：交流源输出后，按电压点 × 功率百分比发电源曲线并录功率计。

指导书里的 5/10/20/25/30/50/75/100% 与静态 MPPT 的功率段相同，
但记录的是功率计效率，不是 MPPT 跟踪效率。文件名用 ConvEff。
"""
from __future__ import annotations

from typing import Any, Dict, List

from utils.static_mppt_commands import PN_PERCENT_CHECKS, build_static_mppt_bluesight_plan

POWER_PERCENTS = tuple(pct for _name, pct in PN_PERCENT_CHECKS)
# 指导书从轻载走到满载。勾选表本身是 100% 在前，这里只改转换效率的执行顺序。
SOP_POWER_ORDER = (5.0, 10.0, 20.0, 25.0, 30.0, 50.0, 75.0, 100.0)
FILE_PREFIX = "ConvEff"


def retag_static_mppt_plan(plan: Dict[str, Any], prefix: str = FILE_PREFIX) -> Dict[str, Any]:
    """把静态 MPPT 计划里的存盘名换成转换效率，不改原计划。"""
    cloned = dict(plan)

    def _swap(name: Any) -> str:
        return str(name).replace("StaticMPPT", prefix)

    cloned["file_names"] = [_swap(name) for name in (plan.get("file_names") or [])]
    metas: List[Dict[str, Any]] = []
    for meta in plan.get("point_metas") or []:
        item = dict(meta)
        if item.get("file"):
            item["file"] = _swap(item["file"])
        metas.append(item)
    cloned["point_metas"] = metas
    return cloned


def _measure_after_first_curve(commands: List[Any]) -> List[Any]:
    """连续录的开始标记改到第一段功率曲线发出之后。

    静态计划把 ASYNC_START 放在曲线前面。转换效率若那样开测，
    自动量程和积分会落在启机 100% 上，5% 还没发出。
    """
    start = None
    for index, row in enumerate(commands):
        if row and len(row) > 6 and str(row[6]).strip().upper() == "ASYNC_START":
            start = index
            break
    if start is None:
        return commands
    end = None
    for index in range(start + 1, len(commands)):
        row = commands[index]
        if not row:
            continue
        # 同一功率点会先给每一路写曲线。中间夹着 SYST:MODE，不能在第一路 STC 处停下。
        if str(row[0]).startswith("DC"):
            end = index
            continue
        if end is not None:
            break
    if end is None:
        return commands
    marker = commands.pop(start)
    insert_at = end if start < end else end + 1
    commands.insert(insert_at, marker)
    return commands


def build_conversion_efficiency_plan(ui, **kwargs) -> Dict[str, Any]:
    """功率从 5% 走到 100%。功率计配置带上两台有功，供开测时左右拼表。"""
    if "pn_order" not in kwargs:
        kwargs["pn_order"] = SOP_POWER_ORDER
    # 静态 MPPT 启机用额定 100%。转换效率要从 5% 轻载走起，不能先打满。
    kwargs["boot_at_first_point"] = True
    from utils.wt_pair_efficiency import merge_pair_into_config

    config = merge_pair_into_config(kwargs.get("wt_config_dict"), ui)
    from utils.wt_pair_efficiency import uses_one_meter, wiring_gap

    if uses_one_meter(ui):
        gap = wiring_gap(config.get("wt_pair") or {})
        if gap:
            return {"ok": False, "error": gap}
    kwargs["wt_config_dict"] = config
    plan = build_static_mppt_bluesight_plan(ui, **kwargs)
    plan = retag_static_mppt_plan(plan)
    plan["commands"] = _measure_after_first_curve(list(plan.get("commands") or []))
    from utils.wt_pair_efficiency import apply_user_save_target
    from utils.wt_recording_mode import patch_last_upper_wt_config

    apply_user_save_target(plan["commands"], ui)
    if plan.get("ok") and plan.get("wt_continuous"):
        # 页面上的停机时间是单台模板默认 5 分钟。到点会停表，后面的功率点驻留也会被跳过。
        patch_last_upper_wt_config(
            plan["commands"],
            stop_time=stop_time_for_measure(plan.get("measure_01s_total")),
        )
    return plan


def stop_time_for_measure(measure_01s) -> str:
    """按各功率点测量时长合计，再留 90 秒给启停。不用操作员填的停机时间。"""
    try:
        total_01s = int(measure_01s or 0)
    except (TypeError, ValueError):
        total_01s = 0
    stop_sec = max(20, int(round(total_01s / 10.0 + 90)))
    hours, rem = divmod(stop_sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return "%02d:%02d:%02d" % (hours, minutes, seconds)
