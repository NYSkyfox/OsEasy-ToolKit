# -*- coding: utf-8 -*-
"""USB 解锁与 OeNetLimit 网络限制解除（运行时，不改文件）。

本文件由既有实现机械迁移而来，保持行为一致；仅补充依赖导入。
"""
from __future__ import annotations

import ctypes
import time

from oseasy_toolkit.features.patch.winapi import wintypes

#: 解锁步骤等待的兜底值（秒）；实际取「间隔设置」里的 patch.unlock_step_ms
_STEP_FALLBACK = 0.5


def _step_seconds(multiplier=1):
    """一步之间的等待秒数：patch.unlock_step_ms / 1000 × multiplier。

    multiplier 用来表达"这一步比基准长一倍"（原来是 0.5s / 1s 两档）。
    """
    try:
        from oseasy_toolkit.features.preferences import timing
        return timing.get("patch.unlock_step_ms") / 1000.0 * multiplier
    except Exception:            # noqa: BLE001 - 配置坏了也要能解锁
        return _STEP_FALLBACK * multiplier


# ==================== USB 解锁（运行时解除，不修改任何文件） ====================
# 原理：easyusbflt.sys 内核 USB 过滤器驱动，唯一拦截开关 DAT_00014420。
#   StopWorking (IOCTL 0x9C412410) → DAT_00014420 = 0 → 驱动不再拦截。
#   若设备在受限期间已被 PnP 标记 offline（SCSI 反复 ACCESS_DENIED），
#   则需触发 CM_Reenumerate_DevNode 让 PnP 重新初始化设备。

_GEN_ALL_RW = 0xC0000000
_OPEN_EXISTING = 3
_FLAG_OVERLAPPED = 0x80
_IOCTL_STOP = 0x9C412410
_IOCTL_START = 0x9C412414
_IOCTL_ISWORKING = 0x9C41241C
_USB_DEV = "\\\\.\\EasyUsbflt"
_USBSTOR_GUID = "{53F56307-B6BF-11D0-94F2-00A0C91EFB8B}"

# --- OeNetLimit 网络限制 ---
_NET_DEV = "\\\\.\\OeNetLimit"
_NET_IOCTL_GET = 0x122044
_NET_IOCTL_SET = 0x122048
_NET_BUF_SIZE = 0xF534
_OFF_DISABLE_INTERNET = 0x3F
_OFF_DISABLE_NET = 0x40


