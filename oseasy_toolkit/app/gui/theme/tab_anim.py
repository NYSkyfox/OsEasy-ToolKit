# -*- coding: utf-8 -*-
"""页签下划线动画：仿 Microsoft Office 顶部页签指示条。

两条指示条：
  * 选中页签：切换时从旧页签底部滑动到新页签底部；鼠标不在页签上时
    宽度收缩（两侧留白），悬浮在该页签上时展开到整格宽度（带缓动动画）；
  * 未选中页签：鼠标悬浮时在页签底部显示灰色条，移开后收缩消失。

同时服务于：
  * 全局 ttk.Notebook（oseasy 主题下通过覆盖层实现，见 TtkNotebookUnderline）；
  * 自绘 ThemeTabs（伪教师端功能区与浅色弹窗页签，直接放在 tab 行内）。
"""
from __future__ import annotations

import time
import tkinter as tk

from oseasy_toolkit.app.gui.theme import palette as PAL

#: 动画帧间隔与时长（毫秒）
FRAME_MS = 15
SLIDE_MS = 180
HOVER_MS = 140
#: 未悬浮时下划线宽度占页签宽度的比例（两侧留白）
IDLE_SCALE = 0.68


def _ease_out(t):
    t = max(0.0, min(1.0, float(t)))
    return 1.0 - (1.0 - t) ** 3


class AnimatedBar(object):
    """一条可动画的细横条：在父控件上用 place 定位，支持跳转与缓动。"""

    def __init__(self, parent, height, color, duration=SLIDE_MS):
        self.parent = parent
        self.height = int(height)
        self.duration = int(duration)
        self._color = color
        self.bar = tk.Frame(parent, bg=color, bd=0, highlightthickness=0)
        self._x = 0.0
        self._y = 0.0
        self._w = 0.0
        self._visible = False
        self._from = (0.0, 0.0)
        self._to = (0.0, 0.0)
        self._t0 = 0.0
        self._dur = 0.0
        self._job = None
        self.bar.bind("<Destroy>", self._on_destroy, add="+")

    @property
    def visible(self):
        return self._visible

    @property
    def x(self):
        return self._x

    @property
    def y(self):
        return self._y

    @property
    def width(self):
        return self._w

    def exists(self):
        try:
            return bool(self.bar.winfo_exists())
        except tk.TclError:
            return False

    def cancel(self):
        if self._job is not None:
            try:
                self.parent.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self.bar:
            return
        self.cancel()
        self._visible = False

    def set_color(self, color):
        if not color or color == self._color:
            return
        self._color = color
        if self.exists():
            try:
                self.bar.configure(bg=color)
            except tk.TclError:
                pass

    def _render(self):
        if not self.exists():
            return
        if not self._visible or self._w < 0.5:
            try:
                self.bar.place_forget()
            except tk.TclError:
                pass
            return
        try:
            self.bar.place(x=int(round(self._x)), y=int(round(self._y)),
                           width=max(1, int(round(self._w))),
                           height=self.height)
            self.bar.lift()
        except tk.TclError:
            self.cancel()

    def jump(self, x, width, y=None, visible=True):
        """立即定位（不播动画）。"""
        self.cancel()
        if y is not None:
            self._y = float(y)
        self._x = float(x)
        self._w = float(width)
        self._visible = bool(visible) and self._w >= 0.5
        self._render()

    def animate(self, x, width, y=None, duration=None, color=None):
        """从当前视觉位置/宽度缓动到目标位置/宽度。"""
        if color is not None:
            self.set_color(color)
        if y is not None:
            self._y = float(y)
        if not self.exists():
            return
        self.cancel()
        x, width = float(x), float(width)
        dur = self.duration if duration is None else duration
        if (dur <= 0 or (abs(self._x - x) < 0.5
                         and abs(self._w - width) < 0.5
                         and (self._visible or width < 0.5))):
            self._x, self._w = x, width
            self._visible = width >= 0.5
            self._render()
            return
        self._from = (self._x, self._w)
        self._to = (x, width)
        self._t0 = time.monotonic() * 1000.0
        self._dur = float(dur)
        self._visible = True
        self._step()

    def _step(self):
        self._job = None
        if not self.exists():
            return
        now = time.monotonic() * 1000.0
        t = (now - self._t0) / self._dur if self._dur > 0 else 1.0
        e = _ease_out(t)
        self._x = self._from[0] + (self._to[0] - self._from[0]) * e
        self._w = self._from[1] + (self._to[1] - self._from[1]) * e
        self._visible = self._w >= 0.5
        self._render()
        if t < 1.0:
            try:
                self._job = self.parent.after(FRAME_MS, self._step)
            except tk.TclError:
                self._job = None
        else:
            self._x, self._w = self._to
            self._visible = self._to[1] >= 0.5
            self._render()


