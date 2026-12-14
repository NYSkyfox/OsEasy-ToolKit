# -*- coding: utf-8 -*-
"""`ImageManageHelper.dll` 策略写入点补丁（让本机还原类型不被服务端覆盖）。

原理：客户端每次拿到服务端策略都会执行 `IMM_ConvertTDesktopStrategyToOsInfo`，把策略里的
还原类型/日期写进 OS 记录。整份 DLL 里这类写入点**恰好 6 处**（全字节扫描确认）：

| 站点 | 文件偏移 | 指令字节 | 含义 |
|---|---|---|---|
| 系统盘 类型 | `0x4AFB9` | `88 84 3B D5 0F 00 00` | `mov [rbx+rdi+0xFD5], al` |
| 系统盘 日期 | `0x4AFDF` | `88 84 3B D6 0F 00 00` | `mov [rbx+rdi+0xFD6], al` |
| 数据盘A 类型 | `0x4AE26` | 同上 | 同上 |
| 数据盘A 日期 | `0x4AE4C` | 同上（D6） | 同上 |
| 数据盘B 类型 | `0x4ABF9` | 同上 | 同上 |
| 数据盘B 日期 | `0x4AC22` | 同上（D6） | 同上 |

每条 7 字节整条换成 NOP：策略照旧拉取、日志照旧打印，但值落不进 OS 记录。
**只补类型不补日期**是不够的 —— 覆盖路径里日期紧跟类型写，留着日期等于半个补丁。

风险与边界：这改的是用户态 DLL，不碰驱动，改坏最多是客户端加载失败（换回备份即可）；
但它位于受还原保护的系统盘，重启还原后补丁会消失，需要用非还原盘常驻或每次重打。
"""
from __future__ import annotations

import hashlib
import os
import shutil

from oseasy_toolkit.platform.win import voi_ctl

__all__ = ["PATTERN_TYPE", "PATTERN_DATE", "NOP", "SITES", "BYTES", "default_path",
           "read", "status", "apply", "revert", "verify", "memory_bytes"]

#: `mov byte ptr [rbx+rdi+0xFD5], al` / `... [rbx+rdi+0xFD6], al`
PATTERN_TYPE = bytes.fromhex("88843BD50F0000")
PATTERN_DATE = bytes.fromhex("88843BD60F0000")

#: 补丁替换字节：7 个 NOP
NOP = b"\x90" * 7

BYTES = 7

#: (键, 文件偏移, 原字节, 说明)
SITES = (
    ("system-type", 0x4AFB9, PATTERN_TYPE, "系统盘·还原类型"),
    ("system-date", 0x4AFDF, PATTERN_DATE, "系统盘·还原日期"),
    ("data-type-a", 0x4AE26, PATTERN_TYPE, "数据盘A·还原类型"),
    ("data-date-a", 0x4AE4C, PATTERN_DATE, "数据盘A·还原日期"),
    ("data-type-b", 0x4ABF9, PATTERN_TYPE, "数据盘B·还原类型"),
    ("data-date-b", 0x4AC22, PATTERN_DATE, "数据盘B·还原日期"),
)

#: 原版 DLL 的 SHA-256（样本 `plugin/ImageManageHelper.dll`）。同版本才允许按偏移补。
KNOWN_SHA256 = "df80e981a7f40a83084ac91d7c949626ad47dffc03876b764dea8d508ec5aa0c"


def default_path(base=""):
    """`<客户端>/plugin/ImageManageHelper.dll`。"""
    folder = voi_ctl.plugin_dir(base)
    return os.path.join(folder, "ImageManageHelper.dll") if folder else ""


def read(path):
    """读文件字节；失败返回 (b"", 原因)。"""
    if not path or not os.path.isfile(path):
        return b"", "文件不存在：%s" % (path or "（空）")
    try:
        with open(path, "rb") as handle:
            return handle.read(), ""
    except OSError as exc:
        return b"", "%s: %s" % (type(exc).__name__, exc)


