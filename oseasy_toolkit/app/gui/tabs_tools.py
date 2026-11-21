# -*- coding: utf-8 -*-
"""工具页签：抓包解析。"""
from __future__ import annotations

import contextlib
import io
import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.features.capture import pcap
from oseasy_toolkit.app.gui.widgets import LogPanel, labeled_entry


class CaptureTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        # R31：解析任务互斥。redirect_stdout 改的是进程级 sys.stdout，
        # 连点两次会让两个线程互相抢 sys.stdout，甚至把它永久留在 StringIO 上。
        self._busy = False
        self._buttons = []
        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.v_pcap = tk.StringVar(value="")
        self.v_out = tk.StringVar(value=os.path.abspath("pcap_out"))
        labeled_entry(left, "pcap", self.v_pcap, width=40, row=0)
        ttk.Button(left, text="选择…", command=self._pick).grid(row=0, column=2)
        labeled_entry(left, "输出目录", self.v_out, width=40, row=1)
        ttk.Button(left, text="浏览…", command=self._pick_out).grid(row=1, column=2)
        for i, (text, argv) in enumerate([
            ("分析(analyze)", ["analyze"]),
            ("只解 9003", ["dissect9003"]),
            ("媒体统计", ["media"]),
        ], start=2):
            btn = ttk.Button(left, text=text, command=lambda a=argv: self._run(a))
            btn.grid(row=i, column=0, sticky="we", pady=2)
            self._buttons.append(btn)
        ttk.Label(left, text="依赖 tshark 4.x / capinfos", foreground="#666666").grid(
            row=6, column=0, columnspan=3, sticky="w")

        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=1, sticky="nsew")
        self.log = LogPanel(right, height=22)
        self.log.pack(fill="both", expand=True)
        btns = ttk.Frame(right)
        btns.pack(fill="x")
        ttk.Button(btns, text="打开报告", command=self._open_report).pack(side="left")
        ttk.Button(btns, text="清空", command=self.log.clear).pack(side="right")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)

    def _pick(self):
        p = filedialog.askopenfilename(filetypes=[("pcap", "*.pcap *.pcapng"), ("All", "*.*")])
        if p:
            self.v_pcap.set(p)

    def _pick_out(self):
        d = filedialog.askdirectory()
        if d:
            self.v_out.set(d)

    def _set_busy(self, busy):
        """运行中禁用/恢复全部解析按钮，避免连点重入。"""
        self._busy = bool(busy)
        for btn in self._buttons:
            try:
                btn.configure(state="disabled" if busy else "normal")
            except tk.TclError:
                pass

    def _run(self, argv):
        if self._busy:
            self.log.log("上一次解析还没结束，请稍候", "warn")
            return
        src = self.v_pcap.get().strip()
        if not src:
            self.log.log("请选择 pcap", "err")
            return
        out = self.v_out.get().strip() or "pcap_out"
        args = list(argv) + [src, "-o", out]

        def work():
            buf = io.StringIO()
            # with 保证异常/SystemExit 时也一定还原 sys.stdout
            with contextlib.redirect_stdout(buf):
                rc = pcap.main(args)
            if rc:
                # main 现在会校验输入并返回退出码（2=输入不合法）；旧代码把非零
                # 退出码照样当成功，日志里只剩"完成"，用户以为解析跑过了。
                raise RuntimeError((buf.getvalue().strip()
                                    or "pcap 分析失败（退出码 %d）" % rc))
            return buf.getvalue()

        self._set_busy(True)
        self.log.log("开始解析：%s" % " ".join(argv), "info")
        self.app.bg.submit(work, on_done=self._done, on_error=self._failed)

    def _done(self, text):
        self._set_busy(False)
        self.log.log((text or "").strip() or "完成", "done")

    def _failed(self, exc):
        self._set_busy(False)
        self.log.log("失败: %s" % exc, "err")

    def shutdown(self):
        """退出钩子（R36）：本页不持有长驻服务/线程，只收尾可能仍在跑的解析。"""
        self._set_busy(False)

    def _open_report(self):
        path = os.path.join(self.v_out.get().strip(), "REPORT.md")
        if os.path.isfile(path):
            if hasattr(os, "startfile"):
                os.startfile(path)
            self.log.log("报告: %s" % path, "info")
        else:
            self.log.log("尚无报告文件", "warn")
