# -*- coding: utf-8 -*-
"""深色标题栏控件：左侧标题/副标题，右侧留给页面按需添加控件。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette


class HeaderBar(tk.Frame):
    """仿桌面应用标题栏的深色横条。

    用法::

        bar = HeaderBar(parent, "标题", "副标题", family=family)
        bar.add_right(tk.Label(bar, text="状态"), padx=(6, 12))
    """

    def __init__(self, parent, title, subtitle="", height=44,
                 bg=palette.HEADER_BG, fg="#ffffff",
                 subtitle_fg=palette.HEADER_SUB, family=None,
                 title_size=13, subtitle_size=9):
        tk.Frame.__init__(self, parent, bg=bg, height=height)
        self.grid_propagate(False)
        self.pack_propagate(False)
        self.bg = bg
        self.family = family or font_family(self) or "TkDefaultFont"
        self.title_label = tk.Label(
            self, text=title, bg=bg, fg=fg,
            font=(self.family, title_size, "bold"))
        self.title_label.pack(side="left", padx=(12, 8))
        self.subtitle_label = tk.Label(
            self, text=subtitle, bg=bg, fg=subtitle_fg,
            font=(self.family, subtitle_size))
        self.subtitle_label.pack(side="left")

    def add_right(self, widget, **kwargs):
        """把控件贴右侧排入标题栏（pack 的次序仍是先加的在最右）。"""
        widget.pack(side="right", **kwargs)
        return widget


__all__ = ["HeaderBar"]
