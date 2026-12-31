# -*- coding: utf-8 -*-
"""发布包入口。编译后同一个程序既能开界面，也能用 --agent 跑台架 Agent。"""

from __future__ import annotations

import sys


def _redirect_missing_stdio() -> None:
    if sys.stdout is not None and sys.stderr is not None:
        return
    import os

    log_path = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "update.log")
    log = open(log_path, "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = log
    if sys.stderr is None:
        sys.stderr = log


def main() -> int:
    _redirect_missing_stdio()
    if "--agent" in sys.argv[1:]:
        sys.argv = [sys.argv[0], *[arg for arg in sys.argv[1:] if arg != "--agent"]]
        from agent.main_loop import main as agent_main

        return int(agent_main() or 0)
    sys._solar_run_gui = True
    import SCPITestWave  # noqa: F401  导入时按上面的标记进入界面主入口

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
