# -*- coding: utf-8 -*-
"""反连监听与端口挑选：解码首包 greeting、accept 回连的 Agent，并挑空闲端口。"""
from __future__ import annotations

import base64
import socket
import threading
import time

from oseasy_toolkit.features.agent.client import Agent


def free_port(prefer=0, bind="0.0.0.0", span=64):
    """从 prefer 起找一个能 bind 的端口；prefer=0 时由系统分配。"""
    candidates = [prefer] if not prefer else list(range(int(prefer), int(prefer) + span))
    for port in candidates:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((bind, int(port)))
            return s.getsockname()[1]
        except OSError:
            continue
        finally:
            s.close()
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((bind, 0))
        return s.getsockname()[1]
    finally:
        s.close()


def pick_ports(prefer_http=8080, prefer_rev=4444, bind="0.0.0.0"):
    """一次挑齐两处端口：脚本 HTTP 与反连 TCP。

    "exfil" 键必须保留（恒为 0）：cli.py 与 gui/pages/mmpc9030/agent/ 仍在读
    ports["exfil"] 显示端口信息，删键会让它们 KeyError。回传 HTTP 端口
    已废弃——目标端脚本从不往它 POST，属于没有生产者的幽灵功能。
    """
    http = free_port(prefer_http, bind)
    rev = free_port(prefer_rev, bind)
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
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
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
