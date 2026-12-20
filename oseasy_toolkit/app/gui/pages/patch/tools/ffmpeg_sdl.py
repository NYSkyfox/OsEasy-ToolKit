# -*- coding: utf-8 -*-
"""ffmpeg 子页：给 ffmpeg.exe 打「整窗刷」补丁，修掉拉大窗口就花屏。

原地改那一份文件，写前自动留 `ffmpeg.exe.bak`（已存在则不覆盖，与补丁页其他条目同一套
口径，备份管理页能识别并回滚）。站点字节对不上就拒绝，不动文件。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.app.gui.common.widgets import labeled_entry
from oseasy_toolkit.features.patch import ffmpeg_sdl


class FfmpegSdlPage(ttk.Frame):
    """ffmpeg.exe 的 SDL 输出补丁子页。"""

    def __init__(self, parent, app, log, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="ffmpeg 补丁")
        self.app = app
        self.log = log
        self.v_dir = v_dir
        self._build()

    def _build(self):
        self.v_bin = tk.StringVar(value=self._derive("ffmpeg.exe"))
        self.v_bout = tk.StringVar(value=self.v_bin.get())   # 兼容旧属性：原地改，输出即输入
        labeled_entry(self, "文件", self.v_bin, width=48, row=0)
        ttk.Button(self, text="选择…",
                   command=self._pick_input).grid(row=0, column=2, padx=4)
        ttk.Label(self, text="补丁：SDL_UpdateRect 的 x/y/w/h 压成 0（每帧整窗刷）",
                  foreground="#666666").grid(row=2, column=0, columnspan=3, sticky="w")
        ttk.Label(self, text="原地写入，写前自动留 ffmpeg.exe.bak；打完这一档，其他页的 ffmpeg 窗口也能自由拉伸。",
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")
        ttk.Button(self, text="应用（原地 + 备份）",
                   command=self.apply).grid(row=4, column=0, sticky="w", pady=4)
        ttk.Button(self, text="仅校验(dry)",
                   command=self.dry).grid(row=4, column=1, sticky="w")
        ttk.Button(self, text="从 .bak 还原",
                   command=self.restore).grid(row=4, column=2, sticky="w")
        self.log_area = LogArea(self, log=self.log, height=8,
                                initialfile="patch_ffmpeg.log")
        self.log_area.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(8, 0))
        self.log_panel = self.log_area.panel
        self.rowconfigure(5, weight=1)

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步默认路径。"""
        self.v_bin.set(self._derive("ffmpeg.exe"))
        self.v_bout.set(self.v_bin.get())

    def _pick_input(self):
        p = filedialog.askopenfilename(
            filetypes=[("可执行文件", "*.exe"), ("全部", "*.*")])
        if p:
            self.v_bin.set(p)
            self.v_bout.set(p)

    def apply(self):
        path = self.v_bin.get()
        if not os.path.isfile(path):
            self.log.log("文件不存在: %s" % path, "err")
            return

        def work():
            return ffmpeg_sdl.patch_file(
                path, log=lambda t, tag="info": self.app.bg.post(
                    lambda: self.log.log(t, tag)))

        self.app.bg.submit(
            work,
            on_done=lambda r: self.log.log(("OK: " if r[0] else "FAIL: ") + r[1],
                                           "done" if r[0] else "err"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def dry(self):
        path = self.v_bin.get()
        if not os.path.isfile(path):
            self.log.log("文件不存在", "err")
            return

        def work():
            state = ffmpeg_sdl.probe_state(path)
            data = bytearray(open(path, "rb").read())
            ok, digest, size = ffmpeg_sdl.check_identity(path, allow_other=True)
            return (state, ffmpeg_sdl.verify_points(data), digest, size)

        self.app.bg.submit(work, on_done=self._dry_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _dry_done(self, r):
        state, errs, digest, size = r
        label = {"clean": "未打补丁", "patched": "已打补丁",
                 "mixed": "部分站点已改（不建议）", "unknown": "站点字节不认识"}[state]
        self.log.log("状态：%s；SHA256=%s size=%d" % (label, digest, size), "info")
        bak = self.v_bin.get() + ffmpeg_sdl.BAK_SUFFIX
        if os.path.exists(bak):
            self.log.log("备份在：%s" % os.path.basename(bak), "info")
        if errs:
            self.log.log("校验失败: %s" % errs, "err")
        else:
            self.log.log("校验通过：四处站点与补丁定义吻合", "done")

    def restore(self):
        path = self.v_bin.get()
        if not self.app.confirm("用 %s.bak 覆盖 %s？" % (os.path.basename(path),
                                                        os.path.basename(path))):
            return

        def work():
            return ffmpeg_sdl.restore_bak(path)

        self.app.bg.submit(
            work,
            on_done=lambda r: self.log.log(("OK: " if r[0] else "FAIL: ") + r[1],
                                           "done" if r[0] else "err"),
            on_error=lambda e: self.log.log(str(e), "err"))


__all__ = ["FfmpegSdlPage"]
