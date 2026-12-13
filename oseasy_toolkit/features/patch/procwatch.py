# -*- coding: utf-8 -*-
"""补丁页的进程观测：运行状态、结束进程、自动 Patch 的判定。

只放纯逻辑，不 import tkinter、不起线程：
GUI 每 2 秒调一次 snapshot()，把结果同时喂给 plan_tick()，因此这里可以在
smoke 测试里用假进程表做确定性验证（Linux 开发机上快照恒为空）。
"""
from __future__ import annotations

import subprocess
import sys

from oseasy_toolkit.features.patch import tables

#: 进程状态显示值
RUNNING = "运行中"
STOPPED = "未运行"
UNKNOWN = "未知"


def _module_to_proc():
    """模块名 -> 承载它的进程名（.dll 没有独立进程，要反查谁在用它）。"""
    out = {}
    for spec in tables.MEM_PATCHES:
        module = (spec.get("module") or "").lower()
        proc = spec.get("proc") or ""
        if module and proc:
            out[module] = proc
    return out


_MODULE_PROC = _module_to_proc()


def snapshot():
    """当前进程表 {进程名小写: [pid, …]}；非 Windows 或快照失败返回空 dict。"""
    if sys.platform != "win32":
        return {}
    try:
        # 内置 psutil 优先，取不到时 psapi 自己回落 ctypes（1.44.1）
        from oseasy_toolkit.platform import psapi
        return psapi.process_map() or {}
    except Exception:
        return {}


def status_of(proc_name, procs=None):
    """返回 (状态文字, [pid…])。快照为空时给「未知」而不是「未运行」。"""
    procs = snapshot() if procs is None else procs
    if not procs:
        return UNKNOWN, []
    pids = list(procs.get((proc_name or "").lower()) or [])
    return (RUNNING, pids) if pids else (STOPPED, [])


def proc_of_spec(spec):
    """内存 patch 规格对应的进程名（proc 字段优先，否则用 module 反查）。"""
    proc = spec.get("proc") or ""
    if proc:
        return proc
    return _MODULE_PROC.get((spec.get("module") or "").lower(), "")


def procs_by_num():
    """{内存 patch 编号: 进程名}，供 plan_tick 使用。"""
    return dict((spec["num"], proc_of_spec(spec)) for spec in tables.MEM_PATCHES)


def procs_for_names(names):
    """把「文件名/模块名」翻译成需要关注的进程名（去重、保序）。

    'Teacher.exe' -> Teacher.exe；'MainLogic.dll' -> Teacher.exe（按模块反查）。
    认不出来的名字直接跳过（例如纯数据文件）。
    """
    out, seen = [], set()
    for name in names or []:
        if not name:
            continue
        low = name.lower()
        proc = name if low.endswith(".exe") else _MODULE_PROC.get(low, "")
        if not proc or proc.lower() in seen:
            continue
        seen.add(proc.lower())
        out.append(proc)
    return out


def running_of(names, procs=None):
    """names 里当前正在运行的进程名列表（执行前的提示用）。"""
    procs = snapshot() if procs is None else procs
    if not procs:
        return []
    out = []
    for proc in procs_for_names(names):
        if status_of(proc, procs)[0] == RUNNING:
            out.append(proc)
    return out


def kill(proc_name, log=None):
    """taskkill /F /IM。返回 (ok, 说明)；非 Windows 直接返回 False。"""
    if sys.platform != "win32":
        return False, "仅支持 Windows"
    from oseasy_toolkit.platform import psapi
    fast = psapi.terminate(proc_name)
    if fast is not None:
        ok, detail = fast
        if log:
            try:
                log("%s: %s" % (proc_name, detail))
            except Exception:                  # noqa: BLE001
                pass
        return ok, detail
    try:
        p = subprocess.run(["taskkill", "/F", "/IM", proc_name],
                           capture_output=True, text=True, timeout=20)
    except Exception as exc:                       # noqa: BLE001 - 结束失败不能崩界面
        detail = "执行 taskkill 失败：%s" % exc
        ok = False
    else:
        ok = p.returncode == 0
        text = (p.stdout or p.stderr or "").strip().splitlines()
        detail = text[-1][:120] if text else "returncode=%d" % p.returncode
    if log:
        try:
            log("%s: %s" % (proc_name, detail))
        except Exception:                          # noqa: BLE001 - 日志失败不影响结果
            pass
    return ok, detail


def plan_tick(intents, auto, applied, seen, procs,
              procs_map=None):
    """算这一轮要做什么（纯函数，不碰界面、不碰进程）。

    参数
    ----
    intents   用户勾选「启用」的编号集合
    auto      用户勾选「自动 Patch」的编号集合（跨启停保持）
    applied   当前确实已写进进程内存的编号集合
    seen      历次快照里"见过它运行"的编号集合
    procs     当前进程表
    procs_map 编号 -> 进程名（默认取 tables 里的映射）

    返回 (to_apply, to_restore, gone_applied, dropped_intent)

    * to_apply       勾了、进程在跑、还没打上 -> 现在打
    * to_restore     已打上、但用户取消了勾选 -> 还原
    * gone_applied   进程退出了，内存补丁随进程消失 -> 只是丢掉"已应用"标记
    * dropped_intent 进程跑过又退出且没勾「自动」-> 撤销勾选，避免下次悄悄改
    """
    procs_map = procs_by_num() if procs_map is None else procs_map
    to_apply, to_restore, gone_applied, dropped_intent = [], [], [], []
    for num in sorted(set(intents) | set(applied)):
        proc = procs_map.get(num, "")
        state, _pids = status_of(proc, procs)
        running = state == RUNNING
        if num in applied and not running:
            # 进程没了：内存补丁随之消失，只丢"已应用"标记
            gone_applied.append(num)
        if num in applied and running and num not in intents:
            to_restore.append(num)
            continue
        if num not in intents:
            continue
        if running:
            if num not in applied:
                to_apply.append(num)
        elif num in seen and num not in auto:
            # 跑过又退出、且没勾「自动」：撤销勾选，避免下次启动被悄悄改
            dropped_intent.append(num)
    return to_apply, to_restore, gone_applied, dropped_intent
