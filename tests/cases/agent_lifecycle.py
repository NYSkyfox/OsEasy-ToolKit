# -*- coding: utf-8 -*-
"""Agent 存活语义与共享通道（1.29.0）。

三件事必须钉住，它们是这一版的核心承诺：

  1. **主动断开**：BYE → 脚本回 BYEOK → 清理自身 → 退出（内存执行无文件可删）；
  2. **异常断开**：脚本不退，按 RECONNECT_S 重连；工具箱侧监听不撤；
  3. **共享通道**：一个脚本服务 + 一个反连端口，所有目标共用 —— 端口稳定才谈得上
     「工具箱重启后等目标机自己回来」。
"""
from __future__ import annotations

import base64
import socket
import tempfile
import time

from oseasy_toolkit.features.agent import templates as TPS
from oseasy_toolkit.features.agent import templates_py as TPY
from oseasy_toolkit.features.agent.hub import AgentHub
from oseasy_toolkit.features.agent.listener import parse_greeting


def test_agent_scripts_keepalive():
    """两版脚本都要有：重连循环、BYE 清理、HELLO3、协议版本。"""
    ps = TPS.build_agent_script("10.0.0.5", 4444).decode("utf-8")
    py = TPY.build_py_script("10.0.0.5", 4444).decode("utf-8")
    # 两版的写法不同（PS 用小写变量 $reconnect，Python 用常量 RECONNECT），
    # 这里只认「各自语言里真正存在的那一个」，避免把大小写当成契约。
    for text, name, reconn in ((ps, "PowerShell", "$reconnect"),
                               (py, "Python", "RECONNECT")):
        for token in ("HELLO3", "BYEOK", reconn, "VER"):
            assert token in text, "%s 脚本缺少 %s" % (name, token)
        assert str(TPS.PROTO_VERSION) in text, name
    # 主动断开才清理：两版都要有「删自身」的实现，并且内存执行时是 no-op
    assert "CleanSelf" in ps and "Remove-Item" in ps
    assert "_clean_self" in py and "os.remove" in py
    # 异常断开保活：循环里必须有 sleep + continue，不能 break 后退出
    assert "Start-Sleep -Seconds $reconnect" in ps
    assert "time.sleep(RECONNECT)" in py
    # Python 版提权自检的 NameError（1.29.0 修的）不能再回来
    assert "_elev_info(user)" in py and "_elev_info()" not in py


def test_greeting_three_shapes():
    """三种历史握手都要认：HELLO / HELLO64 / HELLO3（带版本）。"""
    b = lambda s: base64.b64encode(s.encode("utf-8")).decode("ascii")
    v3 = parse_greeting(("HELLO3 " + b("3|LAB\\student|1|LAB-PC")).encode())
    assert (v3["version"], v3["user"], v3["host"]) == (3, "LAB\\student", "LAB-PC"), v3
    v2 = parse_greeting(("HELLO64 " + b("张三|1|PC-01")).encode())
    assert (v2["version"], v2["host"]) == (1, "PC-01"), v2
    v1 = parse_greeting(b"HELLO lab\\s|1|X")
    assert (v1["version"], v1["host"]) == (1, "X"), v1


def test_hub_shares_one_port():
    """共享通道：一个 HTTP 服务挂两份脚本、一个反连端口收所有连接。"""
    seen = []
    hub = AgentHub(bind="127.0.0.1", on_agent=lambda a: seen.append(a))
    ports = hub.start("127.0.0.1")
    try:
        import urllib.request
        for path, token in (("/agent.ps1", b"HELLO3"), ("/agent.py", b"HELLO3")):
            body = urllib.request.urlopen(
                "http://127.0.0.1:%d%s" % (ports["http"], path), timeout=5).read()
            assert token in body, (path, body[:60])
        # 同一端口连两台（HELLO3 里主机名不同）
        from fixtures.fake_agent import FakeAgent
        b = lambda s: base64.b64encode(s.encode()).decode()
        roots = [tempfile.mkdtemp(), tempfile.mkdtemp()]
        agents = [FakeAgent(roots[0], greeting="HELLO3 " + b("3|a|1|PC-A")),
                  FakeAgent(roots[1], greeting="HELLO3 " + b("3|b|1|PC-B"))]
        for one in agents:
            one.connect("127.0.0.1", ports["rev"])
        end = time.time() + 5
        while time.time() < end and len(seen) < 2:
            time.sleep(0.05)
        assert len(seen) == 2, "共享端口没有同时接住两台：%d" % len(seen)
        hosts = sorted(a.host for a in seen)
        assert hosts == ["PC-A", "PC-B"], hosts
    finally:
        hub.stop()


def test_bye_handshake_and_cleanup():
    """BYE 必须有回执；客户端据此确认「目标端会清理并退出」。"""
    from oseasy_toolkit.features.agent.client import Agent
    from oseasy_toolkit.features.agent.listener import AgentListener
    got = []
    # 监听端让 AgentListener 自己挑端口，测试扮演「目标机」从外面连进来
    listener = AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    port = listener.port

    def serve():
        conn = socket.create_connection(("127.0.0.1", port), timeout=5)
        conn.sendall(b"HELLO3 " + base64.b64encode(b"3|a|1|PC") + b"\n")
        line = conn.recv(64)
        got.append(line.strip())
        conn.sendall(b"BYEOK\n")
        conn.close()

    import threading
    threading.Thread(target=serve, daemon=True).start()
    assert listener.wait(5), "没有接住测试连接"
    agent = listener.agent
    assert agent.host == "PC" and agent.version == 3, (agent.host, agent.version)
    assert agent.bye() is True, "没等到 BYEOK"
    assert got and got[0] == b"BYE", got
    listener.stop()



def test_hub_start_is_idempotent():
    """并发 start() 不许重建端口：否则先建好的监听被第二个线程关掉，脚本全连不上。"""
    import threading as _th
    hub = AgentHub(bind="127.0.0.1", on_agent=lambda a: None)
    try:
        first = hub.start("127.0.0.1")
        results = []
        threads = [_th.Thread(target=lambda: results.append(hub.start("127.0.0.1")))
                   for _ in range(8)]
        for one in threads:
            one.start()
        for one in threads:
            one.join(10)
        assert len(results) == 8, len(results)
        assert all(one == first for one in results), (first, results)
        assert hub.ports() == first and hub.running
    finally:
        hub.stop()
