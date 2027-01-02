# -*- coding: utf-8 -*-
"""页签下划线动画：仿 Microsoft Office 顶部页签指示条。

两条指示条：
  * 选中页签：切换时从旧页签底部滑动到新页签底部；鼠标不在页签上时
    宽度收缩（两侧留白），悬浮在该页签上时展开到整格宽度（带缓动动画）；
  * 未选中页签：鼠标悬浮时在页签底部显示灰色条，移开后收缩消失。

性能：指示条画在一条固定位置的 Canvas 上，每帧只更新矩形图元坐标/颜色，
不再逐帧 place/lift 窗口，避免 Tk 窗口重排和重绘造成的卡顿。
同时服务于：
  * 全局 ttk.Notebook（oseasy 主题下通过覆盖层实现，见 TtkNotebookUnderline）；
  * 自绘 ThemeTabs（伪教师端功能区与浅色弹窗页签，直接放在 tab 行内）。
"""
from __future__ import annotations

import atexit
import sys
import time
import tkinter as tk

from oseasy_toolkit.app.gui.theme import palette as PAL

#: 动画帧间隔与时长（毫秒）
FRAME_MS = 10
SLIDE_MS = 180
HOVER_MS = 140
#: 未悬浮时下划线宽度占页签宽度的比例（两侧留白）
IDLE_SCALE = 0.68
#: 切页后等页面重绘完成再启动滑动动画的延迟（毫秒）
SLIDE_START_DELAY_MS = 16

_TIMER_RAISED = False


def _raise_timer_resolution():
    """Windows 默认定时器粒度约 15.6ms，会把 10ms 帧拉成 31ms 的跳帧；
    动画开始前把进程定时器精度提到 1ms（退出时恢复）。"""
    global _TIMER_RAISED
    if _TIMER_RAISED or sys.platform != "win32":
        return
    _TIMER_RAISED = True
    try:
        import ctypes
        winmm = ctypes.WinDLL("winmm")
        winmm.timeBeginPeriod(1)
        atexit.register(lambda: winmm.timeEndPeriod(1))
    except Exception:        # noqa: BLE001 - 取不到高精度定时器也不能影响动画
        pass


def _ease_out(t):
    t = max(0.0, min(1.0, float(t)))
    return 1.0 - (1.0 - t) ** 3


def _drag_paused(widget):
    try:
        root = widget.winfo_toplevel()
    except Exception:        # noqa: BLE001
        return False
    guard = getattr(root, "drag_guard", None)
    return bool(guard is not None and getattr(guard, "active", False))


class AnimatedBar(object):
    """Canvas 上的一条可动画矩形横条（只更新图元，不重排窗口）。"""

    def __init__(self, canvas, height, color, duration=SLIDE_MS):
        self.canvas = canvas
        self.height = int(height)
        self.duration = int(duration)
        self._color = color
        self.item = canvas.create_rectangle(-10, 0, -10, self.height,
                                            fill=color, outline="",
                                            state="hidden")
        self._x = 0.0
        self._y = 0.0
        self._w = 0.0
        self._visible = False
        self._shown = False
        self._shown_color = color
        self._from = (0.0, 0.0)
        self._to = (0.0, 0.0)
        self._t0 = 0.0
        self._dur = 0.0
        self._job = None
        canvas.bind("<Destroy>", self._on_destroy, add="+")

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

    @property
    def color(self):
        return self._color

    def exists(self):
        try:
            return bool(self.canvas.winfo_exists())
        except tk.TclError:
            return False

    def cancel(self):
        if self._job is not None:
            try:
                self.canvas.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _on_destroy(self, _event=None):
        self.cancel()
        self._visible = False
        self._shown = False

    def set_color(self, color):
        if not color or color == self._color:
            return
        self._color = color
        if self.exists() and self._shown:
            try:
                self.canvas.itemconfigure(self.item, fill=color)
                self._shown_color = color
            except tk.TclError:
                pass

    def _render(self):
        if not self.exists():
            return
        if not self._visible or self._w < 0.5:
            if self._shown:
                try:
                    self.canvas.itemconfigure(self.item, state="hidden")
                except tk.TclError:
                    pass
                self._shown = False
            return
        try:
            self.canvas.coords(self.item, self._x, 0.0,
                               self._x + self._w, float(self.height))
            if not self._shown or self._shown_color != self._color:
                self.canvas.itemconfigure(self.item, fill=self._color,
                                          state="normal")
                self._shown = True
                self._shown_color = self._color
        except tk.TclError:
            self.cancel()

    def jump(self, x, width, y=None, visible=True):
        """立即定位（不播动画）；y 仅为兼容旧接口，Canvas 上固定为 0。"""
        self.cancel()
        self._x = float(x)
        self._w = float(width)
        self._visible = bool(visible) and self._w >= 0.5
        self._render()

    def animate(self, x, width, y=None, duration=None, color=None):
        """从当前视觉位置/宽度缓动到目标位置/宽度。"""
        _raise_timer_resolution()
        if color is not None:
            self.set_color(color)
        if not self.exists():
            return
        self.cancel()
        x, width = float(x), float(width)
        dur = self.duration if duration is None else duration
        if _drag_paused(self.canvas):
            self._x, self._w = x, width
            self._visible = width >= 0.5
            self._render()
            return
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
        if _drag_paused(self.canvas):
            self._x, self._w = self._to
            self._visible = self._to[1] >= 0.5
            self._render()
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
                self._job = self.canvas.after(FRAME_MS, self._step)
            except tk.TclError:
                self._job = None
        else:
            self._x, self._w = self._to
            self._visible = self._to[1] >= 0.5
            self._render()


