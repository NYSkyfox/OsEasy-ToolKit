# -*- coding: utf-8 -*-
"""主 Notebook：ttk 页签条 + 常驻页面栈。

为什么不用 ttk.Notebook 直接管理页面：切页时它会把整页控件取消地图再重新地图，
页面控件上百个时一次切换要几十到上百毫秒；而且 ttk 选页本身会重绘整块内容区。
这里把 ttk.Notebook 压缩成顶部页签条（只挂轻量占位页，保留原主题外观和页签
下划线动画），真实页面放在下方独立的常驻栈里，用 tkraise 切换，避免整页重绘。
对外保留 add/insert/forget/select/index/tabs/tab 与事件语义。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.style import theme as _theme


class StackNotebook(ttk.Frame):
    """ttk 页签条 + 常驻页面栈（替换主窗口的 ttk.Notebook）。"""

    def __init__(self, master=None, **kw):
        ttk.Frame.__init__(self, master, **kw)
        self._entries = []          # [{page, title, placeholder}]
        self._current_entry = None
        self._syncing = False
        # ttk.Notebook 只保留页签条：高度由主题页签自然高度决定（占位页 1x1）
        self._strip = ttk.Notebook(self)
        self._tab_underline = getattr(self._strip, "_tab_underline", None)
        self._strip.pack(side="top", fill="x")
        self._border = tk.Frame(self, bg="#c4d4ea", bd=0, highlightthickness=0)
        self._content = ttk.Frame(self)
        self._content.rowconfigure(0, weight=1)
        self._content.columnconfigure(0, weight=1)
        self._geom_job = None
        self._geom_retry = 0
        self._content_geom = None
        self._border_color = None
        self._strip.bind("<<NotebookTabChanged>>", self._on_ttk_tab_changed, add="+")
        self._theme_bind = self.winfo_toplevel().bind(
            "<<ThemeChanged>>", self._on_stack_theme, add="+")
        self._strip.bind("<Destroy>", self._on_stack_destroy, add="+")

    def _on_stack_destroy(self, event=None):
        if event is not None and event.widget is not self._strip:
            return
        if self._geom_job is not None:
            try:
                self.after_cancel(self._geom_job)
            except tk.TclError:
                pass
            self._geom_job = None
        if self._theme_bind is not None:
            try:
                self.winfo_toplevel().unbind("<<ThemeChanged>>", self._theme_bind)
            except tk.TclError:
                pass
            self._theme_bind = None

    # ------------------------------------------------------------ 兼容代理
    def content(self):
        """真实页面的父控件；页面必须建在它下面。"""
        return self._content

    # ------------------------------------------------------------ 内容区几何
    def _on_stack_theme(self, _event=None):
        self._content_geom = None
        self._border_color = None
        self._schedule_geom()

    def _on_placeholder_configure(self, _event=None):
        self._schedule_geom()

    def _schedule_geom(self):
        if self._geom_job is not None:
            return
        try:
            self._geom_job = self.after_idle(self._sync_content_geom)
        except tk.TclError:
            self._geom_job = None

    def _sync_content_geom(self):
        """按选中占位页的实际矩形摆放内容栈：与旧 ttk.Notebook 页面区域一致。"""
        self._geom_job = None
        if self._current_entry is None:
            return
        try:
            ph = self._current_entry["placeholder"]
            px = int(ph.winfo_x())
            py = int(ph.winfo_y())
        except (tk.TclError, KeyError):
            return
        if py <= 1:
            # 页签条还没完成布局：稍后重试（最多约 1 秒）
            if self._geom_retry < 20:
                self._geom_retry += 1
                try:
                    self._geom_job = self.after(50, self._sync_content_geom)
                except tk.TclError:
                    self._geom_job = None
            return
        self._geom_retry = 0
        inset = px if 0 <= px <= 8 else 2
        key = (inset, py)
        if key == self._content_geom:
            return                      # 普通切页几何不变：不重复 place/lift
        try:
            from tkinter import ttk as _ttk
            bordercolor = _ttk.Style(self).lookup("TNotebook", "bordercolor")
            if bordercolor and bordercolor != self._border_color:
                self._border.configure(bg=bordercolor)
                self._border_color = bordercolor
            self._border.place(x=0, y=py, relwidth=1.0, relheight=1.0, height=-py)
            self._content.place(x=inset, y=py,
                                relwidth=1.0, width=-2 * inset,
                                relheight=1.0, height=-(py + inset))
            self._content.lift()
            self._content_geom = key
        except tk.TclError:
            pass

    def bind(self, sequence=None, func=None, add=None):
        """所有事件绑定转发到内部页签条（与原先 ttk.Notebook 行为一致）。"""
        return self._strip.bind(sequence, func, add)

    def unbind(self, sequence, funcid=None):
        return self._strip.unbind(sequence, funcid)

    def event_generate(self, sequence, **kw):
        return self._strip.event_generate(sequence, **kw)

    def _entry_index(self, which):
        if isinstance(which, bool):
            return None
        if isinstance(which, int):
            return which if 0 <= which < len(self._entries) else None
        s = str(which)
        for i, entry in enumerate(self._entries):
            if (entry["page"] is which or str(entry["page"]) == s
                    or entry["placeholder"] is which
                    or str(entry["placeholder"]) == s):
                return i
        return None

    def _raise_current(self):
        entry = self._current_entry
        if entry is None:
            return
        try:
            entry["page"].tkraise()
        except tk.TclError:
            pass

    def _mark_active(self):
        cur = self._current_entry
        for entry in self._entries:
            try:
                entry["page"]._oseasy_tab_active = (entry is cur)
            except Exception:
                pass

    def _sync_from_ttk(self):
        if self._syncing:
            return
        try:
            sel = str(_theme._ORIG_NOTEBOOK.select(self._strip) or "")
        except tk.TclError:
            return
        if not sel:
            return
        entry = None
        for one in self._entries:
            if str(one["placeholder"]) == sel:
                entry = one
                break
        if entry is None:
            return
        if entry is self._current_entry:
            self._raise_current()
            return
        self._current_entry = entry
        self._mark_active()
        self._raise_current()

    def _on_ttk_tab_changed(self, _event=None):
        self._sync_from_ttk()

    # ------------------------------------------------------------ 页签管理
    def add(self, child=None, **kw):
        text = kw.pop("text", "")
        self.insert(len(self._entries), child, text=text)

    def insert(self, pos, child, **kw):
        text = kw.pop("text", "")
        count = len(self._entries)
        if pos == "end":
            pos = count
        try:
            pos = int(pos)
        except (TypeError, ValueError):
            pos = count
        if pos < 0:
            pos = max(0, count + pos)
        pos = max(0, min(pos, count))
        ph = ttk.Frame(self._strip)
        try:
            ph.bind("<Configure>", self._on_placeholder_configure, add="+")
        except tk.TclError:
            pass
        if pos >= count:
            _theme._ORIG_NOTEBOOK.add(self._strip, ph, text=text)
        else:
            _theme._ORIG_NOTEBOOK.insert(self._strip, pos, ph, text=text)
        entry = {"page": child, "title": str(text), "placeholder": ph}
        self._entries.insert(pos, entry)
        try:
            child._oseasy_tab_active = False
        except Exception:
            pass
        try:
            if child.master is self._content:
                child.grid(row=0, column=0, sticky="nsew")
        except (AttributeError, tk.TclError):
            pass
        if self._current_entry is None:
            self.select(child)
        else:
            self._raise_current()
            self._sync_from_ttk()

    def forget(self, which):
        idx = self._entry_index(which)
        if idx is None:
            return
        entry = self._entries.pop(idx)
        try:
            _theme._ORIG_NOTEBOOK.forget(self._strip, str(entry["placeholder"]))
        except tk.TclError:
            pass
        try:
            entry["page"]._oseasy_tab_active = False
        except Exception:
            pass
        try:
            if entry["page"].master is self._content:
                entry["page"].grid_forget()
        except (AttributeError, tk.TclError):
            pass
        if entry is self._current_entry:
            self._current_entry = None
            if self._entries:
                self.select(self._entries[min(idx, len(self._entries) - 1)]["page"])
        else:
            self._mark_active()

    def select(self, which=None):
        if which is None:
            if self._current_entry is None:
                return ""
            return str(self._current_entry["page"])
        idx = self._entry_index(which)
        if idx is None or idx < 0 or idx >= len(self._entries):
            raise tk.TclError("invalid tab index %r" % (which,))
        entry = self._entries[idx]
        self._current_entry = entry
        self._mark_active()
        try:
            if str(_theme._ORIG_NOTEBOOK.select(self._strip) or "") != str(entry["placeholder"]):
                self._syncing = True
                try:
                    _theme._ORIG_NOTEBOOK.select(self._strip, str(entry["placeholder"]))
                finally:
                    self._syncing = False
        except tk.TclError:
            self._syncing = False
        self._raise_current()
        return str(entry["page"])

    # ------------------------------------------------------------ 查询兼容
    def tabs(self):
        return tuple(str(entry["page"]) for entry in self._entries)

    def index(self, which="current"):
        if which == "current":
            if self._current_entry is None:
                return -1
            try:
                return self._entries.index(self._current_entry)
            except ValueError:
                return -1
        if isinstance(which, str) and which.startswith("@"):
            try:
                return int(_theme._ORIG_NOTEBOOK.index(self._strip, which))
            except (tk.TclError, ValueError, TypeError):
                return -1
        if which == "end":
            return len(self._entries) - 1
        idx = self._entry_index(which)
        return -1 if idx is None else idx

    def tab(self, which, option="text"):
        idx = self._entry_index(which)
        if idx is None or idx < 0 or idx >= len(self._entries):
            raise tk.TclError("invalid tab index %r" % (which,))
        entry = self._entries[idx]
        if option in ("text", "label"):
            return entry["title"]
        return _theme._ORIG_NOTEBOOK.tab(self._strip, str(entry["placeholder"]), option)


__all__ = ["StackNotebook"]
