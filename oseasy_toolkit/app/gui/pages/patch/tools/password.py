# -*- coding: utf-8 -*-
"""core.conf 密码子页：读取明文密码、设置新密码。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.app.gui.common.widgets import add_log_panel, ask_text, labeled_entry
from oseasy_toolkit.app.gui.pages.patch.tools.files_io import read_bytes
from oseasy_toolkit.features.patch import crypto


class PasswordPage(ttk.Frame):
    """core.conf / Student.exe 密码子页。"""

    def __init__(self, parent, log, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="core.conf 密码")
        self.log = log
        self.v_dir = v_dir
        self._build()

    def _build(self):
        self.v_conf = tk.StringVar(value=OSPATHS.core_conf_path(self.v_dir.get()))
        self.v_stu = tk.StringVar(value=self._derive("Student.exe"))
        labeled_entry(self, "core.conf", self.v_conf, width=52, row=0)
        labeled_entry(self, "Student.exe", self.v_stu, width=52, row=1)
        ttk.Button(self, text="读取明文密码",
                   command=self.read_pw).grid(row=2, column=0, sticky="w", pady=4)
        ttk.Button(self, text="设置新密码",
                   command=self.set_pw).grid(row=2, column=1, sticky="w")
        ttk.Label(self, text="算法: Crypto++ Mash + DES-EDE2-CBC + HMAC-SHA1；"
                             "写回时自动重算 /MD5/ 签名；路径跟随安装目录自动更新。",
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")
        # 本页必须有自己的日志格：读到的明文密码只写进 log，不显示就成了"点了没反应"
        logf = ttk.LabelFrame(self, text="日志", padding=4)
        logf.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=(6, 0))
        self.log_panel = add_log_panel(self.log, logf)
        self.log_panel.pack(fill="both", expand=True)
        self.rowconfigure(4, weight=1)

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步默认路径（修掉此前路径不跟随的问题）。

        core.conf 在 <安装目录>/skin/ 下，不是根目录 —— 旧实现按根目录拼，真机上
        默认值指向不存在的文件，用户必须先手动改路径才能读密码。
        """
        self.v_conf.set(OSPATHS.core_conf_path(self.v_dir.get()))
        self.v_stu.set(self._derive("Student.exe"))

    def _pp(self):
        try:
            return crypto.passphrase(self.v_stu.get().strip() or None,
                                     self.v_conf.get().strip())
        except Exception as exc:
            self.log.log("passphrase 获取失败: %s" % exc, "err")
            return None, None

    def read_pw(self):
        pp, src = self._pp()
        if not pp:
            return
        try:
            raw = read_bytes(self.v_conf.get())
            blob = bytes.fromhex(crypto.conf_field(raw))
            text = crypto.decrypt(blob, pp).decode("utf-8", "replace")
            self.log.log("passphrase 来源: %s" % src, "info")
            self.log.log("明文密码: %r" % text, "done")
        except Exception as exc:
            self.log.log("读取失败: %s" % exc, "err")

    def set_pw(self):
        # 与 Agent 页共用同一套主题化输入框（simpledialog 的方角控件太扎眼）
        new = ask_text(self.winfo_toplevel(), "设置密码",
                       "新的退出密码（≤8 字节）", show="*")
        if not new:
            return
        pp, _src = self._pp()
        if not pp:
            return
        try:
            blob = crypto.encrypt(new.encode("utf-8"), pp)
            sig = crypto.conf_write(self.v_conf.get(), blob, resign=True)
            self.log.log("已写入新密码（签名 %s）" % sig, "done")
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")


__all__ = ["PasswordPage"]