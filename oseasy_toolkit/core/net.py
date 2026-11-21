# -*- coding: utf-8 -*-
"""网络辅助：目标解析、UDP 请求/回包、TCP 帧读取。"""
from __future__ import annotations

import re
import socket
import time


def parse_hostport(text, default_port=0):
    """'host:port' -> (host, int port)；无端口时用 default_port。"""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty address")
    if ":" in text:
        host, port = text.rsplit(":", 1)
        return host, int(port)
    return text, int(default_port)


def format_hostport(host, port):
    return "%s:%d" % (host, int(port))


def _valid_ipv4(text):
    parts = (text or "").split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        if not part.isdigit():
            return False
        if not 0 <= int(part) <= 255:
            return False
    return True


def _expand_token(token):
    """展开单个 token；支持 10.0.0.5-9 与 10.0.0.5-10.0.0.9 两种范围。"""
    if "-" in token and "." in token:
        head, _, tail = token.rpartition("-")
        if tail.isdigit() and _valid_ipv4(head):
            start, end = int(head.rsplit(".", 1)[1]), int(tail)
            if 0 <= end <= 255:
                if start > end:
                    start, end = end, start
                prefix = head.rsplit(".", 1)[0]
                return ["%s.%d" % (prefix, i) for i in range(start, end + 1)]
        if _valid_ipv4(head) and _valid_ipv4(tail):
            hp, tp = head.split("."), tail.split(".")
            if hp[:3] == tp[:3]:
                start, end = int(hp[3]), int(tp[3])
                if start > end:
                    start, end = end, start
                prefix = ".".join(hp[:3])
                return ["%s.%d" % (prefix, i) for i in range(start, end + 1)]
    return [token]


def parse_targets(text):
    """解析批量目标列表（保序去重）。

    规则：
      * 分隔符：逗号 / 分号 / 空白 / 换行
      * 范围：末段简写 192.168.1.10-20，或整段 192.168.1.10-192.168.1.20
      * 范围倒序自动翻转；重复目标只保留第一次
      * 只接受主机/IP，不含端口（端口由调用方的 port 参数统一指定）
    """
    if isinstance(text, (list, tuple)):
        tokens = [str(t) for t in text]
    else:
        tokens = [t for t in re.split(r"[,;\s]+", str(text or "")) if t]
    out, seen = [], set()
    for token in tokens:
        for host in _expand_token(token):
            if host not in seen:
                seen.add(host)
                out.append(host)
    return out


def udp_request(host, port, data, timeout=1.5, expect_reply=True, bind=None):
    """发送一个 UDP 数据报，可选等待回包。

    返回 dict: sent / reply(bytes or None) / peer / error / seconds。
    """
    result = {"sent": len(data), "reply": None, "peer": None,
              "error": None, "seconds": 0.0}
    t0 = time.time()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        if bind:
            sock.bind(bind)
        sock.settimeout(timeout)
        if isinstance(port, str) and ":" in str(host):
            host, port = parse_hostport(host)
        sock.sendto(data, (host, int(port)))
        if expect_reply:
            try:
                reply, peer = sock.recvfrom(65535)
                result["reply"] = reply
                result["peer"] = peer
            except socket.timeout:
                result["error"] = "timeout"
            except OSError as exc:
                result["error"] = str(exc)
    except OSError as exc:
        result["error"] = str(exc)
    finally:
        sock.close()
        result["seconds"] = round(time.time() - t0, 3)
    return result


class FrameReader(object):
    """TCP 流式帧读取器：累积字节，按 9003 帧长切分。"""

    def __init__(self, sock, stop_event=None, timeout=0.5):
        self.sock = sock
        self.sock.settimeout(timeout)
        self.buf = b""
        self.stop_event = stop_event

    def poll(self):
        """读取一次，返回本次解出的帧列表（可能为空）。"""
        from .protocol import parse_frames
        try:
            chunk = self.sock.recv(65536)
        except socket.timeout:
            return []
        except OSError:
            return []
        if not chunk:
            raise EOFError("peer closed")
        self.buf += chunk
        frames, self.buf = parse_frames(self.buf)
        return frames

    def send_frame(self, wire):
        self.sock.sendall(wire)


def tcp_connect(host, port, timeout=5.0):
    return socket.create_connection((host, int(port)), timeout=timeout)
