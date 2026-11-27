# -*- coding: utf-8 -*-
"""CI 用的假 9030 目标端：收到 killallproc 就把 cmd3 真的执行掉。

为什么需要它：CI 上不一定能拿到 Os-Easy 安装包（MMPC 服务跑不起来），但没有 MMPC
就证明不了"工具链本身"是通的。这个替身在 9030 上按协议收包，解析出 cmd3 后**真的**
用系统 shell 执行——于是 PowerShell/Python 版 Agent 会真的回连，脚本分发、回连握手、
命令执行、文件传输全部走真实路径，唯独缺 MMPC 实体本身。

用法：python3 scripts/ci/fake_target.py --port 9030 --timeout 120 [--log FILE]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time


def _shell():
    """返回 (可执行文件, 参数前缀)：Windows 用 cmd.exe /c，其它平台用 sh -c。"""
    if os.name == "nt":
        return "cmd.exe", ["/c"]
    return "/bin/sh", ["-c"]


class FakeTarget(object):
    """在 UDP 端口上冒充 MMPC：解析 killallproc，执行 cmd3。"""

    def __init__(self, port=9030, timeout=120.0, log_path=None, shell=None):
        self.port = int(port)
        self.timeout = float(timeout)
        self.log_path = log_path
        self.shell = shell
        self.commands = []
        self.spawned = []
        self._stop = threading.Event()
        self._sock = None

    # ---- 日志 ----
    def log(self, text):
        line = "[%s] %s" % (time.strftime("%H:%M:%S"), text)
        print(line, flush=True)
        if self.log_path:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    # ---- 生命周期 ----
    def start(self):
        import socket
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("0.0.0.0", self.port))
        self._sock.settimeout(0.5)
        self.log("listening on udp/%d" % self.port)
        threading.Thread(target=self._serve, name="fake-9030",
                         daemon=True).start()
        return self

    def stop(self):
        self._stop.set()
        try:
            if self._sock is not None:
                self._sock.close()
        except Exception:
            pass

    def wait(self, timeout=None):
        return self._stop.wait(self.timeout if timeout is None else timeout)

    # ---- 收包 ----
    def _serve(self):
        deadline = time.time() + self.timeout
        while not self._stop.is_set() and time.time() < deadline:
            try:
                raw, peer = self._sock.recvfrom(65535)
            except Exception:
                continue
            self._handle(raw, peer)

    def _handle(self, raw, peer):
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            self.log("非 JSON 报文 %d 字节，忽略" % len(raw))
            return
        kind = obj.get("type")
        cmd3 = obj.get("cmd3") or ""
        self.log("收到 type=%s from %s，cmd3=%s" % (kind, peer[0], cmd3[:120]))
        if kind != "killallproc" or not cmd3:
            return
        self.commands.append(cmd3)
        exe, prefix = self.shell or _shell()
        # 真实执行：Agent 会因此真的回连
        proc = subprocess.Popen([exe] + prefix + [cmd3],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                cwd=os.getcwd())
        self.spawned.append(proc)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9030)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--log", default=None)
    ap.add_argument("--count", type=int, default=0,
                    help="收到这么多条 killallproc 后退出（0=只等超时）")
    args = ap.parse_args(argv)

    target = FakeTarget(port=args.port, timeout=args.timeout,
                        log_path=args.log).start()
    started = time.time()
    try:
        while time.time() - started < args.timeout:
            if args.count and len(target.commands) >= args.count:
                time.sleep(0.5)      # 给子进程一点时间连上来
                break
            time.sleep(0.2)
    finally:
        target.stop()
    target.log("共收到 %d 条 killallproc" % len(target.commands))
    return 0


if __name__ == "__main__":
    sys.exit(main())