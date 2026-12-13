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


def use(module):
    """测试注入：把给定模块当作内置 psutil；传 None 恢复自动探测。"""
    global _loaded, _module
    _loaded = True
    _module = module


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


def process_map():
    """{进程名小写: [pid…]}；psutil 优先，否则用 ctypes。"""
    module = psutil()
    if module is not None:
        out = {}
        try:
            for proc in module.process_iter(["pid", "name"]):
                info = proc.info
                name = (info.get("name") or "").lower()
                if name:
                    out.setdefault(name, []).append(int(info.get("pid") or 0))
        except Exception:           # noqa: BLE001 - 枚举失败就回落
            out = {}
        if out:
            return out
    return _ctypes_map()


def exe_map():
    """{pid: 镜像路径}；psutil 优先，否则用 ctypes。"""
    return {pid: path for pid, _name, path in process_rows() if path}


def names():
    """进程名集合（小写）；取不到时返回空集。"""
    return {name.lower() for _pid, name, _path in process_rows() if name}


def terminate(name):
    """按进程名强制结束：成功 (True, 说明)；psutil 不可用时返回 None（调用方回落）。"""
    module = psutil()
    if module is None:
        return None
    killed = 0
    try:
        for proc in module.process_iter(["pid", "name"]):
            if (proc.info.get("name") or "").lower() != str(name).lower():
                continue
            try:
                proc.kill()
                killed += 1
            except Exception:       # noqa: BLE001 - 单个进程失败不影响其它
                continue
    except Exception:               # noqa: BLE001
        return None
    if killed:
        return True, "已结束 %d 个 %s" % (killed, name)
    return False, "没有找到 %s 进程" % name


def service(name):
    """单个服务的状态与二进制路径；psutil 不可用或查不到返回 None。"""
    module = psutil()
    if module is None:
        return None
    try:
        svc = module.win_service_get(name)
    except Exception:               # noqa: BLE001 - 服务不存在或无权查看
        return None
    return _service_row(svc, name)


def services():
    """{服务名: 状态行}；psutil 不可用时返回空 dict（调用方回落 sc）。"""
    module = psutil()
    if module is None:
        return {}
    out = {}
    try:
        for svc in module.win_service_iter():
            row = _service_row(svc)
            if row:
                out[row["name"]] = row
    except Exception:               # noqa: BLE001
        return {}
    return out


def _service_row(svc, name=None):
    """把 psutil 的服务对象压成一行：name / state / running / binpath。"""
    try:
        state = (svc.status() or "").upper()
    except Exception:               # noqa: BLE001
        state = ""
    try:
        path = svc.binpath() or ""
    except Exception:               # noqa: BLE001
        path = ""
    try:
        label = name or svc.name()
    except Exception:               # noqa: BLE001
        label = name or ""
    if not label:
        return {}
    return {"name": label, "state": state,
            "running": state.lower() == "running", "binpath": path}


def memory_total():
    """物理内存字节数；psutil 不可用时返回 0（调用方回落 ctypes）。"""
    module = psutil()
    if module is None:
        return 0
    try:
        return int(module.virtual_memory().total)
    except Exception:               # noqa: BLE001
        return 0


def _ctypes_map():
    """ctypes 回落路径：{进程名小写: [pid…]}。"""
    out = {}
    for pid, name, _path in _ctypes_rows():
        if name:
            out.setdefault(name.lower(), []).append(pid)
    return out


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


__all__ = ["psutil", "use", "process_rows", "process_map", "exe_map", "names",
           "terminate", "service", "services", "memory_total"]
