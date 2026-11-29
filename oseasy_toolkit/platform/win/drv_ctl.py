# -*- coding: utf-8 -*-
"""设备句柄与 IOCTL 的平台原语。

解锁页所有动作最终都落到「打开某个控制设备 → 下发一个 IOCTL」，所以把这段公共
逻辑收在这里：非 Windows 上一律返回不可用，调用方不需要自己判断平台。
"""
from __future__ import annotations

import ctypes
import sys

__all__ = ["IS_WINDOWS", "GENERIC_READ", "GENERIC_WRITE", "GENERIC_READ_WRITE",
           "supported", "err_text", "open_device", "ioctl", "close",
           "probe_device"]

IS_WINDOWS = sys.platform == "win32"

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
GENERIC_READ_WRITE = 0xC0000000
FILE_SHARE_READ_WRITE = 0x3
OPEN_EXISTING = 3
#: 0x80 同时是 FILE_ATTRIBUTE_NORMAL 与 FILE_FLAG_OVERLAPPED；沿用既有实现的值，
#: 真机上这两个设备都能按同步语义完成，不再改动以免引入行为差异。
FILE_ATTRIBUTE_NORMAL = 0x80

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

#: 常见失败码 → 人话。设备打不开时这句比错误码有用得多。
_ERR_TEXT = {
    2: "设备不存在（驱动未加载，或本机没装该组件）",
    5: "权限不足（请以管理员身份运行）",
    6: "句柄无效",
    50: "请求不受支持",
    87: "参数错误",
    1008: "符号链接已失效",
    1056: "设备实例已在运行",
}


def supported():
    """当前平台能否下发 IOCTL。"""
    return IS_WINDOWS


def err_text(code):
    """把 GetLastError 翻成人话；未知码原样带出。"""
    try:
        code = int(code)
    except (TypeError, ValueError):
        return str(code)
    return _ERR_TEXT.get(code, "unknown error %d" % code)


def _k32():
    return ctypes.windll.kernel32


def open_device(path, access=GENERIC_READ_WRITE):
    """打开控制设备。返回 (handle, err)；失败时 handle 为 None。"""
    if not IS_WINDOWS:
        return None, "非 Windows"
    try:
        k32 = _k32()
        k32.CreateFileW.restype = ctypes.c_void_p
        handle = k32.CreateFileW(path, access, FILE_SHARE_READ_WRITE, None,
                                 OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, None)
    except Exception as exc:                       # noqa: BLE001 - 探测性质
        return None, "%s: %s" % (type(exc).__name__, exc)
    if not handle or handle == INVALID_HANDLE_VALUE:
        code = _k32().GetLastError()
        return None, "打开 %s 失败：%s（%d）" % (path, err_text(code), code)
    return handle, ""


def ioctl(handle, code, in_buf=None, out_size=0):
    """下发一个 IOCTL。返回 (ok, 输出字节, 错误文本)。"""
    if not IS_WINDOWS:
        return False, b"", "非 Windows"
    k32 = _k32()
    in_ptr = None
    in_len = 0
    if in_buf is not None:
        in_ptr = in_buf
        in_len = len(in_buf)
    out_buf = ctypes.create_string_buffer(max(out_size, 1))
    returned = ctypes.c_ulong(0)
    try:
        ok = k32.DeviceIoControl(handle, ctypes.c_ulong(code), in_ptr, in_len,
                                 out_buf if out_size else None, out_size,
                                 ctypes.byref(returned), None)
    except Exception as exc:                       # noqa: BLE001 - 探测性质
        return False, b"", "%s: %s" % (type(exc).__name__, exc)
    if not ok:
        err = k32.GetLastError()
        return False, b"", "DeviceIoControl(0x%08X) 失败：%s（%d）" % (
            code, err_text(err), err)
    data = out_buf.raw[:returned.value] if out_size else b""
    return True, data, ""


def close(handle):
    """关句柄；失败不抛异常（解锁流程不该被收尾动作打断）。"""
    if not handle or not IS_WINDOWS:
        return
    try:
        _k32().CloseHandle(handle)
    except Exception:                              # noqa: BLE001 - 收尾
        pass


def probe_device(path):
    """只探测能否打开，立刻关掉。返回 (ok, msg)。"""
    handle, err = open_device(path, GENERIC_READ)
    if handle is None:
        return False, err
    close(handle)
    return True, "可打开"
