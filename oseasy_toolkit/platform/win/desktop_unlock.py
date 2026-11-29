# -*- coding: utf-8 -*-
"""锁屏（桌面切换）与 `Kbd` 别名的运行时清理。

学生端的「黑屏 + 键鼠全无反应」不是靠 HideWindow 做的，而是：

    CreateDesktopA("MCLOCK Desktop") → SetThreadDesktop → SwitchDesktop → DisableKeyboard

所以切回默认输入桌面就能看到界面；再把键盘放行，输入就恢复了。
另外 `LockKeyboard` 会先用 `DefineDosDeviceW` 把 `Kbd` 指到 `\\Device\\KeyboardClass0`
却**从不删除**这个别名，机器上会留下一条悬空的 DOS 设备映射，这里顺手清掉。
"""
from __future__ import annotations

import ctypes
import sys

__all__ = ["LOCK_DESKTOP_NAME", "desktop_name", "is_locked",
           "switch_to_input_desktop", "cleanup_kbd_alias"]

LOCK_DESKTOP_NAME = "MCLOCK Desktop"

_IS_WINDOWS = sys.platform == "win32"

_GENERIC_ALL = 0x10000000
_UOI_NAME = 2
_DDD_RAW_TARGET_PATH = 0x00000001
_DDD_REMOVE_DEFINITION = 0x00000002


def _user32():
    return ctypes.windll.user32


def desktop_name():
    """当前线程所在桌面的名字。返回 (ok, name, msg)。"""
    if not _IS_WINDOWS:
        return False, "", "非 Windows"
    user32 = _user32()
    try:
        user32.GetThreadDesktop.restype = ctypes.c_void_p
        handle = user32.GetThreadDesktop(ctypes.windll.kernel32.GetCurrentThreadId())
        if not handle:
            return False, "", "GetThreadDesktop 失败（%d）" % ctypes.get_last_error()
        buf = ctypes.create_unicode_buffer(256)
        needed = ctypes.c_ulong(0)
        ok = user32.GetUserObjectInformationW(
            handle, _UOI_NAME, buf, ctypes.sizeof(buf), ctypes.byref(needed))
        if not ok:
            return False, "", "GetUserObjectInformation 失败（%d）" % ctypes.get_last_error()
        return True, buf.value, ""
    except Exception as exc:                       # noqa: BLE001 - 探测性质
        return False, "", "%s: %s" % (type(exc).__name__, exc)


def is_locked():
    """是否被切到了锁定桌面。返回 (ok, locked, msg)。"""
    ok, name, msg = desktop_name()
    if not ok:
        return False, False, msg
    return True, name.strip().lower() == LOCK_DESKTOP_NAME.lower(), name


def switch_to_input_desktop():
    """切回默认输入桌面。返回 (ok, msg)。"""
    if not _IS_WINDOWS:
        return False, "非 Windows"
    user32 = _user32()
    try:
        user32.OpenInputDesktop.restype = ctypes.c_void_p
        handle = user32.OpenInputDesktop(0, False, _GENERIC_ALL)
        if not handle:
            return False, "OpenInputDesktop 失败（%d）" % ctypes.get_last_error()
        try:
            if not user32.SwitchDesktop(handle):
                return False, "SwitchDesktop 失败（%d）" % ctypes.get_last_error()
        finally:
            user32.CloseDesktop(handle)
        return True, "已切回默认输入桌面"
    except Exception as exc:                       # noqa: BLE001 - 探测性质
        return False, "%s: %s" % (type(exc).__name__, exc)


def cleanup_kbd_alias():
    """删除 `LockKeyboard` 留下的 Kbd 别名。返回 (ok, msg)。"""
    if not _IS_WINDOWS:
        return False, "非 Windows"
    try:
        ok = ctypes.windll.kernel32.DefineDosDeviceW(
            _DDD_RAW_TARGET_PATH | _DDD_REMOVE_DEFINITION, "Kbd", None)
    except Exception as exc:                       # noqa: BLE001 - 探测性质
        return False, "%s: %s" % (type(exc).__name__, exc)
    if not ok:
        code = ctypes.windll.kernel32.GetLastError()
        # 2 = 本来就没有这条映射，属于正常情况
        if code == 2:
            return True, "没有残留的 Kbd 别名"
        return False, "DefineDosDevice 删除失败（%d）" % code
    return True, "已删除残留的 Kbd 别名"
