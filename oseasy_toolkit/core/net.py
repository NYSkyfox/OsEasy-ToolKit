# -*- coding: utf-8 -*-
"""网络辅助：主机/目标列表解析（纯标准库，不做网络 IO）。

UDP 收发统一走 services/udp_bus.py；TCP 帧读取已随 R24 的重同步需求移除
（原 udp_request / FrameReader / tcp_connect / format_hostport 全项目零调用）。
"""
from __future__ import annotations

import re


def parse_hostport(text, default_port=0):
    """'host:port' -> (host, int port)；无端口时用 default_port。"""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty address")
    if ":" in text:
        host, port = text.rsplit(":", 1)
        return host, int(port)
    return text, int(default_port)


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
