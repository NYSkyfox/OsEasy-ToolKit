# -*- coding: utf-8 -*-
"""Agent 投放的「发不出去」判定：9030 没监听要立刻报错，而不是等反连超时。

背景（1.28.34）：目标机 MMPC 服务没启动时，9030 根本没有监听；UDP 没有握手，
killallproc 发出去在本地也算「成功」，旧实现只看到 sent=True 就进入「等待反连」，
白等 max(10, wait) 秒才有结论。现场那句「由于目标计算机积极拒绝，无法连接」
正是目标机回的 ICMP 端口不可达（Windows 10061 / 10054，Linux ECONNREFUSED），
以前发完就关 socket，没人去收。
"""
from __future__ import annotations

import os
import socket
import threading
import time

from oseasy_toolkit.core import transport as BUS
from oseasy_toolkit.features.udp import mmpc9030 as S


def test_error_kind():
    """各家表述都要认出「端口没监听 / 不可达」，认不出得老实返回空。"""
    cases = [
        ("recv: [WinError 10054] 远程主机强迫关闭了一个现有的连接。", BUS.KIND_REFUSED),
        ("recv: [WinError 10061] 由于目标计算机积极拒绝，无法连接。", BUS.KIND_REFUSED),
        ("recv: [Errno 111] Connection refused", BUS.KIND_REFUSED),
        ("recv: [Errno 104] Connection reset by peer", BUS.KIND_REFUSED),
        ("recv: [WinError 10065] 没有到主机的路由。", BUS.KIND_UNREACH),
        ("recv: [Errno 113] No route to host", BUS.KIND_UNREACH),
        ("recv: [Errno 101] Network is unreachable", BUS.KIND_UNREACH),
        # 认不出来的不能瞎判：静默丢包（防火墙）是另一回事
        ("send: [Errno 9] Bad file descriptor", ""),
        ("", ""),
        (None, ""),
    ]
    for text, want in cases:
        got = BUS.error_kind(text)
        assert got == want, (text, got, want)


def test_deploy_blocker():
    """只有「确定连不上」才拦；认不出的仍按老流程等反连。"""
    ok = {"sent": True, "error": "", "kind": BUS.KIND_OK}
    assert S.deploy_blocker("10.0.0.9", ok) == ""
    silent = {"sent": True, "error": "", "kind": BUS.KIND_SILENT}
    assert S.deploy_blocker("10.0.0.9", silent) == "", "静默丢包不许误判"
    refused = {"sent": True, "kind": BUS.KIND_REFUSED,
               "error": "recv: [WinError 10061] 由于目标计算机积极拒绝，无法连接。"}
    msg = S.deploy_blocker("10.0.0.9", refused)
    for token in ("9030", "MMPC", "10.0.0.9", "没有监听"):
        assert token in msg, msg
    unreach = {"sent": True, "kind": BUS.KIND_UNREACH, "error": "recv: [Errno 113]"}
    assert "不可达" in S.deploy_blocker("10.0.0.9", unreach)
    not_sent = {"sent": False, "kind": BUS.KIND_SEND, "error": "send: boom"}
    assert "没有发出去" in S.deploy_blocker("10.0.0.9", not_sent)
    send_err = {"sent": True, "kind": BUS.KIND_SEND, "error": "send: boom"}
    assert "发送出错" in S.deploy_blocker("h", send_err)


def test_deploy_watch_window():
    """发完之后必须在同一个 socket 上留一个短接收窗口，否则 ICMP 拒绝没人接。"""
    seen = []
    orig = BUS.send_datagram

    def fake(host, port, data, **kw):
        seen.append((host, port, kw))
        return {"host": host, "port": port, "payload": "", "bytes": len(data),
                "sent": True, "replies": [], "kind": BUS.KIND_REFUSED,
                "error": "recv: [WinError 10054] 远程主机强迫关闭了一个现有的连接。"}

    BUS.send_datagram = fake
    try:
        res = S.deploy_agent_cmd3("10.0.0.9", "powershell -c 1")
        S.deploy_agent_cmd3("10.0.0.9", "pwsh", timeout=0.2)
    finally:
        BUS.send_datagram = orig
    assert res["kind"] == BUS.KIND_REFUSED, res
    assert res["cmd3"] == "powershell -c 1", res
    host, port, kw = seen[0]
    assert host == "10.0.0.9" and port == S.UDP_PORT == 9030
    assert kw["want_reply"] is True, kw          # 要收，才接得到 ICMP 错误
    assert kw["drain"] is False, kw              # 不空等到超时
    assert 0 < kw["timeout"] <= S.DEPLOY_WATCH, kw
    # 调用方给的 timeout 是上限：更小的窗口不能被放大回去
    assert seen[1][2]["timeout"] <= 0.2, seen[1][2]
    assert S.deploy_blocker("10.0.0.9", res) != ""


def test_deploy_send_is_fast():
    """真往一个关掉的本地端口发：不许卡住、不许抛，kind 只许是"没回应/拒绝"。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()                    # 端口随即空出来：发过去就是"没人监听"
    t0 = time.time()
    res = S.deploy_agent_cmd3("127.0.0.1", "echo ok", port=port,
                              watch=0.3, timeout=0.3)
    dt = time.time() - t0
    assert res["sent"] is True, res
    assert dt < 1.0, "发送 + 接收窗口耗时 %.2fs，窗口没生效？" % dt
    assert res["kind"] in ("", BUS.KIND_SILENT, BUS.KIND_REFUSED), res
    # 本机（Linux）能真的把 ICMP 拒绝捞出来：probe_refusal=True 会先 connect 对端，
    # 未连接的 UDP socket 收不到 ICMP，连接过的才会以 ECONNREFUSED 报回来。
    if os.name != "nt":
        assert res["kind"] == BUS.KIND_REFUSED, res
        assert "没有监听" in S.deploy_blocker("127.0.0.1", res)


def test_deploy_listening_not_blocked():
    """目标 9030 有监听（哪怕不回包）就不许判死：那是「等服务」，不是「发不出去」。"""
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    srv.settimeout(3)
    port = srv.getsockname()[1]
    got = {"n": 0}

    def serve():
        try:
            srv.recvfrom(4096)          # 收到就算通，故意不回包
            got["n"] = 1
        except OSError:
            pass

    threading.Thread(target=serve, daemon=True).start()
    try:
        res = S.deploy_agent_cmd3("127.0.0.1", "echo ok", port=port,
                                  watch=0.3, timeout=0.3)
    finally:
        srv.close()
    assert res["sent"] is True, res
    assert res["kind"] in ("", BUS.KIND_SILENT, BUS.KIND_OK), res
    assert S.deploy_blocker("127.0.0.1", res) == "", "有监听却被判死了"
