# -*- coding: utf-8 -*-
"""工具页签：抓包解析。"""
from __future__ import annotations

import contextlib
import io
import os
import subprocess
import tkinter as tk
from tkinter import filedialog, ttk

from ..capture import pcap
from .widgets import LogPanel, labeled_entry


class CaptureTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.v_pcap = tk.StringVar(value="")
        self.v_out = tk.StringVar(value=os.path.abspath("pcap_out"))
        labeled_entry(left, "pcap", self.v_pcap, width=40, row=0)
        ttk.Button(left, text="选择…", command=self._pick).grid(row=0, column=2)
        labeled_entry(left, "输出目录", self.v_out, width=40, row=1)
        ttk.Button(left, text="浏览…", command=self._pick_out).grid(row=1, column=2)
        for i, (text, cmd, argv) in enumerate([
            ("分析(analyze)", "analyze", ["analyze"]),
            ("只解 9003", "dissect9003", ["dissect9003"]),
            ("媒体统计", "media", ["media"]),
        ], start=2):
            ttk.Button(left, text=text, command=lambda a=argv: self._run(a)).grid(
                row=i, column=0, sticky="we", pady=2)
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

    def _run(self, argv):
        src = self.v_pcap.get().strip()
        if not src:
            self.log.log("请选择 pcap", "err")
            return
        out = self.v_out.get().strip() or "pcap_out"
        args = list(argv) + [src, "-o", out]
        def work():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                pcap.main(args)
            return buf.getvalue()
        self.app.bg.submit(work, on_done=lambda text: self.log.log(text.strip() or "完成", "done"),
                           on_error=lambda e: self.log.log("失败: %s" % e, "err"))

    def _open_report(self):
        path = os.path.join(self.v_out.get().strip(), "REPORT.md")
        if os.path.isfile(path):
            os.startfile(path) if hasattr(os, "startfile") else None
            self.log.log("报告: %s" % path, "info")
        else:
            self.log.log("尚无报告文件", "warn")


