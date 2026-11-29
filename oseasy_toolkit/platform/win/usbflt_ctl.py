# -*- coding: utf-8 -*-
"""`easyusbflt` USB 管控的运行时开关。

驱动是设备过滤器，`sc stop` 固定 1052（SCM 自己拒绝，请求到不了内核），而它的卸载
例程又**不 detach 已附加的过滤设备**，残留一个就蓝屏。所以正确做法不是卸驱动，而是
让它别再拦：控制设备 `\\\\.\\EasyUsbflt` 上的 `0x9C412410` 把内部开关
`DAT_00014420` 置 0（1=管控、0=放行）。

设备是**按需创建**的：只有一次 START_DEVICE 才建，机器上没有受管设备时打不开。
"""
from __future__ import annotations

import ctypes

from oseasy_toolkit.platform.win import drv_ctl
from oseasy_toolkit.platform.win import wintypes

__all__ = ["DEVICE_PATH", "IOCTL_ADD_WHITELIST", "IOCTL_READ_WHITELIST",
           "IOCTL_CLEAR_WHITELIST", "IOCTL_STOP", "IOCTL_START",
           "IOCTL_PRODUCT", "IOCTL_IS_WORKING", "USBSTOR_GUID",
           "probe", "stop_working", "start_working", "is_working",
           "reenumerate_storage"]

DEVICE_PATH = "\\\\.\\EasyUsbflt"

IOCTL_ADD_WHITELIST = 0x9C412404
IOCTL_READ_WHITELIST = 0x9C412408
IOCTL_CLEAR_WHITELIST = 0x9C41240C
#: 置 DAT_00014420 = 0 ⇒ 关闭管控、放行全部设备
IOCTL_STOP = 0x9C412410
#: 置 DAT_00014420 = 1 ⇒ 恢复管控
IOCTL_START = 0x9C412414
IOCTL_PRODUCT = 0x9C412418
IOCTL_IS_WORKING = 0x9C41241C

USBSTOR_GUID = "{53F56307-B6BF-11D0-94F2-00A0C91EFB8B}"

_CM_REENUM_SYNCHRONOUS = 0x00000001
_DIGCF_PRESENT = 0x00000002


def probe():
    """设备是否可打开。返回 (ok, msg)。"""
    if not drv_ctl.supported():
        return False, "非 Windows"
    return drv_ctl.probe_device(DEVICE_PATH)


def _send(code, out_size=4):
    handle, err = drv_ctl.open_device(DEVICE_PATH)
    if handle is None:
        return False, b"", err
    try:
        return drv_ctl.ioctl(handle, code, None, out_size)
    finally:
        drv_ctl.close(handle)


def stop_working():
    """关闭管控（放行全部 USB 设备）。返回 (ok, msg)。"""
    ok, _data, msg = _send(IOCTL_STOP)
    if not ok:
        return False, msg
    return True, "已下发放行（0x%08X）" % IOCTL_STOP


def start_working():
    """恢复管控。返回 (ok, msg)。"""
    ok, _data, msg = _send(IOCTL_START)
    if not ok:
        return False, msg
    return True, "已恢复管控（0x%08X）" % IOCTL_START


def is_working():
    """查询驱动内部开关。返回 (ok, 值, msg)；值 0=放行、1=管控、-1=未知。"""
    ok, data, msg = _send(IOCTL_IS_WORKING)
    if not ok:
        return False, -1, msg
    if len(data) >= 4:
        return True, int.from_bytes(data[:4], "little"), ""
    if len(data) >= 1:
        return True, data[0], ""
    return False, -1, "回读为空"


def reenumerate_storage():
    """对 USBSTOR 类所有设备节点触发 PnP 重新枚举。返回 (count, msg)。"""
    if not drv_ctl.supported():
        return 0, "非 Windows"
    try:
        setupdi = ctypes.windll.setupapi
        cfgmgr = ctypes.windll.cfgmgr32
        setupdi.GetClassDevsW.restype = ctypes.c_void_p
        setupdi.EnumDeviceInfoW.restype = wintypes.BOOL
        setupdi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

        class _DevInfo(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD),
                        ("ClassGuid", ctypes.c_ubyte * 16),
                        ("DevInst", ctypes.c_ulong),
                        ("Reserved", ctypes.c_size_t)]

        guid = USBSTOR_GUID.strip("{}").split("-")
        if len(guid) != 5:
            return 0, "USBSTOR GUID 格式错误：%r" % USBSTOR_GUID
        raw = (bytes.fromhex(guid[0])[::-1] + bytes.fromhex(guid[1])[::-1]
               + bytes.fromhex(guid[2])[::-1] + bytes.fromhex(guid[3])
               + bytes.fromhex(guid[4]))
        if len(raw) != 16:
            return 0, "GUID 解析后不是 16 字节：%d" % len(raw)
        guid_arr = (ctypes.c_ubyte * 16).from_buffer_copy(raw)

        info_set = setupdi.GetClassDevsW(ctypes.byref(guid_arr), None, None,
                                         _DIGCF_PRESENT)
        if not info_set or info_set == ctypes.c_void_p(-1).value:
            return 0, "GetClassDevsW 失败"
        count = 0
        item = _DevInfo()
        item.cbSize = ctypes.sizeof(_DevInfo)
        try:
            for index in range(128):
                if not setupdi.EnumDeviceInfoW(info_set, index, ctypes.byref(item)):
                    break
                if cfgmgr.CM_Reenumerate_DevNode(item.DevInst,
                                                _CM_REENUM_SYNCHRONOUS) == 0:
                    count += 1
        finally:
            setupdi.SetupDiDestroyDeviceInfoList(info_set)
        return count, ""
    except Exception as exc:                       # noqa: BLE001 - 必须回传原因
        return 0, "%s: %s" % (type(exc).__name__, exc)
