# -*- coding: utf-8 -*-
"""ffmpeg 子页：给 ffmpeg.exe 打「整窗刷」补丁，修掉拉大窗口就花屏。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.widgets import add_log_panel, labeled_entry
from oseasy_toolkit.app.gui.pages.patch.tools.files_io import read_bytes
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
        self.v_bout = tk.StringVar(value=os.path.join(self.v_dir.get(),
                                                     "ffmpeg.patched.exe"))
        labeled_entry(self, "输入", self.v_bin, width=48, row=0)
        labeled_entry(self, "输出", self.v_bout, width=48, row=1)
        ttk.Button(self, text="选择…",
                   command=self._pick_input).grid(row=0, column=2, padx=4)
        ttk.Label(self, text="补丁：SDL_UpdateRect 的 x/y/w/h 压成 0（每帧整窗刷）",
                  foreground="#666666").grid(row=2, column=0, columnspan=3, sticky="w")
        ttk.Label(self, text="打完补丁后，其他页「播放方式」选 ffmpeg 的 SDL 窗口也能自由拉伸；",
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")
        ttk.Label(self, text="自带的「自带窗口」不受影响（它只借 ffmpeg 解码，不用 SDL 窗口）。",
                  foreground="#666666").grid(row=4, column=0, columnspan=3, sticky="w")
        ttk.Button(self, text="应用（写新文件）",
                   command=self.apply).grid(row=5, column=0, sticky="w", pady=4)
        ttk.Button(self, text="仅校验(dry)",
                   command=self.dry).grid(row=5, column=1, sticky="w")
        ttk.Button(self, text="回滚校验",
                   command=self.revert).grid(row=5, column=2, sticky="w")
        logf = ttk.LabelFrame(self, text="日志", padding=4)
        logf.grid(row=6, column=0, columnspan=3, sticky="nsew", pady=(8, 0))
        self.log_panel = add_log_panel(self.log, logf)
        self.log_panel.pack(fill="both", expand=True)
        self.rowconfigure(6, weight=1)

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步输入/输出默认路径。"""
        self.v_bin.set(self._derive("ffmpeg.exe"))
        self.v_bout.set(os.path.join(self.v_dir.get(), "ffmpeg.patched.exe"))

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

        def work():
            # 不同 OsEasy 版本可能带别的 ffmpeg：SHA 只作参考，真正的门槛是四处站点字节
            _ok, digest, size = ffmpeg_sdl.check_identity(src, allow_other=True)
            known = digest == ffmpeg_sdl.EXPECT_SHA256 and size == ffmpeg_sdl.EXPECT_SIZE
            data = bytearray(read_bytes(src))
            errs = ffmpeg_sdl.verify_points(data)
            if errs:
                return False, "站点校验失败（可能不是同版本 ffmpeg）：" + "；".join(errs)
            applied = ffmpeg_sdl.apply_points(data)
            if not applied:
                return True, "四处站点已是补丁态，无需改动（SHA256=%s size=%d）" % (digest, size)
            with open(dst, "wb") as fh:
                fh.write(bytes(data))
            note = "已知样本" if known else "未在已知清单里，但四处字节吻合"
            return True, "写入 %s（改动 %d 处，%s，源 SHA256=%s size=%d）" % (
                dst, len(applied), note, digest, size)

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

        def work():
            data = bytearray(read_bytes(src))
            _ok, digest, size = ffmpeg_sdl.check_identity(src, allow_other=True)
            return (ffmpeg_sdl.verify_points(data), ffmpeg_sdl.patch_state(data),
                    digest, size)

        self.app.bg.submit(work, on_done=self._dry_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _dry_done(self, r):
        errs, state, digest, size = r
        label = {"clean": "未打补丁", "patched": "已打补丁",
                 "mixed": "部分站点已改（不建议）", "unknown": "站点字节不认识"}[state]
        self.log.log("状态：%s；SHA256=%s size=%d" % (label, digest, size), "info")
        if errs:
            self.log.log("校验失败: %s" % errs, "err")
        else:
            self.log.log("校验通过：四处站点与补丁定义吻合", "done")

    def revert(self):
        src = self.v_bin.get()
        orig = filedialog.askopenfilename(title="选择原始 ffmpeg.exe")
        if not orig:
            return

        def work():
            return ffmpeg_sdl.revert_report(ffmpeg_sdl.POINTS,
                                            read_bytes(src), read_bytes(orig))
        self.app.bg.submit(work, on_done=self._revert_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _revert_done(self, rows):
        for name, status in rows:
            self.log.log("%s: %s" % (name, status), "info")


__all__ = ["FfmpegSdlPage"]
