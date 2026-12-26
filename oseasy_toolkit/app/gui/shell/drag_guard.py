# -*- coding: utf-8 -*-
"""窗口拖动守卫：识别主窗口位置拖动，拖动期间暂停动画与后台定时器。

为什么需要：Windows 上按住标题栏拖动时系统进入 modal move loop，Tk 定时器/重绘
都会与鼠标消息抢主线程；自绘主题控件多，拖动期间若动画/后台刷新还在跑，低配机
会明显滞后并在松手后追赶。这里用顶层窗口 <Configure> + 轻量位置轮询检测位置变化
（尺寸不变的移动才算是拖动，resize 不触发），防抖 140ms 后视为停手恢复。"""
from __future__ import annotations

import ctypes
import sys
import time
import tkinter as tk


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def is_dragging(widget):
    """给任意控件查询所属主窗口是否正在被拖动。"""
    try:
        root = widget.winfo_toplevel()
    except Exception:        # noqa: BLE001
        return False
    guard = getattr(root, "drag_guard", None)
    return bool(guard is not None and getattr(guard, "active", False))


class WindowDragGuard(object):
    """监听主窗口位置变化：拖动开始/结束通知订阅者。"""

    def __init__(self, app, debounce_ms=140, poll_ms=25):
        self.app = app
        self.debounce_ms = int(debounce_ms)
        self.poll_ms = int(poll_ms)
        self.active = False
        self._subs = []
        self._end_job = None
        self._poll_job = None
        self._destroyed = False
        self._last_move = 0.0
        self._win_user32 = None
        self._win_hwnd = None
        if sys.platform == "win32":
            try:
                # 用独立 WinDLL 实例设置 argtypes，避免污染其它 ctypes.windll.user32 调用方
                user32 = ctypes.WinDLL("user32")
                user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
                user32.GetAncestor.restype = ctypes.c_void_p
                user32.GetWindowRect.argtypes = [ctypes.c_void_p,
                                                 ctypes.POINTER(_RECT)]
                child = int(app.winfo_id())
                frame = user32.GetAncestor(child, 2) or child
                self._win_user32 = user32
                self._win_hwnd = int(frame)
            except Exception:        # noqa: BLE001
                self._win_user32 = None
        try:
            self._last_pos = (int(app.winfo_x()), int(app.winfo_y()))
            self._last_size = (int(app.winfo_width()), int(app.winfo_height()))
        except tk.TclError:
            self._last_pos = None
            self._last_size = None
        self._conf_bind = app.bind("<Configure>", self._on_configure, add="+")
        self._destroy_bind = app.bind("<Destroy>", self._on_app_destroy, add="+")
        self._schedule_poll()

    # ------------------------------------------------------------ 订阅
    def subscribe(self, obj):
        if obj not in self._subs:
            self._subs.append(obj)

    def unsubscribe(self, obj):
        try:
            self._subs.remove(obj)
        except ValueError:
            pass

    def is_dragging(self):
        return bool(self.active)

    # ------------------------------------------------------------ 检测
    def _on_configure(self, event=None):
        if self._destroyed:
            return
        if event is not None and event.widget is not self.app:
            return
        self._poll_once()

    def _schedule_poll(self):
        if self._destroyed:
            return
        try:
            self._poll_job = self.app.after(self.poll_ms, self._poll)
        except tk.TclError:
            self._poll_job = None

    def _poll(self):
        self._poll_job = None
        if self._destroyed:
            return
        try:
            self._poll_once()
        except tk.TclError:
            pass
        self._schedule_poll()

    def _poll_once(self):
        geom = self._win_geometry()
        if geom is None:
            try:
                pos = (int(self.app.winfo_x()), int(self.app.winfo_y()))
                size = (int(self.app.winfo_width()), int(self.app.winfo_height()))
            except tk.TclError:
                return
        else:
            pos, size = geom
        prev_pos, prev_size = self._last_pos, self._last_size
        if prev_size is not None and size != prev_size:
            # 尺寸变化 = resize（或最大化/还原），不按拖动暂停
            self._last_size = size
            self._last_pos = pos
            if self.active:
                self._finish()
            return
        self._last_size = size
        if prev_pos is not None and pos != prev_pos:
            self._last_pos = pos
            self._note_move()
        elif self.active and self._end_job is None:
            self._arm_end()

    def _win_geometry(self):
        """Windows 下直接读窗口矩形：modal move loop 中 Tk 的 <Configure> 可能延迟。"""
        user32 = self._win_user32
        if user32 is None or self._win_hwnd is None:
            return None
        try:
            rect = _RECT()
            if not user32.GetWindowRect(ctypes.c_void_p(self._win_hwnd),
                                        ctypes.byref(rect)):
                return None
            return ((int(rect.left), int(rect.top)),
                    (int(rect.right - rect.left), int(rect.bottom - rect.top)))
        except Exception:        # noqa: BLE001
            return None

    def _note_move(self):
        self._last_move = time.monotonic()
        if not self.active:
            self.active = True
            self._notify("on_drag_start")
        self._arm_end()

    def _arm_end(self):
        if self._end_job is not None:
            try:
                self.app.after_cancel(self._end_job)
            except tk.TclError:
                pass
        try:
            self._end_job = self.app.after(self.debounce_ms, self._on_end_timer)
        except tk.TclError:
            self._end_job = None

    def _on_end_timer(self):
        self._end_job = None
        if not self.active or self._destroyed:
            return
        if time.monotonic() - self._last_move >= (self.debounce_ms - 5) / 1000.0:
            self._finish()
        else:
            self._arm_end()

    def _finish(self):
        if self._end_job is not None:
            try:
                self.app.after_cancel(self._end_job)
            except tk.TclError:
                pass
            self._end_job = None
        if not self.active:
            return
        self.active = False
        self._notify("on_drag_end")

    def _notify(self, method):
        for obj in list(self._subs):
            fn = getattr(obj, method, None)
            if callable(fn):
                try:
                    fn()
                except Exception:        # noqa: BLE001 - 单个订阅者异常不影响拖动检测
                    pass

    # ------------------------------------------------------------ 收尾
    def stop(self):
        if self._destroyed:
            return
        self._destroyed = True
        for job in (self._poll_job, self._end_job):
            if job is not None:
                try:
                    self.app.after_cancel(job)
                except tk.TclError:
                    pass
        self._poll_job = self._end_job = None
        self._subs = []
        self.active = False
        try:
            self.app.unbind("<Configure>", self._conf_bind)
        except tk.TclError:
            pass

    def _on_app_destroy(self, event=None):
        if event is not None and event.widget is not self.app:
            return
        self.stop()


__all__ = ["WindowDragGuard", "is_dragging"]
