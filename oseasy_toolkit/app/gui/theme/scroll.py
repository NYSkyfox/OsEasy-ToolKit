# -*- coding: utf-8 -*-
"""细滚动条：圆角滑块 + 无箭头，配合浅色卡片界面。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.theme import palette as PAL

_MIN_THUMB = 26


class SlimScrollbar(tk.Canvas):
    """替代 ttk.Scrollbar 的自绘滚动条，接口只需 set(first, last) + command。"""

    def __init__(self, parent, orient="vertical", command=None, width=10,
                 bg=PAL.CARD, thumb=PAL.SCROLL_THUMB,
                 thumb_hover=PAL.SCROLL_THUMB_HOVER, **kw):
        self.orient = orient
        self.command = command
        self._bg = bg
        self._thumb = thumb
        self._thumb_hover = thumb_hover
        self._first = 0.0
        self._last = 1.0
        self._hover = False
        self._drag_offset = 0.0
        self._y1 = 0.0
        self._y2 = 0.0
        kw.setdefault("highlightthickness", 0)
        kw.setdefault("bd", 0)
        # Canvas 默认请求 276px 高，会把日志/滚动区的最小高度撑到 276；
        # 滚动条高度应由父布局拉伸，自己只声明 1px。
        kw.setdefault("height", 1)
        tk.Canvas.__init__(self, parent, width=width, bg=bg, cursor="",
                           **kw)
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

    def set(self, first, last):
        try:
            self._first = max(0.0, min(1.0, float(first)))
            self._last = max(self._first, min(1.0, float(last)))
        except (TypeError, ValueError):
            self._first, self._last = 0.0, 1.0
        self._redraw()

    def _length(self):
        return (max(1, int(self.winfo_width())),
                max(1, int(self.winfo_height())))

    def _scrollable(self):
        return (self._last - self._first) < 0.999

    def _thumb_span(self, length):
        span = self._last - self._first
        if length <= 0:
            return 0.0
        size = max(_MIN_THUMB, span * length)
        return min(float(length), size)

    def _redraw(self):
        try:
            w, h = self._length()
        except tk.TclError:
            return
        self.delete("thumb")
        self._y1 = self._y2 = 0.0
        if not self._scrollable():
            return
        span = self._last - self._first
        max_first = max(1e-9, 1.0 - span)
        thumb_len = self._thumb_span(h)
        start = (self._first / max_first) * max(0.0, h - thumb_len)
        y1 = max(0.0, min(h - thumb_len, start))
        y2 = y1 + thumb_len
        self._y1, self._y2 = y1, y2
        x = w / 2.0
        color = self._thumb_hover if self._hover else self._thumb
        self.create_line(x, y1 + 3, x, y2 - 3, fill=color, width=6,
                         capstyle=tk.ROUND)

    def _on_enter(self, _event=None):
        self._hover = True
        self.configure(cursor="hand2")
        self._redraw()

    def _on_leave(self, _event=None):
        self._hover = False
        self.configure(cursor="")
        self._redraw()

    def _moveto(self, y1, h, thumb_len):
        span = self._last - self._first
        max_first = max(1e-9, 1.0 - span)
        travel = max(1.0, h - thumb_len)
        frac = max(0.0, min(1.0, y1 / travel)) * max_first
        if self.command is not None:
            self.command("moveto", frac)

    def _on_press(self, event):
        if not self._scrollable():
            return
        _w, h = self._length()
        thumb_len = self._thumb_span(h)
        if self._y1 <= event.y <= self._y2:
            self._drag_offset = event.y - self._y1
        else:
            self._drag_offset = thumb_len / 2.0
            self._moveto(event.y - self._drag_offset, h, thumb_len)

    def _on_drag(self, event):
        if not self._scrollable():
            return
        _w, h = self._length()
        thumb_len = self._thumb_span(h)
        self._moveto(event.y - self._drag_offset, h, thumb_len)

    def _on_release(self, _event=None):
        self._drag_offset = 0.0


__all__ = ["SlimScrollbar"]
