# -*- coding: utf-8 -*-
r"""键盘过滤驱动 KbFilter.sys 的运行时控制（Windows）。

设备与 IOCTL 都取自驱动样本本身（samples/os-easy/KbFilter.sys）：

    控制设备   \Device\DevOeKbdFilter（DeviceType = 0x0B = FILE_DEVICE_KEYBOARD）
    符号链接   \DosDevices\OeKbdFilter  → 用户态打开 \\.\OeKbdFilter
    0x000B2008 放行：驱动状态置 1，并清空「单键黑名单 / 组合规则 / 已按键」三张链表
    0x000B2004 全禁：状态置 2（客户端加锁发的就是这个码）
    0x000B2048 按 ctrl/win/alt/shift 掩码禁用特定键

两个容易踩的点：

1. 0x000B2008 只清状态与三张链表，**不清** 0x000B2048 写进去的特殊键掩码。
   所以「键盘能打字但某些键仍没反应」时要补一次 clear_spec_mask()。
2. 0x000B2048 会按输入缓冲读至少 18 字节，送短包会越界读。这里统一送 32 字节零填充，
   既不越界，语义也正好是「把掩码清空」。

驱动加载时状态初值就是「放行」，且驱动本身没有定时器去重新上锁；重新锁上是
客户端行为（屏幕广播等），所以周期下发的意义是「被重新锁上时再顶回去」，
不是驱动需要喂数据。
"""
from __future__ import annotations

import ctypes
import sys

#: 厂商客户端实际走的路径：把私有码 0xB2004/0xB2008 发给键盘类设备，
#: 由挂在键盘类栈上的 KbFilter 过滤驱动拦下（客户端自己也是这么做的）。
DEVICE_PATH_KBD = "\\\\.\\Kbd"
#: 过滤器自己的控制设备：直连，不依赖键盘类栈上有没有挂过滤器。
DEVICE_PATH = "\\\\.\\OeKbdFilter"
#: 依次尝试的顺序：先按厂商方式，再直连过滤器设备。
DEVICE_PATHS = (DEVICE_PATH_KBD, DEVICE_PATH)
IOCTL_RELEASE = 0x000B2008
IOCTL_DISABLE = 0x000B2004
IOCTL_SPEC_MASK = 0x000B2048
SPEC_MASK_BYTES = 32

_GENERIC_READ_WRITE = 0xC0000000
_FILE_SHARE_READ_WRITE = 0x3
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x80

ERROR_FILE_NOT_FOUND = 2
_DDD_RAW_TARGET_PATH = 0x00000001

ERROR_ACCESS_DENIED = 5
ERROR_INVALID_HANDLE = 6


def is_supported():
    """本模块只在 Windows 上有意义。"""
    return sys.platform.startswith("win")


def describe_error(code):
    """把 Win32 错误码翻成能直接看懂的说明。"""
    if not code:
        return "成功"
    if code == ERROR_FILE_NOT_FOUND:
        return "设备不存在（KbFilter 驱动未安装或未加载）"
    if code == ERROR_ACCESS_DENIED:
        return "权限不足（需要管理员）或设备已被独占打开"
    if code == ERROR_INVALID_HANDLE:
        return "句柄无效"
    return "Windows 错误 %d" % code


def _kernel32():
    return ctypes.WinDLL("kernel32", use_last_error=True)  # 仅 Windows 上存在


def _last_error():
    try:
        return ctypes.get_last_error()
    except Exception:
        return 0


def _open_path(path):
    """按指定路径开一个设备。返回 (handle, 说明)。"""
    try:
        k32 = _kernel32()
    except Exception as exc:  # 极少见：kernel32 加载失败
        return None, "加载 kernel32 失败：%s" % exc
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32,
                                ctypes.c_void_p]
    handle = k32.CreateFileW(path, _GENERIC_READ_WRITE,
                             _FILE_SHARE_READ_WRITE, None, _OPEN_EXISTING,
                             _FILE_ATTRIBUTE_NORMAL, None)
    invalid = ctypes.c_void_p(-1).value
    if handle is None or handle == invalid or handle == 0xFFFFFFFFFFFFFFFF:
        return None, "打开 %s 失败：%s" % (path, describe_error(_last_error()))
    return handle, ""


