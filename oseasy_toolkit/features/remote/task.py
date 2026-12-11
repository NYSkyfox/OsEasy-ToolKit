# -*- coding: utf-8 -*-
"""远端任务：一次「在这个目标机上跑一条工具箱 CLI」的描述与执行（1.30.0）。

为什么以 CLI 为契约：工具箱的每条功能都有 CLI 子命令，远端跑的是**同一份代码、
同一套参数**，所以不需要为每个功能重写一份远端实现（那正是我们想避免的分叉）。
远端入口只做三件事：读任务 → 起子进程跑 CLI → 把 rc/stdout/stderr 写成结果文件。

结果文件是 JSON，不夹带二进制：产物（截图/pcap/报告）由调用方再用 GETB 取回。
"""
from __future__ import annotations

import json
import locale
import os
import subprocess
import sys
import time

TASK_FILE = "oe_task.json"
RESULT_FILE = "oe_result.json"

#: 单次远端命令的默认超时（秒）。CLI 里长任务自己还会再有更细的超时。
DEFAULT_TIMEOUT_S = 900


def repo_root():
    """仓库根（本文件在 oseasy_toolkit/features/remote/ 下）。"""
    here = os.path.dirname(os.path.abspath(__file__))   # .../oseasy_toolkit/features/remote
    for _ in range(3):                                  # -> features -> oseasy_toolkit -> 仓库根
        here = os.path.dirname(here)
    return here


def make_task(argv, nonce="", version="", cwd="", timeout_s=DEFAULT_TIMEOUT_S):
    """构造任务描述。argv 是 main.py 后面的参数列表（不含解释器与 main.py）。"""
    return {"kind": "toolkit-cli",
            "nonce": nonce or "",
            "version": version or "",
            "cwd": cwd or "",
            "timeout_s": int(timeout_s or DEFAULT_TIMEOUT_S),
            "argv": [str(one) for one in (argv or [])]}


def _decode(raw):
    """目标机输出解码：UTF-8 先试，再退回系统首选编码（多为 cp936）。

    原先顺序是「系统首选 → gbk → utf-8」，而 cp936 几乎能"成功"解任何字节序列：
    目标是 UTF-8 输出（工具箱自己的 CLI 会 reconfigure 成 utf-8）时必然乱码，
    而那个 utf-8 回退分支永远轮不到。
    """
    if not raw:
        return ""
    for enc in ("utf-8", locale.getpreferredencoding(False), "gbk"):
        if not enc:
            continue
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def run_task(task, on_log=None):
    """执行任务并返回结果 dict（rc/stdout/stderr/elapsed_ms/argv）。"""
    say = on_log or (lambda text, tag="info": None)
    argv = list(task.get("argv") or [])
    root = task.get("cwd") or repo_root()
    timeout = int(task.get("timeout_s") or DEFAULT_TIMEOUT_S)
    cmd = [sys.executable, os.path.join(root, "main.py")] + argv
    say("远端执行：main.py " + " ".join(argv), "info")
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc = -9
        out = exc.stdout or b""
        err = (exc.stderr or b"") + b"\n[timeout]"
    except Exception as exc:                    # noqa: BLE001
        rc, out, err = -1, b"", ("启动失败: %s" % exc).encode("utf-8", "replace")
    result = {"rc": rc, "stdout": _decode(out), "stderr": _decode(err),
              "elapsed_ms": int((time.time() - t0) * 1000), "argv": argv,
              "nonce": task.get("nonce") or "", "version": task.get("version") or ""}
    say("远端结束：rc=%s，用时 %d ms" % (rc, result["elapsed_ms"]),
        "done" if rc == 0 else "err")
    return result


def write_json(path, data):
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return path


def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


__all__ = ["DEFAULT_TIMEOUT_S", "RESULT_FILE", "TASK_FILE", "make_task",
           "read_json", "repo_root", "run_task", "write_json"]

