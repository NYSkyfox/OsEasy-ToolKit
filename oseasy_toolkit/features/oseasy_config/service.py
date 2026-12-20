# -*- coding: utf-8 -*-
"""MMPC 服务的状态查询与控制（纯逻辑，不 import tkinter）。

为什么需要这些动作：core.conf 的键由学生端进程读取，但 `TeaSide.ini [TeaSide] Flag`
（本机角色）只在 **MMPC 服务启动时读一次**（reports/mmpc/05_9030_COMMAND_COVERAGE.md §310）。
因此写完 Flag 或改完 Limit，光结束学生端进程不够 —— 需要停止/启动/重启服务。
服务缺失时，还要能用学生端安装目录里的 MMPC.exe 重新注册服务：
`sc create MMPC binpath= "<安装目录>\\MMPC.exe" start= auto displayname= "MMPC"`
（见 reports/00_SYSTEM_ARCHITECTURE.md §17；InstallServer.exe 用的就是这条命令）。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

#: 服务名（`sc create MMPC binpath= "<安装目录>\\MMPC.exe" start= auto`）
SERVICE = "MMPC"
EXE_NAME = "MMPC.exe"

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

STATE_NAMES = {
    STATE_STOPPED: "stopped",
    STATE_START_PENDING: "start_pending",
    STATE_STOP_PENDING: "stop_pending",
    STATE_RUNNING: "running",
}

#: 非 Windows / 无法确认时的统一说明
TEXT_UNSUPPORTED = "仅支持 Windows"
TEXT_ABSENT = "服务不存在（未创建）"

#: 页面按钮名（与 action_states 的键一致）
ACTION_KEYS = ("start", "stop", "restart", "delete", "create")


def _tail(text, limit=160):
    """取最后一行非空输出，避免把多行 sc 输出整段塞进界面。"""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return (lines[-1] if lines else "")[:limit]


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


def is_absent(rc, out):
    """sc 输出是否表明服务未安装（1060 / does not exist / 不存在）。"""
    if rc == 1060:
        return True
    text = out or ""
    low = text.lower()
    return bool(re.search(r"\b1060\b", text) or "does not exist" in low
                or "not installed" in low or "不存在" in text
                or "没有安装" in text)


def _sc(action, timeout=30, runner=None, args=()):
    """跑一次 `sc <action> MMPC [args...]`，返回 (returncode, 输出文本)。"""
    cmd = ["sc", action, SERVICE] + list(args or ())
    if runner is not None:
        try:
            rc, out = runner(cmd, timeout)
        except Exception as exc:                       # noqa: BLE001 - 调用失败不能崩界面
            return -1, "执行 sc %s 失败：%s" % (action, exc)
        try:
            rc = int(rc)
        except (TypeError, ValueError):
            rc = -1
        return rc, str(out or "")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, errors="replace")
    except Exception as exc:                           # noqa: BLE001 - 调用失败不能崩界面
        return -1, "执行 sc %s 失败：%s" % (action, exc)
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode, out


def query(runner=None, platform=None):
    """查询 MMPC 服务，返回带状态名的字典（界面按状态点亮按钮）。

    state 取值：unsupported（非 Windows）、running、stopped、start_pending、
    stop_pending、absent（1060 未创建）、unknown（其它失败）。
    """
    plat = sys.platform if platform is None else platform
    if plat != "win32":
        return {"state": "unsupported", "code": None, "exists": False,
                "text": TEXT_UNSUPPORTED, "supported": False, "ok": False}
    rc, out = _sc("query", timeout=15, runner=runner)
    code = parse_query(out)
    if code is not None:
        return {"state": STATE_NAMES.get(code, "unknown"), "code": code,
                "exists": True, "text": STATE_TEXT.get(code, "状态码 %d" % code),
                "supported": True, "ok": True}
    if is_absent(rc, out):
        return {"state": "absent", "code": None, "exists": False,
                "text": TEXT_ABSENT, "supported": True, "ok": True}
    return {"state": "unknown", "code": None, "exists": False,
            "text": _tail(out) or "returncode=%d" % rc,
            "supported": True, "ok": False}


def action_states(state):
    """页面按钮启停表：运行→可停/重启/删除；停止→可启/重启/删除；
    不存在→只亮创建；其余（pending/unknown/unsupported）全置灰。"""
    off = {key: False for key in ACTION_KEYS}
    if state == "running":
        off.update(stop=True, restart=True, delete=True)
    elif state == "stopped":
        off.update(start=True, restart=True, delete=True)
    elif state == "absent":
        off["create"] = True
    return off


def wait_state(want, timeout=25.0, interval=0.4, runner=None, platform=None):
    """等到服务进入 want（状态码或状态名）；返回 (是否达成, 最后一次说明)。"""
    deadline = time.time() + max(0.05, timeout)
    note = ""
    while time.time() < deadline:
        info = query(runner=runner, platform=platform)
        note = info.get("text") or ""
        matched = (info.get("code") == want if isinstance(want, int)
                   else info.get("state") == want)
        if matched:
            return True, note
        time.sleep(max(0.0, interval))
    return False, note


def wait_absent(timeout=25.0, interval=0.4, runner=None, platform=None):
    """等到服务不存在（sc delete 之后可能需要一点时间）。"""
    deadline = time.time() + max(0.05, timeout)
    note = ""
    while time.time() < deadline:
        info = query(runner=runner, platform=platform)
        note = info.get("text") or ""
        if info.get("state") == "absent":
            return True, note
        time.sleep(max(0.0, interval))
    return False, note


def wait_exists(timeout=20.0, interval=0.4, runner=None, platform=None):
    """等到服务已创建（sc create 之后查询可见）。"""
    deadline = time.time() + max(0.05, timeout)
    note = ""
    while time.time() < deadline:
        info = query(runner=runner, platform=platform)
        note = info.get("text") or ""
        if info.get("exists"):
            return True, note
        time.sleep(max(0.0, interval))
    return False, note


def _fail(action, rc, out):
    """把 sc 失败码翻成界面能读懂的说明。"""
    low = (out or "").lower()
    if rc == 5 or "access is denied" in low or "拒绝访问" in (out or ""):
        return "拒绝访问，请以管理员身份运行本工具"
    return "%s 失败：%s" % (action, _tail(out) or "returncode=%d" % rc)


def status():
    """兼容旧接口：返回 (状态码或 None, 说明)。"""
    info = query()
    return info.get("code"), info.get("text") or ""


def start(timeout=25.0, runner=None, platform=None):
    """启动 MMPC 服务；服务不存在时明确报错，不尝试创建。"""
    info = query(runner=runner, platform=platform)
    state = info.get("state")
    if state == "unsupported":
        return False, TEXT_UNSUPPORTED
    if state == "absent":
        return False, "服务不存在，请先创建服务"
    if state == "running":
        return True, "服务已在运行"
    if state == "unknown":
        return False, "无法确认服务状态：%s" % info.get("text")
    if state == "start_pending":
        ok, note = wait_state(STATE_RUNNING, timeout=timeout, runner=runner,
                              platform=platform)
        return ((True, "服务已启动（%s）" % note) if ok else
                (False, "等待服务启动超时（当前：%s）" % note))
    if state == "stop_pending":
        ok, note = wait_state(STATE_STOPPED, timeout=timeout, runner=runner,
                              platform=platform)
        if not ok:
            return False, "服务正在停止，等待停止超时（当前：%s）" % note
    rc, out = _sc("start", timeout=30, runner=runner)
    if rc not in (0, 1056):                            # 1056 = 已在运行
        return False, _fail("sc start", rc, out)
    ok, note = wait_state(STATE_RUNNING, timeout=timeout, runner=runner,
                          platform=platform)
    if not ok:
        return False, "等待服务启动超时（当前：%s）" % note
    return True, "服务已启动（%s）" % note


def stop(timeout=25.0, runner=None, platform=None):
    """停止 MMPC 服务；已停止视为成功，服务不存在则报错。"""
    info = query(runner=runner, platform=platform)
    state = info.get("state")
    if state == "unsupported":
        return False, TEXT_UNSUPPORTED
    if state == "absent":
        return False, "服务不存在"
    if state == "stopped":
        return True, "服务已停止"
    if state == "unknown":
        return False, "无法确认服务状态：%s" % info.get("text")
    rc, out = _sc("stop", timeout=30, runner=runner)
    if rc not in (0, 1062):                            # 1062 = 未启动
        return False, _fail("sc stop", rc, out)
    ok, note = wait_state(STATE_STOPPED, timeout=timeout, runner=runner,
                          platform=platform)
    if not ok:
        return False, "等待服务停止超时（当前：%s）" % note
    return True, "服务已停止（%s）" % note


def restart(timeout=25.0, runner=None, platform=None):
    """sc stop → 等停止 → sc start → 等运行。返回 (ok, 说明)。

    停服务会带走它凭据下运行的子进程（MultiClient / DeviceControl 等），所以这比逐个
    taskkill 更彻底；也正因为如此，上课期间调用会中断课堂 —— 由界面负责二次确认。
    """
    info = query(runner=runner, platform=platform)
    state = info.get("state")
    if state == "unsupported":
        return False, TEXT_UNSUPPORTED
    if state == "absent":
        return False, "服务不存在，请先创建服务"
    if state == "unknown":
        return False, "无法确认服务状态：%s" % info.get("text")
    ok, note = stop(timeout=timeout, runner=runner, platform=platform)
    if not ok:
        return False, "停止阶段失败：%s" % note
    ok, note = start(timeout=timeout, runner=runner, platform=platform)
    if not ok:
        return False, "启动阶段失败：%s" % note
    after = query(runner=runner, platform=platform)
    return True, "服务已重启（%s）" % (after.get("text") or note)


def delete(timeout=30.0, runner=None, platform=None):
    """停止并删除 MMPC 服务（先 stop，再 sc delete，最后等 1060）。"""
    info = query(runner=runner, platform=platform)
    state = info.get("state")
    if state == "unsupported":
        return False, TEXT_UNSUPPORTED
    if state == "absent":
        return True, "服务不存在（无需删除）"
    if state == "unknown":
        return False, "无法确认服务状态：%s" % info.get("text")
    if state != "stopped":
        ok, note = stop(timeout=timeout, runner=runner, platform=platform)
        if not ok:
            return False, "停止服务失败：%s" % note
    rc, out = _sc("delete", timeout=30, runner=runner)
    if rc not in (0, 1060):
        return False, _fail("sc delete", rc, out)
    ok, note = wait_absent(timeout=timeout, runner=runner, platform=platform)
    if not ok:
        return False, "等待服务删除超时（当前：%s）" % note
    return True, "服务已停止并删除"


def find_mmpc_exe(install_dir, exe_name=EXE_NAME):
    """在学生端安装目录里查找 MMPC.exe：先看根目录，再递归查找。"""
    base = (install_dir or "").strip()
    if not base or not os.path.isdir(base):
        return ""
    direct = os.path.join(base, exe_name)
    if os.path.isfile(direct):
        return os.path.abspath(direct)
    target = exe_name.lower()
    found = []
    for root, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            if name.lower() == target:
                found.append(os.path.join(root, name))
    if not found:
        return ""
    found.sort(key=lambda p: (p.count(os.sep), len(p), p.lower()))
    return os.path.abspath(found[0])


def create(install_dir, timeout=20.0, runner=None, platform=None,
           exe_name=EXE_NAME):
    """在安装目录找到 MMPC.exe 并注册为 MMPC 服务（start= auto）。

    只创建、不自动启动：创建成功后服务处于已停止态，界面「启动」按钮点亮。
    """
    plat = sys.platform if platform is None else platform
    if plat != "win32":
        return False, TEXT_UNSUPPORTED
    base = (install_dir or "").strip()
    exe = find_mmpc_exe(base, exe_name)
    if not exe:
        return False, "安装目录内未找到 %s：%s" % (
            exe_name, base or "（未填写）")
    info = query(runner=runner, platform=platform)
    state = info.get("state")
    if state != "absent":
        if info.get("exists"):
            return False, "服务已存在，无需创建"
        return False, "无法确认服务状态：%s" % info.get("text")
    rc, out = _sc("create", timeout=30, runner=runner,
                  args=("binpath=", exe, "start=", "auto",
                        "displayname=", SERVICE))
    if rc != 0:
        low = (out or "").lower()
        if rc == 1073 or "already exists" in low or "已存在" in (out or ""):
            return False, "服务已存在，无需创建"
        return False, _fail("sc create", rc, out)
    ok, note = wait_exists(timeout=timeout, runner=runner, platform=platform)
    if not ok:
        return False, "服务创建后未检测到（当前：%s）" % note
    return True, "MMPC 服务已创建（%s），点「启动」开始运行" % note


__all__ = ["SERVICE", "EXE_NAME", "STATE_RUNNING", "STATE_STOPPED",
           "STATE_START_PENDING", "STATE_STOP_PENDING", "STATE_TEXT",
           "STATE_NAMES", "TEXT_UNSUPPORTED", "TEXT_ABSENT", "ACTION_KEYS",
           "parse_query", "is_absent", "query", "action_states", "status",
           "wait_state", "wait_absent", "wait_exists", "start", "stop",
           "restart", "delete", "find_mmpc_exe", "create"]