# -*- coding: utf-8 -*-
"""远程崩溃引擎：每轮造载荷 → 发包 → 判定，直到给出结论或被停止。

流程::

    循环 {
        造一条随机路径 -> 转十六进制文本
        connect(目标)                     连不上 = 目标不可达，收工
        send(第一包) + recv               r1
        send(第二包) + recv               r2
        close
        r1 <= 0 且 r2 <= 0 ?             两次都没拿到数据才起疑
            再 connect 一次
            连不上 -> 判定"已无响应"，结束
            连上了 -> 判定"仍存活"，继续
    }

护栏（没有这些，工具自身的问题会被误当成目标状态）：

=====================  ============================================
项                     做法
=====================  ============================================
随机                   每轮重新生成（SystemRandom），不重复序列
超时                   连接/接收都可配，不会因为对端不回包永久阻塞
目标校验               启动前校验 IPv4 与端口范围
端口                   参数化，默认 9003
次数/时长              可设轮次上限与时长上限，可随时停止
可观测性               每轮上报 r1/r2/路径/耗时
=====================  ============================================

一条诊断：只有 r1、r2 都 <=0 才会进入探测；若目标每轮都回数据，就永远给不出崩溃结论。
连续 stall_warn 轮后提示一次，避免误以为工具没反应。
"""
from __future__ import annotations

import ipaddress
import socket
import threading
import time

from oseasy_toolkit.domain import crashpayload as CP

VERDICT_CRASHED = "crashed"          # 探测重连失败：判定已崩
VERDICT_ALIVE = "alive"              # 探测重连成功：还活着
VERDICT_CONNECT = "connect_failed"   # 第一轮就连不上：目标不可达，收工
VERDICT_STOPPED = "stopped"          # 用户停止
VERDICT_LIMIT = "limit"              # 到达轮次/时长上限
VERDICT_DRY_RUN = "dry_run"          # 只预览，没发包
VERDICT_ERROR = "error"              # 内部异常

VERDICT_TEXT = {
    VERDICT_CRASHED: "判定：对端已崩溃（探测重连失败）",
    VERDICT_ALIVE: "判定：对端仍然存活（探测重连成功）",
    VERDICT_CONNECT: "连接失败：端口未监听或目标不可达",
    VERDICT_STOPPED: "已手动停止",
    VERDICT_LIMIT: "已到设定上限，停止",
    VERDICT_DRY_RUN: "预览模式，未发送任何数据",
    VERDICT_ERROR: "内部错误，已停止",
}

# recv 的返回值约定：<=0 即"没拿到数据"
_RECV_EOF = 0
_RECV_ERROR = -1
_RECV_TIMEOUT = -2

DEFAULT_PORT = CP.DEFAULT_PORT
SECOND_PACKET = CP.SECOND_PACKET_WIRE


def validate_target(host, port):
    """启动前校验目标：只接受点分十进制 IPv4 与 1-65535 的端口。"""
    host = (host or "").strip()
    if not host:
        raise ValueError("请填写目标 IP")
    try:
        ipaddress.IPv4Address(host)
    except ValueError:
        raise ValueError("目标 IP 不合法：%r（只接受点分十进制 IPv4）" % host)
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise ValueError("端口必须是数字")
    if not 1 <= port <= 65535:
        raise ValueError("端口必须在 1-65535 之间，收到 %r" % port)
    return host, port


class CrashOptions(object):
    """一轮一轮打下去的参数。"""

    def __init__(self, host="", port=DEFAULT_PORT,
                 connect_timeout=3.0, recv_timeout=2.0,
                 max_rounds=0, max_seconds=0.0, round_gap=0.0,
                 second_packet=True, probe=True, dry_run=False,
                 stall_warn=5, stamp=None, src_ip=None):
        self.host = host
        self.port = int(port)
        self.connect_timeout = float(connect_timeout)
        self.recv_timeout = float(recv_timeout)
        self.max_rounds = int(max_rounds)          # 0 = 不限
        self.max_seconds = float(max_seconds)      # 0 = 不限
        self.round_gap = max(0.0, float(round_gap))
        self.second_packet = bool(second_packet)
        self.probe = bool(probe)
        self.dry_run = bool(dry_run)
        self.stall_warn = max(1, int(stall_warn))
        self.stamp = stamp
        #: 发送源地址：空 = 用本机默认地址；给了就 bind 到它（通常是临时第二 IP，
        #: 见 features/crash/source.py：教师端按「对端 IP」踢旧连接，换源地址可避开）
        self.src_ip = (src_ip or "").strip()

    def validated(self):
        host, port = validate_target(self.host, self.port)
        self.host, self.port = host, port
        if self.connect_timeout <= 0 or self.recv_timeout <= 0:
            raise ValueError("超时时间必须大于 0")
        if self.src_ip:
            try:
                ipaddress.IPv4Address(self.src_ip)
            except ValueError:
                raise ValueError("源 IP 不合法：%r（留空表示用本机地址）" % (self.src_ip,))
        return self


