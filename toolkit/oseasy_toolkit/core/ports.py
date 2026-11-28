# -*- coding: utf-8 -*-
"""Os-Easy 相关端口表（协议事实的唯一来源）。

依据：skin/core.conf 的 *Port 键 + 历史逆向报告（reports/behaviorcontrol/）
+ 实测抓包。抓包页的默认过滤器、CLI 的 --ports 默认值、解码器的端口判断都取这里，
避免"端口清单写三份、改一处漏两处"。

约定：
  udp  = 广播 / 组播 / 本机 IPC 的 UDP 端口
  tcp  = 教师端-学生端 / 服务端的 TCP 端口
  local_only = 只在本机回环内出现的 IPC（抓广播时通常看不到，但本机分析很关键）
"""
from __future__ import annotations

#: (port, proto, 说明)。顺序即界面显示顺序（重要的在前）。
PORTS = [
    (7777, "udp", "频道广播 teacherip（每 3s，255.255.255.255）"),
    (7771, "udp", "频道扫描/上线通告（组播 229.9.x.x，载荷含 teacher）"),
    (7778, "udp", "屏幕广播（组播 229.1.x.x，16B 头 + H.264 分片）"),
    (8040, "udp", "管控主通道 UdpMessageControllerPort（16B 头 + JSON）"),
    (8045, "udp", "DeviceControl 本机 IPC（127.0.0.1）"),
    (9030, "udp", "npd-auto 本机 IPC（MMPC 19 条命令）"),
    (9003, "tcp", "ConnectPort 教师端主控制连接（命令/参数/截屏）"),
    (9002, "tcp", "学生↔教师第二条 TCP 连接（约每 30s，疑似心跳保活）"),
    (10118, "tcp", "教师↔学生管理通道（高频双向）"),
    (8002, "tcp", "通道服务器 VdiChannelServerPort（channel_register/match）"),
    (8003, "tcp", "注册服务器 RegisterServerPort"),
    (8555, "tcp", "FileNodeManagerPort（TLV 文件分发控制）"),
    (9100, "tcp", "FileTransferPort（文件数据面）"),
    (9101, "tcp", "SharedDeskTopAppBindPort"),
    (9979, "tcp", "FileReportPort"),
    (9201, "tcp", "StudentDemoPort"),
    (9202, "tcp", "StudentDemoVerityPort"),
    (9001, "tcp", "TalkbackServerPort"),
    (9997, "tcp", "OuterDataPort"),
    (443, "tcp", "DaasServerPort / HTTPS"),
    (80, "tcp", "HomeWorkServerPort"),
    (8888, "udp", "MacroPort"),
    (8889, "udp", "LocalAudioPort"),
    (8908, "udp", "AudioUdpVerityPort"),
    (8898, "udp", "MacUdpVerityPort"),
    (7788, "udp", "ScreenUdpVerityPort"),
]

#: port -> (proto, 说明)
BY_PORT = dict((p, (proto, desc)) for p, proto, desc in PORTS)

#: 全部端口号
PORT_SET = frozenset(BY_PORT)

#: 只在本机回环出现的 IPC 端口（抓网卡流量时默认看不到，但本机抓包很有价值）
LOCAL_ONLY = frozenset((8045, 9030))


def describe(port):
    """端口说明；未知端口返回空串。"""
    item = BY_PORT.get(port)
    return item[1] if item else ""


def proto_of(port):
    """"udp" / "tcp"；未知端口返回 ""。"""
    item = BY_PORT.get(port)
    return item[0] if item else ""


def udp_ports():
    return [p for p, proto, _d in PORTS if proto == "udp"]


def tcp_ports():
    return [p for p, proto, _d in PORTS if proto == "tcp"]


def normalize_ports(spec, default=None):
    """把 "7777,8040" / "7777-7780" / [7777, 8040] 解析成端口集合。

    空值 -> default（再缺省为 PORT_SET）。空集合也回退到 default，
    避免用户输入一串逗号后意外变成"什么都不过滤"或"什么都抓不到"。
    """
    if isinstance(spec, (set, frozenset, list, tuple)):
        out = set(int(x) for x in spec if str(x).strip())
        return out or set(default if default is not None else PORT_SET)
    text = (spec or "").strip()
    if not text:
        return set(default if default is not None else PORT_SET)
    out = set()
    for token in text.replace(";", ",").replace(" ", ",").split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token[1:]:                      # 支持 7777-7780（首字符可能是负号，不支持）
            lo, _, hi = token.partition("-")
            try:
                lo_i, hi_i = int(lo), int(hi)
            except ValueError:
                continue
            if lo_i <= hi_i and hi_i - lo_i <= 65535:
                out.update(range(lo_i, hi_i + 1))
            continue
        try:
            out.add(int(token))
        except ValueError:
            continue
    return out or set(default if default is not None else PORT_SET)


__all__ = ["PORTS", "BY_PORT", "PORT_SET", "LOCAL_ONLY", "describe", "proto_of",
           "udp_ports", "tcp_ports", "normalize_ports"]
