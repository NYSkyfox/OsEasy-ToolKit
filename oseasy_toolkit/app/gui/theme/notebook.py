# -*- coding: utf-8 -*-
"""自绘页签容器：替代 ttk.Notebook，支持深色功能区与浅色内页两套风格。

接口向 ttk.Notebook 靠拢（add / select / tab / index / bind），页面仍建在
stack 子框架下；选中页通过 grid/tkraise 切换，页签下方画强调线。
"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.tab_anim import (
    AnimatedBar, HOVER_MS, IDLE_SCALE, SLIDE_MS)

_STYLES = {
    "header": dict(
        bar_bg=PAL.HEADER_BG, tab_bg=PAL.HEADER_BG, fg=PAL.HEADER_LABEL,
        active_bg=PAL.HEADER_BG, active_fg="#ffffff", hover_bg=PAL.HEADER_MID,
        hover_fg="#ffffff", accent=PAL.ACCENT, padx=16, pady=7,
        font_size=10, content_bg=PAL.SURFACE, border=PAL.HEADER_DARK,
        highlight=1, accent_h=3, hover_bar="#8ea6c4",
        accent_scale=IDLE_SCALE,
    ),
    "light": dict(
        bar_bg=PAL.SURFACE, tab_bg=PAL.SURFACE, fg=PAL.MUTED,
        active_bg=PAL.SURFACE, active_fg=PAL.TEXT, hover_bg=PAL.HOVER,
        hover_fg=PAL.TEXT, accent=PAL.PRIMARY, padx=12, pady=5,
        font_size=9, content_bg=PAL.SURFACE, border=PAL.BORDER,
        highlight=0, accent_h=2, hover_bar=PAL.TAB_HOVER_BAR,
        accent_scale=IDLE_SCALE,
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
        self._hover_page = None
        self._layout_job = None
        self._hover_job = None
        self._paused = False
        self._tab_geom = {}          # entry index -> (x, y, w, h) 缓存
        self._theme_root = self.winfo_toplevel()
        self._strip = tk.Canvas(self.bar, height=style["accent_h"],
                                bg=style["bar_bg"], bd=0,
                                highlightthickness=0)
        self._active_bar = AnimatedBar(self._strip, style["accent_h"],
                                       style["accent"], duration=SLIDE_MS)
        self._hover_bar = AnimatedBar(self._strip, style["accent_h"],
                                      style["hover_bar"], duration=HOVER_MS)
        self._sync_strip()
        self.bar.bind("<Configure>", self._on_layout_event, add="+")
        self.bar.bind("<Motion>", self._on_pointer, add="+")
        self.bar.bind("<Leave>", self._on_leave, add="+")
        self._strip.bind("<Motion>", self._on_pointer, add="+")
        self._strip.bind("<Leave>", self._on_leave, add="+")
        try:
            self._theme_bind = self._theme_root.bind("<<ThemeChanged>>",
                                                      self._on_theme_changed,
                                                      add="+")
        except tk.TclError:
            self._theme_bind = None
        self._guard = getattr(self._theme_root, "drag_guard", None)
        if self._guard is not None:
            try:
                self._guard.subscribe(self)
            except Exception:        # noqa: BLE001
                pass
        self.bind("<Destroy>", self._on_destroy, add="+")

    def on_drag_start(self):
        self._paused = True
        for job in (self._layout_job, self._hover_job):
            if job is not None:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._hover_job = None
        self._active_bar.cancel()
        self._hover_bar.cancel()

    def on_drag_end(self):
        self._paused = False
        self._schedule_layout()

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
        self._raise_strip()
        label.hint_tab = True
        box.hint_key = text
        label.bind("<Button-1>", lambda _e, p=page: self._click(p))
        for widget in (box, label):
            widget.bind("<Configure>", self._on_layout_event, add="+")
            widget.bind("<Motion>", self._on_pointer, add="+")
            widget.bind("<Leave>", self._on_leave, add="+")
        entry = {"page": page, "text": text, "box": box, "label": label,
                 "accent": None}
        self._tabs.append(entry)
        page.grid(row=0, column=0, sticky="nsew")
        if self._current is None:
            self.select(page)
        else:
            self._show(entry, False)
        return entry

    def _click(self, page):
        self._set_hover_page(page)
        return self.select(page)

    # ------------------------------------------------------------ 下划线动画
    def _is_custom(self):
        state = getattr(self._theme_root, "_theme_state", None)
        if not isinstance(state, dict):
            return True
        return state.get("mode", "oe") == "oe"

    def _sync_strip(self):
        if not self._is_custom():
            try:
                self._strip.place_forget()
            except tk.TclError:
                pass
            return
        try:
            h = self._style["accent_h"]
            self._strip.place(x=0, rely=1.0, y=-h, relwidth=1.0, height=h)
        except tk.TclError:
            pass
        self._raise_strip()

    def _raise_strip(self):
        """把下划线 Canvas 提到页签盒之上（Canvas.lift 是 tag_raise，不能用于窗口）。"""
        try:
            self._strip.tk.call("raise", str(self._strip))
        except tk.TclError:
            pass

    def _on_theme_changed(self, _event=None):
        self._schedule_layout()

    def _on_layout_event(self, _event=None):
        self._schedule_layout()

    def _schedule_layout(self):
        if self._paused:
            return
        if self._layout_job is not None:
            try:
                self.after_cancel(self._layout_job)
            except tk.TclError:
                pass
        try:
            # 防抖：最大化/缩放会连发多个 Configure，合并成一次布局更新
            self._layout_job = self.after(30, self._run_layout)
        except tk.TclError:
            self._layout_job = None

    def _run_layout(self):
        self._layout_job = None
        if self._paused:
            return
        if not self._is_custom():
            self._hover_page = None
            self._active_bar.cancel()
            self._hover_bar.cancel()
            self._active_bar.jump(0.0, 0.0, visible=False)
            self._hover_bar.jump(0.0, 0.0, visible=False)
            try:
                self._strip.place_forget()
            except tk.TclError:
                pass
            return
        self._sync_strip()
        self._refresh_tab_geom()
        if self._active_bar._job is None:
            self._update_active(False)
        if self._hover_bar._job is None:
            self._update_hoverbar(False)

    def _refresh_tab_geom(self):
        """把每个页签 box 的 (x, y, w, h) 缓存下来，供 _pointer_page 命中判断。

        只在布局变化（Configure 防抖后）时刷新一次；Motion 事件直接读缓存，
        不再对每个页签调 4 次 winfo（页签多时每次鼠标移动都是 O(n×4) 的 Tcl 往返）。
        """
        geom = {}
        for i, entry in enumerate(self._tabs):
            box = entry["box"]
            try:
                x = box.winfo_x()
                y = box.winfo_y()
                w = box.winfo_width()
                h = box.winfo_height()
                if w > 1 and h > 1:
                    geom[i] = (x, y, w, h)
            except tk.TclError:
                continue
        self._tab_geom = geom

    def _entry_geom(self, entry, full):
        if entry is None:
            return None
        box = entry["box"]
        try:
            w = box.winfo_width()
            h = box.winfo_height()
            if w <= 1 or h <= 1:
                return None
            x = box.winfo_x()
        except tk.TclError:
            return None
        tw = float(w) if full else max(4.0, w * self._style["accent_scale"])
        tx = x + (w - tw) / 2.0
        return tx, 0.0, tw

    def _update_active(self, animate, duration=SLIDE_MS):
        if not self._is_custom():
            self._active_bar.cancel()
            self._active_bar.jump(0.0, 0.0, visible=False)
            return
        entry = self.entry_of(self._current)
        if entry is None:
            self._active_bar.jump(0.0, 0.0, visible=False)
            return
        geom = self._entry_geom(entry, self._hover_page is self._current)
        if geom is None:
            return
        if animate and self._active_bar.visible:
            self._active_bar.animate(geom[0], geom[2], duration=duration)
        else:
            self._active_bar.jump(geom[0], geom[2])

    def _update_hoverbar(self, animate):
        if not self._is_custom():
            self._hover_bar.cancel()
            self._hover_bar.jump(0.0, 0.0, visible=False)
            return
        page = self._hover_page
        entry = self.entry_of(page) if page is not None else None
        if entry is None or page is self._current:
            if self._hover_bar.visible or self._hover_bar._job is not None:
                if animate:
                    cx = self._hover_bar.x + self._hover_bar.width / 2.0
                    self._hover_bar.animate(cx, 0.0, duration=HOVER_MS)
                else:
                    self._hover_bar.jump(0.0, 0.0, visible=False)
            return
        geom = self._entry_geom(entry, True)
        if geom is None:
            return
        if not self._hover_bar.visible:
            cx = geom[0] + geom[2] / 2.0
            self._hover_bar.jump(cx, 0.0, visible=True)
        if animate:
            self._hover_bar.animate(geom[0], geom[2], duration=HOVER_MS)
        else:
            self._hover_bar.jump(geom[0], geom[2])

    def _pointer_page(self):
        try:
            rx = self.bar.winfo_pointerx()
            ry = self.bar.winfo_pointery()
            under = self.bar.winfo_containing(rx, ry)
            if under is None:
                return None
            allowed = {self.bar, self._strip}
            for entry in self._tabs:
                allowed.add(entry["box"])
                allowed.add(entry["label"])
            if under not in allowed:
                return None
            px = rx - self.bar.winfo_rootx()
            py = ry - self.bar.winfo_rooty()
        except tk.TclError:
            return None
        for i, entry in enumerate(self._tabs):
            rect = self._tab_geom.get(i)
            if rect is None:
                continue
            x, y, w, h = rect
            if x <= px < x + w and y <= py < y + h:
                return entry["page"]
        return None

    def _set_hover_page(self, page):
        if not self._is_custom():
            page = None
        if page is not None and self.entry_of(page) is None:
            page = None
        if page is self._hover_page:
            return
        self._hover_page = page
        if self._paused:
            return
        self._update_active(True, HOVER_MS)
        self._update_hoverbar(True)

    def _on_pointer(self, _event=None):
        self._set_hover_page(self._pointer_page())

    def _on_leave(self, _event=None):
        if self._hover_job is not None:
            try:
                self.after_cancel(self._hover_job)
            except tk.TclError:
                pass
        try:
            self._hover_job = self.after(25, self._after_leave)
        except tk.TclError:
            self._hover_job = None

    def _after_leave(self):
        self._hover_job = None
        self._set_hover_page(self._pointer_page())

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        for job in (self._layout_job, self._hover_job):
            if job is not None:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._hover_job = None
        self._active_bar.cancel()
        self._hover_bar.cancel()
        if getattr(self, "_guard", None) is not None:
            try:
                self._guard.unsubscribe(self)
            except Exception:        # noqa: BLE001
                pass
            self._guard = None
        if self._theme_bind is not None:
            try:
                self._theme_root.unbind("<<ThemeChanged>>", self._theme_bind)
            except tk.TclError:
                pass
            self._theme_bind = None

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
        self._update_active(True, SLIDE_MS)
        self._update_hoverbar(True)
        try:
            self.event_generate("<<NotebookTabChanged>>")
        except tk.TclError:
            pass
        return True

    def _show(self, entry, flag):
        style = self._style
        page = entry["page"]
        try:
            page._oseasy_tab_active = bool(flag)
        except Exception:
            pass
        try:
            if flag:
                entry["label"].configure(
                    bg=style["active_bg"], fg=style["active_fg"])
                entry["box"].configure(bg=style["active_bg"])
                page.grid(row=0, column=0, sticky="nsew")
                page.tkraise()
            else:
                entry["label"].configure(
                    bg=style["tab_bg"], fg=style["fg"])
                entry["box"].configure(bg=style["tab_bg"])
                page.lower()
        except tk.TclError:
            pass

    def set_text(self, which, text):
        entry = self.entry_of(which)
        if entry is None:
            return False
        entry["label"].configure(text=text)
        entry["text"] = text
        self._schedule_layout()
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
