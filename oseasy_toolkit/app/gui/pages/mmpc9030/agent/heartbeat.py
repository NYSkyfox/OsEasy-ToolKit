# -*- coding: utf-8 -*-
"""心跳：每个目标一条线程，5 秒一次 PING，失败即判掉线（1.33.0 从 targetview 抽出）。

为什么单独一个文件：

  * **只能有一条**。原来每次重连都新起一条，而旧的那条要等 wait() 返回后才看
    view.agent —— 新连接已经接上，于是它也继续跑：线程按重连次数累积，PING 频率
    与误判概率一起翻倍。现在用「代号」（gen）换代，旧线程下一轮自己退出。
  * **掉线要认人**。判死回调带上是哪条 agent、哪一代：迟到的回调不能把刚接上的
    新连接判成断开。
  * targetview 已经贴着 760 行的结构上限，这段状态机放在这里更好读。
"""
from __future__ import annotations

import threading
import time

#: 心跳间隔与单次 PING 超时（秒）
INTERVAL_S = 5.0
#: 超时从 3 秒放宽到 8 秒：目标端一次 Get-ChildItem / 抓屏就可能超过 3 秒
PING_TIMEOUT_S = 8.0
#: 最近这么多秒内有过收发就认为会话活跃，不发 PING（1.44.3）
QUIET_S = 20.0


def start(view, stop_event, interval=INTERVAL_S, timeout=PING_TIMEOUT_S,
          quiet=QUIET_S):
    """起一条心跳线程；已有存活的那条就什么都不做（代号不变）。

    view 需要提供：agent、_busy_ops、app.bg.post、_on_lost(agent, gen)、_watch_gen。
    """
    old = view.__dict__.get("_watch_thread")
    if old is not None and old.is_alive():
        return old
    gen = view.__dict__.get("_watch_gen", 0) + 1
    view._watch_gen = gen

    def loop():
        while not stop_event.wait(interval):
            if gen != getattr(view, "_watch_gen", gen):
                return                   # 已经换代：这条是旧线程，退出
            agent = view.agent
            if agent is None:
                return
            if getattr(view, "_busy_ops", 0):
                # 代理正忙（EXEC 长命令 / 大文件传输）：PS 版 EXEC 没有目标端超时，
                # 这时发 PING 只会排在它后面，等成超时就被误判成掉线。下一轮再探。
                continue
            # 只探测真正空闲的会话：刚连上要抓图/取 INFO，浏览 C 盘根目录要
            # Get-ChildItem，这些都会把 PING 排在后面。之前 3 秒超时正是这样
            # 把刚连上的会话判死，于是「连上 → 掉线 → 重连」反复（1.44.3）。
            last = getattr(agent, "last_io", 0.0) or 0.0
            if last and (time.monotonic() - last) < quiet:
                continue
            if not agent.ping(timeout):
                view.app.bg.post(lambda a=agent, g=gen: view._on_lost(a, g))
                return

    thread = threading.Thread(target=loop, name="agent-watch", daemon=True)
    view._watch_thread = thread
    thread.start()
    return thread


__all__ = ["INTERVAL_S", "PING_TIMEOUT_S", "QUIET_S", "start"]
