# -*- coding: utf-8 -*-
"""广播窗口化子页：对 MultiClient.exe 套用/校验/回滚窗口化方案。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.app.gui.common.widgets import labeled_entry
from oseasy_toolkit.app.gui.pages.patch.tools.files_io import read_bytes
from oseasy_toolkit.features.patch import broadcast


class BroadcastPage(ttk.Frame):
    """广播窗口化子页。"""

    def __init__(self, parent, app, log, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="广播窗口化")
        self.app = app
        self.log = log
        self.v_dir = v_dir
        self._build()

    def _build(self):
        self.v_bin = tk.StringVar(value=self._derive("MultiClient.exe"))
        self.v_bout = tk.StringVar(value=os.path.join(self.v_dir.get(),
                                                      "MultiClient.patched.exe"))
        labeled_entry(self, "输入", self.v_bin, width=48, row=0)
        labeled_entry(self, "输出", self.v_bout, width=48, row=1)
        ttk.Button(self, text="选择…",
                   command=self._pick_input).grid(row=0, column=2, padx=4)
        self.v_scheme = tk.StringVar(value="E")
        ttk.Label(self, text="方案").grid(row=2, column=0, sticky="w")
        ttk.Combobox(self, textvariable=self.v_scheme, values=sorted(broadcast.SCHEMES),
                     state="readonly", width=6).grid(row=2, column=1, sticky="w")
        ttk.Label(self, text="；".join("%s: %s" % (k, v)
                                       for k, v in broadcast.SCHEME_DESC.items()),
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")
        ttk.Button(self, text="应用",
                   command=self.apply).grid(row=4, column=0, sticky="w", pady=4)
        ttk.Button(self, text="仅校验(dry)",
                   command=self.dry).grid(row=4, column=1, sticky="w")
        ttk.Button(self, text="回滚校验",
                   command=self.revert).grid(row=4, column=2, sticky="w")
        # 本页原来下方一大片空白，而且"应用/校验"的结果只出现在别的页签日志里；
        # 补一块自己的日志格，操作完能当场看到写入路径与改动点数。
        self.log_area = LogArea(self, log=self.log, height=8,
                                initialfile="patch_broadcast.log")
        self.log_area.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(8, 0))
        self.log_panel = self.log_area.panel
        self.rowconfigure(5, weight=1)

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步输入/输出默认路径。"""
        self.v_bin.set(self._derive("MultiClient.exe"))
        self.v_bout.set(os.path.join(self.v_dir.get(), "MultiClient.patched.exe"))

    def _pick_input(self):
        p = filedialog.askopenfilename(
            filetypes=[("可执行文件", "*.exe"), ("全部", "*.*")])
        if p:
            self.v_bin.set(p)

    def apply(self):
        src, dst = self.v_bin.get(), self.v_bout.get()
        if not os.path.isfile(src):
            self.log.log("输入不存在: %s" % src, "err")
            return

        scheme = self.v_scheme.get()

        def work():
            ok, digest, size = broadcast.check_identity(src)
            if not ok:
                return False, "非预期样本 SHA256=%s size=%d" % (digest, size)
            data = bytearray(read_bytes(src))
            points = broadcast.SCHEMES[scheme]
            errs = broadcast.verify_points(data, points)
            if errs:
                return False, "; ".join(errs)
            applied = broadcast.apply_points(data, points)
            with open(dst, "wb") as fh:
                fh.write(bytes(data))
            return True, "写入 %s（改动 %d 处）" % (dst, len(applied))

        self.app.bg.submit(
            work,
            on_done=lambda r: self.log.log(("OK: " if r[0] else "FAIL: ") + r[1],
                                           "done" if r[0] else "err"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def dry(self):
        src = self.v_bin.get()
        if not os.path.isfile(src):
            self.log.log("输入不存在", "err")
            return
        points = broadcast.SCHEMES[self.v_scheme.get()]

        def work():
            return broadcast.verify_points(bytearray(read_bytes(src)), points)
        self.app.bg.submit(work, on_done=self._dry_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _dry_done(self, errs):
        self.log.log("校验通过" if not errs else "校验失败: %s" % errs,
                     "done" if not errs else "err")

    def revert(self):
        src = self.v_bin.get()
        orig = filedialog.askopenfilename(title="选择原始 MultiClient.exe")
        if not orig:
            return
        points = broadcast.SCHEMES[self.v_scheme.get()]

        def work():
            return broadcast.revert_report(points, read_bytes(src), read_bytes(orig))
        self.app.bg.submit(work, on_done=self._revert_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _revert_done(self, rows):
        for name, status in rows:
            self.log.log("%s: %s" % (name, status), "info")


__all__ = ["BroadcastPage"]
