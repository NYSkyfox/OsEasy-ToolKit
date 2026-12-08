# -*- coding: utf-8 -*-
"""反连监听与端口挑选：解码首包 greeting、accept 回连的 Agent，并挑空闲端口。"""
from __future__ import annotations

import base64
import os
import socket
import threading
import time

from oseasy_toolkit.features.agent.client import Agent


def bind_flags(sock):
    """给监听/探测 socket 设正确的复用标志。

    这是多目标投放踩到的坑：Windows 上 SO_REUSEADDR 的语义是「允许抢占一个**已经在
    监听**的端口」，于是第二台设备的探测照样「成功」，监听也能绑上去 —— 表面上都连
    得上，实际两台抢一个端口，只能连一台。Windows 必须用 SO_EXCLUSIVEADDRUSE
    （独占，占用就失败）；POSIX 相反：REUSEADDR 是重启服务的必需品，且抢不了占用中的
    端口，所以保留。
    """
    if os.name == "nt":
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", -5)
        try:
            sock.setsockopt(socket.SOL_SOCKET, exclusive, 1)
            return
        except OSError:
            pass                        # 老系统没有这个选项：退回下面
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    except OSError:
        pass


def probe_socket(bind="0.0.0.0", prefer=0, span=1):
    """绑定并**保持打开**地挑一个端口（调用方负责 close）。

    返回 socket 而不是端口号：调用方能在同一时刻持有多个，保证 http 与 rev 不会
    拿到同一个号；也避免「关了再让别人抢」的空档。
    """
    candidates = [int(prefer)] if not prefer else list(
        range(int(prefer), int(prefer) + max(1, int(span))))
    last = None
    for port in candidates:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        bind_flags(s)
        try:
            s.bind((bind, int(port)))
            return s
        except OSError as exc:
            last = exc
            s.close()
    raise last or OSError("没有可用端口")


def free_port(prefer=0, bind="0.0.0.0", span=64):
    """从 prefer 起找一个能 bind 的端口；prefer=0 时由系统分配。"""
    s = probe_socket(bind, prefer, span if prefer else 1)
    try:
        return s.getsockname()[1]
    finally:
        s.close()


def pick_ports(prefer_http=0, prefer_rev=0, bind="0.0.0.0"):
    """一次挑齐两处端口：脚本 HTTP 与反连 TCP。

    默认 **0 = 交给系统分配**：以前默认 8080/4444，多台设备同时投放必然撞。
    两只探测 socket 在这里**同时持有**，所以 http 与 rev 一定是两个不同的号。

    "exfil" 键必须保留（恒为 0）：cli.py 与 gui/pages/mmpc9030/agent/ 仍在读
    ports["exfil"] 显示端口信息，删键会让它们 KeyError。回传 HTTP 端口
    已废弃——目标端脚本从不往它 POST，属于没有生产者的幽灵功能。
    """
    socks = []
    try:
        socks.append(probe_socket(bind, prefer_http, 64 if prefer_http else 1))
        socks.append(probe_socket(bind, prefer_rev, 64 if prefer_rev else 1))
        http = socks[0].getsockname()[1]
        rev = socks[1].getsockname()[1]
    finally:
        for one in socks:
            try:
                one.close()
            except OSError:
                pass
    return {"http": http, "exfil": 0, "rev": rev}


def _decode_greeting(raw):
    """把首包解码成可读的 greeting 文本（GUI/CLI 直接显示这段）。

    PowerShell 版直接发 "HELLO user|sid|host"（ASCII 流），Python 版因为
    用户名/机器名可能是中文，改成发 "HELLO64 <base64>"；这里统一还原成以
    "HELLO " 开头的可读文本，上层（gui/pages/mmpc9030/agent/、cli.py）无需改解析。
    """
    text = raw.decode("utf-8", "replace").strip()
    if not text.startswith("HELLO64 "):
        return text
    try:
        plain = base64.b64decode(text[8:].strip()).decode("utf-8", "replace")
    except Exception:
        return text                    # 首包被截断时 base64 解不开：原样保留
    return "HELLO " + plain


class AgentListener(object):
    """监听 Agent 反连；accept 后回调 on_agent(Agent)。可多次 accept 吗？只取第一个。"""

    def __init__(self, bind="0.0.0.0", port=4444, on_agent=None, on_log=None,
                 accept_timeout=120):
        self.bind = bind
        self.port = int(port)
        self.on_agent = on_agent or (lambda agent: None)
        self.on_log = on_log or (lambda text, tag="info": None)
        self.accept_timeout = float(accept_timeout)
        self._srv = None
        self._accepted = threading.Event()
        self._stop = threading.Event()
        self.agent = None
        self.peer = None
        self.error = None

    def start(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        bind_flags(srv)          # Windows 独占：第二个监听不会抢同一个端口
        srv.bind((self.bind, self.port))
        srv.listen(2)
        srv.settimeout(0.5)
        self.port = srv.getsockname()[1]
        self._srv = srv
        threading.Thread(target=self._accept, name="agent-accept", daemon=True).start()
        return self

    def _accept(self):
        deadline = time.time() + self.accept_timeout
        while time.time() < deadline and not self._stop.is_set():
            try:
                conn, peer = self._srv.accept()
            except socket.timeout:
                continue
            except OSError as exc:
                self.error = str(exc)
                return
            greeting = b""
            try:
                conn.settimeout(5.0)
                greeting = conn.recv(4096)
            except OSError:
                pass
            self.agent = Agent(conn)
            self.agent.greeting = _decode_greeting(greeting)
            self.peer = peer
            self.on_log("Agent 已连入 %s:%d  %s"
                        % (peer[0], peer[1], self.agent.greeting), "done")
            # 先回调、再开闸：wait() 一旦返回 True，调用方就应当能安全地读
            # session.agent。反过来的话（先 set 再回调）存在一个窗口：
            # wait() 返回了但 on_agent 还没跑，调用方看到 agent 仍是 None——
            # CI 上就是这样炸的（'NoneType' object has no attribute 'greeting'）。
            self.on_agent(self.agent)
            self._accepted.set()
            return
        if not self._stop.is_set():
            self.error = "等待反连超时（%.0fs）" % self.accept_timeout

    def wait(self, timeout=None):
        return self._accepted.wait(self.accept_timeout if timeout is None else timeout)

    def stop(self):
        self._stop.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass
