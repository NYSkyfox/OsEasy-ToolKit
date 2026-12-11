# -*- coding: utf-8 -*-
"""远端命令确认窗（1.32.0）：参数没法自动推断时，把命令交给用户过一眼。

为什么需要它：不是每个页面功能都能可靠地翻译成 CLI 参数（ARP 投毒要目标列表 +
网关、抓包要网卡与过滤条件、教师端要端口与频道）。与其猜错参数在别人机器上执行，
不如预填一条建议命令让操作者确认/修改——**远端模式下绝不静默在本机执行**。

调用方只需要一行（命令必须是真的、CLI 认得出来的，否则用户只会拿到 argparse 报错）：
    if self.app.remote_ask("ARP 投毒",
                           "arp poison --scene gateway --victim 10.0.0.9 "
                           "--gateway 10.0.0.1 --yes", self.log.log):
        return
"""
from __future__ import annotations

import shlex
import tkinter as tk
from tkinter import ttk

TITLE = "在远端执行"


class RemoteAskDialog(tk.Toplevel):
    """可编辑命令 + 执行。执行走 AgentHub 选中的那台设备。"""

    def __init__(self, parent, app, title, argv_text, on_log=None):
        tk.Toplevel.__init__(self, parent)
        self.app = app
        self.on_log = on_log or (lambda text, tag="info": None)
        self.title("%s — 远端命令确认" % title)
        self.transient(parent)
        self.resizable(True, False)
        body = ttk.Frame(self, padding=10)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="目标：%s（顶部「执行方」选择的设备）"
                  % app.executor.describe()).pack(anchor="w")
        ttk.Label(body, text="main.py 后面的参数（可修改）：",
                  foreground="#666666").pack(anchor="w", pady=(6, 2))
        self.v_text = tk.StringVar(value=argv_text or "")
        entry = ttk.Entry(body, textvariable=self.v_text, width=88)
        entry.pack(fill="x")
        entry.focus_set()
        entry.bind("<Return>", lambda _e: self._run())
        self.out = tk.Text(body, height=7, wrap="none", font=("Consolas", 9),
                           background="#0c0c0c", foreground="#d4d4d4")
        self.out.pack(fill="both", expand=True, pady=(8, 0))
        foot = ttk.Frame(body)
        foot.pack(fill="x", pady=(8, 0))
        ttk.Button(foot, text="关闭", command=self.destroy).pack(side="right")
        self.btn_run = ttk.Button(foot, text="执行", command=self._run)
        self.btn_run.pack(side="right", padx=(0, 6))
        self.bind("<Escape>", lambda _e: self.destroy())
        self._center(parent)

    def _center(self, parent):
        try:
            self.update_idletasks()
            w = max(720, self.winfo_reqwidth())
            h = max(240, self.winfo_reqheight())
            x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
            y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 3)
            self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        except tk.TclError:
            pass

    def _append(self, text):
        try:
            self.out.insert("end", text)
            self.out.see("end")
        except tk.TclError:
            pass

    def _run(self):
        argv = shlex.split(self.v_text.get() or "")
        if not argv:
            return
        ex = self.app.executor
        if not ex.remote:
            self._append("当前是「本机」执行方：请先在顶部切到远端。" + chr(10))
            return
        self.btn_run.configure(state="disabled")
        self._append("[%s] main.py %s%s" % (ex.describe(), " ".join(argv), chr(10)))

        # 执行在后台线程：回调和日志都必须 post 回主线程再画。直接在后台线程碰 Tk
        # 会 abort 进程（gui/common/widgets.py 头部那条规矩），或者让按钮永久卡死。
        def done(res):
            self.app.bg.post(lambda: self._show_result(res))

        def say(text, tag="info"):
            cb = self.on_log
            self.app.bg.post(lambda: cb(text, tag))

        ex.run_async(argv, on_log=say, on_done=done)

    def _show_result(self, res):
        try:
            if not self.winfo_exists():
                return
            self.btn_run.configure(state="normal")
        except tk.TclError:
            return
        self._append("rc=%s · %s ms%s" % (res.get("rc"), res.get("elapsed_ms"),
                                          chr(10)))
        out = (res.get("stdout") or "").strip()
        err = (res.get("stderr") or "").strip()
        if out:
            self._append(out + chr(10))
        if err:
            self._append("[stderr] " + err + chr(10))


__all__ = ["RemoteAskDialog", "TITLE"]
