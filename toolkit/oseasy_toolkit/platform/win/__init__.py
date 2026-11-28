# -*- coding: utf-8 -*-
"""Windows 平台原语子包 + Win32 类型兼容层（供本层与 features 共同使用）。"""
from __future__ import annotations

import ctypes

#: 当前解释器是否具备真实 Windows ctypes 绑定。
IS_WINDOWS = hasattr(ctypes, "windll") and hasattr(ctypes, "WinDLL")

try:  # 真 Windows
    from ctypes import wintypes  # noqa: F401
except Exception:  # 非 Windows / 精简 Python：给出一组等价类型，保证模块可 import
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

__all__ = ["IS_WINDOWS", "wintypes"]
