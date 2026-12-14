# -*- coding: utf-8 -*-
"""VOI 还原模式的核心数据结构（VP_OS_INFO）纯逻辑。

只做字节 ↔ 字典的换算，不碰驱动、不碰文件。这样单元测试在没有 VOI 驱动的 Linux 上也能
跑，把「偏移算错」这类致命错误挡在做任何写盘动作之前 —— 这里的偏移一旦错位，写下去就是
驱动校验失败（蓝屏 `KeBugCheck(0xE6111112)`）而不是报错退出。

结构来源：`VoiOperSDK.dll!VH_GetCurOsInfo` 分配并填充 0x87D6 字节；同一模块
`VH_IsCurOsEditMode` 读 `+0xAF8`，`VH_GetCurOsInfo` 的调用方按 `+0xFD5` 取还原类型。
`ImageManageHelper.dll` 的策略转换函数在 `0x18004BBAC` 处 `movzx eax,[rsi+0x77]`、
`0x18004BBDB` 处 `movzx eax,[rsi+0x78]`，随后写 `[rbx+rdi+0xFD5]`/`[rbx+rdi+0xD6 ……0xFD6]`，
反证了「第 i 条磁盘记录的还原类型 = 0xFD5 + i*0xC91」。
"""
from __future__ import annotations

import struct

__all__ = [
    "OS_SIZE", "DISK_STRIDE", "DISK_BASE", "DISK_COUNT_OFF", "EXT_FLAG_OFF",
    "EXT_TYPE_OFF", "EXT_DATE_OFF", "EXT_RESERVED", "EDIT_MODE_OFF", "DESKTOP_MODE_OFF",
    "NAME_OFF", "UUID_OFF", "COMPUTER_OFF", "MAX_DISKS",
    "MODES", "MODE_KEYS", "MODE_TEXTS", "mode_text", "mode_key",
    "type_offset", "date_offset", "flag_offset", "parse", "apply", "validate",
    "diff_offsets", "describe",
]

#: VH_GetCurOsInfo 的输出长度（同一模块 VH_IsCurOsEditMode 按 0x87D6 分配）
OS_SIZE = 0x87D6

#: 每条磁盘记录的步长与起点（VP_OS_INFO 里的磁盘数组）
DISK_STRIDE = 0xC91
DISK_BASE = 0x34C

#: 磁盘记录数（byte）；驱动侧同一限制是 `param+0x7DF8 < 0xB`，即最多 10 条
DISK_COUNT_OFF = 0x80F6
MAX_DISKS = 10

#: 每条磁盘记录尾部的 9 字节扩展：标志 / 还原类型 / 还原日期 / 6 字节保留
EXT_FLAG_OFF = 0xC88
EXT_TYPE_OFF = 0xC89
EXT_DATE_OFF = 0xC8A
EXT_RESERVED = 6

#: 编辑模式标志（dword == 1 表示处于编辑模式）；桌面模式（1=普通 / 2=3V）
EDIT_MODE_OFF = 0xAF8
DESKTOP_MODE_OFF = 0x8101

#: 名称字段：+0 为 OS/桌面标识（VH_GetCurOsUuid 从 +0 拷出），+0x30C 为计算机名
NAME_OFF = 0x00
UUID_OFF = 0x00
COMPUTER_OFF = 0x30C

#: 还原类型：数值 -> (键, 语言包条目对应的显示文本)
MODES = (
    (0, "open", "还原模式（完全开放）"),
    (1, "everytime", "还原模式（每次）"),
    (2, "everyweek", "还原模式（每周）"),
    (3, "everymonth", "还原模式（每月）"),
    (4, "everyday", "还原模式（每天）"),
)
MODE_KEYS = {value: key for value, key, _text in MODES}
MODE_TEXTS = {value: text for value, _key, text in MODES}


def mode_text(value):
    """数值 -> 显示文本；越界一律按「每次」解释 —— 与客户端填充器的 default 分支一致。

    客户端 `HeartBeatHelper!FUN_180001C10` 对未知取值的处理是 `status+0x190 = 1`，所以
    状态窗显示「每次还原」。这里照抄，避免我们自己发明一套显示。
    """
    return MODE_TEXTS.get(_as_int(value, -1), "还原模式（每次）")


def mode_key(value):
    """数值 -> 稳定键名（配置/报告里用，不随语言包变）。"""
    return MODE_KEYS.get(_as_int(value, -1), "everytime")


def type_offset(index):
    """第 index 条磁盘记录的还原类型绝对偏移。"""
    return EXT_TYPE_OFF + DISK_BASE + index * DISK_STRIDE


def date_offset(index):
    """第 index 条磁盘记录的还原日期绝对偏移。"""
    return EXT_DATE_OFF + DISK_BASE + index * DISK_STRIDE


def flag_offset(index):
    """第 index 条磁盘记录的扩展标志偏移（客户端判断系统盘/数据盘用）。"""
    return EXT_FLAG_OFF + DISK_BASE + index * DISK_STRIDE


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _wstr(buf, offset, limit=0x60):
    """从 offset 读一个以 NUL 结尾的 UTF-16LE 字符串；越界或没结束就截断。"""
    if offset < 0 or offset + 2 > len(buf):
        return ""
    out = []
    for i in range(limit):
        at = offset + i * 2
        if at + 2 > len(buf):
            break
        code = struct.unpack_from("<H", buf, at)[0]
        if code == 0:
            break
        out.append(code)
    if not out:
        return ""
    try:
        return struct.pack("<%dH" % len(out), *out).decode("utf-16-le", "replace")
    except Exception:                                   # noqa: BLE001 - 展示用
        return ""


