# -*- coding: utf-8 -*-
"""Win32 类型兼容层（兼容壳）：真实实现在 platform/win/__init__.py。

历史上 features/patch 与 platform/win 各写了一份等价的 ctypes 类型兼容层，
两份一旦漂移就会出现"同一个类型在两个层里宽度不同"的隐蔽 bug。现在统一到
platform.win，本模块只做 re-export，保留旧的导入路径给已有调用方。
"""
from __future__ import annotations

from oseasy_toolkit.platform.win import IS_WINDOWS, wintypes  # noqa: F401

__all__ = ["IS_WINDOWS", "wintypes"]
