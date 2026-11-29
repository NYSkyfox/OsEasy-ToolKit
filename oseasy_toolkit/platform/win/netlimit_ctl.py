# -*- coding: utf-8 -*-
"""`OeNetLimit` 网络管控的运行时控制（不动文件、不停驱动）。

结构来自驱动静态分析（见 reports/drivers/30_KERNEL_USB_NET_MISC.md）：

    IOCTL_GET  0x122044   读出 0xF534 字节策略块
    IOCTL_SET  0x122048   写入 0xF534 字节策略块
    0x533 头部 + 表B(+0x533, 120 槽 × 0x100) + 表A(+0x7D33, 120 槽 × 0x100)

⚠️ 关键语义（与本项目早期实现相反）：头部 +0x3F/+0x40 的两个 disable 标志是
「选表开关」不是「总开关」。把这两位清 0 会切到表 A 并按表 A 做 DROP，反而继续
受限。真正「无规则」的状态是整块全 0（switches=0 且表 A 首字节 0，驱动里
`0x12BE8` 立即返回放行），所以这里清的是整块。
"""
from __future__ import annotations

from oseasy_toolkit.platform.win import drv_ctl

__all__ = ["DEVICE_PATH", "IOCTL_GET", "IOCTL_SET", "BLOCK_SIZE",
           "HEADER_SIZE", "TABLE_B_OFFSET", "TABLE_A_OFFSET", "SLOT_SIZE",
           "SLOT_COUNT", "OFF_IS_DOWN_LIMIT", "OFF_DISABLE_INTERNET",
           "OFF_DISABLE_NET", "empty_block", "describe_block",
           "is_unrestricted", "probe", "read_block", "write_block",
           "clear_all"]

DEVICE_PATH = "\\\\.\\OeNetLimit"
IOCTL_GET = 0x122044
IOCTL_SET = 0x122048
BLOCK_SIZE = 0xF534
HEADER_SIZE = 0x533
TABLE_B_OFFSET = 0x533
TABLE_A_OFFSET = 0x7D33
SLOT_SIZE = 0x100
SLOT_COUNT = 120

#: 头部字段偏移
OFF_IS_DOWN_LIMIT = 0x02
OFF_DISABLE_INTERNET = 0x3F
OFF_DISABLE_NET = 0x40


def empty_block():
    """全 0 策略块 = 无任何规则。"""
    return b"\x00" * BLOCK_SIZE


def _slot_nonzero(data, base, count=SLOT_COUNT, size=SLOT_SIZE):
    """统计某张表里非全 0 的槽位数（用来判断「有没有规则」）。"""
    used = 0
    for i in range(count):
        start = base + i * size
        chunk = data[start:start + size]
        if chunk and any(chunk):
            used += 1
    return used


def describe_block(data):
    """把策略块翻成人能看的字段。传入长度不足时按可读部分解释。"""
    raw = bytes(data or b"")
    info = {
        "size": len(raw),
        "is_down_limit": 0,
        "disable_internet": 0,
        "disable_net": 0,
        "table_b_used": 0,
        "table_a_used": 0,
    }
    if len(raw) > OFF_IS_DOWN_LIMIT:
        info["is_down_limit"] = raw[OFF_IS_DOWN_LIMIT]
    if len(raw) > OFF_DISABLE_NET:
        info["disable_internet"] = raw[OFF_DISABLE_INTERNET]
        info["disable_net"] = raw[OFF_DISABLE_NET]
    if len(raw) >= TABLE_A_OFFSET:
        info["table_b_used"] = _slot_nonzero(raw, TABLE_B_OFFSET)
    if len(raw) >= BLOCK_SIZE:
        info["table_a_used"] = _slot_nonzero(raw, TABLE_A_OFFSET)
    return info


def is_unrestricted(data):
    """判断策略块是否处于「无规则」状态（全 0 等价）。"""
    raw = bytes(data or b"")
    if len(raw) < BLOCK_SIZE:
        return False
    return not any(raw)


def probe():
    """设备是否可打开。返回 (ok, msg)。"""
    if not drv_ctl.supported():
        return False, "非 Windows"
    return drv_ctl.probe_device(DEVICE_PATH)


def read_block():
    """读当前策略块。返回 (ok, data, msg)。"""
    handle, err = drv_ctl.open_device(DEVICE_PATH)
    if handle is None:
        return False, b"", err
    try:
        ok, data, msg = drv_ctl.ioctl(handle, IOCTL_GET, None, BLOCK_SIZE)
    finally:
        drv_ctl.close(handle)
    if not ok:
        return False, b"", msg
    if len(data) < BLOCK_SIZE:
        return False, data, "回读字节数不足：%d < %d" % (len(data), BLOCK_SIZE)
    return True, data, ""


def write_block(data):
    """写策略块。长度会被补齐/截断到 BLOCK_SIZE。返回 (ok, msg)。"""
    raw = bytes(data or b"")
    if len(raw) < BLOCK_SIZE:
        raw = raw + b"\x00" * (BLOCK_SIZE - len(raw))
    raw = raw[:BLOCK_SIZE]
    handle, err = drv_ctl.open_device(DEVICE_PATH)
    if handle is None:
        return False, err
    try:
        ok, _out, msg = drv_ctl.ioctl(handle, IOCTL_SET, raw, 0)
    finally:
        drv_ctl.close(handle)
    return ok, msg


def clear_all():
    """把策略块整块清 0 并回读验证。返回 (ok, 说明, 明细)。"""
    ok, before, msg = read_block()
    if not ok:
        return False, msg, {}
    detail = {"before": describe_block(before)}
    if is_unrestricted(before):
        detail["after"] = detail["before"]
        return True, "策略块本来就是全 0（当前无任何网络规则）", detail
    ok, msg = write_block(empty_block())
    if not ok:
        return False, msg, detail
    ok2, after, msg2 = read_block()
    if not ok2:
        detail["after"] = {}
        return True, "已下发清零，但回读失败：%s" % msg2, detail
    detail["after"] = describe_block(after)
    if is_unrestricted(after):
        return True, "已清空策略块，回读确认无规则", detail
    return False, "已下发清零，但回读仍有残留规则", detail
