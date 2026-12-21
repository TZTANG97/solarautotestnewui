# -*- coding: utf-8 -*-
"""交流/直流开跑后旗标被清掉，只要句柄或「取消连接」还在，心跳仍要报已连接。"""
from utils.iot_slot_session import session_open


def test_flag_or_handle_or_cancel_button_counts_as_open():
    assert session_open(connected=True) is True
    assert session_open(handle_open=True) is True
    assert session_open(button_texts=["取消连接"]) is True
    assert session_open(button_texts=["连接设备"]) is False
    assert session_open() is False
