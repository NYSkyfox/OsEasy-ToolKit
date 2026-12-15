# -*- coding: utf-8 -*-
"""退出时并发关闭所有目标（1.34.1 从 agent/tab.py 抽出）。

为什么并发：每台目标的 shutdown() 内部要发 BYE 并等回执（上限 2 秒），串行关
100 台就是 200 秒的冻结——用户看到的是「点了退出，窗口卡住两分钟」。
现在全部同时起，只等一个总预算（limits.SHUTDOWN_BUDGET_S），超时的记一条日志。
"""
from __future__ import annotations

import threading
import time


def _quiet(view):
    """单目标关闭：任何异常都不许打断别人。"""
    try:
        view.shutdown()
    except Exception:                # noqa: BLE001 - 退出流程不因单点失败中断
        pass


def stop_with_timeout(label, fn, log, timeout=2.0):
    """在子线程里关服务并限时等待，结果写日志（R36）。

    退出时既不能冻结界面，也要尽量把 listener / HTTP 服务端关干净；
    session.stop() 内部按 0.5s 轮询，多目标串行关会明显变慢。
    """
    err = []

    def run():
        try:
            fn()
        except Exception as exc:      # noqa: BLE001 - 关闭失败只记录
            err.append(exc)

    thread = threading.Thread(target=run, name="shutdown-" + label, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        if log is not None:
            log("%s 超过 %.1fs 未关闭，已放弃等待" % (label, timeout), "warn")
        return False
    if err:
        if log is not None:
            log("%s 关闭失败: %s" % (label, err[0]), "err")
        return False
    return True


def shutdown_targets(views, log=None, budget=3.0):
    """并发关闭 views；返回 [(view, 是否按时关完)]，超时的也写一条日志。"""
    views = list(views or [])
    if not views:
        return []
    started = []
    for view in views:
        thread = threading.Thread(target=_quiet, args=(view,),
                                  name="shutdown-call", daemon=True)
        thread.start()
        started.append((thread, view))
    deadline = time.time() + float(budget)
    out = []
    for thread, view in started:
        thread.join(max(0.0, deadline - time.time()))
        ok = not thread.is_alive()
        if not ok and log is not None:
            try:
                label = view.label() if hasattr(view, "label") else "目标"
                log("%s 超过 %.0fs 未关闭，已放弃等待" % (label, budget), "warn")
            except Exception:        # noqa: BLE001
                pass
        out.append((view, ok))
    return out


__all__ = ["shutdown_targets", "stop_with_timeout"]
