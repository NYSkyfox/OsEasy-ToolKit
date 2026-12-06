# -*- coding: utf-8 -*-
"""概览页的「远程桌面」组件：实拍缩略图 + 自动截图 + 另存原图。

为什么单独一个文件：1.28.5 之前这块逻辑塞在 overview.py 里，把概览页从 213 行撑到 458 行
（状态行、键值表、定时器、抓取、保存全在一个类里）。抓取与保存只依赖 host 的三样东西
（agent / run / alog），与概览页的「设备信息」没有交集，拆开之后两边各自能一屏读完。

一次只有一个目标在抓：本组件属于各自的 TargetView，页签切走时父控件被 PageTabs 收起，
`winfo_ismapped()` 变 0，定时器到点直接跳过，一个字节都不发。
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.config import ui
from oseasy_toolkit.features.preferences import timing
from oseasy_toolkit.features.udp import mmpc9030 as S

#: 缩略图的最大显示尺寸（像素）：超过就整数倍缩小，避免把整屏原图塞进页签
SHOT_MAX_W = 300
SHOT_MAX_H = 200

#: 自动截图的间隔：键名登记在 config/timings.py，这里只管边界与默认
LIVE_KEY = "agent.shot_s"
MIN_INTERVAL_S = 0.5
MAX_INTERVAL_S = 120.0


def scale_factor(width, height):
    """缩略图的整数缩小倍数：两个方向都不超过上限，至少 1（0 尺寸按 1 处理）。"""
    if width <= 0 or height <= 0:
        return 1
    return max(1, -(-width // SHOT_MAX_W), -(-height // SHOT_MAX_H))


class ShotView(ttk.Labelframe):
    """远程桌面：一张缩略图 + 「实时 / 间隔 / 抓屏 / 保存」四件控件。

    对宿主（OverviewPage）暴露：
      start() / stop()            自动截图的起停（连接/断开时由宿主通知）
      grab()                     立刻抓一张
      save()                     把最近一帧的原始 PNG 另存
      set_placeholder(text)      没有帧时的说明文字（有帧就不动）
      interval_seconds()         当前间隔（非法输入退回已保存值）
      has_frame()                是否已经有帧（保存按钮据此启用）
    """

    def __init__(self, parent, host):
        ttk.Labelframe.__init__(self, parent, text="远程桌面", padding=(10, 6))
        self.host = host
        self._busy = False
        self._img = None        # 必须留引用：PhotoImage 被回收后控件会变空白
        self._raw = None        # 最近一帧的原始 PNG（保存用，不是缩略图）
        self._live_id = None    # 自动截图的 after id
        self.v_live = tk.BooleanVar(value=True)
        self.v_interval = tk.StringVar(value="%g" % timing.get(LIVE_KEY))
        self._build()

    # ================================================================ 构建
    def _build(self):
        head = ttk.Frame(self)
        head.pack(side="top", fill="x")
        self.btn_save = ttk.Button(head, text="保存", width=6, state="disabled",
                                   command=self.save)
        self.btn_save.pack(side="right")
        self.btn_shot = ttk.Button(head, text="抓屏", width=6, command=self.grab)
        self.btn_shot.pack(side="right", padx=(0, 4))
        self.chk_live = ttk.Checkbutton(head, text="实时", variable=self.v_live,
                                       command=self._on_live_toggle)
        self.chk_live.pack(side="left")

        line = ttk.Frame(self)
        line.pack(side="top", fill="x", pady=(2, 0))
        ttk.Label(line, text="间隔", foreground=ui.COLOR_MUTED).pack(side="left")
        self.e_interval = ttk.Entry(line, textvariable=self.v_interval, width=5)
        self.e_interval.pack(side="left", padx=(4, 2))
        ttk.Label(line, text="秒", foreground=ui.COLOR_MUTED).pack(side="left")
        self.e_interval.bind("<Return>", self._on_interval_change)
        self.e_interval.bind("<FocusOut>", self._on_interval_change)
        self.lbl_info = ttk.Label(line, text="", foreground=ui.COLOR_MUTED)
        self.lbl_info.pack(side="right")

        bg = ui.LOG_BACKGROUND
        try:
            bg = ttk.Style(self).lookup("TFrame", "background") or bg
        except tk.TclError:
            pass
        self.lbl_shot = tk.Label(self,
                                 text="连上目标后自动抓一张\n（也可以点「抓屏」重抓）",
                                 bg=bg, fg=ui.COLOR_MUTED, justify="center",
                                 width=30, height=7, bd=0)
        self.lbl_shot.pack(side="top", fill="both", expand=True, pady=(6, 0))

    # ================================================================ 查询
    def has_frame(self):
        return bool(self._raw)

    @property
    def image(self):
        return self._img

    @property
    def raw(self):
        return self._raw

    def set_placeholder(self, text):
        """没有帧时显示一句说明；已有帧就保持不动（断线后仍看得到最后一帧）。"""
        if self._raw is not None:
            return
        try:
            self.lbl_shot.config(image="", text=text)
            self.lbl_info.config(text="")
        except tk.TclError:
            pass

    def note_session_zero(self):
        """Agent 在服务会话（会话 0）：那里没有桌面，实时抓只会反复拿黑图。

        所以直接关掉「实时」并把原因写在信息行上，而不是每 3 秒报一次错。
        """
        try:
            self.v_live.set(False)
        except tk.TclError:
            pass
        self.stop()
        self._msg("会话 0（无桌面）")

    def _set_buttons(self, able):
        """抓屏按钮跟着「是否在抓」走；保存按钮跟着「有没有帧」走。"""
        try:
            self.btn_shot.config(state="normal" if able else "disabled")
            self.btn_save.config(
                state="normal" if (able and self._raw) else "disabled")
        except tk.TclError:
            pass

    # ============================================================ 间隔与定时
    def interval_seconds(self):
        """当前间隔（秒）：非法输入退回已保存值，并夹到 [MIN, MAX]。"""
        try:
            value = float(self.v_interval.get())
        except (TypeError, ValueError):
            value = timing.get(LIVE_KEY)
        return max(MIN_INTERVAL_S, min(MAX_INTERVAL_S, value))

    def _on_interval_change(self, _event=None):
        value = self.interval_seconds()
        ok, note = timing.set_value(LIVE_KEY, value)
        if not ok:
            self.host.alog("自动截图间隔没保存（%s）：%s" % (value, note), "warn")
        try:
            self.v_interval.set("%g" % value)
        except tk.TclError:
            return value
        if self.v_live.get():
            self.start()
        return value

    def _on_live_toggle(self):
        if self.v_live.get():
            self.start()
        else:
            self.stop()

    def start(self):
        """开始自动截图（已经在跑就按新间隔重排）。"""
        self.stop()
        if not self.v_live.get():
            return
        self._schedule()

    def stop(self):
        if self._live_id is not None:
            try:
                self.after_cancel(self._live_id)
            except tk.TclError:
                pass
            self._live_id = None

    def _schedule(self):
        try:
            self._live_id = self.after(int(self.interval_seconds() * 1000),
                                       self._tick)
        except tk.TclError:
            self._live_id = None

    def _tick(self):
        """到点抓一张：只在「本页可见 + 在线 + 没在抓」时真的发命令。

        页签切走时父控件被收起（winfo_ismapped() 为 0），这里直接跳过 ——
        所以同一时刻只有当前显示的那台目标在抓。
        """
        self._live_id = None
        if not self.v_live.get():
            return
        try:
            visible = bool(self.winfo_ismapped())
        except tk.TclError:
            return
        if visible and not self._busy and getattr(self.host, "agent", None):
            self.grab()
        self._schedule()

    # ============================================================ 抓取与保存
    def grab(self, *_args, **_kwargs):
        """让目标机截一张屏并显示（原图留在内存，供「保存」用）。"""
        if getattr(self.host, "agent", None) is None:
            self._msg("尚未连接：先在左侧选中目标并点「投放 Agent」")
            return False
        if self._busy:
            return False
        self._busy = True
        self._set_buttons(False)
        try:
            self.lbl_info.config(text="正在抓屏…")
        except tk.TclError:
            pass
        self.host.run(lambda: self.host.agent.shot(),
                      on_done=self._done, on_error=self._failed)
        return True

    def _done(self, data):
        self._busy = False
        self._set_buttons(True)
        if not data:
            self._failed(IOError("目标机返回了空数据"))
            return
        try:
            img = tk.PhotoImage(data=data)      # Tk 8.6 直接认 PNG
        except tk.TclError as exc:
            self._failed(exc)
            return
        raw_w, raw_h = img.width(), img.height()
        factor = scale_factor(raw_w, raw_h)
        if factor > 1:
            img = img.subsample(factor, factor)
        self._img = img
        self._raw = data                        # 保存原图，不是缩略图
        try:
            self.lbl_shot.config(image=img, text="")
            self.lbl_info.config(text="%dx%d · %s（缩到 1/%d）"
                                      % (raw_w, raw_h,
                                         S.natural_size(len(data)), factor))
            self.btn_save.config(state="normal")
        except tk.TclError:
            return
        self.host.alog("远程桌面截图已更新（%dx%d）" % (raw_w, raw_h), "done")

    def _failed(self, exc):
        self._busy = False
        self._set_buttons(True)
        message = "抓屏失败：%s" % (exc,)
        try:
            if self._raw is None:
                self.lbl_shot.config(image="", text=message)
            self.lbl_info.config(text="抓屏失败")
        except tk.TclError:
            return
        self.host.alog(message, "err")

    def save(self):
        """把最近一帧的**原始 PNG**存到本地（界面上显示的是缩略图）。"""
        if not self._raw:
            self._msg("还没有截图：先连上目标，或点「抓屏」")
            return False
        label = (self.host.label() or "remote").replace(":", "_").replace("\\", "_")
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            initialfile="screen_%s_%s.png" % (label, time.strftime("%H%M%S")),
            filetypes=[("PNG 图片", "*.png")])
        if not path:
            return False
        try:
            with open(path, "wb") as fh:
                fh.write(self._raw)
        except OSError as exc:
            self._msg("保存失败：%s" % exc)
            self.host.alog("截图保存失败 %s：%s" % (path, exc), "err")
            return False
        self._msg("已保存 %s" % path)
        self.host.alog("截图已保存 %s（%s）"
                       % (path, S.natural_size(len(self._raw))), "done")
        return True

    def _msg(self, text):
        try:
            self.lbl_info.config(text=text)
        except tk.TclError:
            pass


__all__ = ["ShotView", "LIVE_KEY", "SHOT_MAX_W", "SHOT_MAX_H",
           "MIN_INTERVAL_S", "MAX_INTERVAL_S"]
