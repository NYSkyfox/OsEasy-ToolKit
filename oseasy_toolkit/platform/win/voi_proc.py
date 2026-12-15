# -*- coding: utf-8 -*-
"""VOI 客户端进程：结束进程树、按登记路径拉起、重启客户端。

现场事实（2026-12-15 真机）：

  * `sc stop VoiClient` 返回 1061（服务无法在此时接受控制信息）—— sc 停不掉它；
  * `sc start VoiClient` 返回 1058（服务被禁用）—— 服务启动类型是 DISABLED；
  * `taskkill /f /t /im VoiClient.exe` 一次结束 3 个 PID（进程树），杀完不保证自己回来。

所以「重启 VOI 客户端」按这个顺序做：

  1. 结束全部 VoiClient.exe（含子进程），等它们真正退出；
  2. 服务没被禁用时先试 `sc start`；
  3. 禁用或启动失败时，按服务登记的 BINARY_PATH_NAME 直接拉起（拿不到就用客户端目录下的 exe）；
  4. 回查进程是否真的起来了。

全程不自动改服务启动类型 —— 除非调用方显式 allow_config=True（界面有对应勾选）。
"""
from __future__ import annotations

import re
import subprocess
import sys
import time

from oseasy_toolkit.platform import psapi
from oseasy_toolkit.platform.win import scm
from oseasy_toolkit.platform.win import svc_cfg

__all__ = ["CLIENT_EXE", "SERVICE", "client_pids", "kill_client", "launch_client",
           "explain", "restart_client"]

IS_WINDOWS = sys.platform == "win32"

#: 客户端进程名与服务名（服务名就是进程名）
CLIENT_EXE = "VoiClient.exe"
SERVICE = "VoiClient"

#: `sc` 失败码 -> 人话 + 建议（只收现场真会遇到的）
_ERR = {
    "1058": "服务被禁用（DISABLED），sc start 不会成功；先把启动类型改成「手动」",
    "1061": "服务不接受停止控制（VoiClient 就是这样），sc stop 无效，只能结束进程或等它自己重连",
    "1056": "服务已在运行（进程可能刚被结束，SCM 尚未刷新）",
    "1053": "服务没有及时响应停止/启动请求",
    "1054": "服务不接受控制命令",
    "1060": "服务未安装",
    "1062": "服务没有在运行",
    "5": "权限不足，需要管理员",
}


def explain(text):
    """把 sc / taskkill 的输出翻成「原因 + 下一步」；认不出就原样返回。"""
    raw = str(text or "").strip()
    if not raw:
        return ""
    for code, tip in _ERR.items():
        if re.search(r"(^|\D)%s(\D|$)" % code, raw):
            return "%s：%s" % (raw, tip)
    return raw


def client_pids(name=CLIENT_EXE):
    """同名进程的全部 PID（VoiClient 现场通常有 3 个）。"""
    try:
        table = psapi.process_map()
    except Exception:                                 # noqa: BLE001 - 探测性质
        return []
    return list(table.get(str(name).lower()) or [])


def kill_client(name=CLIENT_EXE, timeout=8.0):
    """结束同名进程树。返回 (ok, 说明)。

    先走 psutil 批量结束；不行再退回 `taskkill /F /T /IM`（现场验证过一次结束 3 个）。
    结束之后不保证它自己回来：启动类型被禁用时要靠 restart_client 的拉起步骤。
    """
    pids = client_pids(name)
    if not pids:
        return False, "没有找到 %s 进程" % name
    try:
        done = psapi.terminate(name)
    except Exception:                                 # noqa: BLE001
        done = None
    if done and done[0]:
        return True, "已结束 %d 个进程（PID %s）" % (len(pids), "、".join(str(p) for p in pids))
    if not IS_WINDOWS:
        return False, "非 Windows"
    try:
        proc = subprocess.run(["taskkill", "/F", "/T", "/IM", name],
                              capture_output=True, timeout=timeout)
    except Exception as exc:                          # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, exc)
    out = proc.stdout or b""
    err = proc.stderr or b""
    text = (out.decode("gbk", "replace") + err.decode("gbk", "replace")).strip()
    return proc.returncode == 0, text or ("taskkill 退出码 %d" % proc.returncode)


def _binpath(base=""):
    """服务登记的命令行（含参数）；拿不到就退回 <目录> 下的 VoiClient.exe。"""
    try:
        ok, info, _msg = svc_cfg.query(SERVICE)
    except Exception:                                 # noqa: BLE001
        ok, info = False, {}
    path = (info or {}).get("binpath") or ""
    if not path and base:
        sep = "\\"
        path = base.rstrip(sep + "/") + sep + CLIENT_EXE
    return path


