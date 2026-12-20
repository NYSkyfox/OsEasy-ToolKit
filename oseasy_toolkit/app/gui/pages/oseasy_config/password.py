# -*- coding: utf-8 -*-
"""学生端密码：界面（读改流程在 features/oseasy_config/passwd.py），标准 ttk 控件。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import passwd


class PasswordSection(ttk.LabelFrame):
    """学生端密码：当前密码（只读，自动读）+ 新密码（输入即改）。"""

    def __init__(self, parent, log, v_dir):
        ttk.LabelFrame.__init__(self, parent, text="学生端密码", padding=6)
        self.log = log
        self.v_dir = v_dir
        self.v_conf = tk.StringVar(value=OSPATHS.core_conf_path(v_dir.get()))
        self.v_stu = tk.StringVar(value=self._derive("Student.exe"))
        self.v_cur = tk.StringVar(value="")
        self.v_new = tk.StringVar(value="")
        self._build()
        self.v_new.trace_add("write", lambda *_a: self._sync_button())

    def _build(self):
        self.columnconfigure(3, weight=1)

        ttk.Label(self, text="当前密码").grid(row=0, column=0, sticky="e", padx=(0, 6), pady=3)
        self.e_cur = ttk.Entry(self, textvariable=self.v_cur, state="readonly", width=28)
        self.e_cur.grid(row=0, column=1, sticky="w")

        ttk.Label(self, text="新密码").grid(row=1, column=0, sticky="e", padx=(0, 6), pady=3)
        self.e_new = ttk.Entry(self, textvariable=self.v_new, show="*", width=28)
        self.e_new.grid(row=1, column=1, sticky="w")
        self.btn_apply = ttk.Button(self, text="确认修改", command=self.apply_pw,
                                    state="disabled")
        self.btn_apply.grid(row=1, column=2, sticky="w", padx=(8, 0))
        self.e_new.bind("<Return>", lambda _e: self.apply_pw())

        ttk.Label(self, foreground="#666666", justify="left", wraplength=1000, text=(
            "该密码在学生端退出、卸载、修改受保护设置时都会要求输入；"
            "写入后自动重算 /MD5/ 并留 core.conf.bak。"
            "算法：Crypto++ Mash(200 轮) + DES-EDE2-CBC + HMAC-SHA1，passphrase 取自 Student.exe。"
        )).grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))
        self._sync_button()

    # ---- 路径 ----------------------------------------------------------
    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时重算两个路径（不再显示，但读写仍要用）。"""
        self.v_conf.set(OSPATHS.core_conf_path(self.v_dir.get()))
        self.v_stu.set(self._derive("Student.exe"))

    def _exe(self):
        return self.v_stu.get().strip() or None

    # ---- 读（自动） ----------------------------------------------------
    def load(self, silent=True):
        """自动读一次明文密码填进只读框。"""
        self.sync_paths()
        self.v_cur.set("")
        try:
            text, src = passwd.read_plain(self.v_conf.get(), self._exe())
        except Exception as exc:
            if not silent:
                self.log.log("读取密码失败: %s" % exc, "err")
            return
        self.v_cur.set(text)
        if not silent:
            self.log.log("passphrase 来源: %s" % src, "info")

    # ---- 写 ------------------------------------------------------------
    def _sync_button(self):
        """空输入时「确认修改」置灰。"""
        self.btn_apply.config(
            state="normal" if self.v_new.get().strip() else "disabled")

    def apply_pw(self):
        new = self.v_new.get()
        if not new.strip():
            return
        try:
            sig = passwd.write_plain(self.v_conf.get(), new, self._exe())
            self.log.log("已更新学生端密码（签名 %s）" % sig, "done")
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")
            return
        self.v_new.set("")
        self.load(silent=False)      # 回读确认，用户能立刻看到改成了什么


__all__ = ["PasswordSection"]