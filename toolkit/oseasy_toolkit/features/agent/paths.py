# -*- coding: utf-8 -*-
"""远端路径与显示格式化：Windows 路径拆分/拼接/上级目录，以及大小与时间戳文案。"""
from __future__ import annotations

import time


def split_path(path):
    """拆分 Windows 远端路径为 (目录, 名字)。"""
    p = (path or "").replace("/", "\\").rstrip("\\")
    if not p:
        return "\\", ""
    idx = p.rfind("\\")
    if idx <= 1:
        return p[:idx + 1] or "\\", p[idx + 1:]
    return p[:idx], p[idx + 1:]


def remote_parent(path):
    """上一级目录；已在盘根时返回自身（C:\\ → C:\\）。"""
    p = (path or "").replace("/", "\\").rstrip("\\")
    if not p:
        return "\\"
    if len(p) == 2 and p[1] == ":":
        return p + "\\"
    if len(p) <= 3:
        return p
    head, _name = split_path(p)
    if head and len(head) == 2 and head[1] == ":":
        return head + "\\"
    return head or "\\"


def remote_join(dirpath, name):
    """拼接远端路径（name 为绝对路径时直接返回 name）。"""
    name = (name or "").replace("/", "\\")
    if len(name) > 1 and name[1] == ":":
        return name
    base = (dirpath or "").replace("/", "\\").rstrip("\\")
    if not base:
        return name
    return base + "\\" + name


def natural_size(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "-"
    if n < 1024:
        return "%d B" % n
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1024.0
        if n < 1024:
            return "%.1f %s" % (n, unit)
    return "%.1f PB" % n


def ticks_to_str(ticks):
    try:
        t = int(ticks)
        if t <= 0:
            return "-"
        return time.strftime("%Y-%m-%d %H:%M:%S",
                             time.localtime(t / 10000000.0 - 11644473600))
    except Exception:
        return "-"
