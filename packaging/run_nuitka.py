# -*- coding: utf-8 -*-
"""启动 Nuitka。新生成的 exe 可能被本机安全软件短暂锁住，资源写入要多等一会儿。"""

from __future__ import annotations

import runpy
import sys

import nuitka.utils.Utils as nuitka_utils

_orig = nuitka_utils.decoratorRetries


def decoratorRetries(*args, **kwargs):
    kwargs["attempts"] = max(int(kwargs.get("attempts", 5)), 24)
    kwargs["sleep_time"] = max(int(kwargs.get("sleep_time", 1)), 5)
    return _orig(*args, **kwargs)


nuitka_utils.decoratorRetries = decoratorRetries


if __name__ == "__main__":
    sys.argv = ["nuitka", *sys.argv[1:]]
    runpy.run_module("nuitka", run_name="__main__", alter_sys=True)
