# -*- coding: utf-8 -*-
"""实时测量页的纯数据：解析一轮读数、滚动缓存、按已连接仪器读一帧。

不写文件。试验正在跑或正在录波时只看已有最新行，不再改 NUMERIC 通道。
"""
from __future__ import annotations

from typing import Dict, List, Mapping, MutableMapping, Optional, Sequence, Tuple


def parse_numeric_list(raw: str) -> List[float]:
    """把 VALUE? 回包收成浮点。开头的绝对时间（非数字）丢掉。"""
    text = str(raw or "").strip()
    if not text:
        return []
    if text.startswith(":"):
        parts = text.split(None, 1)
        text = parts[1] if len(parts) > 1 else ""
    out: List[float] = []
    for piece in text.split(","):
        token = piece.strip().strip('"').strip("'")
        if not token:
            continue
        try:
            out.append(float(token))
        except ValueError:
            # 日期和时间可能分成两段，开头的非数字都丢掉，避免占掉后面的测量列。
            if not out:
                continue
            out.append(float("nan"))
    return out


def zip_items(items: Sequence[str], values: Sequence[float]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for index, name in enumerate(items):
        if index >= len(values):
            break
        number = values[index]
        if number != number:
            continue
        key = str(name).strip()
        if key:
            out[key] = float(number)
    return out


def append_history(
    history: MutableMapping[str, List[float]],
    sample: Mapping[str, float],
    *,
    limit: int = 180,
) -> None:
    """勾选中的通道各追加一个点；本轮没有的通道补一个空位，曲线对齐。"""
    names = list(history.keys())
    for name in sample:
        if name not in history:
            history[name] = [float("nan")] * (len(history[names[0]]) if names else 0)
            names.append(name)
    if not names:
        return
    for name in list(history.keys()):
        history[name].append(float(sample[name]) if name in sample else float("nan"))
        if len(history[name]) > limit:
            del history[name][: len(history[name]) - limit]


def split_item_names(raw: str) -> List[str]:
    text = str(raw or "").strip()
    if text.startswith(":"):
        parts = text.split(None, 1)
        text = parts[1] if len(parts) > 1 else text
    names = []
    for piece in text.replace(";", ",").split(","):
        name = piece.strip().strip('"').strip("'")
        if name and not name.endswith("?"):
            names.append(name)
    return names


_wt_prepared: Dict[int, Tuple[str, ...]] = {}
_last_wt_model = "3000"
_model_by_ctrl: Dict[int, str] = {}
_extra_collectors: Dict[int, object] = {}

_WT_STYLE = {
    "3000": "Thai_WT3000E_Config",
    "1800": "Thai_WT1800_Config",
    "1806": "Thai_WT1806E_Config",
    "5000": "Thai_WT5000_Config",
}


def wt_style_for_model(model: str) -> str:
    return _WT_STYLE.get(str(model or "").strip(), _WT_STYLE["3000"])


def detect_connected_wt_model() -> str:
    """3000 / 1800 / 1806 / 5000。录波中不再问 *IDN?，沿用上次识别。"""
    ctrl = _controller_attr("wt3000_controller")
    if ctrl is not None:
        return model_for_controller(ctrl)
    return _last_wt_model


def _confirmed_model(raw: str) -> str:
    """只认回包里写明的型号。认不出时不要默认成 3000。"""
    text = str(raw or "").upper()
    for tag in ("5000", "1806", "1800", "3000"):
        if tag in text:
            return tag
    return ""


def model_for_controller(ctrl) -> str:
    """认出这一台功率计的型号。正在录波或试验占着仪器时不发 *IDN?。"""
    global _last_wt_model
    from devices.wt_data_collector import gathering_collector

    active = gathering_collector(ctrl)
    if active is not None:
        # U,/I,/TOTAL 才能确定是 3000。URMS 这一族分不出 1800、1806、5000，不能记成 1800。
        if _model_from_open_items(active.latest_item_map()) == "3000":
            _last_wt_model = "3000"
            _model_by_ctrl[id(ctrl)] = "3000"
            return "3000"
        return _model_by_ctrl.get(id(ctrl), "")
    cached = _model_by_ctrl.get(id(ctrl))
    if cached in _WT_STYLE:
        return cached
    collector = _idle_collector(ctrl, None)
    if collector is None or collector.is_gather.is_set() or _test_owns_meter(collector):
        return _model_by_ctrl.get(id(ctrl), "")
    raw = str(collector._query("*IDN?") or "").strip()
    model = _confirmed_model(raw)
    if not model:
        return _model_by_ctrl.get(id(ctrl), "")
    _last_wt_model = model
    _model_by_ctrl[id(ctrl)] = model
    return model


def _model_from_open_items(measures: Mapping[str, float]) -> str:
    """录波中的列名：带 TOTAL 或 U, / I, 是 3000；URMS 这一族是 1800/1806/5000。"""
    for key in measures:
        upper = str(key).upper()
        if ",TOTAL" in upper or upper.startswith("U,") or upper.startswith("I,"):
            return "3000"
        if upper.startswith(("URMS", "IRMS", "UK,", "UFND")):
            return "1800"
    return ""


def items_for_wt_checks(config: Mapping, model: str) -> List[str]:
    from utils.wt_scpi_items import items_from_wt_config

    payload = dict(config)
    payload["Style"] = wt_style_for_model(model)
    return items_from_wt_config(payload)


def tag_meter_sample(sample: Mapping[str, float], label: str) -> Dict[str, float]:
    """同一路 URMS,1 在两台功率计上各留一份，键名带上功率计。"""
    tag = str(label or "").strip() or "功率计"
    out: Dict[str, float] = {}
    for key, value in sample.items():
        name = str(key).strip()
        if not name:
            continue
        out[f"{name}|{tag}"] = float(value)
    return out


_WT_FUNC_ALIAS = {
    "URMS": "U",
    "IRMS": "I",
    "UK": "U",
    "IK": "I",
    "PK": "P",
    "SK": "S",
    "QK": "Q",
    "LAMBDAK": "LAMBDA",
    "PF": "LAMBDA",
    "WH": "WP",
    "WHP": "WP+",
    "WHM": "WP-",
}


def _split_meter_name(name: str) -> Tuple[str, str]:
    text = str(name or "").strip()
    if "|" in text:
        body, tag = text.rsplit("|", 1)
        tag = tag.strip()
        if tag.startswith("功率计"):
            return body.strip(), tag
    return text, ""


def canonical_wt_item(name: str) -> str:
    """把 WT3000 的 U,1,TOTAL 和 1800 的 URMS,1 收成同一个键。"""
    body, _tag = _split_meter_name(name)
    parts = [part.strip().upper() for part in body.split(",") if part.strip()]
    if not parts:
        return ""
    parts[0] = _WT_FUNC_ALIAS.get(parts[0], parts[0])
    if len(parts) >= 3 and parts[-1] == "TOTAL":
        parts = parts[:-1]
    if len(parts) >= 2 and parts[1].startswith("SIGM"):
        parts[1] = "SIGMA"
    return ",".join(parts)


def wanted_wt_keys(config: Mapping) -> set:
    """本页勾选在各型号上会发出的项，收成可比对的键。"""
    keys = set()
    for model in ("3000", "1800", "1806", "5000"):
        for item in items_for_wt_checks(config, model):
            key = canonical_wt_item(item)
            if key:
                keys.add(key)
    return keys


def filter_wt_sample(sample: Mapping[str, float], config: Mapping) -> Dict[str, float]:
    """试验录波会带回全部采集项。数据测量只留下本页勾选的量。"""
    wanted = wanted_wt_keys(config)
    if not wanted:
        return {}
    out: Dict[str, float] = {}
    for name, value in dict(sample or {}).items():
        if canonical_wt_item(name) in wanted:
            out[str(name)] = float(value)
    return out


def connected_wt_meters() -> List[Tuple[str, object]]:
    """已连接的功率计。试验正在这台上录波时，即使连接标志闪一下也算上。"""
    from devices.wt_data_collector import gathering_collector

    found: List[Tuple[str, object]] = []
    for label, attr in (("功率计1", "wt3000_controller"), ("功率计2", "wt2_controller")):
        ctrl = _controller_attr(attr)
        if ctrl is None:
            continue
        if getattr(ctrl, "connected", False) or gathering_collector(ctrl) is not None:
            found.append((label, ctrl))
    return found


def _controller_attr(attr: str):
    import sys

    for name in ("SCPITestWave", "__main__"):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        ctrl = getattr(mod, attr, None)
        if ctrl is not None:
            return ctrl
    try:
        from app.context import get_app_context

        return getattr(get_app_context(), attr, None)
    except Exception:
        return None


def read_wt_checks(config: Mapping) -> Tuple[Dict[str, float], str]:
    """功率计 1、功率计 2 各读一帧。试验录波时不再改 NUMERIC 测量项。"""
    meters = connected_wt_meters()
    if not meters:
        return {}, "WT 未连接"
    merged: Dict[str, float] = {}
    notes: List[str] = []
    for label, ctrl in meters:
        sample, note = _read_one_meter(ctrl, config, label)
        merged.update(tag_meter_sample(sample, label))
        if note:
            notes.append(note)
    return merged, " · ".join(notes) or "WT 实时"


def _test_owns_meter(collector=None) -> bool:
    """试验在跑，或这台采集器正在录波。数据查看这时不能改测量项。"""
    if collector is not None and collector.is_gather.is_set():
        return True
    import sys

    for name in ("SCPITestWave", "__main__"):
        mod = sys.modules.get(name)
        if mod is not None and getattr(mod, "strTestStatusFlag", "") == "运行":
            return True
    try:
        from utils.wt_scpi_session import recording_hold

        if recording_hold():
            return True
    except Exception:
        pass
    return False


def _read_one_meter(ctrl, config: Mapping, label: str) -> Tuple[Dict[str, float], str]:
    from devices.wt_data_collector import gathering_collector

    active = gathering_collector(ctrl)
    if active is not None:
        row = active.latest_item_map()
        if not row:
            return {}, f"{label} 试验录波中，还没有数。只看实时，不写文件"
        return row, f"{label} 试验录波，不写文件"
    collector = _idle_collector(ctrl, None)
    if collector is None:
        return {}, f"{label} 未连接"
    if _test_owns_meter(collector):
        _wt_prepared.pop(id(collector), None)
        row = collector.latest_item_map()
        if not row:
            return {}, f"{label} 试验进行中，还没有数。只看实时，不改测量项、不写文件"
        return row, f"{label} 试验进行中，只看已采到的数，不写文件"
    model = model_for_controller(ctrl)
    if model not in _WT_STYLE:
        return {}, f"{label} 没认出型号，没有改测量项，也不写文件"
    items = items_for_wt_checks(config, model)
    if not items:
        return {}, f"{label} 先勾选测量项"
    row, note = _sample_idle_wt(collector, items)
    if not row:
        return {}, f"{label} {note}" if note else f"{label} 没有读到数"
    return row, f"{label} WT{model}" + (f" {note}" if note and note != "实时" else "")


def _idle_collector(ctrl, logger):
    from utils.wt_scpi_session import ensure_collector

    shared = ensure_collector(logger)
    if shared is not None and getattr(shared, "_ctrl", None) is ctrl:
        return shared
    slot = _extra_collectors.get(id(ctrl))
    if slot is None or getattr(slot, "_ctrl", None) is not ctrl:
        from devices.wt_data_collector import WtScpiCollector

        slot = WtScpiCollector(ctrl, logger)
        slot.start()
        _extra_collectors[id(ctrl)] = slot
    return slot


def _configure_view_items(collector, wanted: Sequence[str]):
    """按勾选改测量项。试验占着仪器时返回 None，调用方只读已有数。"""
    from utils.wt_scpi_session import configure_live_meter

    key = tuple(wanted)
    if _wt_prepared.get(id(collector)) == key and not _test_owns_meter(collector):
        return True, "", ""
    result = configure_live_meter(
        collector,
        items=list(wanted),
        rate_text="500ms",
        save_path="",
    )
    if result is None:
        _wt_prepared.pop(id(collector), None)
        return None
    ok, _accepted, warnings = result
    if not ok:
        _wt_prepared.pop(id(collector), None)
        return False, collector.last_error() or "WT 测量项配置失败", ""
    _wt_prepared[id(collector)] = key
    note = "；".join(str(item) for item in warnings[:2]) if warnings else ""
    return True, "", note


def _sample_idle_wt(collector, items: Sequence[str]) -> Tuple[Dict[str, float], str]:
    """空闲功率计按本页勾选读一帧。不把点写入录波缓冲，也不设 CSV 路径。"""
    wanted = [str(item).strip() for item in items if str(item).strip()]
    if not wanted:
        return {}, "先勾选测量项"
    configured = _configure_view_items(collector, wanted)
    if configured is None:
        row = collector.latest_item_map()
        if not row:
            return {}, "试验进行中，没有改测量项，也不写文件"
        return row, "试验进行中，只看已采到的数，不写文件"
    ok, err, note = configured
    if not ok:
        return {}, err
    row = collector.peek_item_map()
    if not row:
        return {}, collector.last_error() or note or "WT 没有读到数"
    return row, note or "实时"


def read_snapshot(kind: str, items: Sequence[str]) -> Tuple[Dict[str, float], str]:
    """读一帧。返回 (通道->值, 状态说明)。"""
    from app.context import get_app_context

    ctx = get_app_context()
    if kind == "dew":
        return _read_dewetron(ctx, items)
    return _read_wt(ctx, items)


def _read_wt(ctx, items: Sequence[str]) -> Tuple[Dict[str, float], str]:
    from utils.wt_scpi_session import ensure_collector

    collector = ensure_collector(getattr(ctx, "logger", None))
    if collector is None:
        return {}, "WT 未连接"
    if collector.is_gather.is_set() or _test_owns_meter(collector):
        current = collector.latest_item_map()
        if items:
            wanted = {str(item).strip().upper() for item in items}
            current = {key: value for key, value in current.items() if key in wanted}
        if not current:
            return {}, "试验进行中，只看已采到的数，不写文件"
        return current, "试验正在录波，只显示已采到的数，不写文件"
    wanted = [str(item).strip() for item in items if str(item).strip()]
    if not wanted:
        return {}, "先勾选测量项"
    configured = _configure_view_items(collector, wanted)
    if configured is None:
        return {}, "试验进行中，只看已采到的数，不写文件"
    ok, err, note = configured
    if not ok:
        return {}, err
    row = collector.peek_item_map()
    if not row:
        return {}, collector.last_error() or note or "WT 没有读到数"
    return row, note or "实时"


def _read_dewetron(ctx, items: Sequence[str]) -> Tuple[Dict[str, float], str]:
    collector = getattr(ctx, "dewetron_collector", None)
    if collector is not None and collector.is_gather.is_set():
        return {}, "德威创正在录波，实时页暂停读取，避免和录波抢数据"
    ctrl = getattr(ctx, "dewetron_controller", None)
    if ctrl is None or not getattr(ctrl, "connected", False):
        return {}, "德威创未连接"
    wanted = [str(item).strip() for item in items if str(item).strip()]
    if not wanted:
        return {}, "先勾选测量项"
    query = getattr(ctrl, "query", None) or getattr(ctrl, "query_command", None)
    if query is None:
        return {}, "德威创没有查询接口"
    query(":NUM:NORM:ITEMs " + ",".join(wanted), timeout_ms=3000)
    raw = query(":NUM:NORM:VALue?", timeout_ms=3000)
    values = parse_numeric_list(str(raw or ""))
    if len(values) == len(wanted) + 1:
        values = values[1:]
    if not values:
        return {}, "德威创没有读到数"
    return zip_items(wanted, values), "德威创实时"


# Oxygen 电力组里试验员常用的项。没连上仪器时先列出这些，接上后再换成设备实际项。
# 元组是 (通道名, 默认是否勾选)。默认勾选和导出预设一致，其余在列表里可勾。
DEW_LIVE_GROUPS = (
    (
        "电压",
        (
            ("U1_tRMS", True),
            ("U2_tRMS", True),
            ("U3_tRMS", True),
            ("U_tRMS", False),
            ("U12_tRMS", False),
            ("U23_tRMS", False),
            ("U31_tRMS", False),
            ("U1_fundRMS", False),
            ("U2_fundRMS", False),
            ("U3_fundRMS", False),
            ("U1_THD", False),
            ("U2_THD", False),
            ("U3_THD", False),
            ("U1_fluc_Pst", False),
            ("U2_fluc_Pst", False),
            ("U3_fluc_Pst", False),
        ),
    ),
    (
        "电流",
        (
            ("I1_tRMS", True),
            ("I2_tRMS", True),
            ("I3_tRMS", True),
            ("I_tRMS", False),
            ("I1_fundRMS", False),
            ("I2_fundRMS", False),
            ("I3_fundRMS", False),
            ("I1_THD", False),
            ("I2_THD", False),
            ("I3_THD", False),
        ),
    ),
    (
        "功率",
        (
            ("P1_t", True),
            ("P2_t", True),
            ("P3_t", True),
            ("P_t", True),
            ("Q1_t", False),
            ("Q2_t", False),
            ("Q3_t", False),
            ("Q_t", True),
            ("Q_fund", False),
            ("S1_t", False),
            ("S2_t", False),
            ("S3_t", False),
            ("S_t", True),
        ),
    ),
    (
        "功率因数",
        (
            ("PF1_t", False),
            ("PF2_t", False),
            ("PF3_t", False),
            ("PF_t", True),
        ),
    ),
    (
        "频率",
        (("F_fund", True),),
    ),
    (
        "电能",
        (
            ("W1_t", False),
            ("W2_t", False),
            ("W3_t", False),
            ("W_t", False),
        ),
    ),
)


def read_dewetron_item_names() -> Tuple[List[str], str]:
    from app.context import get_app_context

    ctx = get_app_context()
    ctrl = getattr(ctx, "dewetron_controller", None)
    if ctrl is None or not getattr(ctrl, "connected", False):
        return [], "德威创未连接"
    query = getattr(ctrl, "query", None) or getattr(ctrl, "query_command", None)
    if query is None:
        return [], "德威创没有查询接口"
    raw = query(":NUM:NORM:ITEMs?", timeout_ms=3000)
    names = split_item_names(str(raw or ""))
    if not names:
        return [], "设备上还没有测量项，先在试验里点测试生效"
    return names, "已读取当前测量项"