def parse(buf):
    """把 0x87D6 的 VP_OS_INFO 解成字典。

    解析失败不抛异常：调用方（首页/页面）要能区分「本机没有 VOI」和「结构不对」两种
    情况，前者正常显示「未安装」，后者必须拒绝写入。所以把判断写进返回值。
    """
    data = bytes(buf or b"")
    out = {"ok": False, "reason": "", "size": len(data), "count": 0,
           "name": "", "computer": "", "uuid": "", "edit_mode": False,
           "desktop_mode": 0, "disks": []}
    if not data:
        out["reason"] = "没有读到 OS 信息（驱动未加载或不是 VOI 客户端）"
        return out
    if len(data) < OS_SIZE:
        out["reason"] = "OS 信息长度 %d 小于 0x%X" % (len(data), OS_SIZE)
        return out
    out["name"] = _wstr(data, NAME_OFF)
    out["uuid"] = out["name"]
    out["computer"] = _wstr(data, COMPUTER_OFF)
    out["edit_mode"] = struct.unpack_from("<I", data, EDIT_MODE_OFF)[0] == 1
    out["desktop_mode"] = data[DESKTOP_MODE_OFF]
    count = data[DISK_COUNT_OFF]
    out["count"] = count
    if count < 1 or count > MAX_DISKS:
        out["reason"] = "磁盘记录数 %d 不在 1..%d（驱动会拒绝）" % (count, MAX_DISKS)
        return out
    disks = []
    for index in range(count):
        at = EXT_FLAG_OFF + DISK_BASE + index * DISK_STRIDE
        if at + 1 + EXT_RESERVED > len(data):
            out["reason"] = "第 %d 条磁盘记录越界" % index
            return out
        value = data[at + 1]
        disks.append({"index": index,
                      "flag": data[at],
                      "type": value,
                      "date": data[at + 2],
                      "reserved": bytes(data[at + 3:at + 3 + EXT_RESERVED]).hex(),
                      "mode": mode_key(value),
                      "text": mode_text(value)})
    out["disks"] = disks
    out["ok"] = True
    return out


def validate(buf, indexes=None, mode=None, date=None):
    """写入前的一致性检查，返回问题清单（空表示可以写）。

    这些条件全部来自驱动侧：`FUN_0001bd44 VerifyOsInfo` 只校验磁盘条数 < 0xB 与每条
    记录的镜像/共享盘字段，不看还原类型；但 `FUN_0001cbbc` 找不到记录会直接返回 4。
    所以「结构对不上就不可能写成功」，与其让驱动报失败，不如在客户端先拦住。
    """
    problems = []
    info = parse(buf)
    if not info["ok"]:
        problems.append(info["reason"] or "OS 信息不可用")
        return problems
    count = info["count"]
    for index in (indexes if indexes is not None else range(count)):
        if index < 0 or index >= count:
            problems.append("磁盘序号 %s 超出 0..%d" % (index, count - 1))
    if mode is not None:
        if _as_int(mode, -1) not in MODE_KEYS:
            problems.append("还原类型 %s 不在 0..4" % (mode,))
    if date is not None:
        value = _as_int(date, -1)
        if value < 0 or value > 31:
            problems.append("还原日期 %s 不在 0..31" % (date,))
    return problems


def apply(buf, indexes, mode, date=0):
    """返回改好还原类型/日期的副本；参数不合法直接抛 ValueError。

    只动弹 EXT_TYPE_OFF/EXT_DATE_OFF 两个字节以及后面 6 字节保留位（客户端自己的策略
    转换在改写类型时也会把 +0xFD7/+0xFD9/+0xFDB 三个 word 清零），其余字节原样保留 ——
    这是能安全写回驱动的唯一做法。
    """
    data = bytearray(buf or b"")
    if len(data) < OS_SIZE:
        raise ValueError("OS 信息长度不足 0x%X，拒绝写入" % OS_SIZE)
    problems = validate(data, indexes, mode, date)
    if problems:
        raise ValueError("；".join(problems))
    value = _as_int(mode)
    date_value = _as_int(date)
    for index in indexes:
        at = EXT_FLAG_OFF + DISK_BASE + index * DISK_STRIDE
        data[at + 1] = value & 0xFF
        data[at + 2] = date_value & 0xFF
        for offset in range(3, 3 + EXT_RESERVED):
            data[at + offset] = 0
    return bytes(data)


def diff_offsets(before, after):
    """逐字节比对，返回 [(偏移, 旧值, 新值)]，用于写入日志与校验。"""
    left = bytes(before or b"")
    right = bytes(after or b"")
    out = []
    for index in range(min(len(left), len(right))):
        if left[index] != right[index]:
            out.append((index, left[index], right[index]))
    return out


def describe(info):
    """把 parse() 的结果压成一行摘要（首页/日志用）。"""
    if not info or not info.get("ok"):
        return (info or {}).get("reason") or "未知"
    parts = []
    for disk in info.get("disks") or []:
        parts.append("盘%d=%s" % (disk["index"], disk["text"].replace("还原模式", "")))
    text = " / ".join(parts)
    if info.get("edit_mode"):
        text += "（编辑模式中）"
    return text

