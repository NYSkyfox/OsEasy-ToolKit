# -*- coding: utf-8 -*-
"""主 Notebook：自绘轻量页签条 + 常驻页面栈。

Windows 上 ttk.Notebook 选中一个页签会重绘全部页签（15 个页签约 50–95ms），
是切页延迟的主要来源；这里改成自绘 tk.Label 页签（固定宽度，选中加粗不改变
布局）+ Canvas 下划线动画，页面仍放在常驻栈中用 tkraise 切换。
对外保留 add/insert/forget/select/index/tabs/tab、事件与 tooltip 语义。
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.tab_anim import (
    AnimatedBar, HOVER_MS, IDLE_SCALE, SLIDE_MS, SLIDE_START_DELAY_MS)
from oseasy_toolkit.config import ui

#: 页签条高度（旧 ttk 页签区域 38px）；页面内容区从 y=40 开始，左右下各留 2px 主题边框
BAR_HEIGHT = 38
TAB_HEIGHT = 33
TAB_PADX = 12
CONTENT_Y = 40
CONTENT_INSET = 2


class StackUnderline(object):
    """主 Notebook 的 Canvas 下划线动画器（接口对齐 TtkNotebookUnderline）。"""

    def __init__(self, nb):
        self.nb = nb
        self.height = 3
        self.idle_scale = IDLE_SCALE
        self._rects = {}
        self._current = None
        self._hover = None
        self._destroyed = False
        self._layout_job = None
        self._tab_job = None
        self._slide_job = None
        self._paused = False
        self._tab_pending = False
        self.canvas = tk.Canvas(nb.bar, height=self.height, bg=PAL.SURFACE,
                                bd=0, highlightthickness=0)
        self._active = AnimatedBar(self.canvas, self.height, PAL.ACCENT,
                                   duration=SLIDE_MS)
        self._hoverbar = AnimatedBar(self.canvas, self.height,
                                     PAL.TAB_HOVER_BAR, duration=HOVER_MS)
        nb.bind("<Destroy>", self._on_destroy, add="+")
        self._guard = getattr(nb.winfo_toplevel(), "drag_guard", None)
        if self._guard is not None:
            try:
                self._guard.subscribe(self)
            except Exception:        # noqa: BLE001
                pass
        self._sync_theme()
        self.schedule_layout()

    def on_drag_start(self):
        self._paused = True
        for job in (self._layout_job, self._tab_job, self._slide_job):
            if job is not None:
                try:
                    self.nb.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._tab_job = self._slide_job = None
        self._active.cancel()
        self._hoverbar.cancel()

    def on_drag_end(self):
        if self._destroyed:
            return
        self._paused = False
        self._tab_pending = False
        self.schedule_layout()

    # ------------------------------------------------------------ 主题/销毁
    def _is_custom(self):
        state = getattr(self.nb.winfo_toplevel(), "_theme_state", None)
        if not isinstance(state, dict):
            return True
        return state.get("mode", "oe") == "oe"

    def _sync_theme(self):
        if self._is_custom():
            try:
                self.canvas.place(x=0, rely=1.0, y=-self.height,
                                  relwidth=1.0, height=self.height)
                self.canvas.tk.call("raise", str(self.canvas))
            except tk.TclError:
                pass
            return
        self._active.cancel()
        self._hoverbar.cancel()
        if getattr(self, "_guard", None) is not None:
            try:
                self._guard.unsubscribe(self)
            except Exception:        # noqa: BLE001
                pass
            self._guard = None
        self._active.jump(0.0, 0.0, visible=False)
        self._hoverbar.jump(0.0, 0.0, visible=False)
        try:
            self.canvas.place_forget()
        except tk.TclError:
            pass

    def _on_theme_changed(self):
        if self._destroyed:
            return
        self._sync_theme()
        self.schedule_layout()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self.nb:
            return
        self._destroyed = True
        for job in (self._layout_job, self._tab_job, self._slide_job):
            if job is not None:
                try:
                    self.nb.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._tab_job = self._slide_job = None
        self._active.cancel()
        self._hoverbar.cancel()

    # ------------------------------------------------------------ 几何/动画
    def refresh_rects(self):
        rects = {}
        holder = self.nb._holder
        try:
            base_x = int(holder.winfo_x())
            bar_h = int(self.nb.bar.winfo_height())
            for i, entry in enumerate(self.nb._entries):
                box = entry["box"]
                w = int(box.winfo_width())
                if w <= 1:
                    continue
                rects[i] = (base_x + int(box.winfo_x()), bar_h, w)
        except tk.TclError:
            return
        self._rects = rects

    def schedule_layout(self):
        if self._destroyed or self._paused or self._layout_job is not None:
            return
        try:
            self._layout_job = self.nb.after_idle(self._do_layout)
        except tk.TclError:
            self._layout_job = None

    def _do_layout(self):
        self._layout_job = None
        if self._destroyed:
            return
        if self._paused:
            return
        if not self._is_custom():
            self._sync_theme()
            return
        self._sync_theme()
        self.refresh_rects()
        idx = self._current_index()
        if idx is None or idx not in self._rects:
            self._active.jump(0.0, 0.0, visible=False)
            return
        old = self._current
        self._current = idx
        if old is None or old == idx or not self._active.visible:
            self._update_active(False)
        else:
            self._schedule_slide()
        if self._hoverbar._job is None:
            self._update_hoverbar(False)

    def schedule_tab_changed(self):
        if self._destroyed or self._tab_job is not None:
            return
        if self._paused:
            self._tab_pending = True
            return
        try:
            self._tab_job = self.nb.after_idle(self.tab_changed)
        except tk.TclError:
            self._tab_job = None

    def tab_changed(self):
        self._tab_job = None
        if self._destroyed:
            return
        if self._paused:
            self._tab_pending = True
            return
        if not self._is_custom():
            self._sync_theme()
            return
        if not self._rects or len(self._rects) != len(self.nb._entries):
            self.refresh_rects()
        idx = self._current_index()
        if idx is None or idx not in self._rects:
            self._active.jump(0.0, 0.0, visible=False)
            return
        old = self._current
        self._current = idx
        if old is None or old == idx or not self._active.visible:
            self._update_active(False)
        else:
            self._schedule_slide()
        self._update_hoverbar(True)

    def _current_index(self):
        try:
            val = self.nb.index("current")
            return int(val)
        except (tk.TclError, ValueError, TypeError):
            return None

    def _abs_geom(self, idx, full):
        rect = self._rects.get(idx)
        if not rect:
            return None
        x, _bottom, width = rect
        if full:
            return float(x), 0.0, float(width)
        tw = max(4.0, width * self.idle_scale)
        tx = x + (width - tw) / 2.0
        return float(tx), 0.0, tw

    def _update_active(self, animate, duration=SLIDE_MS):
        if not self._is_custom():
            self._active.cancel()
            self._active.jump(0.0, 0.0, visible=False)
            return
        idx = self._current
        if idx is None or idx not in self._rects:
            self._active.jump(0.0, 0.0, visible=False)
            return
        geom = self._abs_geom(idx, self._hover == idx)
        if geom is None:
            return
        if animate and self._active.visible:
            self._active.animate(geom[0], geom[2], duration=duration)
        else:
            self._active.jump(geom[0], geom[2])

    def _update_hoverbar(self, animate):
        if not self._is_custom():
            self._hoverbar.cancel()
            self._hoverbar.jump(0.0, 0.0, visible=False)
            return
        idx = self._hover
        if idx is None or idx == self._current or idx not in self._rects:
            if self._hoverbar.visible or self._hoverbar._job is not None:
                if animate:
                    cx = self._hoverbar.x + self._hoverbar.width / 2.0
                    self._hoverbar.animate(cx, 0.0, duration=HOVER_MS)
                else:
                    self._hoverbar.jump(0.0, 0.0, visible=False)
            return
        geom = self._abs_geom(idx, True)
        if geom is None:
            return
        if not self._hoverbar.visible:
            cx = geom[0] + geom[2] / 2.0
            self._hoverbar.jump(cx, 0.0, visible=True)
        if animate:
            self._hoverbar.animate(geom[0], geom[2], duration=HOVER_MS)
        else:
            self._hoverbar.jump(geom[0], geom[2])

    def set_hover(self, idx):
        if self._destroyed:
            return
        if not self._is_custom():
            idx = None
        if not self._rects:
            self.refresh_rects()
        if idx not in self._rects:
            idx = None
        if idx == self._hover:
            return
        self._hover = idx
        if self._paused:
            return
        self._update_active(True, HOVER_MS)
        self._update_hoverbar(True)

    def _schedule_slide(self):
        if self._slide_job is not None:
            try:
                self.nb.after_cancel(self._slide_job)
            except tk.TclError:
                pass
            self._slide_job = None
        self._active.cancel()
        try:
            self._slide_job = self.nb.after(SLIDE_START_DELAY_MS, self._run_slide)
        except tk.TclError:
            self._slide_job = None

    def _run_slide(self):
        self._slide_job = None
        if self._destroyed or self._paused or not self._is_custom():
            return
        self._update_active(True, SLIDE_MS)


class StackNotebook(tk.Frame):
    """自绘页签条 + 常驻页面栈（替换主窗口的 ttk.Notebook）。"""

    def __init__(self, master=None, **kw):
        tk.Frame.__init__(self, master, bg=PAL.SURFACE, **kw)
        self._entries = []          # [{page, title, box, label}]
        self._current_entry = None
        self._hover_entry = None
        self._leave_job = None
        self.prefetch = None
        family = font_family(self) or "TkDefaultFont"
        self._font_normal = tkfont.Font(root=self, family=family,
                                        size=ui.BASE_FONT_SIZE)
        self._font_bold = tkfont.Font(root=self, family=family,
                                      size=ui.BASE_FONT_SIZE, weight="bold")
        self.bar = tk.Frame(self, bg=PAL.SURFACE, height=BAR_HEIGHT, bd=0,
                            highlightthickness=0)
        self.bar.pack(side="top", fill="x")
        self.bar.pack_propagate(False)
        self._holder = tk.Frame(self.bar, bg=PAL.SURFACE)
        self._holder.pack(side="left", padx=(2, 0), pady=(2, 0), anchor="n")
        self._border = tk.Frame(self, bg=PAL.BORDER, bd=0, highlightthickness=0)
        self._content = ttk.Frame(self)
        self._content.rowconfigure(0, weight=1)
        self._content.columnconfigure(0, weight=1)
        self._border.place(x=0, y=CONTENT_Y, relwidth=1.0, relheight=1.0,
                           height=-CONTENT_Y)
        self._content.place(x=CONTENT_INSET, y=CONTENT_Y,
                            relwidth=1.0, width=-2 * CONTENT_INSET,
                            relheight=1.0, height=-(CONTENT_Y + CONTENT_INSET))
        self._content.lift()
        self._tab_underline = StackUnderline(self)
        self._theme_bind = self.winfo_toplevel().bind(
            "<<ThemeChanged>>", self._on_theme_changed, add="+")
        self.bar.bind("<Leave>", self._on_leave, add="+")
        self._holder.bind("<Leave>", self._on_leave, add="+")
        self._holder.bind("<Motion>", self._on_holder_motion, add="+")
        self._tab_underline.canvas.bind("<Leave>", self._on_leave, add="+")
        self._tab_underline.canvas.bind("<Motion>", self._on_canvas_motion,
                                         add="+")
        self.bind("<Destroy>", self._on_destroy, add="+")

    # ------------------------------------------------------------ 兼容接口
    def winfo_class(self):
        # 悬停说明（shell/hints.py）按 TNotebook 识别页签容器并挂 <Motion>
        return "TNotebook"

    def content(self):
        return self._content

    def _on_theme_changed(self, _event=None):
        try:
            color = ttk.Style(self).lookup("TNotebook", "bordercolor")
            if color:
                self._border.configure(bg=color)
        except tk.TclError:
            pass
        self.bar.configure(bg=PAL.SURFACE)
        self._holder.configure(bg=PAL.SURFACE)
        for entry in self._entries:
            self._apply_entry_style(entry)
        if self._tab_underline is not None:
            self._tab_underline._on_theme_changed()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        if self._leave_job is not None:
            try:
                self.after_cancel(self._leave_job)
            except tk.TclError:
                pass
            self._leave_job = None
        if self._theme_bind is not None:
            try:
                self.winfo_toplevel().unbind("<<ThemeChanged>>", self._theme_bind)
            except tk.TclError:
                pass
            self._theme_bind = None

    # ------------------------------------------------------------ 样式
    def _apply_entry_style(self, entry):
        if entry is self._current_entry:
            bg, fg, font = PAL.SURFACE, PAL.HEADER_DARK, self._font_bold
        elif entry is self._hover_entry:
            bg, fg, font = PAL.HOVER, PAL.MUTED, self._font_normal
        else:
            bg, fg, font = PAL.SURFACE, PAL.MUTED, self._font_normal
        try:
            entry["box"].configure(bg=bg)
            entry["label"].configure(bg=bg, fg=fg, font=font)
        except tk.TclError:
            pass

    def _restyle_selection(self, old, new):
        if old is not None and old is not new:
            self._apply_entry_style(old)
        if new is not None:
            self._apply_entry_style(new)
        if self._hover_entry is not None and self._hover_entry not in (old, new):
            self._apply_entry_style(self._hover_entry)

    # ------------------------------------------------------------ 悬停/点击
    def _entry_index(self, which):
        if isinstance(which, bool):
            return None
        if isinstance(which, int):
            return which if 0 <= which < len(self._entries) else None
        s = str(which)
        for i, entry in enumerate(self._entries):
            if entry["page"] is which or str(entry["page"]) == s:
                return i
        return None

    def _entry_of(self, entry):
        for i, one in enumerate(self._entries):
            if one is entry:
                return i
        return None

    def _set_hover_index(self, idx):
        if idx is not None and not (0 <= idx < len(self._entries)):
            idx = None
        entry = self._entries[idx] if idx is not None else None
        if entry is self._hover_entry:
            if self._tab_underline is not None:
                self._tab_underline.set_hover(idx)
            return
        old = self._hover_entry
        self._hover_entry = entry
        if old is not None:
            self._apply_entry_style(old)
        if entry is not None:
            self._apply_entry_style(entry)
        if self._tab_underline is not None:
            self._tab_underline.set_hover(idx)

    def _hit_index(self, x, y):
        """坐标相对本控件（bar 在 y=0），返回命中的页签序号或 -1。"""
        try:
            hx = int(self._holder.winfo_x())
            hy = int(self._holder.winfo_y())
        except tk.TclError:
            return -1
        px = int(x) - hx
        py = int(y) - hy
        for i, entry in enumerate(self._entries):
            box = entry["box"]
            try:
                bx = int(box.winfo_x())
                by = int(box.winfo_y())
                bw = int(box.winfo_width())
                bh = int(box.winfo_height())
            except tk.TclError:
                continue
            if bx <= px < bx + bw and by <= py < by + bh:
                return i
        return -1

    def _pointer_entry(self, entry):
        if self._dragging():
            return
        self._cancel_leave()
        self._set_hover_index(self._entry_of(entry))

    def _on_holder_motion(self, event):
        if self._dragging():
            return
        self._cancel_leave()
        self._set_hover_index(self._hit_index(event.x, event.y))

    def _on_canvas_motion(self, event):
        if self._dragging():
            return
        self._cancel_leave()
        self._set_hover_index(self._hit_index(event.x, event.y))

    def _cancel_leave(self):
        if self._leave_job is not None:
            try:
                self.after_cancel(self._leave_job)
            except tk.TclError:
                pass
            self._leave_job = None

    def _dragging(self):
        try:
            guard = getattr(self.winfo_toplevel(), "drag_guard", None)
        except tk.TclError:
            return False
        return bool(guard is not None and getattr(guard, "active", False))

    def _on_leave(self, _event=None):
        self._cancel_leave()
        try:
            self._leave_job = self.after(25, self._after_leave)
        except tk.TclError:
            self._leave_job = None

    def _after_leave(self):
        self._leave_job = None
        try:
            rx = self.winfo_pointerx()
            ry = self.winfo_pointery()
            under = self.winfo_containing(rx, ry)
        except tk.TclError:
            self._set_hover_index(None)
            return
        idx = None
        if under is not None:
            for i, entry in enumerate(self._entries):
                if under is entry["box"] or under is entry["label"]:
                    idx = i
                    break
            if idx is None and under in (self.bar, self._holder,
                                         self._tab_underline.canvas):
                try:
                    px = rx - self._holder.winfo_rootx()
                    py = ry - self._holder.winfo_rooty()
                except tk.TclError:
                    px = py = -1
                for i, entry in enumerate(self._entries):
                    box = entry["box"]
                    try:
                        bx, by = box.winfo_x(), box.winfo_y()
                        bw, bh = box.winfo_width(), box.winfo_height()
                    except tk.TclError:
                        continue
                    if bx <= px < bx + bw and by <= py < by + bh:
                        idx = i
                        break
        self._set_hover_index(idx)

    def _click_entry(self, entry):
        page = entry["page"]
        if callable(self.prefetch):
            try:
                real = self.prefetch(page)
            except Exception:        # noqa: BLE001 - 建页失败保持原状
                real = None
            if real is not None:
                page = real
        idx = self._entry_index(page)
        if idx is None:
            idx = self._entry_index(entry["page"])
        if idx is None:
            return
        self._set_hover_index(idx)
        self.select(self._entries[idx]["page"])

    def event_generate(self, sequence, **kw):
        if sequence in ("<ButtonPress-1>", "<Button-1>") and "x" in kw and "y" in kw:
            idx = self.index("@%d,%d" % (int(kw["x"]), int(kw["y"])))
            if 0 <= idx < len(self._entries):
                self._click_entry(self._entries[idx])
                return
        return tk.Frame.event_generate(self, sequence, **kw)

    # ------------------------------------------------------------ 页签管理
    def _new_entry(self, page, title):
        width = max(self._font_bold.measure(title),
                    self._font_normal.measure(title)) + 2 * TAB_PADX
        box = tk.Frame(self._holder, bg=PAL.SURFACE, width=width,
                       height=TAB_HEIGHT, bd=0, highlightthickness=0)
        box.pack_propagate(False)
        label = tk.Label(box, text=title, bg=PAL.SURFACE, fg=PAL.MUTED,
                         bd=0, padx=0, pady=0, cursor="hand2",
                         font=self._font_normal)
        label.pack(fill="both", expand=True)
        label.hint_tab = True
        box.hint_key = title
        entry = {"page": page, "title": str(title), "box": box,
                 "label": label}
        for widget in (box, label):
            widget.bind("<Button-1>",
                        lambda _e, ent=entry: self._click_entry(ent))
            widget.bind("<Motion>",
                        lambda _e, ent=entry: self._pointer_entry(ent))
            widget.bind("<Leave>", self._on_leave, add="+")
        return entry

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
        entry = self._new_entry(child, str(text))
        self._entries.insert(pos, entry)
        neighbor = None
        if pos + 1 < len(self._entries):
            neighbor = self._entries[pos + 1]["box"]
        if neighbor is not None:
            entry["box"].pack(side="left", padx=(0, 1), before=neighbor)
        else:
            entry["box"].pack(side="left", padx=(0, 1))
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
            self._apply_entry_style(entry)
            self._tab_underline.schedule_layout()

    def forget(self, which):
        idx = self._entry_index(which)
        if idx is None:
            return
        entry = self._entries.pop(idx)
        if entry is self._hover_entry:
            self._hover_entry = None
        try:
            entry["box"].destroy()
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
            self._tab_underline.schedule_layout()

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

    def select(self, which=None):
        if which is None:
            if self._current_entry is None:
                return ""
            return str(self._current_entry["page"])
        idx = self._entry_index(which)
        if idx is None or idx < 0 or idx >= len(self._entries):
            raise tk.TclError("invalid tab index %r" % (which,))
        entry = self._entries[idx]
        old = self._current_entry
        self._current_entry = entry
        self._mark_active()
        self._restyle_selection(old, entry)
        self._raise_current()
        try:
            self.event_generate("<<NotebookTabChanged>>")
        except tk.TclError:
            pass
        if self._tab_underline is not None:
            self._tab_underline.schedule_tab_changed()
        cur = self._current_entry or entry
        return str(cur["page"])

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
                x, y = which[1:].split(",", 1)
                return self._hit_index(int(float(x)), int(float(y)))
            except (ValueError, TypeError):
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
        raise ValueError("unsupported tab option %r" % (option,))


__all__ = ["StackNotebook", "StackUnderline"]
