# -*- coding: utf-8 -*-
"""自绘页签容器：替代 ttk.Notebook，支持深色功能区与浅色内页两套风格。

接口向 ttk.Notebook 靠拢（add / select / tab / index / bind），页面仍建在
stack 子框架下；选中页通过 grid/tkraise 切换，页签下方画强调线。
"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL

_STYLES = {
    "header": dict(
        bar_bg=PAL.HEADER_BG, tab_bg=PAL.HEADER_BG, fg=PAL.HEADER_LABEL,
        active_bg=PAL.HEADER_BG, active_fg="#ffffff", hover_bg=PAL.HEADER_MID,
        hover_fg="#ffffff", accent=PAL.ACCENT, padx=16, pady=7,
        font_size=10, content_bg=PAL.SURFACE, border=PAL.HEADER_DARK,
        highlight=1, accent_h=3,
    ),
    "light": dict(
        bar_bg=PAL.SURFACE, tab_bg=PAL.SURFACE, fg=PAL.MUTED,
        active_bg=PAL.SURFACE, active_fg=PAL.TEXT, hover_bg=PAL.HOVER,
        hover_fg=PAL.TEXT, accent=PAL.PRIMARY, padx=12, pady=5,
        font_size=9, content_bg=PAL.SURFACE, border=PAL.BORDER,
        highlight=0, accent_h=2,
    ),
}


class ThemeTabs(tk.Frame):
    """自绘页签行 + 页面栈；variant 取 header 或 light。"""

    def __init__(self, parent, variant="light", family=None, **kw):
        style = _STYLES.get(variant, _STYLES["light"])
        self._style = style
        self.variant = variant
        self._family = family or font_family(parent) or "TkDefaultFont"
        tk.Frame.__init__(self, parent, bg=style["content_bg"], **kw)
        self._tabs = []
        self._current = None
        self.bar = tk.Frame(self, bg=style["bar_bg"])
        self.bar.pack(side="top", fill="x")
        self.stack = tk.Frame(
            self, bg=style["content_bg"],
            highlightthickness=style["highlight"],
            highlightbackground=style["border"])
        self.stack.pack(side="top", fill="both", expand=True)
        self.stack.rowconfigure(0, weight=1)
        self.stack.columnconfigure(0, weight=1)

    # ------------------------------------------------------------ 页签管理
    def add(self, page, text):
        if page.master is not self.stack:
            raise ValueError("页签页面必须建在 ThemeTabs.stack 下：%r" % (page,))
        style = self._style
        box = tk.Frame(self.bar, bg=style["tab_bg"])
        box.pack(side="left", padx=(0, 1), pady=(2, 0))
        label = tk.Label(
            box, text=text, bg=style["tab_bg"], fg=style["fg"],
            padx=style["padx"], pady=style["pady"], bd=0, cursor="hand2",
            font=(self._family, style["font_size"]))
        label.pack(side="top")
        accent = tk.Frame(box, height=style["accent_h"],
                          bg=style["bar_bg"])
        accent.pack(side="bottom", fill="x")
        label.hint_tab = True
        box.hint_key = text
        accent.hint_key = text
        label.bind("<Button-1>", lambda _e, p=page: self.select(p))
        label.bind("<Enter>", lambda _e, p=page: self._hover(page, True))
        label.bind("<Leave>", lambda _e, p=page: self._hover(page, False))
        entry = {"page": page, "text": text, "box": box, "label": label,
                 "accent": accent}
        self._tabs.append(entry)
        page.grid(row=0, column=0, sticky="nsew")
        if self._current is None:
            self.select(page)
        else:
            self._show(entry, False)
        return entry

    def _hover(self, page, inside):
        entry = self.entry_of(page)
        if entry is None:
            return
        if entry["page"] is self._current:
            return
        style = self._style
        try:
            if inside:
                entry["label"].configure(bg=style["hover_bg"],
                                         fg=style["hover_fg"])
                entry["box"].configure(bg=style["hover_bg"])
            else:
                entry["label"].configure(bg=style["tab_bg"], fg=style["fg"])
                entry["box"].configure(bg=style["tab_bg"])
        except tk.TclError:
            pass

    def select(self, which=None):
        """不传参数返回当前页面控件；传页面/序号切换选中页。"""
        if which is None:
            return self._current
        page = self.page_of(which)
        if page is None:
            return False
        if page is self._current:
            return True
        self._current = page
        for entry in self._tabs:
            self._show(entry, entry["page"] is page)
        try:
            self.event_generate("<<NotebookTabChanged>>")
        except tk.TclError:
            pass
        return True

    def _show(self, entry, flag):
        style = self._style
        page = entry["page"]
        try:
            if flag:
                entry["label"].configure(
                    bg=style["active_bg"], fg=style["active_fg"],
                    font=(self._family, style["font_size"], "bold"))
                entry["box"].configure(bg=style["active_bg"])
                entry["accent"].configure(bg=style["accent"])
                page.grid(row=0, column=0, sticky="nsew")
                page.tkraise()
            else:
                entry["label"].configure(
                    bg=style["tab_bg"], fg=style["fg"],
                    font=(self._family, style["font_size"]))
                entry["box"].configure(bg=style["tab_bg"])
                entry["accent"].configure(bg=style["bar_bg"])
                page.grid_remove()
        except tk.TclError:
            pass

    def set_text(self, which, text):
        entry = self.entry_of(which)
        if entry is None:
            return False
        entry["label"].configure(text=text)
        entry["text"] = text
        return True

    # ------------------------------------------------------------ 查询
    def tabs(self):
        return tuple(str(entry["page"]) for entry in self._tabs)

    def pages(self):
        return tuple(entry["page"] for entry in self._tabs)

    def count(self):
        return len(self._tabs)

    def tab(self, index, option="text"):
        entry = self.entry_of(index)
        if entry is None:
            raise IndexError("没有第 %r 个页签" % (index,))
        if option in ("text", "page"):
            return entry[option]
        raise ValueError("不认识的页签属性：%r" % (option,))

    def index(self, which="current"):
        if which == "current":
            which = self._current
        page = self.page_of(which)
        for idx, entry in enumerate(self._tabs):
            if entry["page"] is page:
                return idx
        return -1

    def current_page(self):
        return self._current

    def page_of(self, which):
        if which is None:
            return None
        if isinstance(which, bool):
            return None
        if isinstance(which, int):
            if 0 <= which < len(self._tabs):
                return self._tabs[which]["page"]
            return None
        for entry in self._tabs:
            if entry["page"] is which or str(entry["page"]) == str(which):
                return entry["page"]
        return None

    def entry_of(self, which):
        page = self.page_of(which)
        for entry in self._tabs:
            if entry["page"] is page:
                return entry
        return None


__all__ = ["ThemeTabs"]
