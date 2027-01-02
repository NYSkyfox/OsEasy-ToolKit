# -*- coding: utf-8 -*-
"""自带播放窗口：黑底画布 + 等比居中贴图。

为什么不用 ffmpeg 的 ``-f sdl`` 窗口：学生端自带的是 FFmpeg N-77953（2016 年），
那个 SDL 输出设备在窗口被拉扯后不重建渲染视口，画面会错位、右下角留着上一帧，
看着就是花屏（本机用 xvfb 复现过，截图见 docs/analysis/cast-window-resize.md）。

这里自己画，窗口多大都只做三件事：算出等比矩形、居中、四周留黑。像素由
features/screencast/view.py 的 FramePump 提供（ffmpeg 负责缩放，tk 只负责贴图，
实测 960x540 能贴到 90 fps，滚动/拖动都不卡）。
"""
from __future__ import annotations

import time
import tkinter as tk

from oseasy_toolkit.features.screencast import view as VIEW

#: 画布底色 = 黑边颜色
BG = "#000000"
HINT_FG = "#dddddd"
HINT_FONT = ("", 12)
#: 拖动窗口时别每像素都重开解码：停手这么久才重新对齐
RESIZE_DEBOUNCE_MS = 250
#: 贴图轮询间隔（60 fps 的上限，实际按帧到达走）
FRAME_POLL_MS = 15
#: 目标尺寸变化小于这么多像素就不折腾解码器
MIN_RETARGET = 4
#: 拿不到真实分辨率时的兜底比例（与 view.FALLBACK_SIZE 一致）
FALLBACK_SIZE = VIEW.FALLBACK_SIZE


