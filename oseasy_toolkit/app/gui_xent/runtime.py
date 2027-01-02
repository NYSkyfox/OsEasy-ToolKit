# -*- coding: utf-8 -*-
"""GUI 后台任务运行时：线程、停止事件与退出清理。"""
from __future__ import annotations

import threading
import traceback


class AppRuntime(object):
    """收集后台线程和可停止事件；不含任何 Tk / xenthon 依赖。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._threads = []
        self._stopping = threading.Event()
        self._scan_stop = None
        self._udp_stops = {}

    @property
    def stopping(self):
        return self._stopping.is_set()

    def spawn(self, fn, name="xent-worker"):
        """启动 daemon 线程；异常只打印，不让后台线程静默死掉。"""
        def run():
            try:
                fn()
            except BaseException:      # noqa: BLE001 - 工作线程错误不能拖垮进程
                traceback.print_exc()

        thread = threading.Thread(target=run, name=name, daemon=True)
        with self._lock:
            self._threads = [one for one in self._threads if one.is_alive()]
            self._threads.append(thread)
        thread.start()
        return thread

    def new_scan_stop(self):
        event = threading.Event()
        self._scan_stop = event
        return event

    def stop_scan(self):
        if self._scan_stop is not None:
            self._scan_stop.set()

    def new_udp_stop(self, key):
        event = threading.Event()
        self._udp_stops[key] = event
        return event

    def stop_udp(self, key):
        event = self._udp_stops.get(key)
        if event is not None:
            event.set()

    def stop(self):
        """退出时通知所有长任务停止。"""
        self._stopping.set()
        self.stop_scan()
        for event in list(self._udp_stops.values()):
            event.set()


__all__ = ["AppRuntime"]
