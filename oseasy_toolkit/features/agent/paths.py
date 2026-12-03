# -*- coding: utf-8 -*-
"""远端路径与显示格式化：Windows 路径拆分/拼接/上级目录，以及大小与时间戳文案。"""
from __future__ import annotations

import time

#: 反斜杠：用常量拼接，避免多层转义数错
BS = chr(92)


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
    """上一级目录。

    边界：**盘根与 UNC 共享都是边界**，到边界后返回自身（再点不会动）。
      * C:\Windows -> C:\ ; C:\ -> C:\（幂等）
      * \\host\share\dir -> \\host\share（共享是最后一层，再往上只有主机名）

    旧实现只认「盘符 + 反斜杠」这一种形状，UNC 路径会一路退成 \\ 再退成单个 \，
    而单个 \ 不是合法远端路径：PowerShell 把它当「当前驱动器根」，于是从共享目录
    莫名其妙掉到 C 盘根，且再也回不去。
    """
    p = (path or "").replace("/", BS).rstrip(BS)
    if not p:
        return BS
    if p.startswith(BS * 2):
        body = p[2:]
        head, _, name = body.rpartition(BS)
        if not head or not name:
            return BS * 2 + body        # 只剩 host：停在原处
        if BS not in head:
            return BS * 2 + body        # host\share 就是边界：不再上到 host
        return BS * 2 + head
    if len(p) == 2 and p[1] == ":":
        return p + BS
    if len(p) <= 3:
        return p
    head, _name = split_path(p)
    if head and len(head) == 2 and head[1] == ":":
        return head + BS
    return head or BS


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