def ensure_kbd_alias():
    r"""临时把 Kbd 指到 \Device\KeyboardClass0（厂商客户端的做法）。

    只在两条路径都打不开时兜底用：机器上从来没锁过键盘时，客户端不会留下这条
    别名，而键盘类设备本身又没有开放设备名。返回 (ok, 说明)。
    """
    if not is_supported():
        return False, "非 Windows 平台"
    try:
        k32 = _kernel32()
        ok = k32.DefineDosDeviceW(_DDD_RAW_TARGET_PATH, "Kbd",
                                  "\\Device\\KeyboardClass0")
    except Exception as exc:  # 极少见
        return False, "%s: %s" % (type(exc).__name__, exc)
    if not ok:
        return False, "DefineDosDeviceW 失败：%s" % describe_error(_last_error())
    return True, "已临时建立 Kbd 别名"


def open_device(path=None):
    r"""打开键盘设备，返回 (handle, 说明)；失败时 handle 为 None。

    顺序：\.Kbd（厂商方式）→ \.OeKbdFilter（直连过滤器）。两条都失败时
    再尝试临时建立 Kbd 别名后重试一次。共享模式给 READ|WRITE：客户端自己也会
    打开同一个设备，独占会把它的加锁/解锁顶掉，反过来也可能被它顶掉。
    """
    if not is_supported():
        return None, "非 Windows 平台，键盘解锁不可用"
    paths = (path,) if path else DEVICE_PATHS
    errors = []
    for item in paths:
        handle, err = _open_path(item)
        if handle is not None:
            return handle, ""
        errors.append(err)
    if not path:
        ok, msg = ensure_kbd_alias()
        if ok:
            handle, err = _open_path(DEVICE_PATH_KBD)
            if handle is not None:
                return handle, ""
            errors.append(err)
        else:
            errors.append(msg)
    return None, "；".join(errors)


def _device_ioctl(code, in_bytes=b"", out_size=0):
    """打开设备 → 下发一个 IOCTL → 关句柄。返回 (ok, 说明)。"""
    handle, err = open_device()
    if handle is None:
        return False, err
    k32 = _kernel32()
    k32.DeviceIoControl.restype = ctypes.c_int
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    try:
        in_len = len(in_bytes)
        in_buf = None
        if in_len:
            in_buf = ctypes.create_string_buffer(bytes(in_bytes), in_len)
        out_buf = ctypes.create_string_buffer(out_size) if out_size else None
        returned = ctypes.c_uint32(0)
        ok = k32.DeviceIoControl(ctypes.c_void_p(handle), ctypes.c_uint32(code),
                                 in_buf, ctypes.c_uint32(in_len),
                                 out_buf, ctypes.c_uint32(out_size),
                                 ctypes.byref(returned), None)
        if not ok:
            return False, "DeviceIoControl(0x%08X) 失败：%s" % (code, describe_error(_last_error()))
        return True, ""
    finally:
        try:
            k32.CloseHandle(ctypes.c_void_p(handle))
        except Exception:
            pass


def release_once():
    """下发一次放行（0x000B2008）。返回 (ok, 说明)。"""
    return _device_ioctl(IOCTL_RELEASE)


def clear_spec_mask():
    """清空特殊键掩码（0x000B2048 + 32 字节零）。返回 (ok, 说明)。"""
    return _device_ioctl(IOCTL_SPEC_MASK, b"\x00" * SPEC_MASK_BYTES)


def device_available():
    """设备当前是否可打开（不代表解锁一定成功）。返回 (ok, 说明)。

    说明里会带上到底哪条路径通了，现场排查时不用猜。
    """
    for item in DEVICE_PATHS:
        handle, _err = _open_path(item)
        if handle is not None:
            try:
                k32 = _kernel32()
                k32.CloseHandle.argtypes = [ctypes.c_void_p]
                k32.CloseHandle(ctypes.c_void_p(handle))
            except Exception:
                pass
            return True, "通道 %s 可用" % item
    handle, err = open_device()
    if handle is None:
        return False, err
    try:
        k32 = _kernel32()
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        k32.CloseHandle(ctypes.c_void_p(handle))
    except Exception:
        pass
    return True, ""