def status(path=None):
    """逐站点检查：原文 / 已补 / 都不是。返回 dict。

    三种状态必须分开报：「已是 NOP」说明之前补过（可还原），「两者都不是」说明 DLL 版本
    不同、偏移不可信 —— 这时绝对不能写，写下去就是随机破坏指令。
    """
    target = path or default_path()
    data, err = read(target)
    out = {"path": target, "exists": bool(data), "error": err, "size": len(data),
           "sha256": hashlib.sha256(data).hexdigest() if data else "",
           "sites": [], "patched": 0, "intact": 0, "unknown": 0, "ok": False,
           "known_version": False}
    if not data:
        return out
    out["known_version"] = out["sha256"] == KNOWN_SHA256
    for key, offset, pattern, label in SITES:
        piece = data[offset:offset + len(pattern)]
        state = "unknown"
        if piece == pattern:
            state = "intact"
            out["intact"] += 1
        elif piece == NOP:
            state = "patched"
            out["patched"] += 1
        else:
            out["unknown"] += 1
        out["sites"].append({"key": key, "label": label, "offset": offset,
                             "offset_hex": "0x%X" % offset, "state": state,
                             "current": piece.hex(" ")})
    out["ok"] = out["patched"] == len(SITES)
    return out


def verify(path=None):
    """补丁是否全部到位（等价 status()["ok"]，留给测试与门禁用）。"""
    return bool(status(path).get("ok"))


def _write_atomic(path, data):
    """同目录临时文件 + os.replace：中途失败不会留下半个 DLL。"""
    temp = path + ".voi-tmp"
    with open(temp, "wb") as handle:
        handle.write(data)
    os.replace(temp, path)


def apply(path=None, keep_backup=True):
    """打补丁。返回 dict（ok/error/backup/before/after/changed）。

    要求 6 个站点全部还是原字节（`intact == 6`）：只要有一个已是 NOP 就说明补过，直接
    返回成功（幂等）；只要有一个「两者都不是」就整体拒绝，不写任何字节。
    """
    target = path or default_path()
    out = {"ok": False, "error": "", "backup": "", "before": "", "after": "",
           "changed": 0, "sites": []}
    info = status(target)
    out["before"] = info["sha256"]
    if not info["exists"]:
        out["error"] = info["error"] or "DLL 不存在"
        return out
    if info["ok"]:
        out["ok"] = True
        out["error"] = "已经是补丁状态"
        out["after"] = info["sha256"]
        out["sites"] = info["sites"]
        return out
    if info["intact"] != len(SITES):
        bad = [one for one in info["sites"] if one["state"] == "unknown"]
        out["error"] = ("%d 处站点字节与原版不符（%s），版本不同，拒绝按偏移修改"
                        % (len(bad), "、".join(one["label"] for one in bad[:3])))
        out["sites"] = info["sites"]
        return out
    data, err = read(target)
    if not data:
        out["error"] = err
        return out
    backup = ""
    if keep_backup:
        backup = target + ".voi-bak"
        try:
            shutil.copy2(target, backup)
        except OSError as exc:
            out["error"] = "备份失败：%s: %s" % (type(exc).__name__, exc)
            return out
    out["backup"] = backup
    patched = bytearray(data)
    for _key, offset, pattern, _label in SITES:
        patched[offset:offset + len(pattern)] = NOP
    try:
        _write_atomic(target, bytes(patched))
    except OSError as exc:
        out["error"] = "写入失败：%s: %s" % (type(exc).__name__, exc)
        return out
    after = status(target)
    out["after"] = after["sha256"]
    out["changed"] = sum(1 for one in after["sites"] if one["state"] == "patched")
    out["sites"] = after["sites"]
    if not after["ok"]:
        out["error"] = "写入后校验失败（%d/%d 处已补）" % (out["changed"], len(SITES))
        return out
    out["ok"] = True
    return out


def revert(path=None, backup=None):
    """从 `.voi-bak` 还原。返回 dict（ok/error/source）。"""
    target = path or default_path()
    out = {"ok": False, "error": "", "source": ""}
    source = backup or (target + ".voi-bak")
    out["source"] = source
    data, err = read(source)
    if not data:
        out["error"] = "没有可用的备份：%s" % err
        return out
    try:
        _write_atomic(target, data)
    except OSError as exc:
        out["error"] = "写入失败：%s: %s" % (type(exc).__name__, exc)
        return out
    info = status(target)
    out["ok"] = info["intact"] == len(SITES)
    if not out["ok"]:
        out["error"] = "还原后站点字节仍不符（intact=%d）" % info["intact"]
    return out


def memory_bytes(data):
    """把补丁后的字节按站点切片返回，给内存改写用（agent 侧按同样偏移写）。"""
    blob = bytes(data or b"")
    return [(key, offset, blob[offset:offset + BYTES].hex(" ")) for key, offset, _p, _l in SITES]
