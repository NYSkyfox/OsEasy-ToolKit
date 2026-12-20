# -*- coding: utf-8 -*-
"""假截图子页：用本地 BMP 替换截图函数（文件模式 / 内存模式）。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.app.gui.common.widgets import labeled_entry
from oseasy_toolkit.features.patch import engine, shellcode


class FakeScreenPage(ttk.Frame):
    """假截图子页。"""

    def __init__(self, parent, app, log, log_cb, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="假截图")
        self.app = app
        self.log = log
        self._log_cb = log_cb
        self.v_dir = v_dir
        self.v_bmp = tk.StringVar(value="")
        self._build()

    def _build(self):
        labeled_entry(self, "BMP(32bpp)", self.v_bmp, width=48, row=0)
        ttk.Button(self, text="选择…",
                   command=self._pick_bmp).grid(row=0, column=2, padx=4)
        ttk.Button(self, text="应用到文件（StudentLogic.dll）",
                   command=self.apply_file).grid(row=1, column=0, sticky="w", pady=4)
        ttk.Button(self, text="应用到运行中进程",
                   command=self.apply_mem).grid(row=1, column=1, sticky="w")
        ttk.Label(self, text="把 FUN_1008CB70 函数体替换为读取本地 BMP 的 shellcode；"
                             "文件模式会先备份。", foreground="#666666").grid(
            row=2, column=0, columnspan=3, sticky="w")
        # 与其它子页一致：本页自己的日志格（写盘/写内存的进度都落在这里）
        self.log_area = LogArea(self, log=self.log, height=8,
                                initialfile="patch_fake_screen.log")
        self.log_area.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=(6, 0))
        self.log_panel = self.log_area.panel
        self.rowconfigure(3, weight=1)

    def _pick_bmp(self):
        p = filedialog.askopenfilename(filetypes=[("BMP", "*.bmp")])
        if p:
            self.v_bmp.set(p)

    def apply_file(self):
        # R7：Tk 变量只能在主线程读；worker 里只接收普通字符串
        bmp = self.v_bmp.get().strip()
        d = self.v_dir.get().strip()
        if not bmp or not os.path.isfile(bmp):
            self.log.log("请先选择 BMP 文件", "warn")
            return
        tgt = engine.target_for("screencap_fake")
        if not tgt:
            self.log.log("数据表缺少 screencap_fake 目标", "err")
            return
        self.app.bg.submit(
            lambda: shellcode.apply_fake_screen(d, tgt, bmp, self._log_cb),
            on_done=lambda _r: self.log.log("假截图 patch 完成", "done"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def apply_mem(self):
        # R7：同上，后台线程不碰 Tk
        bmp = self.v_bmp.get().strip()
        if not bmp or not os.path.isfile(bmp):
            self.log.log("请先选择 BMP 文件", "warn")
            return
        self.app.bg.submit(
            lambda: shellcode.apply_fake_screen_mem(self._log_cb, bmp),
            on_done=lambda r: self.log.log("完成: %s" % (r,), "done"),
            on_error=lambda e: self.log.log(str(e), "err"))


__all__ = ["FakeScreenPage"]
