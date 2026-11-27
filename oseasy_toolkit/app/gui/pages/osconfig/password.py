# -*- coding: utf-8 -*-
"""退出密码分组：读取 / 设置 core.conf 的 /Password/ 密文。

原本是补丁页的「core.conf 密码」子页签，现随「OsEasy 配置」页独立：它改的是学生端配置，
和补丁（改程序字节）不是一类操作。逻辑未变：passphrase 来自 Student.exe，
密文 = salt‖encKeyCheck‖encBody（48 字节），写入后重算 /MD5/。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import ask_text, labeled_entry
from oseasy_toolkit.app.gui.pages.patch.tools.files_io import read_bytes
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.patch import crypto


class PasswordSection(ttk.LabelFrame):
    """退出密码：读明文 / 设新密码。日志写到页面的统一日志面板。"""

    def __init__(self, parent, log, v_dir, on_dir_sync=None):
        ttk.LabelFrame.__init__(self, parent, text="退出密码（core.conf）", padding=6)
        self.log = log
        self.v_dir = v_dir
        self._on_dir_sync = on_dir_sync
        self._build()

    def _build(self):
        self.v_conf = tk.StringVar(value=OSPATHS.core_conf_path(self.v_dir.get()))
        self.v_stu = tk.StringVar(value=self._derive("Student.exe"))
        labeled_entry(self, "core.conf", self.v_conf, width=52, row=0)
        labeled_entry(self, "Student.exe", self.v_stu, width=52, row=1)
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Button(bar, text="读取明文密码", command=self.read_pw).pack(side="left")
        ttk.Button(bar, text="设置新密码", command=self.set_pw).pack(side="left", padx=(6, 0))
        ttk.Label(self, text="Crypto++ Mash + DES-EDE2-CBC + HMAC-SHA1；写回时自动重算 /MD5/ 签名。",
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步默认路径。

        core.conf 在 <安装目录>/skin/ 下，不是根目录 —— 旧实现按根目录拼，真机上默认值
        指向不存在的文件，用户必须先手动改路径才能读密码。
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


__all__ = ["PasswordSection"]