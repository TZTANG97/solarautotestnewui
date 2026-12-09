# -*- coding: utf-8 -*-
"""按功率计把当前交流源电压收到目标附近。

只处理这一档：不改页面上的目标，也不把补偿带进后面的电压点。
"""
from __future__ import annotations

from typing import Callable, Dict, Mapping, Optional, Tuple

TOLERANCE_V = 1.0
MAX_ATTEMPTS = 5
MAX_TRIM_V = 20.0
SETTLE_S = 2.0
_OFF_METER_V = 5.0


def quantize_volt(value: float) -> float:
    """交流源电压按 0.1 V 取整。"""
    snapped = round(float(value) / 0.1) * 0.1
    return round(snapped, 1)


def trim_setpoint(
    current: float,
    target: float,
    measured: float,
    *,
    limit: float = MAX_TRIM_V,
) -> float:
    """下一次源设定 = 当前设定 + (目标 − 功率计)，并限制在目标 ±limit。"""
    guess = float(current) + (float(target) - float(measured))
    lo = float(target) - float(limit)
    hi = float(target) + float(limit)
    if guess < lo:
        guess = lo
    elif guess > hi:
        guess = hi
    return quantize_volt(guess)


def meter_looks_off(measured: Mapping[int, float], targets: Mapping[int, float]) -> bool:
    """目标是正常网压，功率计却接近 0：输出没开或元件没接上。"""
    if not measured or not targets:
        return False
    if not any(float(targets[phase]) > 20.0 for phase in targets):
        return False
    return all(abs(float(measured[phase])) < _OFF_METER_V for phase in measured)


def voltage_tokens(model: str, elements) -> list:
    """WT3000 用 U,n,TOTAL，其余机型用 URMS,n。"""
    names = []
    for element in elements:
        number = int(element)
        if str(model or "") == "3000":
            names.append("U,%d,TOTAL" % number)
        else:
            names.append("URMS,%d" % number)
    return names


def _same_setpoints(left: Mapping[int, float], right: Mapping[int, float]) -> bool:
    if set(left) != set(right):
        return False
    return all(abs(float(left[phase]) - float(right[phase])) < 0.05 for phase in left)


def _within(measured: Mapping[int, float], targets: Mapping[int, float], tolerance: float) -> bool:
    return all(
        abs(float(measured[phase]) - float(targets[phase])) <= float(tolerance) + 1e-9
        for phase in targets
    )


def _format_phase(phase: int, target: float, measured: Optional[float], setpoint: float) -> str:
    meter = "—" if measured is None else "%.1f" % float(measured)
    return "相%d 目标 %.1f V，功率计 %s V，源设定 %.1f V" % (
        int(phase),
        float(target),
        meter,
        float(setpoint),
    )


def calibrate_current(
    targets: Mapping[int, float],
    write_volts: Callable[[Mapping[int, float]], Tuple[bool, str]],
    read_volts: Callable[[], Tuple[Optional[Mapping[int, float]], str]],
    sleep: Callable[[float], None],
    *,
    tolerance: float = TOLERANCE_V,
    attempts: int = MAX_ATTEMPTS,
    settle_s: float = SETTLE_S,
) -> Dict[str, object]:
    """写当前设定、等稳、读功率计，差过允差就按偏差再改源。

    最多 attempts 次。仍超差、功率计接近 0、或设定已经加不上去时停下，不再写。
    """
    wanted = {int(phase): float(value) for phase, value in targets.items()}
    if not wanted:
        return {"ok": False, "message": "没有要校准的电压", "setpoints": {}, "measured": {}, "attempts": 0}

    setpoints = {phase: quantize_volt(value) for phase, value in wanted.items()}
    measured: Dict[int, float] = {}
    used = 0
    for index in range(1, int(attempts) + 1):
        used = index
        ok, error = write_volts(setpoints)
        if not ok:
            return {
                "ok": False,
                "message": error or "交流源写入失败",
                "setpoints": dict(setpoints),
                "measured": dict(measured),
                "attempts": used,
            }
        sleep(float(settle_s))
        reading, error = read_volts()
        if not reading:
            return {
                "ok": False,
                "message": error or "功率计没有读到电压",
                "setpoints": dict(setpoints),
                "measured": {},
                "attempts": used,
            }
        measured = {}
        missing = []
        for phase in wanted:
            if phase not in reading:
                missing.append(str(phase))
                continue
            measured[phase] = float(reading[phase])
        if missing:
            return {
                "ok": False,
                "message": "功率计没有读到相 %s 的电压" % "、".join(missing),
                "setpoints": dict(setpoints),
                "measured": dict(measured),
                "attempts": used,
            }
        if meter_looks_off(measured, wanted):
            detail = "；".join(
                _format_phase(phase, wanted[phase], measured.get(phase), setpoints[phase])
                for phase in sorted(wanted)
            )
            return {
                "ok": False,
                "message": "功率计电压接近 0，已停止。先确认交流输出已打开，交流接在功率计元件 1/2/3。"
                + detail,
                "setpoints": dict(setpoints),
                "measured": dict(measured),
                "attempts": used,
            }
        if _within(measured, wanted, tolerance):
            detail = "；".join(
                _format_phase(phase, wanted[phase], measured.get(phase), setpoints[phase])
                for phase in sorted(wanted)
            )
            return {
                "ok": True,
                "message": "已校准到相差 %.0f V 以内。%s。页面上的目标电压没有改。"
                % (float(tolerance), detail),
                "setpoints": dict(setpoints),
                "measured": dict(measured),
                "attempts": used,
            }
        if index == int(attempts):
            break
        nxt = {
            phase: trim_setpoint(setpoints[phase], wanted[phase], measured[phase])
            for phase in wanted
        }
        if _same_setpoints(nxt, setpoints):
            detail = "；".join(
                _format_phase(phase, wanted[phase], measured.get(phase), setpoints[phase])
                for phase in sorted(wanted)
            )
            return {
                "ok": False,
                "message": "源设定无法再调（0.1 V 步进或已到目标 ±%.0f V），已停止。%s"
                % (MAX_TRIM_V, detail),
                "setpoints": dict(setpoints),
                "measured": dict(measured),
                "attempts": used,
            }
        setpoints = nxt

    detail = "；".join(
        _format_phase(phase, wanted[phase], measured.get(phase), setpoints[phase])
        for phase in sorted(wanted)
    )
    return {
        "ok": False,
        "message": "试了 %d 次仍超过 %.0f V，已停止，不再改源。%s" % (used, float(tolerance), detail),
        "setpoints": dict(setpoints),
        "measured": dict(measured),
        "attempts": used,
    }
