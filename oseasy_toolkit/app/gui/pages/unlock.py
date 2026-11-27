# -*- coding: utf-8 -*-
r"""「解锁」页：键盘过滤驱动放行（可勾选、可自定义周期）+ USB/网络运行时解锁。

键盘锁定发生在学生机的键盘过滤驱动里（KbFilter.sys，设备 \\.\OeKbdFilter）：
客户端加锁发 0x000B2004，本页发的是同一张表里的 0x000B2008（放行）。驱动自己不
会定时重新上锁，但屏幕广播等动作会重新下发加锁，所以这里提供「循环周期」把状态顶回去。
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel
from oseasy_toolkit.features.patch import runtime_unlock
from oseasy_toolkit.features.unlock import (DEFAULT_INTERVAL_MS,
                                            KeyboardUnlocker, UnlockOptions)
from oseasy_toolkit.platform.win import keyboard_unlock


def _ts():
    return time.strftime("%Y%m%d-%H%M%S")


class UnlockTab(ttk.Frame):
    """解锁页：键盘解锁（循环下发）+ 运行时解锁（USB / 网络）。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.unlocker = None
        self._running = False

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        # ---------------- 键盘解锁
        kbd = ttk.LabelFrame(left, text="键盘解锁", padding=6)
        kbd.grid(row=0, column=0, sticky="we")
        self.v_kbd = tk.BooleanVar(value=True)
        ttk.Checkbutton(kbd, text="启用键盘解锁（放行 KbFilter 驱动级封锁）",
                        variable=self.v_kbd).grid(row=0, column=0, columnspan=3,
                                                  sticky="w")
        row = ttk.Frame(kbd)
        row.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(row, text="循环周期(毫秒)").pack(side="left")
        from oseasy_toolkit.features.preferences import timing
        self._timing = timing
        self.v_interval = tk.StringVar(
            value=str(timing.get_int("unlock.interval_ms")))
        ttk.Entry(row, textvariable=self.v_interval, width=8).pack(side="left", padx=6)
        ttk.Label(row, text="（默认 400；广播开始后会重新锁上，靠它顶回去）",
                  foreground="#666666").pack(side="left")

        self.v_spec = tk.BooleanVar(value=False)
        ttk.Checkbutton(kbd, text="同时清除特殊键掩码（键盘能打字但个别键没反应时勾）",
                        variable=self.v_spec).grid(row=2, column=0, columnspan=3,
                                                   sticky="w", pady=(4, 0))

        actions = ttk.Frame(kbd)
        actions.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.btn_start = ttk.Button(actions, text="开始", command=self.start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(actions, text="停止", command=self.stop, state="disabled")
        self.btn_stop.pack(side="left", padx=4)
        ttk.Button(actions, text="立即解锁一次", command=self.once).pack(side="left")

        self.v_st_kbd = tk.StringVar(value="状态：未启动")
        ttk.Label(kbd, textvariable=self.v_st_kbd, justify="left").grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))

        # ---------------- 运行时解锁
        run = ttk.LabelFrame(left, text="运行时解锁（只改状态，不改文件）", padding=6)
        run.grid(row=1, column=0, sticky="we", pady=(6, 0))
        ttk.Button(run, text="USB 解锁（StopWorking + 重枚举）",
                   command=lambda: self._bg(runtime_unlock.usb_unlock_full)
                   ).pack(anchor="w", pady=3)
        ttk.Button(run, text="解除 OeNetLimit 网络限制",
                   command=lambda: self._bg(runtime_unlock.net_enable_full)).pack(anchor="w")
        from oseasy_toolkit.app.gui.common.interval import IntervalField
        # 每一步之间等多久：只影响上面两条运行时解锁
        step_row = ttk.Frame(run)
        step_row.pack(anchor="w", pady=(6, 0))
        IntervalField(step_row, "patch.unlock_step_ms", label="步骤等待",
                      on_error=lambda m: self.log.log(m, "warn")).pack(side="left")
        ttk.Label(run, text="需 Windows + 管理员；结果写在右侧日志。",
                  foreground="#666666").pack(anchor="w", pady=(6, 0))

        # ---------------- 日志
        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=1, sticky="nsew")
        self.log = LogPanel(right, height=26)
        self.log.pack(fill="both", expand=True)
        bar = ttk.Frame(right)
        bar.pack(fill="x", pady=(2, 0))
        ttk.Button(bar, text="清空", command=self.log.clear).pack(side="right")
        ttk.Button(bar, text="保存", command=self.save_log).pack(side="right", padx=4)

        ttk.Label(left,
                  text="键盘锁来自学生机的键盘过滤驱动：客户端下发 0x000B2004 加锁，本页下发\n"
                       "0x000B2008 放行（同一张 IOCTL 表，方向相反）。驱动不会自己重新上锁，\n"
                       "但屏幕广播开始、黑屏肃静等动作会重新加锁，所以要周期下发把状态顶回去。\n"
                       "0x000B2008 不清特殊键掩码；个别键仍没反应时，勾上「清除特殊键掩码」再跑一次。\n"
                       "设备打不开通常是驱动没装、没加载，或没以管理员身份运行。\n"
                       "放行是对整台机器生效的，会一并放开本机其它键盘限制；只在自有或\n"
                       "已获授权的设备上使用。\n",
                  foreground="#666666", justify="left").grid(
            row=2, column=0, sticky="w", pady=(8, 0))

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        ok, msg = keyboard_unlock.device_available()
        if ok:
            self.log.log("设备 %s 可打开。" % keyboard_unlock.DEVICE_PATH, "info")
        else:
            self.log.log("设备 %s 暂不可用：%s" % (keyboard_unlock.DEVICE_PATH, msg), "warn")
        self.log.log("就绪：勾选键盘解锁后点「开始」，或先点「立即解锁一次」试一下。", "info")

    # ------------------------------------------------------------ 日志
    def _log(self, text, tag="info"):
        try:
            self.log.log(text, tag)
        except tk.TclError:
            pass

    def save_log(self):
        default = "unlock_%s.log" % _ts()
        path = filedialog.asksaveasfilename(parent=self, title="保存日志",
                                            initialfile=default,
                                            defaultextension=".log")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.log.dump())
        except OSError as exc:
            self._log("保存失败：%s" % exc, "err")
            return
        self._log("日志已保存到 %s" % path, "done")

    # ------------------------------------------------------------ 运行时解锁（USB/网络）
    def _bg(self, fn):
        self.app.bg.submit(lambda: fn(self._log),
                           on_done=lambda r: self._log("完成: %s" % (r,), "done"),
                           on_error=lambda e: self._log(str(e), "err"))

    # ------------------------------------------------------------ 键盘解锁
    def _unlock_options(self):
        raw = self.v_interval.get().strip() or DEFAULT_INTERVAL_MS
        # 顺手记成默认值：下次打开还是这个间隔
        self._timing.set_value("unlock.interval_ms", raw)
        return UnlockOptions(interval_ms=raw,
                             clear_spec=self.v_spec.get()).validated()

    def once(self):
        """单次下发，不进循环。"""
        if not self.v_kbd.get():
            self._log("未勾选「启用键盘解锁」。", "warn")
            return
        try:
            opts = self._unlock_options()
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        if opts.clear_spec:
            ok, msg = keyboard_unlock.clear_spec_mask()
            self._log("清空特殊键掩码：%s" % ("成功" if ok else msg),
                      "done" if ok else "warn")
        ok, msg = keyboard_unlock.release_once()
        if ok:
            self.v_st_kbd.set("状态：已下发一次解锁")
            self._log("已下发一次解锁（0x%08X）。" % keyboard_unlock.IOCTL_RELEASE, "done")
        else:
            self.v_st_kbd.set("状态：解锁失败")
            self._log("解锁失败：%s" % msg, "err")

    def start(self):
        if self._running:
            return
        if not self.v_kbd.get():
            self._log("未勾选「启用键盘解锁」，没有可执行的动作。", "warn")
            return
        try:
            opts = self._unlock_options()
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        self.unlocker = KeyboardUnlocker(keyboard_unlock, opts, on_event=self._on_event)
        self._running = True
        self._set_running(True)
        self.v_st_kbd.set("状态：循环中（每 %d 毫秒一次）" % opts.interval_ms)
        self._log("=" * 56, "head")
        self.app.bg.submit(self.unlocker.run,
                           on_done=self._finished, on_error=self._failed)

    def _on_event(self, kind, data):
        self.app.bg.post(lambda k=kind, d=data: self._handle(k, d))

    def _handle(self, kind, data):
        if kind == "log":
            text, tag = data
            self._log(text, tag)
            return
        if kind == "tick":
            self.v_st_kbd.set("状态：循环中 · 下发 %d 次，成功 %d，失败 %d"
                              % (data.get("attempts", 0), data.get("ok", 0),
                                 data.get("failed", 0)))
            return
        if kind == "done":
            self.v_st_kbd.set("状态：已停止 · 下发 %d 次，成功 %d，失败 %d"
                              % (data.get("attempts", 0), data.get("ok", 0),
                                 data.get("failed", 0)))

    def _finished(self, stats):
        self._running = False
        self._set_running(False)
        stats = stats or {}
        self.v_st_kbd.set("状态：已停止 · 下发 %d 次，成功 %d，失败 %d"
                          % (stats.get("attempts", 0), stats.get("ok", 0),
                             stats.get("failed", 0)))
        reason = {"giving-up": "连续失败已放弃", "single": "单次"}.get(
            stats.get("reason"), "已停止")
        self._log("循环结束（%s），耗时 %.1f 秒。" % (reason, stats.get("seconds", 0.0)),
                  "head")

    def _failed(self, exc):
        self._running = False
        self._set_running(False)
        self.v_st_kbd.set("状态：内部错误")
        self._log("解锁循环异常：%s" % exc, "err")

    def stop(self):
        if self.unlocker is not None and self._running:
            self._log("正在停止…（当前一轮收工后退出）", "warn")
            self.unlocker.stop()

    def _set_running(self, running):
        self.btn_start.configure(state="disabled" if running else "normal")
        self.btn_stop.configure(state="normal" if running else "disabled")

    # ------------------------------------------------------------ 生命周期
    def shutdown(self):
        if self.unlocker is not None:
            try:
                self.unlocker.stop()
            except Exception:
                pass
        self._running = False
        try:
            self._set_running(False)
        except tk.TclError:
            pass