class TtkNotebookUnderline(object):
    """oseasy 主题下给 ttk.Notebook 叠加 Office 风格滑动下划线。

    ttk.Notebook 不提供子页签控件与 bbox，这里通过 index("@x,y") 扫描出
    每个页签的 x 范围与条带底部，再用兄弟 Frame + place 覆盖绘制两条指示条。
    """

    def __init__(self, nb, height=3, idle_scale=IDLE_SCALE):
        self.nb = nb
        self.parent = nb.master
        self.root = nb.winfo_toplevel()
        self.height = int(height)
        self.idle_scale = float(idle_scale)
        self._rects = {}
        self._tab_bottom = 0
        self._current = None
        self._hover = None
        self._destroyed = False
        self._layout_job = None
        self._tab_job = None
        self._hover_job = None
        self._active = AnimatedBar(self.parent, self.height, PAL.ACCENT,
                                   duration=SLIDE_MS)
        self._hoverbar = AnimatedBar(self.parent, self.height,
                                     PAL.TAB_HOVER_BAR, duration=HOVER_MS)
        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed, add="+")
        nb.bind("<Configure>", self._on_configure, add="+")
        nb.bind("<Map>", self._on_configure, add="+")
        nb.bind("<Motion>", self._on_pointer, add="+")
        nb.bind("<Leave>", self._on_leave, add="+")
        nb.bind("<ButtonPress-1>", self._on_pointer, add="+")
        nb.bind("<Destroy>", self._on_destroy, add="+")
        for bar in (self._active.bar, self._hoverbar.bar):
            bar.bind("<Motion>", self._on_pointer, add="+")
            bar.bind("<Leave>", self._on_leave, add="+")
        try:
            self._theme_bind = self.root.bind("<<ThemeChanged>>",
                                              self._on_theme_changed, add="+")
        except tk.TclError:
            self._theme_bind = None
        self._schedule_layout()

    # ------------------------------------------------------------ 主题/销毁
    def _is_custom(self):
        state = getattr(self.root, "_theme_state", None)
        if not isinstance(state, dict):
            return True
        return state.get("mode") != "native"

    def _on_theme_changed(self, _event=None):
        if self._destroyed:
            return
        self._schedule_layout()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self.nb:
            return
        self._destroyed = True
        for job in (self._layout_job, self._tab_job, self._hover_job):
            if job is not None:
                try:
                    self.nb.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._tab_job = self._hover_job = None
        self._active.cancel()
        self._hoverbar.cancel()
        if self._theme_bind is not None:
            try:
                self.root.unbind("<<ThemeChanged>>", self._theme_bind)
            except tk.TclError:
                pass
            self._theme_bind = None
        for bar in (self._active.bar, self._hoverbar.bar):
            try:
                if bar.winfo_exists():
                    bar.destroy()
            except tk.TclError:
                pass

    # ------------------------------------------------------------ 几何测量
    def _safe_index(self, x, y):
        try:
            val = self.nb.index("@%d,%d" % (int(x), int(y)))
            return int(val)
        except (tk.TclError, ValueError, TypeError):
            return -1

    def _measure(self):
        """扫描出每个页签的 (x, bottom, width)（相对 notebook）。"""
        try:
            if not self.nb.winfo_exists():
                return False
            width = int(self.nb.winfo_width())
            height = int(self.nb.winfo_height())
            count = len(self.nb.tabs())
        except tk.TclError:
            return False
        if width <= 2 or height <= 2 or count <= 0:
            return False
        probe_x = 4
        ys = [y for y in range(0, min(height, 64))
              if self._safe_index(probe_x, y) >= 0]
        if not ys:
            for x in range(0, min(width, 120)):
                if self._safe_index(x, 6) >= 0:
                    probe_x = x
                    ys = [y for y in range(0, min(height, 64))
                          if self._safe_index(probe_x, y) >= 0]
                    break
        if not ys:
            return False
        y_mid = ys[len(ys) // 2]
        bottom = max(ys) + 1
        rects = {}
        cur = -1
        start = 0
        for x in range(width):
            idx = self._safe_index(x, y_mid)
            if idx != cur:
                if cur >= 0 and x > start:
                    rects[cur] = (start, bottom, x - start)
                if idx >= 0:
                    start = x
                cur = idx
                if len(rects) >= count:
                    break
        if cur >= 0 and len(rects) < count:
            rects[cur] = (start, bottom, width - start)
        if not rects:
            return False
        self._rects = rects
        self._tab_bottom = bottom
        return True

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
        x, bottom, width = rect
        try:
            ax = self.nb.winfo_x() + x
            ay = self.nb.winfo_y() + bottom - self.height
        except tk.TclError:
            return None
        if full:
            tw = float(width)
            tx = float(ax)
        else:
            tw = max(4.0, width * self.idle_scale)
            tx = ax + (width - tw) / 2.0
        return tx, float(ay), tw

    def _hover_index_at_pointer(self):
        if not self._rects:
            return None
        try:
            rx = self.nb.winfo_pointerx()
            ry = self.nb.winfo_pointery()
            under = self.nb.winfo_containing(rx, ry)
            if under not in (self.nb, self._active.bar, self._hoverbar.bar):
                return None
            px = rx - self.nb.winfo_rootx()
            py = ry - self.nb.winfo_rooty()
        except tk.TclError:
            return None
        if py < 0 or py > self._tab_bottom:
            return None
        for idx, (x, _bottom, width) in self._rects.items():
            if x <= px < x + width:
                return idx
        return None

    # ------------------------------------------------------------ 动画状态
    def _update_active(self, animate, duration=SLIDE_MS):
        idx = self._current
        if idx is None or idx not in self._rects:
            self._active.jump(0.0, 0.0, visible=False)
            return
        geom = self._abs_geom(idx, self._hover == idx)
        if geom is None:
            return
        if animate and self._active.visible:
            self._active.animate(geom[0], geom[2], geom[1], duration=duration)
        else:
            self._active.jump(geom[0], geom[2], geom[1])

    def _update_hoverbar(self, animate):
        idx = self._hover
        if idx is None or idx == self._current or idx not in self._rects:
            if self._hoverbar.visible or self._hoverbar._job is not None:
                if animate:
                    cx = self._hoverbar.x + self._hoverbar.width / 2.0
                    self._hoverbar.animate(cx, 0.0, self._hoverbar.y,
                                           duration=HOVER_MS)
                else:
                    self._hoverbar.jump(0.0, 0.0, visible=False)
            return
        geom = self._abs_geom(idx, True)
        if geom is None:
            return
        if not self._hoverbar.visible:
            cx = geom[0] + geom[2] / 2.0
            self._hoverbar.jump(cx, 0.0, geom[1], visible=True)
        if animate:
            self._hoverbar.animate(geom[0], geom[2], geom[1],
                                   duration=HOVER_MS)
        else:
            self._hoverbar.jump(geom[0], geom[2], geom[1])

    def set_hover(self, idx):
        """设置当前鼠标悬浮的页签序号（None 表示不在任何页签上）。"""
        if self._destroyed:
            return
        if idx not in self._rects:
            idx = None
        if idx == self._hover:
            return
        self._hover = idx
        self._update_active(True, HOVER_MS)
        self._update_hoverbar(True)

    # ------------------------------------------------------------ 事件
    def _schedule_layout(self):
        if self._destroyed or self._layout_job is not None:
            return
        try:
            self._layout_job = self.nb.after_idle(self._do_layout)
        except tk.TclError:
            self._layout_job = None

    def _on_configure(self, _event=None):
        self._schedule_layout()

    def _do_layout(self):
        self._layout_job = None
        if self._destroyed:
            return
        if not self._is_custom():
            self._active.jump(0.0, 0.0, visible=False)
            self._hoverbar.jump(0.0, 0.0, visible=False)
            return
        if not self._measure():
            return
        idx = self._current_index()
        if idx is None or idx not in self._rects:
            return
        old = self._current
        self._current = idx
        if old is None or not self._active.visible:
            self._update_active(False)
        elif old != idx:
            self._update_active(True, SLIDE_MS)
        else:
            self._update_active(False)
        if self._hoverbar._job is None:
            self._update_hoverbar(False)

    def _on_tab_changed(self, _event=None):
        if self._destroyed:
            return
        if self._tab_job is not None:
            return
        try:
            self._tab_job = self.nb.after_idle(self._handle_tab_changed)
        except tk.TclError:
            self._tab_job = None

    def _handle_tab_changed(self):
        self._tab_job = None
        if self._destroyed or not self._is_custom():
            return
        if not self._measure():
            return
        idx = self._current_index()
        if idx is None or idx not in self._rects:
            return
        old = self._current
        self._current = idx
        if old is None or old == idx or not self._active.visible:
            self._update_active(False)
        else:
            self._update_active(True, SLIDE_MS)
        self._update_hoverbar(True)

    def _on_pointer(self, _event=None):
        if self._destroyed:
            return
        self.set_hover(self._hover_index_at_pointer())

    def _on_leave(self, _event=None):
        if self._destroyed:
            return
        if self._hover_job is not None:
            try:
                self.nb.after_cancel(self._hover_job)
            except tk.TclError:
                pass
        try:
            self._hover_job = self.nb.after(25, self._after_leave)
        except tk.TclError:
            self._hover_job = None

    def _after_leave(self):
        self._hover_job = None
        if self._destroyed:
            return
        self.set_hover(self._hover_index_at_pointer())


def attach_notebook(nb):
    """给一个 ttk.Notebook 挂载下划线动画；失败返回 None。"""
    try:
        return TtkNotebookUnderline(nb)
    except Exception:
        return None


__all__ = ["AnimatedBar", "TtkNotebookUnderline", "attach_notebook",
           "FRAME_MS", "SLIDE_MS", "HOVER_MS", "IDLE_SCALE"]
