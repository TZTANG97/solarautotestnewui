# -*- coding: utf-8 -*-
from pathlib import Path


def test_main_loops_no_longer_self_reschedule_with_timer():
    src = Path(__file__).resolve().parents[1] / "SCPITestWave.py"
    text = src.read_text(encoding="utf-8")
    assert "threading.Timer(0.001, RunProject)" not in text
    assert "threading.Timer(0.5, messure_testing)" not in text
    assert "threading.Timer(1, ThreadSendDCCommandInfomationTimer)" not in text
    assert "run_forever(RunProject, 0.05" in text
    assert "run_forever(messure_testing, 0.5" in text
    assert "target=messure_testing_loop" in text
