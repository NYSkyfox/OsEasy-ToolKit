# -*- coding: utf-8 -*-
"""Agent 心跳的判定规则（1.44.3：只探空闲会话）。

从 cases/agent.py 拆出来：那个文件已到 736 行，触发了「单文件 700 行」的结构约束。
"""
from __future__ import annotations

def test_agent_heartbeat_idle_gate():
    """心跳只探空闲会话：忙或刚有收发就不发 PING，失败才判掉线（1.44.3）。"""
    import threading
    import time
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent import heartbeat as HB

    class _Bg(object):
        @staticmethod
        def post(fn):
            fn()

    class _App(object):
        bg = _Bg()

    class _Agent(object):
        def __init__(self, ok=True, last=0.0):
            self.ok, self.last_io, self.calls = ok, last, 0

        def ping(self, timeout=0):
            self.calls += 1
            return self.ok

    class _View(object):
        def __init__(self, agent, busy=0):
            self.agent, self._busy_ops = agent, busy
            self.app, self.lost = _App(), []

        def _on_lost(self, agent=None, gen=None):
            self.lost.append(gen)

    def run_once(agent, busy=0, quiet=0.0, interval=0.02, wait=0.15):
        view = _View(agent, busy)
        stop = threading.Event()
        HB.start(view, stop, interval=interval, timeout=0.05, quiet=quiet)
        time.sleep(wait)
        stop.set()
        time.sleep(0.05)
        return view

    # ① 刚刚有过收发：不发 PING（概览抓图 / 列目录期间不打扰）
    fresh = _Agent(last=time.monotonic())
    run_once(fresh, quiet=60)
    assert fresh.calls == 0, fresh.calls

    # ② 忙：不发 PING
    busy = _Agent()
    run_once(busy, busy=2)
    assert busy.calls == 0, busy.calls

    # ③ 空闲且 PING 失败：判掉线（带代号，迟到的回调会被忽略）
    idle = _Agent(ok=False)
    view = run_once(idle)
    assert idle.calls >= 1 and view.lost, (idle.calls, view.lost)

    # ④ 空闲且 PING 成功：不掉线
    alive = _Agent(ok=True)
    view = run_once(alive)
    assert alive.calls >= 1 and not view.lost, (alive.calls, view.lost)