def _is_admin():
    """检查当前进程是否有管理员权限。"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


def _usb_open():
    """打开 EasyUsbflt 设备。成功返回 HANDLE，失败返回 None。"""
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    h = k32.CreateFileW(_USB_DEV, _GEN_ALL_RW, 0, None, _OPEN_EXISTING, _FLAG_OVERLAPPED, None)
    if h is None or h == ctypes.c_void_p(-1).value:
        return None
    return h


def _usb_stop_working():
    """调用 StopWorking。返回 (ok: bool, msg: str)。"""
    h = _usb_open()
    if h is None:
        err = ctypes.windll.kernel32.GetLastError()
        return False, "CreateFile 失败 (error=%d)：%s" % (
            err, "设备不存在" if err == 2 else "权限不足（需管理员）" if err == 5 else "未知错误")
    buf_out = wintypes.DWORD(0)
    ok = ctypes.windll.kernel32.DeviceIoControl(
        h, _IOCTL_STOP, None, 0, ctypes.byref(buf_out), 4, None, None)
    ctypes.windll.kernel32.CloseHandle(h)
    if not ok:
        err = ctypes.windll.kernel32.GetLastError()
        return False, "DeviceIoControl(Stop) 失败 (error=0x%08X)" % err
    return True, "StopWorking IOCTL 成功"


def _usb_is_working():
    """查询当前工作状态。返回 (ok: bool, working: int, msg: str)。"""
    h = _usb_open()
    if h is None:
        err = ctypes.windll.kernel32.GetLastError()
        return False, -1, "CreateFile 失败 (error=%d)" % err
    state = wintypes.DWORD(0)
    ok = ctypes.windll.kernel32.DeviceIoControl(
        h, _IOCTL_ISWORKING, None, 0, ctypes.byref(state), 4, None, None)
    ctypes.windll.kernel32.CloseHandle(h)
    if not ok:
        err = ctypes.windll.kernel32.GetLastError()
        return False, -1, "DeviceIoControl(IsWorking) 失败 (error=0x%08X)" % err
    return True, state.value, ""


def _usb_reenumerate_storage():
    """对 USBSTOR 类所有设备节点触发 PnP 重新枚举。返回 (count: int, msg: str)。"""
    try:
        SetupDi = ctypes.windll.setupapi
        cfgmgr = ctypes.windll.cfgmgr32
        SetupDi.GetClassDevsW.restype = ctypes.c_void_p
        SetupDi.EnumDeviceInfoW.restype = wintypes.BOOL
        SetupDi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
        CM_REENUM_SYNCHRONOUS = 0x00000001
        DIGCF_PRESENT = 0x00000002

        class SP_DEVINFO_DATA(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("ClassGuid", ctypes.c_ubyte * 16),
                ("DevInst", ctypes.c_ulong),
                ("Reserved", ctypes.c_size_t),
            ]

        # 解析 USBSTOR GUID 为 16 字节（Windows 内部小端序）
        # 规范 GUID 文本只有 5 段：4+2+2+2+6 = 16 字节。旧实现多取了一个
        # parts[5]，每次都 IndexError 被 except 吞掉，重枚举从未真正执行过（R4）。
        g = _USBSTOR_GUID.strip('{}')
        parts = g.split('-')
        if len(parts) != 5:
            return 0, "USBSTOR GUID 格式错误（应为 5 段）：%r" % _USBSTOR_GUID
        # 前 3 段（4+2+2 字节）按字节序反序，后 2 段（2+6 字节）保持原序
        raw = (bytes.fromhex(parts[0])[::-1] + bytes.fromhex(parts[1])[::-1]
               + bytes.fromhex(parts[2])[::-1] + bytes.fromhex(parts[3])
               + bytes.fromhex(parts[4]))
        if len(raw) != 16:
            return 0, "USBSTOR GUID 解析后不是 16 字节：%d" % len(raw)
        guid_arr = (ctypes.c_ubyte * 16).from_buffer_copy(raw)

        hDevInfo = SetupDi.GetClassDevsW(
            ctypes.byref(guid_arr), None, None, DIGCF_PRESENT)
        if not hDevInfo or hDevInfo == ctypes.c_void_p(-1).value:
            return 0, "GetClassDevsW 失败"

        count = 0
        did = SP_DEVINFO_DATA()
        did.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
        for i in range(128):
            if not SetupDi.EnumDeviceInfoW(hDevInfo, i, ctypes.byref(did)):
                break
            rc = cfgmgr.CM_Reenumerate_DevNode(did.DevInst, CM_REENUM_SYNCHRONOUS)
            if rc == 0:
                count += 1
        SetupDi.SetupDiDestroyDeviceInfoList(hDevInfo)
        return count, ""
    except Exception as e:
        # 异常文本必须回传：旧实现把它吞掉，上层只能显示「未检测到 USBSTOR 设备」
        return 0, "%s: %s" % (type(e).__name__, e)


def usb_unlock_full(log_func):
    """完整 USB 解锁流程：Stop → 验证 → 若设备已死则重枚举。"""
    log_func("===== USB 解锁开始 =====", "head")

    if not _is_admin():
        log_func("  [错误] 当前非管理员权限，无法打开内核设备。", "err")
        log_func("  请右键本工具 → 以管理员身份运行。", "err")
        return False

    # Step 1: StopWorking
    ok, msg = _usb_stop_working()
    if not ok:
        log_func("  [失败] %s" % msg, "err")
        return False
    log_func("  [OK] %s" % msg, "done")

    # Step 2: 验证（步骤等待可在「间隔设置」里调）
    time.sleep(_step_seconds())
    ok2, state, msg2 = _usb_is_working()
    if not ok2:
        log_func("  [警告] 状态查询失败：%s（Stop 可能已生效）" % msg2, "err")
    elif state == 0:
        log_func("  [OK] 驱动状态 = 0（已停止拦截）", "done")
    else:
        log_func("  [异常] 驱动状态 = %d，重试一次…" % state, "err")
        time.sleep(_step_seconds(2))
        ok3, msg3 = _usb_stop_working()
        if ok3:
            log_func("  [OK] 重试 StopWorking 成功", "done")
            time.sleep(_step_seconds())
            ok4, state2, _ = _usb_is_working()
            log_func("  驱动状态 = %s" % ("0（已停止）" if ok4 and state2 == 0 else "仍非 0"),
                     "done" if ok4 and state2 == 0 else "err")

    # Step 3: 重枚举 USBSTOR 设备（处理"设备已死"的情况）
    log_func("  → 正在重新枚举 USB 存储设备…", "info")
    time.sleep(_step_seconds(2))
    n, msg4 = _usb_reenumerate_storage()
    if n > 0:
        log_func("  [OK] 已重新枚举 %d 个 USB 存储设备节点" % n, "done")
    elif msg4:
        # 失败原因必须打出来：旧实现把异常吞成「U 盘未插入」，把用户引向查硬件
        log_func("  [失败] USB 存储设备重枚举失败：%s" % msg4, "err")
    else:
        log_func("  [信息] 未检测到 USBSTOR 设备（U 盘未插入？）", "info")

    log_func("===== USB 解锁完成，请尝试使用 U 盘 =====", "head")
    return True


def _net_open():
    """打开 .\\OeNetLimit 设备。成功返回 HANDLE，失败返回 None。"""
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    h = k32.CreateFileW(_NET_DEV, _GEN_ALL_RW, 0, None, _OPEN_EXISTING, _FLAG_OVERLAPPED, None)
    if h is None or h == ctypes.c_void_p(-1).value:
        return None
    return h


def _net_get_speed(h):
    """GET 当前 SpeedControl 结构。成功返回 bytes，失败返回 None。"""
    buf = ctypes.create_string_buffer(_NET_BUF_SIZE)
    out = wintypes.DWORD(0)
    k32 = ctypes.windll.kernel32
    ok = k32.DeviceIoControl(
        h, _NET_IOCTL_GET, None, 0, buf, _NET_BUF_SIZE, ctypes.byref(out), None)
    if not ok:
        return None
    return buf.raw


def _net_set_speed(h, data):
    """SET SpeedControl 结构。成功返回 True。"""
    k32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, _NET_BUF_SIZE)
    out = wintypes.DWORD(0)
    ok = k32.DeviceIoControl(
        h, _NET_IOCTL_SET, buf, _NET_BUF_SIZE, None, 0, ctypes.byref(out), None)
    return bool(ok)


def net_enable_full(log_func):
    """完整网络解锁：GET → 清零 disableInternet/disableNet → SET 回写。"""
    log_func("===== 网络解锁开始 =====", "head")

    if not _is_admin():
        log_func("  [错误] 当前非管理员权限，无法打开内核设备。", "err")
        log_func("  请右键本工具 → 以管理员身份运行。", "err")
        return False

    h = _net_open()
    if h is None:
        err = ctypes.windll.kernel32.GetLastError()
        log_func("  [失败] CreateFile 失败 (error=%d)：%s" % (
            err, "驱动未加载/设备不存在" if err == 2 else "权限不足（需管理员）" if err == 5 else "未知错误"), "err")
        return False

    # Step 1: GET 当前设置
    cur = _net_get_speed(h)
    if cur is None:
        err = ctypes.windll.kernel32.GetLastError()
        log_func("  [失败] GET SpeedControl 失败 (error=0x%08X)" % err, "err")
        ctypes.windll.kernel32.CloseHandle(h)
        return False
    log_func("  [OK] 读取当前设置：disableInternet=%d, disableNet=%d" % (
        cur[_OFF_DISABLE_INTERNET], cur[_OFF_DISABLE_NET]), "done")

    # Step 2: 清零两个禁用标志（其余字段原样保留）
    arr = bytearray(cur)
    arr[_OFF_DISABLE_INTERNET] = 0
    arr[_OFF_DISABLE_NET] = 0

    # Step 3: SET 回写
    ok = _net_set_speed(h, bytes(arr))
    ctypes.windll.kernel32.CloseHandle(h)
    if not ok:
        err = ctypes.windll.kernel32.GetLastError()
        log_func("  [失败] SET SpeedControl 失败 (error=0x%08X)" % err, "err")
        return False
    log_func("  [OK] 已清除 disableInternet / disableNet 并回写", "done")

    # Step 4: 回读验证
    time.sleep(_step_seconds())
    h2 = _net_open()
    if h2 is not None:
        chk = _net_get_speed(h2)
        ctypes.windll.kernel32.CloseHandle(h2)
        if chk is not None and chk[_OFF_DISABLE_INTERNET] == 0 and chk[_OFF_DISABLE_NET] == 0:
            log_func("  [OK] 回读验证：网络拦截已关闭", "done")
        else:
            log_func("  [警告] 回读验证未通过，请重试", "err")

    log_func("===== 网络解锁完成，请测试上网 =====", "head")
    return True

