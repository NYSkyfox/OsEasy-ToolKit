# -*- coding: utf-8 -*-
"""Windows WebClient（WebDAV 客户端）前置条件：服务状态与基本认证策略。

为什么必须管这个：Windows 的「映射网络驱动器」连 http:// 地址走的是 WebClient
服务，而它默认 **禁止** 非 SSL 连接上的 Basic 认证（BasicAuthLevel=1）。不谈这个，
用户只会看到 net use 报「系统发生 67 错误」，与真实原因（策略太严）毫无关系。

所以本模块负责三件事：
  1. 读/写 HKLM\\SYSTEM\\CurrentControlSet\\Services\\WebClient\\Parameters\\BasicAuthLevel；
  2. 启停 WebClient 服务（它默认是手动触发，没被调用时是 stopped）；
  3. 挂载前检查、卸载后按需还原策略 —— 改注册表是**本机**的事，属于可接受范围，
     但必须能被还原，不能留下永久改动。
"""
from __future__ import annotations

import subprocess
import sys

#: 允许 Basic 认证的注册表位置（与值名）
REG_PATH = "SYSTEM" + chr(92) + "CurrentControlSet" + chr(92) + "Services" + chr(92) \
           + "WebClient" + chr(92) + "Parameters"
REG_VALUE = "BasicAuthLevel"
#: 2 = 允许 http 的 Basic 认证；1 = 仅 https
WANTED_LEVEL = 2
SERVICE = "WebClient"

_CREATE_NO_WINDOW = 0x08000000


def _run(args, timeout=25):
    if sys.platform != "win32":
        return False, "非 Windows"
    kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
              "timeout": timeout}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = _CREATE_NO_WINDOW
    try:
        proc = subprocess.run(args, **kwargs)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    out = (proc.stdout or b"").decode("gbk", "replace")
    return proc.returncode == 0, out


def parse_dword(line):
    """从 `reg query` 的一行里取 DWORD 值。

    真机踩到的坑：`reg query` 打的是 **十六进制**（`BasicAuthLevel    REG_DWORD    0x2`），
    旧实现只认 `.isdigit()`，于是永远读成 None —— 诊断里那行
    「BasicAuthLevel：None（需要 >= 2）」就是它，连带把「读不到」当成「已就绪」。
    """
    parts = (line or "").split()
    if not parts:
        return None
    token = parts[-1].strip()
    try:
        return int(token, 16) if token.lower().startswith("0x") else int(token, 10)
    except ValueError:
        return None


def basic_auth_level():
    """当前 BasicAuthLevel；读不到返回 None。"""
    ok, out = _run(["reg", "query", "HKLM" + chr(92) + REG_PATH, "/v", REG_VALUE])
    if not ok:
        return None
    for line in out.splitlines():
        if REG_VALUE in line:
            value = parse_dword(line)
            if value is not None:
                return value
    return None


def set_basic_auth_level(level):
    """写 BasicAuthLevel（需要管理员）；返回 (ok, 说明)。"""
    ok, out = _run(["reg", "add", "HKLM" + chr(92) + REG_PATH, "/v", REG_VALUE,
                    "/t", "REG_DWORD", "/d", str(int(level)), "/f"])
    if ok:
        return True, "BasicAuthLevel=%d" % int(level)
    return False, "写注册表失败（需要管理员）：%s" % out.strip()[:120]


def service_state():
    """WebClient 服务状态：running / stopped / running-state / 未知。"""
    ok, out = _run(["sc", "query", SERVICE])
    if not ok:
        return "unknown"
    low = out.upper()
    if "RUNNING" in low and "STOPPED" not in low:
        return "running"
    if "STOPPED" in low:
        return "stopped"
    if "START_PENDING" in low or "STOP_PENDING" in low:
        return "pending"
    return "unknown"


def start_service():
    """启动 WebClient；返回 (ok, 说明)。"""
    state = service_state()
    if state == "running":
        return True, "WebClient 已在运行"
    ok, out = _run(["sc", "start", SERVICE])
    if ok or "already" in out.lower():
        return True, "已启动 WebClient"
    return False, "启动 WebClient 失败：%s" % out.strip()[:140]


def stop_service():
    """停止 WebClient（还原用；失败不致命）。"""
    ok, out = _run(["sc", "stop", SERVICE])
    return ok, out.strip()[:140]


def is_admin():
    """当前进程有没有管理员令牌（改 HKLM、启服务都要它）。非 Windows 恒 False。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:            # noqa: BLE001 - 拿不到就当没有
        return False


def winhttp_proxy():
    """系统 WinHTTP 代理：返回 (有没有代理, 代理串, 绕过列表)。

    为什么要看它：WebDAV 重定向器走的是 WinHTTP。机器上一旦配了代理，连 127.0.0.1
    也会被转给代理 —— 表现就是 net use 回 **67「找不到网络名」**，而我们在本机直连
    做的端点自检却是通的。这种情况只能靠绕过列表里有 127.0.0.1/localhost 解决。
    """
    ok, out = _run(["netsh", "winhttp", "show", "proxy"])
    if not ok:
        return False, "", ""
    text = out or ""
    low = text.lower()
    if "直接访问" in text or "direct access" in low or "没有代理" in text:
        return False, "", ""
    server = bypass = ""
    for line in text.splitlines():
        if ":" not in line:
            continue
        head, _sep, tail = line.partition(":")
        head_low = head.strip().lower()
        tail = tail.strip()
        if not tail:
            continue
        if "代理服务器" in head or "proxy server" in head_low:
            server = tail
        elif "绕过" in head or "bypass" in head_low:
            bypass = tail
    return bool(server), server, bypass


def describe():
    """WebDAV 相关的全部事实，供「诊断」逐行打印：[(项, 值, 是否正常)]。"""
    state = service_state()
    level = basic_auth_level()
    admin = is_admin()
    return [
        ("WebClient 服务", state, state == "running"),
        ("BasicAuthLevel", "%s（需要 >= %d）" % (level, WANTED_LEVEL),
         level is not None and level >= WANTED_LEVEL),
        ("管理员权限", "有" if admin else "没有（改策略/启服务都要它）", admin),
    ]


def ready():
    """挂载前的体检：返回 (ok, 说明, 需要做的动作)。"""
    if sys.platform != "win32":
        return False, "非 Windows：WebDAV 挂载只支持 Windows 客户端", ""
    level = basic_auth_level()
    state = service_state()
    todo = []
    # 读不到 ≠ 没问题：value 不存在时 WebClient 会按默认（只允许 https）走，
    # 必须当成「未就绪」并把「写注册表」列进待办，否则挂载必然收到 67。
    if level is None or level < WANTED_LEVEL:
        todo.append("basic_auth")
    if state != "running":
        todo.append("start")
    if not todo:
        return True, "WebClient 已就绪（BasicAuthLevel=%s）" % level, ""
    return False, "WebClient 未就绪：%s" % ("；".join(
        {"basic_auth": ("BasicAuthLevel 读不到，需要 2" if level is None
                        else "BasicAuthLevel=%s，需要 2" % level),
         "start": "服务未运行"}[one] for one in todo)), ",".join(todo)


__all__ = ["REG_PATH", "REG_VALUE", "WANTED_LEVEL", "SERVICE", "basic_auth_level",
           "parse_dword", "winhttp_proxy",
           "set_basic_auth_level", "service_state", "start_service", "stop_service",
           "ready"]

