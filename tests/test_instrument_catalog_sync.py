# -*- coding: utf-8 -*-
"""AC/DC/DEW 命令库运行时覆盖。"""
from __future__ import annotations

from utils.ac_scpi_commands import append_single_phase_setpoints
from utils.ac_source_catalog_sync import (
    clear_ac_source_overrides,
    get_ac_scpi_verb,
    set_ac_source_overrides,
)
from utils.dc_source_catalog_sync import (
    clear_dc_source_overrides,
    get_dc_mode_preamble,
    set_dc_source_overrides,
)
from utils.dew_catalog_sync import clear_dew_overrides, get_dew_acq_command, set_dew_overrides

_DEW_START_DEFAULT = "ACQUISITION:START"
_DEW_STOP_DEFAULT = "ACQUISITION:STOP"


def setup_function():
    clear_ac_source_overrides()
    clear_dc_source_overrides()
    clear_dew_overrides()


def teardown_function():
    clear_ac_source_overrides()
    clear_dc_source_overrides()
    clear_dew_overrides()


def test_ac_volt_verb_override_in_setpoints():
    set_ac_source_overrides({"VOLT": "VOLT:LIN"})
    assert get_ac_scpi_verb("VOLT", "VOLT") == "VOLT:LIN"
    rows = []
    append_single_phase_setpoints(rows, "230", "50", chroma_61800=False)
    volt_writes = [r[2] for r in rows if r[1] == "write" and "VOLT" in r[2]]
    assert any(w.startswith("VOLT:LIN ") for w in volt_writes)


def test_dc_mode_preamble_split_from_override():
    set_dc_source_overrides(
        "Chroma",
        {"dc_mode_preamble": "OUTP:MODE CURR\nIVCurve:SELect 2"},
    )
    pre = get_dc_mode_preamble("Chroma")
    assert pre == ["OUTP:MODE CURR", "IVCurve:SELect 2"]
    assert get_dc_mode_preamble("Itech") == ["SOL 0", "SOL 1"]


def test_linked_device_pulls_only_that_catalog():
    from utils.blockly_command_profile import CommandProfileStore
    from utils.instrument_catalog_bootstrap import (
        note_device_link,
        reset_device_link_memory,
        sync_linked_device,
    )

    class _Client:
        def __init__(self):
            self.calls = []

        def get_dc_source_commands(self, firm):
            self.calls.append(("dc", firm))
            return {"data": {"tokens": {"dc_mode_preamble": "OUTP:MODE TABLE"}}}

        def get_wt_measure_commands(self, model):
            self.calls.append(("wt", model))
            return {"data": {"tokens": {"checkBox_SetU": "URMS"}}}

        def get_ac_source_commands(self, family):
            self.calls.append(("ac", family))
            return {"data": {"tokens": {"VOLT": "VOLT:AC"}}}

        def get_dew_commands(self):
            self.calls.append(("dew",))
            return {"data": {"tokens": {"dew_acq_start": "ACQUISITION:START"}}}

        def get_command_profile(self, **kwargs):
            self.calls.append(("profile", kwargs.get("equ_num"), kwargs.get("device_type")))
            return {
                "matched": True,
                "equFirmName": kwargs.get("equ_firm_name"),
                "equNum": kwargs.get("equ_num"),
                "commands": [{"key": "OUT", "mode": "write", "comContent": "OUTP {1}"}],
            }

    reset_device_link_memory()
    assert note_device_link("直流电源1", True) is True
    assert note_device_link("直流电源1", True) is False
    assert note_device_link("直流电源1", False) is False
    assert note_device_link("直流电源1", True) is True

    client = _Client()
    store = CommandProfileStore()
    summary = sync_linked_device(
        device_name="直流电源1",
        brand="致茂",
        model="62000H",
        client=client,
        store=store,
    )
    assert summary["dc"] == {"Chroma": 1}
    assert summary["profile"] == 1
    assert [item[0] for item in client.calls] == ["dc", "profile"]

    client.calls.clear()
    sync_linked_device(
        device_name="WT3000",
        brand="横河",
        model="WT1806E",
        idn="YOKOGAWA,WT1806E,1",
        client=client,
        store=CommandProfileStore(),
    )
    assert ("wt", "1806") in client.calls
    assert not any(item[0] in ("dc", "ac", "dew") for item in client.calls)

    client.calls.clear()
    sync_linked_device(
        device_name="交流电源",
        brand="chroma",
        model="61800",
        client=client,
        store=CommandProfileStore(),
    )
    assert ("ac", "61800") in client.calls
    assert ("ac", "AC_GENERIC") not in client.calls


def test_dew_acq_start_stop_override():
    set_dew_overrides(
        {
            "dew_acq_start": ":ACQUISITION:START NOW",
            "dew_acq_stop": ":ACQUISITION:STOP",
        }
    )
    assert get_dew_acq_command("start", _DEW_START_DEFAULT) == ":ACQUISITION:START NOW"
    assert get_dew_acq_command("stop", _DEW_STOP_DEFAULT) == ":ACQUISITION:STOP"
    assert get_dew_acq_command("dew_acq_start", _DEW_START_DEFAULT) == ":ACQUISITION:START NOW"
