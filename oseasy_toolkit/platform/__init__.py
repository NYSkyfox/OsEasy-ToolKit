# -*- coding: utf-8 -*-
"""平台能力层：Windows 原语（win 子包）与将来的其它平台实现（只依赖 core/domain）。

保持按需导入：platform.win 在非 Windows 上也能 import（只是调用时才失败），
但不希望默认就把 ctypes 结构体全定义一遍。
"""

__all__ = ["win"]
