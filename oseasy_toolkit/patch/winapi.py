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
        ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    wintypes = _WinTypes()

kernel32 = None
if IS_WINDOWS:  # pragma: no cover - 仅在 Windows 执行
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    except Exception:
        kernel32 = ctypes.windll.kernel32
