# -*- coding: utf-8 -*-
"""`ProcFireWall` 应用管控的运行时停止开关。

驱动程序把每个新建进程推给用户态判定；`0x222008` 是「停止」语义（DeviceControl 在
自己收工、以及被策略要求停用应用管控时下发它）。下发后驱动不再冻结/终止进程，
但驱动本身仍在内存里 —— 属于「停管控不停驱动」，可随时被重新注册恢复。
"""
from __future__ import annotations

from oseasy_toolkit.platform.win import drv_ctl

__all__ = ["DEVICE_PATH", "IOCTL_REGISTER", "IOCTL_PIDS", "IOCTL_STOP",
           "probe", "stop"]

DEVICE_PATH = "\\\\.\\ProcFireWall"
IOCTL_REGISTER = 0x222000
IOCTL_PIDS = 0x222004
IOCTL_STOP = 0x222008


def probe():
    """设备是否可打开。返回 (ok, msg)。"""
    if not drv_ctl.supported():
        return False, "非 Windows"
    return drv_ctl.probe_device(DEVICE_PATH)


def stop():
    """停止进程事件推送（解除应用管控）。返回 (ok, msg)。"""
    handle, err = drv_ctl.open_device(DEVICE_PATH)
    if handle is None:
        return False, err
    try:
        ok, _data, msg = drv_ctl.ioctl(handle, IOCTL_STOP, None, 0)
    finally:
        drv_ctl.close(handle)
    if not ok:
        return False, msg
    return True, "已停止应用管控（0x%08X）" % IOCTL_STOP