def _split(command):
    """把 BINARY_PATH_NAME 拆成 argv（处理成对引号）。"""
    text = str(command or "").strip()
    if not text:
        return []
    quote = chr(34)
    out = []
    buf = ""
    quoted = False
    for ch in text:
        if ch == quote:
            quoted = not quoted
            continue
        if ch == " " and not quoted:
            if buf:
                out.append(buf)
                buf = ""
            continue
        buf += ch
    if buf:
        out.append(buf)
    return out


def launch_client(base=""):
    """按服务登记的路径把客户端拉起来。返回 (ok, 说明)。

    只做 CreateProcess：不注入、不改参数。DETACHED_PROCESS | NEW_PROCESS_GROUP 让它在
    后台独立运行，不随工具箱退出而结束。
    """
    if not IS_WINDOWS:
        return False, "非 Windows"
    path = _binpath(base)
    if not path:
        return False, "不知道 VoiClient.exe 在哪（服务未登记、也没指定客户端目录）"
    argv = _split(path)
    if not argv:
        return False, "服务登记的命令行为空"
    try:
        flags = 0x00000008 | 0x00000200          # DETACHED_PROCESS | NEW_PROCESS_GROUP
        proc = subprocess.Popen(argv, close_fds=True, creationflags=flags)
    except Exception as exc:                          # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, exc)
    return True, "已启动 PID %d（%s）" % (proc.pid, argv[0])


def _wait_pids(pids_fn, sleep_fn, rounds=20, delay=0.2):
    """轮询等进程出现；出现即返回，等到上限还没出现返回空列表。"""
    current = pids_fn()
    for _ in range(max(1, int(rounds))):
        if current:
            return current
        sleep_fn(delay)
        current = pids_fn()
    return current


def _wait_gone(pids_fn, sleep_fn, rounds=40, delay=0.2):
    """轮询等进程消失；全部消失返回空列表，否则返回残留 PID。"""
    current = pids_fn()
    for _ in range(max(1, int(rounds))):
        if not current:
            return []
        sleep_fn(delay)
        current = pids_fn()
    return current


def restart_client(base="", allow_config=False, pids=None, kill=None,
                   cfg=None, start=None, launch=None, set_start=None,
                   sleep=None):
    """重启 VOI 客户端。返回 dict(ok/steps/error/pids)。

    先结束进程树；然后服务可用（未被禁用）时优先 `sc start`，否则或启动后没看到进程时
    按登记的命令行直接拉起；最后回查进程。可注入的函数参数只为离线测试，默认全走真实平台调用。
    """
    out = {"ok": False, "steps": [], "error": "", "pids": []}
    pids_fn = pids or client_pids
    kill_fn = kill or kill_client
    cfg_fn = cfg or (lambda: svc_cfg.query(SERVICE))
    start_fn = start or (lambda: scm.start(SERVICE))
    launch_fn = launch or (lambda: launch_client(base))
    set_start_fn = set_start or (lambda kind: svc_cfg.set_start_type(SERVICE, kind))
    sleep_fn = sleep or time.sleep

    before = pids_fn()
    if before:
        done, msg = kill_fn()
        out["steps"].append("结束进程：%s" % msg)
        if not done:
            out["error"] = msg
            return out
        left = _wait_gone(pids_fn, sleep_fn)
        if left:
            out["error"] = "结束进程后仍有残留 PID：%s" % "、".join(str(one) for one in left)
            return out
    else:
        out["steps"].append("当前没有 %s 进程" % CLIENT_EXE)

    try:
        _ok, cfg_info, _msg = cfg_fn()
    except Exception as exc:                          # noqa: BLE001
        cfg_info = {}
        out["steps"].append("读服务配置失败：%s: %s" % (type(exc).__name__, exc))
    start_key = (cfg_info or {}).get("start_key", "")
    out["steps"].append("服务启动类型：%s" % svc_cfg.start_label(start_key))

    if start_key == "disabled" and allow_config:
        changed, why = set_start_fn("demand")
        out["steps"].append("改启动类型：%s" % why)
        if changed:
            start_key = "demand"

    started = []
    if start_key and start_key != "disabled":
        done, msg = start_fn()
        out["steps"].append("启动服务：%s" % explain(msg))
        if done:
            started = _wait_pids(pids_fn, sleep_fn)
    elif start_key == "disabled":
        out["steps"].append("服务被禁用（1058）：不调用 sc start")
    else:
        out["steps"].append("读不到服务启动类型：跳过 sc start")

    if not started:
        done, msg = launch_fn()
        out["steps"].append("拉起进程：%s" % msg)
        if done:
            started = _wait_pids(pids_fn, sleep_fn)

    now = pids_fn()
    out["pids"] = list(now)
    out["ok"] = bool(now)
    if not out["ok"]:
        out["error"] = "重启后没有看到 %s 进程" % CLIENT_EXE
    return out
