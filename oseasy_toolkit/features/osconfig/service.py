# -*- coding: utf-8 -*-
"""MMPC 服务的状态查询与重启（纯逻辑，不 import tkinter）。

为什么要它：core.conf 的键由学生端进程读取，但 `TeaSide.ini [TeaSide] Flag`（本机角色）
只在 **MMPC 服务启动时读一次**（reports/mmpc/05_9030_COMMAND_COVERAGE.md §310）。因此写完
Flag 或改完 `Limit`，光结束学生端进程不够 —— 必须 `sc stop MMPC && sc start MMPC`。

服务名来自 reports/00_SYSTEM_ARCHITECTURE.md：`InstallServer.exe` 用 `sc create MMPC ...
start= auto` 注册，MMPC 自己调 `StartServiceCtrlDispatcherA`。
"""
from __future__ import annotations

import subprocess
import sys
import time

#: 服务名（`sc create MMPC binpath= "<安装目录>\\MMPC.exe" start= auto`）
SERVICE = "MMPC"

#: SC 状态码（winnt.h）：1 stopped / 2 start_pending / 3 stop_pending / 4 running
STATE_STOPPED = 1
STATE_START_PENDING = 2
STATE_STOP_PENDING = 3
STATE_RUNNING = 4

STATE_TEXT = {
    STATE_STOPPED: "已停止",
    STATE_START_PENDING: "正在启动",
    STATE_STOP_PENDING: "正在停止",
    STATE_RUNNING: "运行中",
}


def parse_query(text):
    """从 `sc query MMPC` 的输出里取状态码；取不到返回 None。

    sc 的输出随系统语言变化（"STATE" / "状态"），但 `STATE : 4  RUNNING` 里的数字稳定，
    所以只认 STATE 行里的那个整数，不认文字。
    """
    for line in (text or "").splitlines():
        head = line.split(":", 1)[0].strip().upper()
        if head not in ("STATE", "状态"):
            continue
        rest = line.split(":", 1)[1].strip().split()
        if rest and rest[0].isdigit():
            return int(rest[0])
    return None


def _sc(action, timeout=30):
    """跑一次 `sc <action> MMPC`，返回 (returncode, 输出文本)。"""
    try:
        p = subprocess.run(["sc", action, SERVICE], capture_output=True,
                           text=True, timeout=timeout,
                           errors="replace")
    except Exception as exc:                       # noqa: BLE001 - 调用失败不能崩界面
        return -1, "执行 sc %s 失败：%s" % (action, exc)
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode, out


def status():
    """返回 (状态码或 None, 说明)。非 Windows 返回 (None, "仅支持 Windows")。"""
    if sys.platform != "win32":
        return None, "仅支持 Windows"
    rc, out = _sc("query", timeout=15)
    code = parse_query(out)
    if code is None:
        tail = out.splitlines()[-1][:120] if out else "returncode=%d" % rc
        return None, tail
    return code, STATE_TEXT.get(code, "状态码 %d" % code)


def wait_state(want, timeout=25.0, interval=0.4):
    """等到服务进入 want 状态；返回 (是否达成, 最后一次说明)。"""
    deadline = time.time() + max(1.0, timeout)
    note = ""
    while time.time() < deadline:
        code, note = status()
        if code == want:
            return True, note
        time.sleep(interval)
    return False, note


def restart(timeout=25.0):
    """sc stop → 等停止 → sc start。返回 (ok, 说明)。

    停服务会带走它凭据下运行的子进程（MultiClient / DeviceControl 等），所以这比逐个
    taskkill 更彻底；也正因为如此，上课期间调用会中断课堂 —— 由界面负责二次确认。
    """
    if sys.platform != "win32":
        return False, "仅支持 Windows"
    rc, out = _sc("stop")
    code_before, _note = status()
    # 1056/1062 = 服务已在运行/未启动；都不算失败，继续往下走
    if rc != 0 and rc not in (1056, 1062):
        tail = out.splitlines()[-1][:160] if out else "returncode=%d" % rc
        if rc == 5:
            return False, "拒绝访问，请以管理员身份运行本工具"
        return False, "sc stop 失败：%s" % tail
    if code_before == STATE_RUNNING:
        ok, note = wait_state(STATE_STOPPED, timeout=timeout)
        if not ok:
            return False, "等待服务停止超时（当前：%s）" % note
    rc, out = _sc("start")
    if rc != 0:
        tail = out.splitlines()[-1][:160] if out else "returncode=%d" % rc
        if rc == 5:
            return False, "拒绝访问，请以管理员身份运行本工具"
        return False, "sc start 失败：%s" % tail
    ok, note = wait_state(STATE_RUNNING, timeout=timeout)
    if not ok:
        return False, "等待服务启动超时（当前：%s）" % note
    return True, "服务已重启（%s）" % note


__all__ = ["SERVICE", "STATE_RUNNING", "STATE_STOPPED", "STATE_TEXT",
           "parse_query", "status", "restart", "wait_state"]
