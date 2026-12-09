# -*- coding: utf-8 -*-
"""广播探测器（自动监听）的用例：命中、冷却、取消勾选不许卡界面。

从 cases/channels.py 拆出来（1.28.33）：那个文件已经 731 行，触发了「单文件 700 行」
的结构约束。本模块只装 watchdog 相关断言，收流/播放器/DHCP 之类仍留在 channels.py。
"""
from __future__ import annotations

import socket
import struct
import threading
import time


def test_broadcast_watchdog():
    """全局探测器：回环打一包就命中；没配置时只等待，不把线程带死。"""
    import socket as _socket
    from oseasy_toolkit.features.screencast import watchdog as W

    cfg = {"group": "127.0.0.1", "udp": 17803, "join_group": False,
           "teacher": "127.0.0.1"}
    found = []
    wd = W.Watchdog(lambda: cfg, found.append, probe_timeout=1.0, gap=0.1)
    assert wd.armed is False, "未 start 时不该算已武装"
    wd.start()
    assert wd.armed is True
    # UDP 探测有 bind 竞态：在超时内反复打，别只发一包
    tx = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
    try:
        deadline = time.time() + 5
        while time.time() < deadline and not found:
            tx.sendto(b"x" * 7, ("127.0.0.1", 17803))
            time.sleep(0.05)
    finally:
        tx.close()
    wd.stop()
    assert found and found[0]["bytes"] == 7, found
    assert wd.hits == 1 and wd.probes >= 1, (wd.hits, wd.probes)
    assert wd.armed is False, "stop 之后不该还算武装"
    assert "监听" in wd.describe(), wd.describe()

    # 没有配置（还不知道教师机）：只等待，不抛异常、不自增命中
    wd2 = W.Watchdog(lambda: None, found.append, probe_timeout=0.2, gap=0.05)
    wd2.start()
    time.sleep(0.3)
    wd2.stop()
    assert wd2.hits == 0, wd2.hits
    assert wd2.last_error is None, wd2.last_error


def test_broadcast_watchdog_stop_is_fast():
    """取消勾选「自动监听」不许卡界面：stop() 必须是纯置位，不等线程。

    实机现象：勾上再取消勾选，整个界面冻一下再恢复。原因是 stop() 在 Tk 主线程上
    join 探测线程最多 2 秒，而探测线程当时正卡在 3 秒的 recvfrom 里。
    """
    from oseasy_toolkit.features.screencast import watchdog

    hits = []
    dog = watchdog.Watchdog(
        lambda: {"group": "239.2.2.2", "udp": 28772, "local": "127.0.0.1",
                 "join_group": False},
        lambda info: hits.append(info), probe_timeout=3.0)
    try:
        dog.start()
        time.sleep(0.25)
        assert dog.armed
        started = time.perf_counter()
        dog.stop()
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        assert elapsed_ms < 50, "stop() 阻塞了 %.0f ms" % elapsed_ms
        assert dog.armed is False, "置位后不该再算监听中"
        # 线程自己要在分片超时（200 ms）量级内退干净
        deadline = time.time() + 2.0
        while time.time() < deadline and dog._thread.is_alive():
            time.sleep(0.01)
        assert not dog._thread.is_alive(), "探测线程没退出"
        # 立刻重新勾上也要能起来
        dog.start()
        assert dog.armed
    finally:
        dog.stop(wait=True)

    # probe_once 自己也要能被叫停：整段超时 3 s，置位后应远早于此返回
    stop = threading.Event()
    stop.set()
    started = time.perf_counter()
    assert watchdog.probe_once("239.2.2.2", 28773, local="127.0.0.1",
                               join_group=False, timeout=3.0, stop=stop) is None
    assert (time.perf_counter() - started) * 1000.0 < 100, "probe_once 没看 stop"