class CastWindow(tk.Toplevel):
    """一个自绘的广播画面窗口。关掉就停解码，接口与 player.Player 对齐。"""

    def __init__(self, master, url, exe, video_size=None,
                 title="OsEasy 屏幕广播", on_log=None, on_close=None,
                 low_latency=True, feed=False):
        tk.Toplevel.__init__(self, master)
        self.title(title)
        self.configure(bg=BG)
        self.geometry("960x600")
        self.minsize(240, 160)
        self.url = str(url)
        self.exe = str(exe or "")
        size = tuple(int(v) for v in (video_size or ()) if int(v) > 0)
        self.video_size = size if len(size) == 2 else FALLBACK_SIZE
        self._on_log = on_log or (lambda text, level="info": None)
        self._on_close = on_close

        #: 直连方案：不连 URL，整帧 H.264 由 DirectCast 推进解码器的 stdin
        self.feed_mode = bool(feed)
        self.pump = VIEW.FramePump(exe, url, on_frame=self._on_frame,
                                   on_log=self._on_log, low_latency=low_latency,
                                   feed=self.feed_mode)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, borderwidth=0)
        self.canvas.pack(fill="both", expand=True)
        self._item = self.canvas.create_image(0, 0, anchor="nw")
        self._hint = self.canvas.create_text(0, 0, text="正在接收教师画面…",
                                            fill=HINT_FG, font=HINT_FONT)
        self._photo = None
        self._pending = None
        self._box = (1, 1)
        self._target = (0, 0)
        self._resize_job = None
        self._tick_job = None
        self._closed = False
        self.shown = 0
        self.last_fps = 0.0
        self._fps_t = time.time()
        self._fps_n = 0
        self.canvas.bind("<Configure>", self._on_configure)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._tick_job = self.after(FRAME_POLL_MS, self._tick)

    # ---------------------------------------------------------- 对外
    def alive(self):
        """窗口还在不在（画面中断不算关闭，由上层「画面停了就关」兜底）。"""
        return not self._closed

    def stop(self, timeout=3.0):
        """关窗并停解码；返回 True 表示确实关过。"""
        was_open = not self._closed
        self.close()
        return was_open

    def describe(self):
        return "自带窗口 %dx%d（画面 %dx%d，%s）" % (
            self._target + self.video_size,
            "直连" if self.feed_mode else "TS")

    def feed(self, data):
        """直连：把一整帧 H.264 交给解码管道（由 DirectCast 调用）。"""
        if self.feed_mode:
            self.pump.feed(data)

    def close(self):
        if self._closed:
            return
        self._closed = True
        for job in (self._tick_job, self._resize_job):
            if job:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        self._tick_job = self._resize_job = None
        try:
            self.pump.stop()
        except Exception:                 # noqa: BLE001 - 关窗优先
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass
        if self._on_close:
            try:
                self._on_close()
            except Exception:            # noqa: BLE001
                pass

    # ---------------------------------------------------------- 布局
    def _on_configure(self, event):
        if self._closed:
            return
        self._box = (max(int(event.width), 1), max(int(event.height), 1))
        self.canvas.coords(self._hint, self._box[0] // 2, self._box[1] // 2)
        if self._photo is not None:
            self._place()
        self._schedule_retarget()

    def _schedule_retarget(self):
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except tk.TclError:
                pass
        self._resize_job = self.after(RESIZE_DEBOUNCE_MS, self._retarget)

    def _retarget(self):
        self._resize_job = None
        if self._closed:
            return
        want = VIEW.fit_inner(self.video_size[0], self.video_size[1],
                             self._box[0], self._box[1])
        if (self._target == want and self.pump.alive()):
            return
        if (abs(self._target[0] - want[0]) < MIN_RETARGET
                and abs(self._target[1] - want[1]) < MIN_RETARGET
                and self.pump.alive()):
            return
        self._target = want
        ok, msg = self.pump.start(want[0], want[1])
        if not ok:
            self._on_log(msg, "err")
            self.canvas.itemconfigure(self._hint, text="打不开画面\n%s" % msg)

    # ---------------------------------------------------------- 贴图
    def _on_frame(self, width, height, data):
        """解码线程回调：只丢进信箱，绝不在这里碰 Tk。"""
        self._pending = (width, height, data)

    def _tick(self):
        self._tick_job = None
        if self._closed:
            return
        pending, self._pending = self._pending, None
        if pending is not None:
            self._show(*pending)
        self._tick_job = self.after(FRAME_POLL_MS, self._tick)

    def _show(self, width, height, data):
        try:
            photo = tk.PhotoImage(master=self,
                                  data=VIEW.ppm_header(width, height) + data)
        except tk.TclError as exc:
            self._on_log("贴图失败：%s" % exc, "warn")
            return
        self._photo = photo
        self.canvas.itemconfigure(self._item, image=photo)
        self.canvas.itemconfigure(self._hint, state="hidden")
        self._place()
        self.shown += 1
        self._fps_n += 1
        now = time.time()
        if now - self._fps_t >= 1.0:
            self.last_fps = self._fps_n / (now - self._fps_t)
            self._fps_t, self._fps_n = now, 0

    def _place(self):
        """把画面摆到画布正中；尺寸不变时 tk 只挪坐标，不做缩放。"""
        size = self.pump.size or self._target
        if not size:
            return
        x = max(0, (self._box[0] - size[0]) // 2)
        y = max(0, (self._box[1] - size[1]) // 2)
        self.canvas.coords(self._item, x, y)


class CastPreview(tk.Frame):
    """屏幕广播页底部内嵌预览：无关闭按钮，有画面就贴图，没有就显示提示文案。

    与 CastWindow 共用同一套 FramePump 解码；区别是它嵌在页面里、可随时
    start/stop（切到别的页面/未收流时停止解码，回到本页且收到画面再继续）。
    """

    def __init__(self, master, on_log=None, height=170):
        tk.Frame.__init__(self, master)
        self._on_log = on_log or (lambda text, level="info": None)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, borderwidth=0,
                                height=height)
        self.canvas.pack(fill="both", expand=True)
        self._item = self.canvas.create_image(0, 0, anchor="nw")
        self._placeholder = self.canvas.create_text(
            0, 0, text="", fill=HINT_FG, font=HINT_FONT, justify="center",
            width=420)
        self._photo = None
        self._pending = None
        self.pump = None
        self._video_size = FALLBACK_SIZE
        self._url = ""
        self._exe = ""
        self._feed_mode = False
        self._box = (1, 1)
        self._target = (0, 0)
        self._resize_job = None
        self._tick_job = None
        self._closed = False
        self.shown = 0
        self._placeholder_text = ""
        self.canvas.bind("<Configure>", self._on_configure)
        self._tick_job = self.after(FRAME_POLL_MS, self._tick)

    # ---------------------------------------------------------- 对外
    def set_placeholder(self, text):
        """显示占位文案（没有收到广播流时）。重复调用不会反复重画。"""
        text = str(text or "")
        if self._placeholder_text == text and self._photo is None:
            return
        self._placeholder_text = text
        self._photo = None
        self._pending = None
        try:
            self.canvas.itemconfigure(self._item, image="")
            self.canvas.itemconfigure(self._placeholder, text=text, state="normal")
        except tk.TclError:
            return
        self._place_hint()

    def start(self, url, exe, video_size=None, feed=False):
        """启动内嵌解码器；返回 (ok, 说明)。"""
        size = tuple(int(v) for v in (video_size or ()) if int(v) > 0)
        if len(size) == 2:
            self._video_size = size
        self._url = str(url or "")
        self._exe = str(exe or "")
        self._feed_mode = bool(feed)
        self._stop_pump()
        self._target = (0, 0)
        self._placeholder_text = ""
        try:
            self.canvas.itemconfigure(self._placeholder, state="hidden")
        except tk.TclError:
            pass
        self.pump = VIEW.FramePump(self._exe, self._url, on_frame=self._on_frame,
                                   on_log=self._on_log, low_latency=True,
                                   feed=self._feed_mode)
        self._schedule_retarget()
        return True, ""

    def feed(self, data):
        """直连：把整帧 H.264 交给内嵌解码器。"""
        if self._feed_mode and self.pump is not None:
            self.pump.feed(data)

    def stop(self):
        """停解码（保留控件与占位能力）。"""
        self._stop_pump()
        self._pending = None
        self._target = (0, 0)

    def close(self):
        """控件销毁前调用：停定时器与解码进程。"""
        if self._closed:
            return
        self._closed = True
        self._stop_pump()
        for job in (self._tick_job, self._resize_job):
            if job:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        self._tick_job = self._resize_job = None

    def alive(self):
        return self.pump is not None and self.pump.alive()

    # ---------------------------------------------------------- 内部
    def _stop_pump(self):
        pump, self.pump = self.pump, None
        if pump is not None:
            try:
                pump.stop()
            except Exception:              # noqa: BLE001 - 停解码优先
                pass

    def _on_configure(self, event):
        if self._closed:
            return
        self._box = (max(int(event.width), 1), max(int(event.height), 1))
        self._place_hint()
        if self._photo is not None:
            self._place()
        if self.pump is not None:
            self._schedule_retarget()

    def _place_hint(self):
        try:
            self.canvas.coords(self._placeholder, self._box[0] // 2,
                               self._box[1] // 2)
            self.canvas.itemconfigure(
                self._placeholder, width=max(80, self._box[0] - 20))
        except tk.TclError:
            pass

    def _schedule_retarget(self):
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except tk.TclError:
                pass
        try:
            self._resize_job = self.after(RESIZE_DEBOUNCE_MS, self._retarget)
        except tk.TclError:
            self._resize_job = None

    def _retarget(self):
        self._resize_job = None
        if self._closed or self.pump is None:
            return
        want = VIEW.fit_inner(self._video_size[0], self._video_size[1],
                             self._box[0], self._box[1])
        if self._target == want and self.pump.alive():
            return
        self._target = want
        ok, msg = self.pump.start(want[0], want[1])
        if not ok:
            self._on_log(msg, "err")
            self.set_placeholder("打开预览失败\n%s" % msg)

    def _on_frame(self, width, height, data):
        self._pending = (width, height, data)

    def _tick(self):
        self._tick_job = None
        if self._closed:
            return
        pending, self._pending = self._pending, None
        if pending is not None:
            self._show(*pending)
        try:
            self._tick_job = self.after(FRAME_POLL_MS, self._tick)
        except tk.TclError:
            self._tick_job = None

    def _show(self, width, height, data):
        try:
            photo = tk.PhotoImage(master=self,
                                  data=VIEW.ppm_header(width, height) + data)
        except tk.TclError as exc:
            self._on_log("预览贴图失败：%s" % exc, "warn")
            return
        self._photo = photo
        self._placeholder_text = ""
        try:
            self.canvas.itemconfigure(self._item, image=photo)
            self.canvas.itemconfigure(self._placeholder, state="hidden")
        except tk.TclError:
            return
        self._place()
        self.shown += 1

    def _place(self):
        size = (self.pump.size if self.pump is not None else None) or self._target
        if not size:
            return
        x = max(0, (self._box[0] - size[0]) // 2)
        y = max(0, (self._box[1] - size[1]) // 2)
        try:
            self.canvas.coords(self._item, x, y)
        except tk.TclError:
            pass


__all__ = ["CastWindow", "CastPreview"]
