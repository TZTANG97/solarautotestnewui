# -*- coding: utf-8 -*-
"""单元测试默认不访问试验标准库，目录断言保持本地 8 套工况档。"""
from __future__ import annotations

import os

os.environ.setdefault("SOLAR_UTOO_STANDARDS", "0")