class CrashEngine(object):
    """阻塞式引擎：`run()` 在调用方线程里跑，`stop()` 可随时打断。

    事件通过 `on_event(kind, payload)` 上报（可能来自任意线程，界面层要自己
    搬回主线程；本项目统一用 widgets.Background.post）：

        ("log",     (文本, 标签))
        ("round",   {index, r1, r2, path, hex_text, first_bytes, second_bytes, cost})
        ("verdict", {state, text, round})
        ("done",    {rounds, sent_bytes, elapsed, verdict, stopped})
    """

    def __init__(self, opts, on_event=None):
        self.opts = opts
        self.on_event = on_event or (lambda kind, data: None)
        self.stop_evt = threading.Event()
        self.stats = {"rounds": 0, "sent_bytes": 0, "elapsed": 0.0,
                      "verdict": None, "probes": 0, "silent_rounds": 0}

    # ---- 对外 ----------------------------------------------------------
    def stop(self):
        self.stop_evt.set()

    @property
    def stopped(self):
        return self.stop_evt.is_set()

    def run(self):
        """跑到底并返回 stats（不抛异常；失败走 verdict=error）。"""
        started = time.time()
        try:
            self.opts.validated()
        except ValueError as exc:
            self._emit("log", (str(exc), "err"))
            return self._finish(VERDICT_ERROR, started)

        if self.opts.dry_run:
            round_data = CP.build_round(stamp=self.opts.stamp)
            self._emit("log", ("预览模式：只生成载荷，不连接目标", "warn"))
            self._emit("round", self._round_event(0, None, None, round_data, 0.0))
            self._emit("log", (CP.describe_round(round_data), "info"))
            return self._finish(VERDICT_DRY_RUN, started)

        self._emit("log", ("逻辑同 oseasycrasher.exe：发包 → 两次静默才探测 → "
                           "探测重连失败才判定崩溃", "info"))
        self._emit("log", ("目标 %s:%d  连接超时 %.1fs  接收超时 %.1fs  轮次上限 %s  时长上限 %s"
                           % (self.opts.host, self.opts.port,
                              self.opts.connect_timeout, self.opts.recv_timeout,
                              self.opts.max_rounds or "不限",
                              ("%.0fs" % self.opts.max_seconds) if self.opts.max_seconds else "不限"),
                           "info"))

        stalled = 0
        index = 0
        while not self.stopped:
            if self.opts.max_rounds and index >= self.opts.max_rounds:
                return self._finish(VERDICT_LIMIT, started)
            if self.opts.max_seconds and (time.time() - started) >= self.opts.max_seconds:
                return self._finish(VERDICT_LIMIT, started)
            index += 1
            round_data = CP.build_round(stamp=self.opts.stamp)
            t0 = time.time()

            r1, r2, stop_reason = self._exchange(round_data)
            cost = time.time() - t0
            self.stats["rounds"] = index
            self.stats["sent_bytes"] += (round_data["first_bytes"]
                                         + (round_data["second_bytes"]
                                            if self.opts.second_packet else 0))
            self._emit("round", self._round_event(index, r1, r2, round_data, cost))

            if stop_reason == "stopped":
                return self._finish(VERDICT_STOPPED, started)
            if stop_reason == "connect_failed":
                # 连不上说明教师端没开或已经崩了，直接收工
                return self._finish(VERDICT_CONNECT, started)

            if r1 <= 0 and r2 <= 0:
                if not self.opts.probe:
                    self._emit("log", ("两次都没回数据，但探测已关闭，继续下一轮", "warn"))
                else:
                    self.stats["probes"] += 1
                    if self._probe_alive():
                        self._emit("verdict", {"state": VERDICT_ALIVE,
                                               "text": "探测重连成功，对端仍然存活",
                                               "round": index})
                    else:
                        self._emit("verdict", {"state": VERDICT_CRASHED,
                                               "text": "探测重连失败，对端已崩溃",
                                               "round": index})
                        return self._finish(VERDICT_CRASHED, started)
                stalled = 0
            else:
                # 只要有任一 recv 有数据，就跳过探测、继续下一轮。
                # 这会导致"永远判不出崩溃"，所以这里做一次诊断提示。
                stalled += 1
                if stalled == self.opts.stall_warn:
                    self._emit("log", (
                        "已连续 %d 轮收到回包；两次都无数据才会进入探测判定。"
                        "目标若持续回数据，本功能只能压测、给不出崩溃结论。" % stalled,
                        "warn"))

            if self.opts.round_gap and self.stop_evt.wait(self.opts.round_gap):
                return self._finish(VERDICT_STOPPED, started)

        return self._finish(VERDICT_STOPPED, started)

    # ---- 一轮交换 -------------------------------------------------------
    def _connect(self):
        """建连接：给了源 IP 就 bind 到它，否则用系统默认出口地址。

        绑定这一步是「换源地址发送」的全部实现——教师端只看见一个新的对端 IP，
        本机原本那条学生会话不会被它踢掉。

        如果源地址不在本机网卡上（临时地址没加上/已被清理），绑定会失败。此时
        不能让每一轮都报「连接失败」：记录一次警告后回退用默认地址重连。
        """
        src = (self.opts.src_ip or "").strip()
        if not src:
            return socket.create_connection(
                (self.opts.host, self.opts.port), timeout=self.opts.connect_timeout)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind((src, 0))
        except OSError as exc:
            self._close(sock)
            if not getattr(self, "_src_fallback_logged", False):
                self._src_fallback_logged = True
                self._emit("log", (
                    "源地址 %s 无法绑定（%s）：临时地址可能不在网卡上，"
                    "改用本机默认地址发送" % (src, exc), "warn"))
            return socket.create_connection(
                (self.opts.host, self.opts.port), timeout=self.opts.connect_timeout)
        try:
            sock.settimeout(self.opts.connect_timeout)
            sock.connect((self.opts.host, self.opts.port))
            return sock
        except OSError:
            self._close(sock)
            raise

    def _exchange(self, round_data):
        """发两包各收一次；返回 (r1, r2, stop_reason)。"""
        sock = None
        try:
            sock = self._connect()
        except OSError as exc:
            self._emit("log", ("连接 %s:%d 失败：%s"
                               % (self.opts.host, self.opts.port, exc), "err"))
            if sock is not None:
                self._close(sock)
            return _RECV_ERROR, _RECV_ERROR, "connect_failed"

        r1 = r2 = _RECV_ERROR
        try:
            r1 = self._send_recv(sock, round_data["first_wire"])
            if self.opts.second_packet:
                r2 = self._send_recv(sock, SECOND_PACKET)
        finally:
            self._close(sock)

        if self.stopped:
            return r1, r2, "stopped"
        return r1, r2, None

    def _send_recv(self, sock, wire):
        """发一包再收一次，返回 recv 码（>0 字节数 / 0 EOF / 负数为失败）。"""
        try:
            sock.sendall(wire)
        except OSError as exc:
            self._emit("log", ("发送失败：%s（按『没拿到数据』继续）" % exc, "warn"))
            return _RECV_ERROR
        return self._recv_code(sock)

    def _recv_code(self, sock, timeout=None):
        timeout = self.opts.recv_timeout if timeout is None else timeout
        try:
            sock.settimeout(timeout)
            data = sock.recv(CP.RECV_BUFFER)
        except socket.timeout:
            return _RECV_TIMEOUT
        except OSError:
            return _RECV_ERROR
        return len(data) if data else _RECV_EOF

    def _probe_alive(self):
        """再连一次：连上=还活着，连不上=崩了。"""
        sock = None
        try:
            sock = self._connect()
            return True
        except OSError:
            return False
        finally:
            if sock is not None:
                self._close(sock)

    @staticmethod
    def _close(sock):
        try:
            sock.close()
        except OSError:
            pass

    # ---- 事件与收尾 -----------------------------------------------------
    def _round_event(self, index, r1, r2, round_data, cost):
        return {"index": index,
                "src": self.opts.src_ip or "",
                "r1": r1, "r2": r2,
                "r1_text": self._recv_text(r1),
                "r2_text": self._recv_text(r2),
                "path": round_data["path"],
                "hex_text": round_data["hex_text"],
                "first_bytes": round_data["first_bytes"],
                "second_bytes": round_data["second_bytes"],
                "cost": cost}

    @staticmethod
    def _recv_text(code):
        if code is None:
            return "未发送"
        if code > 0:
            return "收到 %d 字节" % code
        if code == _RECV_EOF:
            return "对端关闭连接 (EOF)"
        if code == _RECV_TIMEOUT:
            return "接收超时（无数据）"
        return "连接异常断开"

    def _finish(self, verdict, started):
        self.stats["verdict"] = verdict
        self.stats["elapsed"] = time.time() - started
        self._emit("verdict", {"state": verdict,
                               "text": VERDICT_TEXT.get(verdict, verdict),
                               "round": self.stats["rounds"]})
        self._emit("done", dict(self.stats))
        return self.stats

    def _emit(self, kind, data):
        try:
            self.on_event(kind, data)
        except Exception:          # 界面回调自己的 bug 不该打断发包循环
            pass
