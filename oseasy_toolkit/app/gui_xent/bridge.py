# -*- coding: utf-8 -*-
"""xenthon 分支用到的小型系统桥接：剪贴板与打开目录。"""
from __future__ import annotations

import os
import subprocess


def open_path(path):
    """在系统文件管理器里打开目录或文件。"""
    target = str(path or "").strip()
    if not target:
        raise ValueError("路径为空")
    if not os.path.exists(target):
        raise FileNotFoundError(target)
    if hasattr(os, "startfile"):
        os.startfile(target)       # noqa: S606 - 用户主动点开
        return True
    subprocess.Popen(["xdg-open", target])
    return True


def set_clipboard_text(text):
    """把文本放入 Windows 剪贴板；非 Windows 返回 False。"""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    cf_unicodetext = 13
    gmem_moveable = 0x0002
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    data = ctypes.create_unicode_buffer(str(text))
    size = ctypes.sizeof(data)
    handle = kernel32.GlobalAlloc(gmem_moveable, size)
    if not handle:
        return False
    pointer = kernel32.GlobalLock(handle)
    if not pointer:
        kernel32.GlobalFree(handle)
        return False
    ctypes.memmove(pointer, ctypes.addressof(data), size)
    kernel32.GlobalUnlock(handle)
    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(handle)
        return False
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(cf_unicodetext, handle):
            kernel32.GlobalFree(handle)
            return False
    finally:
        user32.CloseClipboard()
    return True


__all__ = ["open_path", "set_clipboard_text"]
