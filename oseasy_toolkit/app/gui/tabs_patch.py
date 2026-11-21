# -*- coding: utf-8 -*-
"""补丁页聚合出口。

实现已按职责拆到 app/gui/tabs/patch/ 下（tab / files / memory / tools），
本模块只保留 import，供 app.py 与外部脚本按旧路径导入 PatchTab。
"""
from __future__ import annotations

from oseasy_toolkit.app.gui.tabs.patch import PatchTab

__all__ = ["PatchTab"]
