# -*- coding: utf-8 -*-
"""VOI 客户端日志：定位、截尾、按关键词筛选。

日志是唯一能在没有管理台的情况下核对「策略到底下发没下发」的证据：`ImageManage.log` 里
有 `Request %s strategy from server`，`VoiClient.log` 里有 `Image[i]: ImgType[..]
RestoreType[..] RestoreDate[..]`。所以页面把这两类行单独拎出来，而不是让人翻 5 万行。
"""
from __future__ import annotations

import os

from oseasy_toolkit.platform.win import voi_ctl

__all__ = ["log_dir", "log_files", "tail", "grep", "restore_lines", "policy_lines",
           "MAX_READ"]

#: 单次最多读的字节数：日志可能有几十 MB，全读进来会让页面卡住
MAX_READ = 512 * 1024

#: 还原相关的关键词
RESTORE_KEYS = ("RestoreType", "RestoreDate", "ucRestore", "IsNonRestored",
                "EditMode", "edit mode", "Backfile", "BackFile")

#: 策略相关的关键词
POLICY_KEYS = ("strategy", "Strategy", "serveraddr", "ServerAddr")


def log_dir(base=""):
    """`<客户端>/log`。"""
    root = base or voi_ctl.client_dir()
    return os.path.join(root, "log") if root else ""


def log_files(base=""):
    """日志文件清单 [(名字, 路径, 大小)]，按大小倒序。"""
    folder = log_dir(base)
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    for name in os.listdir(folder):
        if not name.lower().endswith(".log"):
            continue
        path = os.path.join(folder, name)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        out.append((name, path, size))
    out.sort(key=lambda one: -one[2])
    return out


def tail(name, base="", limit=200, max_read=MAX_READ):
    """读某个日志的最后 limit 行。返回 (文本, 错误)。

    只读尾部 max_read 字节：`vp_log.log` 在样本里已经 124KB 且会持续增长，整读没必要。
    """
    path = name if os.path.isabs(name) else os.path.join(log_dir(base), name)
    if not os.path.isfile(path):
        return "", "日志不存在：%s" % path
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as handle:
            if size > max_read:
                handle.seek(size - max_read)
            data = handle.read()
    except OSError as exc:
        return "", "%s: %s" % (type(exc).__name__, exc)
    text = data.decode("utf-8", "replace")
    lines = text.splitlines()
    if size > max_read and lines:
        lines = lines[1:]                       # 首行可能被截断，丢掉
    return "\n".join(lines[-limit:]), ""


def grep(text, keys):
    """按关键词筛行（不区分大小写），保持原顺序。"""
    wanted = [one.lower() for one in keys]
    return [line for line in (text or "").splitlines()
            if any(word in line.lower() for word in wanted)]


def restore_lines(base="", limit=40):
    """两个主日志里与还原相关的行，按时间拼在一起（各自取尾部）。"""
    out = []
    for name in ("VoiClient.log", "ImageManage.log", "MirrorLayered.log"):
        text, _err = tail(name, base=base, limit=4000)
        out.extend(grep(text, RESTORE_KEYS))
    return out[-limit:][::-1]


def policy_lines(base="", limit=40):
    """策略请求相关的行。"""
    out = []
    for name in ("ImageManage.log", "VoiClient.log"):
        text, _err = tail(name, base=base, limit=4000)
        out.extend(grep(text, POLICY_KEYS))
    return out[-limit:][::-1]
