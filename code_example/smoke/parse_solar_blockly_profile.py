# -*- coding: utf-8 -*-
"""用 IOT 下发的光伏积木句子，走自动化软件的配置档解析。"""
from utils.blockly_command_profile import CommandProfileStore, bind_blockly

CODE = """
ldw^control^start;
$do^EQID^AC1,write^Single_or_Three_Phase^Three;
EQID^AC1,write^VOLT^230^;
EQID^AC1,write^FREQ^50^;
EQID^AC1,write^OUTP^ON;
EQID^AC1,write^WaitTime^5^s;
EQID^DC1,write^Vmp^400^;
EQID^DC1,write^Imp^10^;
EQID^B1,write^solar_overload^;
EQID^AC1,write^OUTP^OFF;
ldw^control^stop;
"""

PROFILES = {
    ("CHROMA", "61800"): {
        "equFirmName": "CHROMA",
        "equNum": "61800",
        "deviceType": "AC",
        "matched": True,
        "commands": [
            {"key": "Single_or_Three_Phase", "comContent": "INST:PHAS {1}", "mode": "write"},
            {"key": "VOLT", "comContent": "VOLT:AC", "mode": "write"},
            {"key": "FREQ", "comContent": "FREQ {1}", "mode": "write"},
            {"key": "OUTP", "comContent": "OUTP {1}", "mode": "write"},
        ],
    },
    ("ITECH", "IT-M3900"): {
        "equFirmName": "ITECH",
        "equNum": "IT-M3900",
        "deviceType": "DC",
        "matched": True,
        "commands": [
            {"key": "Vmp", "comContent": "VOLT {1}", "mode": "write"},
            {"key": "Imp", "comContent": "CURR {1}", "mode": "write"},
        ],
    },
}


def fetch(**kwargs):
    return PROFILES[(kwargs["equ_firm_name"], kwargs["equ_num"])]


def main() -> None:
    params = {
        "instruments": [
            {"slot": "ac", "brand": "CHROMA", "model": "61800"},
            {"slot": "dc1", "brand": "ITECH", "model": "IT-M3900"},
        ]
    }
    actions = bind_blockly(CODE, params, fetch=fetch, store=CommandProfileStore())
    print("EQID | key | op | command")
    for item in actions:
        op = item.get("op")
        if op == "struct":
            continue
        if op == "wait":
            print(f"{item.get('equId', '')} | WaitTime | wait | {item.get('amount')} {item.get('unit')}")
            continue
        text = item.get("comContent") or "(未配置)"
        print(f"{item.get('equId', '')} | {item.get('key')} | {op} | {text}")


if __name__ == "__main__":
    main()
