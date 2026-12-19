# -*- coding: utf-8 -*-
"""反连监听与端口挑选：解码首包 greeting、accept 回连的 Agent，并挑空闲端口。

1.29.0 起监听不再「接一个就退出线程」：

  * loop=False（默认，CLI 用）：老行为，accept 到一个就退出，wait() 返回 True；
  * loop=True（GUI 的共享通道用）：一直 accept 到 stop()。目标端脚本在异常断开后
    会每 10 秒重连一次，能不能「自己回来」全靠这里仍然在听。

greeting 的三种历史形状都要认（现场机器上的旧脚本还在跑）：

    HELLO  user|sid|host                  PowerShell 版（明文）
    HELLO64 <b64 user|sid|host>           Python 版（中文用户名）
    HELLO3 <b64 ver|user|sid|host>        1.29.0 起两版都用这个（带协议版本）
"""
from __future__ import annotations

import base64
import os
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
import time

from oseasy_toolkit.features.agent.client import Agent

#: 老脚本没有版本字段：按 1 处理（只保证最早那批命令）
LEGACY_VERSION = 1

#: 握手并发数：读首包最长等 2 秒，100 台同时回连时必须并行读，
#: 否则后面的机器只能排队，超时后还会被当成「看不懂的旧握手」降级处理（1.34.1）
HANDSHAKE_WORKERS = 8


