# -*- coding: utf-8 -*-
"""测试用假 Agent：按与 AGENT_PS 相同的行协议应答，后端是本地临时目录。

用途：在 Linux/macOS 上验证 Agent 客户端与 GUI 交互（不依赖 Windows）。
远端路径按 Windows 语义书写，C:\... 映射到 self.root 之下。
"""
from __future__ import annotations

import base64
import os
import socket
import threading
import time

from oseasy_toolkit.features.agent.templates import PROTO_VERSION

# 1x1 PNG，仅用于验证 SHOT 通道
TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082")


def _tick_now():
    return int((time.time() + 11644473600) * 10000000)


def _hello3(ver, user, sid, host):
    plain = "%s|%s|%s|%s" % (ver, user, sid, host)
    return "HELLO3 " + base64.b64encode(plain.encode("utf-8")).decode("ascii")


class FakeAgent(object):
    """一个可被 AgentListener accept 的假目标端。"""

    def __init__(self, root, greeting=None, drives=("C:\\",)):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        self.greeting = greeting if greeting is not None else _hello3(
            PROTO_VERSION, "lab\\student", "1", "LAB-PC")
        #: 可用磁盘根；None 表示模拟老版本 Agent（不认 DRIVES，回 ERR）
        self.drives = None if drives is None else list(drives)
        self.conn = None
        self.closed = threading.Event()
        self.commands = []
        self.thread = None

    # ---- 生命周期 -----------------------------------------------------
    def connect(self, host, port, timeout=5.0):
        """像真实 Agent 一样主动回连监听端，然后开始应答。"""
        self.conn = socket.create_connection((host, int(port)), timeout=timeout)
        self.conn.settimeout(30.0)
        self.thread = threading.Thread(target=self._serve, name="fake-agent", daemon=True)
        self.thread.start()
        return self

    def stop(self):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass
        self.closed.set()

    # ---- 路径映射 -----------------------------------------------------
    def _local(self, remote):
        # Windows 语义 → 本地路径：反斜杠在 Linux 只是普通字符，必须换成 /
        p = (remote or "").replace("/", "\\")
        if len(p) > 1 and p[1] == ":":
            p = p[2:]
        p = p.replace("\\", "/").strip("/")
        return os.path.join(self.root, p) if p else self.root

    def _remote_of(self, local):
        rel = os.path.relpath(local, self.root).replace(os.sep, "\\").replace("/", "\\")
        return "C:\\" + rel if rel != "." else "C:\\"

    # ---- 协议实现 -----------------------------------------------------
    def _serve(self):
        try:
            self._writeline(self.greeting)
            while True:
                line = self._readline()
                if line is None:
                    break
                if not line.strip():
                    continue
                if not self._dispatch(line):
                    break
        finally:
            self.closed.set()

    def _readline(self):
        buf = b""
        while True:
            try:
                ch = self.conn.recv(1)
            except OSError:
                return None
            if not ch:
                return None
            if ch == b"\n":
                return buf.decode("ascii", "replace").rstrip("\r")
            buf += ch

    def _writeline(self, text):
        self.conn.sendall((text + "\n").encode("ascii"))

    def _blob(self, tag, data):
        b = base64.b64encode(data).decode("ascii")
        self._writeline("%sB %d" % (tag, len(b)))
        for i in range(0, len(b), 4096):
            self._writeline(b[i:i + 4096])
        self._writeline(tag + "E")

    def _dispatch(self, line):
        cmd, _, rest = line.partition(" ")
        self.commands.append(cmd)
        handler = getattr(self, "_cmd_" + cmd.lower(), None)
        if handler is None:
            self._writeline("ERR " + self._b64("unknown command: " + cmd))
            return True
        return handler(rest)

    @staticmethod
    def _b64(text):
        return base64.b64encode(text.encode("utf-8")).decode("ascii")

    @staticmethod
    def _unb64(text):
        try:
            return base64.b64decode(text).decode("utf-8")
        except Exception:
            return ""

    def _cmd_ping(self, _rest):
        self._writeline("PONG " + time.strftime("%Y-%m-%dT%H:%M:%S"))
        return True

    def _cmd_info(self, _rest):
        self._writeline("INFO " + self._b64("lab\\student|1|LAB-PC|Windows 10 Pro"))
        return True

    def _cmd_pwd(self, _rest):
        self._writeline("PWD " + self._b64("C:\\"))
        return True

    def _cmd_drives(self, _rest):
        if self.drives is None:
            self._writeline("ERR " + self._b64("unknown command: DRIVES"))
            return True
        self._writeline("DRIVES " + self._b64("|".join(self.drives)))
        return True

    def _cmd_stat(self, rest):
        path = self._local(self._unb64(rest.split(" ")[0]))
        if not os.path.exists(path):
            self._writeline("ERR " + self._b64("not found: " + self._unb64(rest.split(" ")[0])))
            return True
        size = 0 if os.path.isdir(path) else os.path.getsize(path)
        typ = "D" if os.path.isdir(path) else "F"
        self._writeline("STAT %s|%d|%d|%s"
                        % (self._b64(self._remote_of(path)), size, _tick_now(), typ))
        return True

    def _cmd_ls(self, rest):
        remote = self._unb64(rest.split(" ")[0])
        path = self._local(remote)
        if not os.path.isdir(path):
            self._writeline("ERR " + self._b64("not found: " + remote))
            return True
        names = sorted(os.listdir(path))
        self._writeline("LSB %d" % len(names))
        for name in names:
            full = os.path.join(path, name)
            typ = "D" if os.path.isdir(full) else "F"
            size = 0 if typ == "D" else os.path.getsize(full)
            self._writeline("E %s|%d|%d|%s" % (self._b64(name), size, _tick_now(), typ))
        self._writeline("LSE")
        return True

    def _cmd_getb(self, rest):
        parts = rest.split(" ")
        path = self._local(self._unb64(parts[0]))
        off, length = int(parts[1]), int(parts[2])
        try:
            with open(path, "rb") as fh:
                fh.seek(off)
                self._blob("DB", fh.read(length))
        except OSError as exc:
            self._writeline("ERR " + self._b64(str(exc)))
        return True

    def _cmd_putb(self, rest):
        parts = rest.split(" ")
        path = self._local(self._unb64(parts[0]))
        self._writeline("READY")
        got = 0
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "wb") as fh:
            while True:
                line = self._readline()
                if line is None or line == "DONE":
                    break
                data = base64.b64decode(line)
                fh.write(data)
                got += len(data)
        self._writeline("PUTOK %d" % got)
        return True

    def _cmd_elev(self, _rest):
        # 与 INFO 同一身份；构建号取一个「受影响」的版本，便于界面演示判定结果
        self._writeline("ELEV " + self._b64("lab\\student|1|0|10.0.19045.7724"))
        return True

    def _cmd_shot(self, _rest):
        self._blob("SHOT", TINY_PNG)
        return True

    def _cmd_exec(self, rest):
        cmd = self._unb64(rest)
        canned = {"whoami": "lab\\student\r\n", "ver": "\r\nMicrosoft Windows [Version 10.0.19045]\r\n"}
        out = canned.get(cmd.strip().lower(), "ok: %s\r\n" % cmd)
        self._blob("XB", out.encode("utf-8"))
        return True

    def _cmd_mkdir(self, rest):
        path = self._local(self._unb64(rest))
        try:
            os.makedirs(path, exist_ok=True)
            self._writeline("OK")
        except OSError as exc:
            self._writeline("ERR " + self._b64(str(exc)))
        return True

    def _cmd_rm(self, rest):
        path = self._local(self._unb64(rest))
        try:
            if os.path.isdir(path):
                import shutil
                shutil.rmtree(path)
            else:
                os.remove(path)
            self._writeline("OK")
        except OSError as exc:
            self._writeline("ERR " + self._b64(str(exc)))
        return True

    def _cmd_ren(self, rest):
        a, b = rest.split(" ")
        src, dst = self._local(self._unb64(a)), self._local(self._unb64(b))
        try:
            os.replace(src, dst)
            self._writeline("OK")
        except OSError as exc:
            self._writeline("ERR " + self._b64(str(exc)))
        return True

    def _cmd_cp(self, rest):
        a, b = rest.split(" ")
        src, dst = self._local(self._unb64(a)), self._local(self._unb64(b))
        try:
            if os.path.isdir(src):
                import shutil
                shutil.copytree(src, dst)
            else:
                import shutil
                shutil.copyfile(src, dst)
            self._writeline("OK")
        except OSError as exc:
            self._writeline("ERR " + self._b64(str(exc)))
        return True

    def _cmd_bye(self, _rest):
        # 1.29.0：主动断开要先回 BYEOK，客户端据此确认「脚本已收到并会清理退出」
        self._writeline("BYEOK")
        return False
