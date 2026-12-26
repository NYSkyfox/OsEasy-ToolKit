# -*- coding: utf-8 -*-
"""模态 grab 看门狗：主窗口最小化时释放子窗 grab，还原后交还。"""
from __future__ import annotations

import tkinter as tk

#: 看门狗轮询间隔（毫秒）
WATCH_INTERVAL_MS = 1500


class GrabWatchdog(object):
    """最后一道保险：任何遗留的 grab 都不能把主窗口锁死。

    正常的对话框（扫描、输入框）自己会在 Unmap/Map 上放/收 grab；这里兜底处理
    最小化期间握着 grab 的子窗——否则主窗口还原不了、任务栏也关不掉。
    """

    def __init__(self, app, interval_ms=WATCH_INTERVAL_MS):
        self.app = app
        self.interval_ms = interval_ms
        self.after_id = None
        self.held_by_watch = False

    def start(self):
        self.after_id = None
        self._tick()
        return self.after_id

    def stop(self):
        if self.after_id is not None:
            try:
                self.app.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None

    def _tick(self):
        self.after_id = None
        guard = getattr(self.app, "drag_guard", None)
        if not (guard is not None and getattr(guard, "active", False)):
            self._apply()
        try:
            self.after_id = self.app.after(self.interval_ms, self._tick)
        except tk.TclError:
            pass

    def _apply(self):
        try:
            current = str(self.app.tk.call("grab", "current") or "")
        except Exception:
            current = ""
        try:
            iconic = self.app.state() == "iconic" or not self.app.winfo_ismapped()
        except Exception:
            iconic = False
        try:
            if iconic and current:
                self.app.tk.call("grab", "release", current)
                self.held_by_watch = True
            elif not iconic and self.held_by_watch:
                self.held_by_watch = False
                if current:
                    self.app.tk.call("grab", "set", current)
        except Exception:
            self.held_by_watch = False


__all__ = ["GrabWatchdog", "WATCH_INTERVAL_MS"]
