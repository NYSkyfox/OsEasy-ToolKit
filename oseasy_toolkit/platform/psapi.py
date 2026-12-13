# -*- coding: utf-8 -*-
"""进程信息读取：优先用内置 psutil，取不到时回落 ctypes（1.44.0）。

为什么要有这一层：调用方只想要「有哪些进程、各自的镜像路径」，不关心底层是谁。
内置 psutil 在 Windows 64 位上是现成的；其它情况（Linux、32 位解释器）走本仓库
已有的 Toolhelp / EnumProcesses 实现，行为一致、没有新依赖。

psutil 只在这里出现一次：其它模块通过 process_rows() / exe_map() 取数据，
不直接 import 第三方包 —— 换实现时只改这一处。
"""
from __future__ import annotations

import os

_loaded = False
_module = None


def psutil():
    """内置的 psutil 模块；不可用时返回 None（结果缓存，不反复尝试）。"""
    global _loaded, _module
    if _loaded:
        return _module
    _loaded = True
    if os.name != "nt":
        return None
    try:
        from oseasy_toolkit.vendor import psutil as module
        module.pids()               # 触发扩展加载：pyd 位数不符会在这里抛
        _module = module
    except Exception:               # noqa: BLE001 - 内置库取不到就回落，不报错
        _module = None
    return _module


def process_rows():
    """[(pid, 进程名, 镜像路径)]；psutil 优先，否则用 ctypes 枚举。"""
    module = psutil()
    if module is not None:
        rows = []
        for proc in module.process_iter(["pid", "name", "exe"]):
            info = proc.info
            rows.append((int(info.get("pid") or 0),
                         info.get("name") or "",
                         info.get("exe") or ""))
        return rows
    return _ctypes_rows()


def exe_map():
    """{pid: 镜像路径}；psutil 优先，否则用 ctypes。"""
    return {pid: path for pid, _name, path in process_rows() if path}


def names():
    """进程名集合（小写）；取不到时返回空集。"""
    return {name.lower() for _pid, name, _path in process_rows() if name}


def _ctypes_rows():
    from oseasy_toolkit.platform.win import process as PROC
    try:
        paths = PROC.process_image_paths() or {}
        table = PROC.list_processes() or {}
    except Exception:               # noqa: BLE001 - 非 Windows 或绑定失败
        return []
    rows = []
    for name, pids in table.items():
        for pid in pids:
            rows.append((int(pid), name, paths.get(int(pid), "")))
    return rows


__all__ = ["psutil", "process_rows", "exe_map", "names"]
