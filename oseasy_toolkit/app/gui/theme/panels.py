# -*- coding: utf-8 -*-
"""统一主题的容器与文本区：卡片面板、扁平文本框、带滚动条的日志区。"""
from __future__ import annotations

import time
import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import (font_family, trim_text)
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.scroll import SlimScrollbar
from oseasy_toolkit.config import limits, ui


class SectionCard(tk.Frame):
    """白底卡片面板：顶部标题条 + 左侧强调条 + 内容区 body。"""

    def __init__(self, parent, title="", family=None, bg=PAL.CARD,
                 border=PAL.BORDER, title_bg=PAL.PANEL_HEADER,
                 accent=PAL.ACCENT, **kw):
        tk.Frame.__init__(self, parent, bg=bg, highlightthickness=1,
                          highlightbackground=border, bd=0, **kw)
        self.section_title = title
        self.bg = bg
        self._family = family or font_family(parent) or "TkDefaultFont"
        if title:
            header = tk.Frame(self, bg=title_bg)
            header.pack(side="top", fill="x")
            tk.Frame(header, bg=accent, width=3, height=14).pack(
                side="left", padx=(8, 6), pady=6)
            self.title_label = tk.Label(
                header, text=title, bg=title_bg, fg=PAL.HEADER_DARK,
                font=(self._family, 9, "bold"), anchor="w")
            self.title_label.pack(side="left", pady=4)
            tk.Frame(self, bg=border, height=1).pack(side="top", fill="x")
        self.body = tk.Frame(self, bg=bg)
        self.body.pack(side="top", fill="both", expand=True)
        self.body.section_title = title
        self.body.bg = bg
        self.body._family = self._family


class ThemeText(tk.Text):
    """扁平文本框：白底描边，聚焦描边变蓝。"""

    def __init__(self, parent, height=3, width=30, wrap="none", family=None,
                 font_size=9, hint_key=None, **kw):
        f = family or font_family(parent) or "TkDefaultFont"
        kw.setdefault("relief", "flat")
        kw.setdefault("bd", 0)
        kw.setdefault("highlightthickness", 1)
        kw.setdefault("highlightbackground", PAL.INPUT_BORDER)
        kw.setdefault("highlightcolor", PAL.INPUT_FOCUS)
        kw.setdefault("bg", PAL.INPUT_BG)
        kw.setdefault("fg", PAL.TEXT)
        kw.setdefault("insertbackground", PAL.TEXT)
        kw.setdefault("selectbackground", PAL.SELECT_INPUT_BG)
        kw.setdefault("selectforeground", PAL.TEXT)
        kw.setdefault("font", (f, font_size))
        kw.setdefault("padx", 6)
        kw.setdefault("pady", 4)
        tk.Text.__init__(self, parent, height=height, width=width, wrap=wrap,
                         **kw)
        if hint_key:
            self.hint_key = hint_key


class ThemedLog(tk.Frame):
    """日志区：只追加输出 + 细滚动条 + 清空接口，与 LogPanel 接口一致。"""

    def __init__(self, parent, height=limits.LOG_PANEL_HEIGHT,
                 family=None, **kw):
        tk.Frame.__init__(self, parent, bg=PAL.CARD, **kw)
        self.text = tk.Text(
            self, height=height, width=24, wrap="word", state="disabled",
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=PAL.BORDER, highlightcolor=PAL.INPUT_BORDER,
            bg=PAL.LOG_BG, fg=PAL.TEXT,
            font=(ui.MONO_FAMILIES[0], ui.BASE_FONT_SIZE),
            padx=6, pady=4)
        self.scroll = SlimScrollbar(self, command=self.text.yview,
                                    bg=PAL.CARD, width=10)
        self.text.configure(yscrollcommand=self.scroll.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        for tag, cfg in ui.LOG_TAGS.items():
            self.text.tag_configure(tag, **cfg)
        name = family or font_family(self)
        if name:
            self.text.tag_configure("head", font=(name, 9, "bold"))
        self._count = 0

    def log(self, text, tag="info"):
        self.text.configure(state="normal")
        self.text.insert("end", time.strftime("[%H:%M:%S] ") + str(text) + "\n",
                         tag)
        self._count += 1
        trim_text(self.text)
        self.text.see("end")
        self.text.configure(state="disabled")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")
        self._count = 0

    def dump(self):
        return self.text.get("1.0", "end")


class ScrollFrame(tk.Frame):
    """主题化滚动容器：画布 + 内部 Frame + 细滚动条，内容放在 ``inner``。"""

    def __init__(self, parent, bg=PAL.SURFACE, **kw):
        tk.Frame.__init__(self, parent, bg=bg, **kw)
        self.bg = bg
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scroll = SlimScrollbar(self, command=self.canvas.yview, bg=bg)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner,
                                              anchor="nw")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                self.bind_all(seq, self._on_wheel, add="+")
            except tk.TclError:
                pass

    def _on_inner(self, _event=None):
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_canvas(self, event):
        try:
            self.canvas.itemconfigure(self._win, width=event.width)
        except tk.TclError:
            pass

    def _on_wheel(self, event):
        try:
            if not self.winfo_exists():
                return
            widget = self.winfo_containing(event.x_root, event.y_root)
        except (tk.TclError, KeyError):
            return
        node = widget
        while node is not None:
            if node is self:
                break
            node = getattr(node, "master", None)
        if node is not self:
            return
        if getattr(event, "num", 0) == 4:
            step = -1
        elif getattr(event, "num", 0) == 5:
            step = 1
        else:
            step = -1 if getattr(event, "delta", 0) > 0 else 1
        self.canvas.yview_scroll(step, "units")

    def scroll_to_top(self):
        try:
            self.canvas.yview_moveto(0)
        except tk.TclError:
            pass


__all__ = ["SectionCard", "ThemeText", "ThemedLog", "ScrollFrame"]