class TtkNotebookUnderline(object):
    """oseasy 主题下给 ttk.Notebook 叠加 Office 风格滑动下划线。

    ttk.Notebook 不提供子页签控件与 bbox，这里通过 index("@x,y") 二分扫描
    出每个页签的 x 范围与条带底部，再用兄弟 Canvas 覆盖绘制两条指示条。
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
        self._slide_job = None
        self._hover_job = None
        self._configure_job = None
        self._canvas_geom = None
        self._canvas_lifted = False
        self._layout_dirty = True
        self._measured_count = None
        self._measured_width = None
        self._paused = False
        self.canvas = tk.Canvas(self.parent, height=self.height,
                                bg=PAL.SURFACE, bd=0, highlightthickness=0)
        self._active = AnimatedBar(self.canvas, self.height, PAL.ACCENT,
                                   duration=SLIDE_MS)
        self._hoverbar = AnimatedBar(self.canvas, self.height,
                                     PAL.TAB_HOVER_BAR, duration=HOVER_MS)
        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed, add="+")
        nb.bind("<Configure>", self._on_configure, add="+")
        nb.bind("<Map>", self._on_configure, add="+")
        nb.bind("<Motion>", self._on_pointer, add="+")
        nb.bind("<Leave>", self._on_leave, add="+")
        nb.bind("<ButtonPress-1>", self._on_pointer, add="+")
        nb.bind("<Destroy>", self._on_destroy, add="+")
        self.canvas.bind("<Motion>", self._on_pointer, add="+")
        self.canvas.bind("<Leave>", self._on_leave, add="+")
        try:
            self._theme_bind = self.root.bind("<<ThemeChanged>>",
                                              self._on_theme_changed, add="+")
        except tk.TclError:
            self._theme_bind = None
        self._guard = getattr(self.root, "drag_guard", None)
        if self._guard is not None:
            try:
                self._guard.subscribe(self)
            except Exception:        # noqa: BLE001
                pass
        self._schedule_layout()

    def on_drag_start(self):
        self._paused = True
        for job in (self._layout_job, self._tab_job, self._slide_job,
                    self._hover_job):
            if job is not None:
                try:
                    self.nb.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._tab_job = None
        self._slide_job = self._hover_job = None
        self._active.cancel()
        self._hoverbar.cancel()

    def on_drag_end(self):
        if self._destroyed:
            return
        self._paused = False
        self._layout_dirty = True
        self._schedule_layout()

    # ------------------------------------------------------------ 主题/销毁
    def _is_custom(self):
        state = getattr(self.root, "_theme_state", None)
        if not isinstance(state, dict):
            return True
        return state.get("mode", "oe") == "oe"

    def _on_theme_changed(self, _event=None):
        if self._destroyed:
            return
        self._layout_dirty = True
        self._schedule_layout()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self.nb:
            return
        self._destroyed = True
        for job in (self._layout_job, self._tab_job, self._slide_job,
                    self._hover_job, self._configure_job):
            if job is not None:
                try:
                    self.nb.after_cancel(job)
                except tk.TclError:
                    pass
        self._layout_job = self._tab_job = None
        self._slide_job = self._hover_job = None
        self._configure_job = None
        self._active.cancel()
        self._hoverbar.cancel()
        if getattr(self, "_guard", None) is not None:
            try:
                self._guard.unsubscribe(self)
            except Exception:        # noqa: BLE001
                pass
            self._guard = None
        if self._theme_bind is not None:
            try:
                self.root.unbind("<<ThemeChanged>>", self._theme_bind)
            except tk.TclError:
                pass
            self._theme_bind = None
        try:
            if self.canvas.winfo_exists():
                self.canvas.destroy()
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
        """二分扫描出每个页签的 (x, bottom, width)（相对 notebook）。"""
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
        try:
            script = (
                "set out {}; set prev -2\n"
                "for {set px 0} {$px < %d} {incr px} {\n"
                "  if {[catch {%s index \"@$px,%d\"} idx] || $idx eq \"\"} {set idx -1}\n"
                "  if {$idx != $prev} {lappend out $px $idx; set prev $idx}\n"
                "}\n"
                "lappend out %d -2\n"
                "return $out"
            ) % (width, str(self.nb), int(y_mid), width)
            vals = [int(v) for v in self.nb.tk.splitlist(
                self.nb.tk.eval(script))]
        except (tk.TclError, ValueError):
            return False
        rects = {}
        for pos in range(0, len(vals) - 3, 2):
            start, idx = vals[pos], vals[pos + 1]
            end = vals[pos + 2]
            if idx < 0 or end <= start:
                continue
            if idx in rects:
                old = rects[idx]
                rects[idx] = (min(old[0], start), bottom,
                              max(old[0] + old[2], end) - min(old[0], start))
            else:
                rects[idx] = (start, bottom, end - start)
        if not rects:
            return False
        self._rects = rects
        self._tab_bottom = bottom
        self._measured_count = count
        self._measured_width = width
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
        x, _bottom, width = rect
        if full:
            tw = float(width)
            tx = float(x)
        else:
            tw = max(4.0, width * self.idle_scale)
            tx = x + (width - tw) / 2.0
        return tx, 0.0, tw

    def _place_canvas(self):
        if self._destroyed:
            return
        if not self._is_custom() or not self._rects:
            try:
                self.canvas.place_forget()
            except tk.TclError:
                pass
            self._canvas_geom = None
            self._canvas_lifted = False
            return
        try:
            geom = (self.nb.winfo_x(),
                    self.nb.winfo_y() + self._tab_bottom - self.height,
                    max(1, self.nb.winfo_width()), self.height)
            if geom != self._canvas_geom:
                self.canvas.place(x=geom[0], y=geom[1],
                                  width=geom[2], height=geom[3])
                self._canvas_geom = geom
            if not self._canvas_lifted:
                self.canvas.lift()
                self._canvas_lifted = True
        except tk.TclError:
            pass

    def _hide_all(self):
        if self._slide_job is not None:
            try:
                self.nb.after_cancel(self._slide_job)
            except tk.TclError:
                pass
            self._slide_job = None
        self._active.cancel()
        self._hoverbar.cancel()
        self._active.jump(0.0, 0.0, visible=False)
        self._hoverbar.jump(0.0, 0.0, visible=False)
        try:
            self.canvas.place_forget()
        except tk.TclError:
            pass
        self._canvas_geom = None
        self._canvas_lifted = False

    def _hover_index_at_pointer(self):
        if not self._rects:
            return None
        try:
            rx = self.nb.winfo_pointerx()
            ry = self.nb.winfo_pointery()
            under = self.nb.winfo_containing(rx, ry)
            if under not in (self.nb, self.canvas):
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
        """设置当前鼠标悬浮的页签序号（None 表示不在任何页签上）。"""
        if self._destroyed:
            return
        if not self._is_custom():
            idx = None
        if idx not in self._rects:
            idx = None
        if idx == self._hover:
            return
        self._hover = idx
        if self._paused:
            return
        self._update_active(True, HOVER_MS)
        self._update_hoverbar(True)

    # ------------------------------------------------------------ 事件
    def _schedule_layout(self):
        if self._destroyed or self._paused or self._layout_job is not None:
            return
        try:
            self._layout_job = self.nb.after_idle(self._do_layout)
        except tk.TclError:
            self._layout_job = None

    def _on_configure(self, _event=None):
        # 防抖：最大化/还原/拖动边框时合并连续 Configure，避免反复测量+重绘
        if self._destroyed:
            return
        self._layout_dirty = True
        if self._paused:
            return
        if self._configure_job is not None:
            try:
                self.nb.after_cancel(self._configure_job)
            except tk.TclError:
                pass
        try:
            self._configure_job = self.nb.after(30, self._run_configure)
        except tk.TclError:
            self._configure_job = None

    def _run_configure(self):
        self._configure_job = None
        self._schedule_layout()

    def _do_layout(self):
        self._layout_job = None
        if self._destroyed:
            return
        if self._paused:
            return
        if not self._is_custom():
            self._hide_all()
            return
        if not self._measure():
            return
        self._layout_dirty = False
        self._place_canvas()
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
        if self._paused:
            self._layout_dirty = True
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
        if self._paused:
            return
        # 页签几何只在尺寸/主题/页签数量变化时重新测量；普通切页直接复用缓存，
        # 省掉每次切页约 5ms 的 Tcl 全宽扫描。
        try:
            count = len(self.nb.tabs())
            width = int(self.nb.winfo_width())
        except tk.TclError:
            return
        if (self._layout_dirty or not self._rects
                or count != self._measured_count
                or width != self._measured_width):
            if not self._measure():
                return
            self._layout_dirty = False
        self._place_canvas()
        idx = self._current_index()
        if idx is None or idx not in self._rects:
            return
        old = self._current
        self._current = idx
        if old is None or old == idx or not self._active.visible:
            self._update_active(False)
        else:
            # 页面刚切换时主线程还要完成页签/页面重绘（几十毫秒）；立即启动
            # 动画会被堵住导致首帧跳变。延后一小段，等重绘结束再平滑滑动。
            self._schedule_slide()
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
            self._slide_job = self.nb.after(SLIDE_START_DELAY_MS,
                                            self._run_slide)
        except tk.TclError:
            self._slide_job = None

    def _run_slide(self):
        self._slide_job = None
        if self._destroyed or not self._is_custom():
            return
        self._update_active(True, SLIDE_MS)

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
