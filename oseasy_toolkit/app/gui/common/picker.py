# -*- coding: utf-8 -*-
"""可复用的「教师机 IP」选择控件（自动获取 + 手工填）。

做成独立控件而不是塞进某个页签，是因为 7777 教师端广播发现属于**全局能力**：
以后新增功能（下发命令、点名、锁屏…）都要先知道教师机是谁，直接把这个控件
嵌进新页面即可：

    picker = TeacherIpPicker(parent, app, on_log=self._log)
    ip = picker.get()
    ...
    def shutdown(self):
        picker.shutdown()

真正的发现逻辑在 oseasy_toolkit.features.discovery.facade.teacher_finder，本控件只做界面与
线程编排（Background.submit），不重复实现协议。
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.features.discovery import teacher_finder as FINDER

CHANNEL_CHOICES = ("自动（读 core.conf）", "不过滤", "手动指定频道")
_CHANNEL_MODES = {
    "自动（读 core.conf）": "auto",
    "不过滤": "off",
    "手动指定频道": "channel",
}


class TeacherIpPicker(ttk.Frame):
    """IP 输入框 + 频道选择。

    默认从首页启动扫描写入的缓存自动填写教师机 IP；show_find=False 时不再画
    「自动获取」按钮与频道行（高级页用），由顶部「刷新教师机列表」统一刷新。
    """

    def __init__(self, parent, app, on_log=None, on_change=None, timeout=8.0,
                 show_find=True, auto_fill=True):
        ttk.Frame.__init__(self, parent)
        self.app = app
        self.on_log = on_log or (lambda text, tag="info": None)
        self.on_change = on_change
        self.timeout = float(timeout)
        self.stop_evt = threading.Event()
        self._busy = False
        self.show_find = bool(show_find)
        self.auto_fill = bool(auto_fill)

        ttk.Label(self, text="教师机 IP").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.v_ip = tk.StringVar(value="")
        self.entry = ttk.Entry(self, textvariable=self.v_ip, width=18)
        self.entry.grid(row=0, column=1, sticky="we")
        self.v_ip.trace_add("write", lambda *_: self._changed())
        self.v_channel = tk.StringVar(value=CHANNEL_CHOICES[0])
        self.v_chan = tk.StringVar(value="")
        self.btn_find = None
        self.cb_channel = None
        self.e_chan = None
        if self.show_find:
            self.btn_find = ttk.Button(self, text="自动获取", width=10,
                                       command=self.find)
            self.btn_find.grid(row=0, column=2, padx=(6, 0))
            ttk.Label(self, text="频道").grid(row=1, column=0, sticky="w",
                                              padx=(0, 6), pady=(4, 0))
            self.cb_channel = ttk.Combobox(self, textvariable=self.v_channel,
                                           values=list(CHANNEL_CHOICES),
                                           state="readonly", width=16)
            self.cb_channel.grid(row=1, column=1, sticky="we", pady=(4, 0))
            # 手动填的是**频道号**（1-30），掩码由 core.channel 换算：用户面对的是「频道 3」
            self.e_chan = ttk.Entry(self, textvariable=self.v_chan, width=6)
            self.e_chan.grid(row=1, column=2, sticky="we", padx=(6, 0), pady=(4, 0))
            self.e_chan.configure(state="disabled")
            self.cb_channel.bind("<<ComboboxSelected>>",
                                 lambda _e: self._sync_chan_entry())
            self._sync_chan_entry()

        self.lbl_status = ttk.Label(self, text="（未获取）", foreground="#666666",
                                    wraplength=260, justify="left")
        self.lbl_status.grid(row=2 if self.show_find else 1, column=0,
                             columnspan=3, sticky="w", pady=(4, 0))
        self.columnconfigure(1, weight=1)
        if self.auto_fill:
            self.refresh_from_cache()

    # ---- 取值 ----------------------------------------------------------
    def get(self):
        return self.v_ip.get().strip()

    def set_ip(self, ip):
        self.v_ip.set(ip or "")

    def set_status(self, text, color="#666666"):
        self.lbl_status.config(text=text, foreground=color)

    def refresh_from_cache(self, result=None, announce=False):
        """从首页教师机缓存自动填写 IP；顶部刷新完成后也由页面钩子调到这里。"""
        from oseasy_toolkit.features.home import status as HOME
        try:
            info = HOME.current_teacher() or {}
        except Exception:                    # noqa: BLE001 - 缓存坏了当没有
            info = {}
        ip = ""
        if isinstance(result, dict):
            ips = result.get("ips") or []
            ip = (ips[0] if ips else "").strip()
        if not ip:
            ip = (info.get("ip") or "").strip()
        if ip:
            changed = ip != self.get()
            if changed:
                self.set_ip(ip)
            chan = info.get("channel")
            text = "已自动填写：%s" % ip
            if chan is not None:
                text += "（本机频道 %s）" % chan
            self.set_status(text, "#1e7b34")
            if announce and changed:
                self.on_log("[教师机] 自动填写：%s" % ip, "info")
            return
        if not self.get():
            self.set_status("暂无教师机缓存，可用顶部「刷新教师机列表」重新获取",
                            "#b26a00")

    def _changed(self):
        if self.on_change is not None:
            try:
                self.on_change(self.get())
            except Exception:
                pass

    def _sync_chan_entry(self):
        """频道号输入框只在「手动指定频道」时出现，否则收起来（别留个空框让人以为漏填）。"""
        if self.cb_channel is None or self.e_chan is None:
            return
        mode = _CHANNEL_MODES.get(self.v_channel.get(), "auto")
        manual = mode == "channel"
        self.e_chan.configure(state="normal" if manual else "disabled")
        try:
            if manual:
                self.e_chan.grid()
            else:
                self.e_chan.grid_remove()
        except tk.TclError:
            pass
        if not manual:
            self.v_chan.set("")

    # ---- 自动获取 ------------------------------------------------------
    def find(self):
        if not self.show_find or self.btn_find is None:
            return
        if self._busy:
            self.on_log("正在监听教师端广播，请稍候…", "warn")
            return
        try:
            mode = _CHANNEL_MODES.get(self.v_channel.get(), "auto")
            expected, explain = FINDER.resolve_channel(mode, self.v_chan.get().strip())
        except ValueError as exc:
            self.on_log(str(exc), "err")
            return
        self._busy = True
        self.stop_evt.clear()
        self.btn_find.configure(state="disabled", text="监听中…")
        self.set_status("正在监听 7777 教师端广播…", "#1f4e79")
        self.on_log("[自动获取] %s" % explain, "info")
        self.on_log("[自动获取] 监听 7777 中，最多 %.0f 秒…" % self.timeout, "info")

        port = FINDER.PORT
        stop_evt = self.stop_evt
        timeout = self.timeout

        def work():
            return FINDER.find_teacher(timeout=timeout, port=port,
                                       expected_channel=expected,
                                       stop_evt=stop_evt,
                                       on_event=lambda kind, data: self.app.bg.post(
                                           lambda k=kind, d=data: self._on_event(k, d)))

        self.app.bg.submit(work, on_done=self._done, on_error=self._failed)

    def _on_event(self, kind, data):
        if kind == "heard":
            # 报文里是掩码；日志里给频道号，掩码留作括注便于对抓包
            self.on_log("[自动获取] 听到广播：teacher_ip=%s %s 来自 %s"
                        % (data.get("teacher_ip"), CHANNEL.describe(data.get("channel")),
                           data.get("src")),
                        "info")
        elif kind == "skip":
            self.on_log("[自动获取] 忽略 %s：%s" % (data.get("src"), data.get("why")), "dim")

    def _done(self, result):
        self._busy = False
        if self.btn_find is not None:
            self.btn_find.configure(state="normal", text="自动获取")
        if result is None:
            self.set_status("（没有结果）", "#b00020")
            return
        if result.ok:
            self.set_ip(result.ip)
            self.set_status(result.describe(), "#1e7b34")
            self.on_log("[自动获取] 已填入教师机 IP：%s" % result.ip, "done")
            self._changed()
            return
        self.set_status(result.reason_text, "#b26a00")
        for line in result.describe().splitlines():
            self.on_log("[自动获取] %s" % line.strip(), "warn")

    def _failed(self, exc):
        self._busy = False
        if self.btn_find is not None:
            self.btn_find.configure(state="normal", text="自动获取")
        self.set_status("获取失败：%s" % exc, "#b00020")
        self.on_log("[自动获取] 失败：%s" % exc, "err")

    # ---- 生命周期 ------------------------------------------------------
    def shutdown(self):
        """页签关闭时调用：把正在阻塞的监听叫停，按钮恢复。"""
        try:
            self.stop_evt.set()
        except Exception:
            pass
        self._busy = False
        try:
            if self.btn_find is not None:
                self.btn_find.configure(state="normal", text="自动获取")
        except tk.TclError:
            pass