def bind_flags(sock):
    """给监听/探测 socket 设正确的复用标志。

    这是多目标投放踩到的坑：Windows 上 SO_REUSEADDR 的语义是「允许抢占一个**已经在
    监听**的端口」，于是第二台设备的探测照样「成功」，监听也能绑上去 —— 表面上都
    连得上，实际两台抢一个端口，只能连一台。Windows 必须用 SO_EXCLUSIVEADDRUSE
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

    注意（1.29.0）：GUI 的共享通道只用**一个**反连端口（所有目标共用），
    这个函数现在主要给 CLI 的单目标投放和自检用。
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
    return {"http": http, "rev": rev}


def parse_greeting(raw):
    """把首包解成结构化字段（GUI 路由与恢复判断都靠它）。

    返回 {"raw","version","user","sid","host","note"}；note 是给人看的一句摘要。
    解不出来时字段为空、raw 原样保留 —— 绝不因为握手畸形把连接丢掉。
    """
    text = raw.decode("utf-8", "replace").strip()
    out = {"raw": text, "version": LEGACY_VERSION, "user": "", "sid": "",
           "host": "", "token": "", "note": text}
    if not text:
        out["note"] = "（没有握手）"
        return out
    head, _, rest = text.partition(" ")
    rest = rest.strip()
    if head in ("HELLO3", "HELLO4") and rest:
        try:
            plain = base64.b64decode(rest).decode("utf-8", "replace")
        except Exception:
            plain = ""
        parts = plain.split("|")
        if len(parts) >= 4:
            out["version"] = _int(parts[0], 3)
            out["user"], out["sid"], out["host"] = parts[1], parts[2], parts[3]
        elif len(parts) == 3:
            out["version"] = 3
            out["user"], out["sid"], out["host"] = parts[0], parts[1], parts[2]
        if len(parts) >= 5:
            # 1.33.0：HELLO4 多带一个通道口令，用来区分"这台机器"和"冒充这台机器"。
            out["token"] = parts[4]
        if out["host"]:
            out["note"] = "%s|%s|%s" % (out["user"], out["sid"], out["host"])
        return out
    if head == "HELLO64" and rest:
        try:
            plain = base64.b64decode(rest).decode("utf-8", "replace")
        except Exception:
            return out
        parts = plain.split("|")
        if len(parts) >= 3:
            out["user"], out["sid"], out["host"] = parts[0], parts[1], parts[2]
            out["note"] = plain
        return out
    if head == "HELLO":
        parts = rest.split("|")
        if len(parts) >= 3:
            out["user"], out["sid"], out["host"] = parts[0], parts[1], parts[2]
            out["note"] = rest
        return out
    return out


def _int(text, fallback):
    try:
        return int(text)
    except (TypeError, ValueError):
        return fallback


def _decode_greeting(raw):
    """兼容名：把首包解成一句可读文本（老代码按字符串用）。"""
    info = parse_greeting(raw)
    if info["raw"].startswith("HELLO"):
        return "HELLO " + info["note"] if info["note"] else info["raw"]
    return info["raw"]


class AgentListener(object):
    """监听 Agent 反连；每接到一个连接就回调 on_agent(Agent)。

    参数：
      loop           True = 一直 accept 到 stop()（GUI 共享通道）；False = 接一个就退
      accept_timeout 只在 loop=False 时有意义（等反连的上限）；
                     loop=True 时忽略它，靠 stop() 结束
      on_agent(agent) 每到一条新连接回调一次（在 accept 线程里，调用方自行切线程）
      on_error(exc)   监听异常（端口被抢、socket 失效）时回调，便于界面提示
    """

    def __init__(self, bind="0.0.0.0", port=4444, on_agent=None, on_log=None,
                 accept_timeout=120, loop=False, on_error=None, token=""):
        self.bind = bind
        self.port = int(port)
        self.on_agent = on_agent or (lambda agent: None)
        self.on_log = on_log or (lambda text, tag="info": None)
        self.accept_timeout = float(accept_timeout)
        self.loop = bool(loop)
        self.on_error = on_error or (lambda exc: None)
        #: 通道口令：非空时只认带同一个口令的 HELLO4（1.33.0）
        self.token = str(token or "")
        #: 握手线程池：accept 循环只负责 accept，读首包交给它（1.34.1）
        self._pool = None
        self._agents_lock = threading.Lock()
        self._srv = None
        self._thread = None
        self._accepted = threading.Event()
        self._stop = threading.Event()
        self.agents = []
        self.agent = None
        self.peer = None
        self.greeting = {}
        self.error = None

    @property
    def listening(self):
        """监听 socket 还在、且没人叫停（accept 线程异常退出后会变 False）。"""
        return self._srv is not None and not self._stop.is_set()

    def start(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        bind_flags(srv)          # Windows 独占：第二个监听不会抢同一个端口
        srv.bind((self.bind, self.port))
        srv.listen(8 if self.loop else 2)
        srv.settimeout(0.1)
        self.port = srv.getsockname()[1]
        self._srv = srv
        self._pool = ThreadPoolExecutor(max_workers=HANDSHAKE_WORKERS)
        self._thread = threading.Thread(target=self._accept,
                                        name="agent-accept", daemon=True)
        self._thread.start()
        return self

    # ------------------------------------------------------------------ accept
    def _accept(self):
        deadline = None if self.loop else time.time() + self.accept_timeout
        while not self._stop.is_set():
            if deadline is not None and time.time() >= deadline:
                break
            try:
                conn, peer = self._srv.accept()
            except socket.timeout:
                continue
            except OSError as exc:
                if self._stop.is_set():
                    break
                self.error = str(exc)
                try:
                    self.on_error(exc)
                except Exception:                        # noqa: BLE001
                    pass
                # accept 线程死了就别再假装在听：关掉 socket 让 listening 变 False，
                # 上层下次投放会重建通道（否则目标连得上 TCP 却永远收不到 greeting）
                try:
                    if self._srv is not None:
                        self._srv.close()
                except OSError:
                    pass
                self._srv = None
                return
            if self._stop.is_set():
                try:
                    conn.close()
                except OSError:
                    pass
                break
            # 握手交给线程池：每台最多 2 秒的读首包互不相关，串行做就是排队。
            if self._pool is not None:
                try:
                    self._pool.submit(self._handshake_task, conn, peer)
                except RuntimeError:          # 池已关（stop 与 accept 竞态）
                    try:
                        conn.close()
                    except OSError:
                        pass
                    break
            else:
                self._handshake_task(conn, peer)
            if not self.loop:
                return
        if not self._stop.is_set() and not self.loop:
            self.error = "等待反连超时（%.0fs）" % self.accept_timeout

    def _handshake_task(self, conn, peer):
        """读首包 → 建 Agent → 回调；跑在手握手线程池里（accept 循环不等它）。"""
        agent = self._handshake(conn, peer)
        if agent is None:
            return False
        # 先回调、再开闸：wait() 一旦返回 True，调用方就应当能安全地读 agent。
        # 反过来的话（先 set 再回调）存在一个窗口：wait() 返回了但 on_agent
        # 还没跑，调用方看到 agent 仍是 None——CI 上就是这样炸的。
        try:
            self.on_agent(agent)
        except Exception as exc:                     # noqa: BLE001
            try:
                self.on_log("处理回连时出错：%s" % exc, "err")
            except Exception:
                pass
        self._accepted.set()
        return True

    def _handshake(self, conn, peer):
        """读首包、造 Agent；畸形握手也只记一句日志，不丢连接。"""
        greeting = b""
        try:
            # 首包只需要读一行 HELLO：2 秒足够。上百台同时回连时 accept 线程是串行
            # 读首包的，5 秒会让后面的机器排队几十秒（1.30.2）。
            # 必须读到换行：TCP 不保证一次 recv 就是完整一行，拆包时 handshake
            # 会解成空主机名，随后所有按版本分支的逻辑都按"老脚本"处理。
            conn.settimeout(2.0)
            while b"\n" not in greeting and len(greeting) < 4096:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                greeting += chunk
        except OSError:
            pass
        try:
            agent = Agent(conn)
        except Exception:                                # noqa: BLE001
            try:
                conn.close()
            except OSError:
                pass
            return None
        info = parse_greeting(greeting)
        agent.greeting = "HELLO " + info["note"] if info["note"] else "HELLO"
        agent.greeting_info = info
        agent.peer = peer
        agent.host = info.get("host") or ""
        agent.version = info.get("version") or LEGACY_VERSION
        agent.token = info.get("token") or ""
        # 没配口令（测试/单机调试）时按认证通过处理，保持旧行为；
        # 配了口令就只有握手带同一个口令才算认证过 —— 认证与否决定它能不能
        # 顶掉一条已在线的连接（见 hubui._route_agent）。
        agent.authenticated = (not self.token) or (agent.token == self.token)
        # 只留还活着的：反复重连时旧 Agent 的 socket 不会自己消失（fd/线程泄漏）
        # 握手现在跑在线程池里，列表必须加锁
        with self._agents_lock:
            self.agents = [one for one in self.agents
                           if getattr(one, "alive", False)]
            self.agents.append(agent)
        self.agent = agent
        self.peer = peer
        self.greeting = info
        try:
            self.on_log("Agent 已连入 %s:%d  %s（协议 v%d）"
                        % (peer[0], peer[1], agent.greeting, agent.version), "done")
        except Exception:                                # noqa: BLE001
            pass
        return agent

    def wait(self, timeout=None):
        return self._accepted.wait(self.accept_timeout if timeout is None else timeout)

    def stop(self):
        self._stop.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass
        self._srv = None
        # accept 线程阻塞在 socket timeout 上：等它退出后再返回，端口立刻可复用
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(0.5)
        pool, self._pool = self._pool, None
        if pool is not None:
            try:
                pool.shutdown(wait=False)
            except Exception:                # noqa: BLE001
                pass
        # 已接受的连接也要关：只关监听 socket 会把每条 Agent 的 fd 留在进程里
        for one in list(self.agents):
            try:
                one.close()
            except Exception:                # noqa: BLE001 - 关闭失败只影响复用
                pass
        self.agents = []
        self.agent = None


__all__ = ["AgentListener", "LEGACY_VERSION", "bind_flags", "free_port",
           "parse_greeting", "pick_ports", "probe_socket", "_decode_greeting"]
