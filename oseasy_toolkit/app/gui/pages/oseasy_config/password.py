# -*- coding: utf-8 -*-
"""学生端密码：自绘主题卡片；读改流程在 features/oseasy_config/passwd.py。"""
from __future__ import annotations

import os
import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeButton, ThemeEntry
from oseasy_toolkit.app.gui.theme.panels import SectionCard
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import passwd


class PasswordSection(SectionCard):
    """学生端密码：当前密码（只读，自动读）+ 新密码（输入即改）。"""

    def __init__(self, parent, log, v_dir):
        self.log = log
        self.v_dir = v_dir
        self._family = font_family(parent) or "TkDefaultFont"
        SectionCard.__init__(self, parent, "学生端密码", family=self._family)
        self.v_conf = tk.StringVar(master=self, value=OSPATHS.core_conf_path(v_dir.get()))
        self.v_stu = tk.StringVar(master=self, value=self._derive("Student.exe"))
        self.v_cur = tk.StringVar(master=self, value="")
        self.v_new = tk.StringVar(master=self, value="")
        self._build()
        self.v_new.trace_add("write", lambda *_a: self._sync_button())

    def _build(self):
        f = self._family
        body = self.body
        body.columnconfigure(3, weight=1)

        tk.Label(body, text="当前密码", bg=PAL.CARD, fg=PAL.MUTED,
                 font=(f, 8)).grid(row=0, column=0, sticky="e",
                                    padx=(10, 6), pady=3)
        self.e_cur = ThemeEntry(
            body, textvariable=self.v_cur, state="readonly", width=28,
            family=f, hint_key="当前密码")
        self.e_cur.grid(row=0, column=1, sticky="w", pady=3)

        tk.Label(body, text="新密码", bg=PAL.CARD, fg=PAL.MUTED,
                 font=(f, 8)).grid(row=1, column=0, sticky="e",
                                    padx=(10, 6), pady=3)
        self.e_new = ThemeEntry(
            body, textvariable=self.v_new, show="*", width=28,
            family=f, hint_key="新密码")
        self.e_new.grid(row=1, column=1, sticky="w", pady=3)
        self.btn_apply = ThemeButton(
            body, "确认修改", self.apply_pw, variant="primary",
            state="disabled", family=f, padx=10, pady=4,
            hint_key="确认修改")
        self.btn_apply.grid(row=1, column=2, sticky="w", padx=(8, 0))
        self.e_new.bind("<Return>", lambda _e: self.apply_pw())

        tk.Label(body, bg=PAL.CARD, fg=PAL.MUTED, justify="left",
                 wraplength=1000, font=(f, 8), text=(
                     "该密码在学生端退出、卸载、修改受保护设置时都会要求输入；"
                     "写入后自动重算 /MD5/ 并留 core.conf.bak。"
                     "算法：Crypto++ Mash(200 轮) + DES-EDE2-CBC + HMAC-SHA1，passphrase 取自 Student.exe。"
                 )).grid(row=2, column=0, columnspan=4, sticky="w",
                         padx=10, pady=(4, 8))
        self._sync_button()

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        self.v_conf.set(OSPATHS.core_conf_path(self.v_dir.get()))
        self.v_stu.set(self._derive("Student.exe"))

    def _exe(self):
        return self.v_stu.get().strip() or None

    def load(self, silent=True):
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

    def _sync_button(self):
        self.btn_apply.configure(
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
        self.load(silent=False)


__all__ = ["PasswordSection"]
