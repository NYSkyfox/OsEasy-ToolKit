# -*- coding: utf-8 -*-
"""Win32 类型兼容层。

非 Windows 平台也给出一组等价 ctypes 类型，保证模块可 import（不会被调用）。
"""
from __future__ import annotations

import ctypes

IS_WINDOWS = hasattr(ctypes, "windll") and hasattr(ctypes, "WinDLL")

try:  # 真 Windows
    from ctypes import wintypes  # noqa: F401
except Exception:  # 非 Windows / 精简 Python
    class _WinTypes(object):
        DWORD = ctypes.c_ulong
        BOOL = ctypes.c_int
        WORD = ctypes.c_ushort
        BYTE = ctypes.c_ubyte
        CHAR = ctypes.c_char
        HANDLE = ctypes.c_void_p
        LPVOID = ctypes.c_void_p
        LPCVOID = ctypes.c_void_p
        LPCWSTR = ctypes.c_wchar_p
        LPWSTR = ctypes.c_wchar_p

    wintypes = _WinTypes()

# 说明：本模块只提供 ctypes 类型兼容层。不在这里缓存 kernel32：memory.py 自行
# 按需 WinDLL(..., use_last_error=True) 并声明原型（_k32()），重复持有一份
# kernel32 句柄既无用又会让人误以为可以直接调用。
