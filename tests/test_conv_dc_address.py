# -*- coding: utf-8 -*-
"""转换效率：手填蓝电 IP 不被扫描列表盖掉；10kW 的 10% 寄存器是 1kW。"""
from utils.bluesight_static_curve import endpoints_from_pmpp
from utils.conversion_efficiency import describe_startup_power
from utils.equ_address import keep_manual_tcp, same_endpoint
from utils.guochan_sim_matrix import bluesight_stc_from_iv


def test_typed_modbus_ip_survives_visa_refresh():
    scanned = [
        "TCPIP0::192.168.40.10::INSTR",
        "TCPIP0::192.168.40.11::INSTR",
    ]
    merged = keep_manual_tcp(scanned, "192.168.40.69:502")
    assert merged[-1] == "192.168.40.69:502"
    assert keep_manual_tcp(scanned, "192.168.40.69")[-1] == "192.168.40.69"
    socket = "TCPIP0::192.168.40.69::10001::SOCKET"
    assert keep_manual_tcp(scanned, socket)[-1] == socket
    assert keep_manual_tcp(scanned, "TCPIP0::192.168.40.10::INSTR") == scanned


def test_same_socket_ignores_visa_wrapping():
    assert same_endpoint("192.168.40.69:502", "TCPIP0::192.168.40.69::502::INSTR")
    assert same_endpoint("192.168.40.69", "192.168.40.69:502")
    assert not same_endpoint("192.168.40.69:502", "192.168.40.74:502")
    # 致茂 SCPI 没有端口号，不能当成蓝电 502。
    assert not same_endpoint("TCPIP0::192.168.40.10::INSTR", "192.168.40.10:502")


def test_ten_kilowatt_curve_register_is_one_kilowatt_at_ten_percent():
    """900V、额定 10kW。设备寄存器按瓦取整：10% 是 1000，100% 是 10000。"""
    ends = endpoints_from_pmpp(900.0, 10.0, 0.8)
    imp = "%.16g" % ends["imp"]
    light = bluesight_stc_from_iv("900", imp, pf="10", ff="0.8")
    full = bluesight_stc_from_iv("900", imp, pf="100", ff="0.8")
    assert light is not None and full is not None
    assert round(light[0] * 1000.0) == 1000
    assert round(full[0] * 1000.0) == 10000
    # 旧的 8 位有效数字会把 10% 打成日志里的 0.99999999kW，寄存器仍是 1000。
    old = bluesight_stc_from_iv("900", "%.8g" % ends["imp"], pf="10", ff="0.8")
    assert old is not None
    assert abs(old[0] - 0.9999999900000001) < 1e-18
    assert round(old[0] * 1000.0) == 1000


def test_startup_note_says_the_first_step_is_not_rated():
    text = describe_startup_power(
        [{"pn_pct": 10.0, "p_w": 1000.0}],
        rated_w=10000.0,
    )
    assert "10%" in text
    assert "1.000 kW" in text
    assert "10.000 kW" in text
    custom = describe_startup_power(
        [{"pn_pct": 10.0, "p_w": 1500.0}],
        rated_w=10000.0,
    )
    assert "1.000 kW" in custom
    assert "1.500 kW" in custom
