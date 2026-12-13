# -*- coding: utf-8 -*-
"""服务/驱动的查询与控制（`sc` 与 `fltmc` 的结构化包装）。

解锁页要告诉用户「这台机器上到底装了什么、正在不在跑」，这需要一次可靠的服务查询；
同时进阶动作（停 `ssdtTookit`、`fltmc unload mmcprotect`）也需要能拿到真实输出。
这里只做两件事：跑命令 + 把输出解析成结构，业务判断留给上层。
"""
from __future__ import annotations

import re
import subprocess
import sys

__all__ = ["supported", "parse_sc_query", "query", "stop", "start",
           "unload_filter"]

_STATE_TEXT = {
    1: "STOPPED", 2: "START_PENDING", 3: "STOP_PENDING", 4: "RUNNING",
    5: "CONTINUE_PENDING", 6: "PAUSE_PENDING", 7: "PAUSED",
}



def supported():
    """当前平台能否跑 sc/fltmc。"""
    return sys.platform == "win32"


def _decode(raw):
    """sc/fltmc 的输出在中文系统上是 GBK；按 utf-8 → gbk → 替换兜底。"""
    if isinstance(raw, str):
        return raw
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _run(args, timeout=10):
    """跑一个命令，返回 (returncode, 合并输出)。"""
    if not supported():
        return -1, "非 Windows"
    creationflags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    try:
        proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout, creationflags=creationflags)
    except FileNotFoundError:
        return -1, "找不到命令：%s" % args[0]
    except subprocess.TimeoutExpired:
        return -1, "命令超时：%s" % " ".join(args)
    except Exception as exc:                       # noqa: BLE001 - 探测性质
        return -1, "%s: %s" % (type(exc).__name__, exc)
    return proc.returncode, _decode(proc.stdout or b"")


def parse_sc_query(text):
    """从 `sc query` 输出里取状态。返回 {state, state_code, running, exists}。"""
    info = {"state": "", "state_code": None, "running": False, "exists": True}
    if not text:
        info["exists"] = False
        return info
    upper = text.upper()
    if "FAILED 1060" in upper or "DOES NOT EXIST" in upper or "指定的服务未安装" in text:
        info["exists"] = False
        return info
    match = re.search(r"STATE\s*:\s*(\d+)\s+([A-Z_]+)", text)
    if match:
        code = int(match.group(1))
        info["state_code"] = code
        info["state"] = match.group(2) or _STATE_TEXT.get(code, "")
        info["running"] = code == 4
        return info
    # 中文系统可能是「状态 : 4  RUNNING」，正则放宽
    match = re.search(r"(\d)\s{1,4}([A-Z_]{3,})", text)
    if match:
        code = int(match.group(1))
        info["state_code"] = code
        info["state"] = match.group(2)
        info["running"] = code == 4
    return info


def _from_psutil(name):
    """用内置 psutil 查服务；不可用或查不到返回 None（回落 sc）。"""
    from oseasy_toolkit.platform import psapi
    row = psapi.service(name)
    if not row:
        return None
    return {"state": row.get("state") or "", "state_code": None,
            "running": bool(row.get("running")), "exists": True}


def query(name):
    """查询一个服务/驱动。返回 (ok, info, msg)。"""
    fast = _from_psutil(name)
    if fast is not None:
        return True, fast, ""
    code, out = _run(["sc", "query", name])
    info = parse_sc_query(out)
    if code != 0 and not info.get("state"):
        return False, info, out.strip() or ("sc query 退出码 %d" % code)
    return True, info, ""


def binary_path(name):
    """服务的可执行文件路径（`sc qc` 的 BINARY_PATH_NAME）；查不到返回空串。

    返回值保留原文（可能带引号或启动参数），由调用方决定怎么解析 —— 这里只负责
    把「服务的真实落地位置」拿出来，安装目录定位靠它（1.43.1）。
    """
    from oseasy_toolkit.platform import psapi
    row = psapi.service(name)
    if row and row.get("binpath"):
        return row["binpath"]
    code, out = _run(["sc", "qc", name])
    if "FAILED 1060" in (out or "").upper() or "指定的服务未安装" in (out or ""):
        return ""
    match = re.search(r"BINARY_PATH_NAME\s*:\s*(.+)", out or "")
    if not match:
        return ""
    return match.group(1).strip()


def stop(name):
    """停止一个服务/驱动。返回 (ok, msg)。"""
    code, out = _run(["sc", "stop", name])
    if code == 0 and "FAILED" not in out.upper():
        return True, out.strip() or "已下发停止"
    return False, out.strip() or ("sc stop 退出码 %d" % code)


def start(name):
    """启动一个服务/驱动。返回 (ok, msg)。"""
    code, out = _run(["sc", "start", name])
    if code == 0 and "FAILED" not in out.upper():
        return True, out.strip() or "已下发启动"
    return False, out.strip() or ("sc start 退出码 %d" % code)


def unload_filter(name):
    """用 fltmc 卸载一个微过滤器（失活但镜像仍驻留）。返回 (ok, msg)。"""
    code, out = _run(["fltmc", "unload", name])
    if code == 0 and "failed" not in out.lower():
        return True, out.strip() or "已卸载"
    return False, out.strip() or ("fltmc 退出码 %d" % code)
