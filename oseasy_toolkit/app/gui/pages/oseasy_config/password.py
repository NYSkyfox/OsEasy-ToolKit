# -*- coding: utf-8 -*-
"""学生端密码：界面（读改流程在 features/oseasy_config/passwd.py）。

为什么叫「学生端密码」而不是「退出密码」：学生端在**退出、卸载、修改某些设置**等多个入口
都会要求输入这个密码，只叫「退出」把它的用途说窄了。

本文件只做三件事：摆控件、把用户输入交给 passwd.read_plain / write_plain、把结果写进日志。
路径（core.conf / Student.exe）不显示：都由顶部「安装目录」推导，显示两行只会重复且容易改错。
"""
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
    """学生端密码卡片：当前密码（只读，自动读）+ 新密码（输入即改）。"""

    def __init__(self, parent, log, v_dir):
        family = font_family(parent) or "TkDefaultFont"
        SectionCard.__init__(self, parent, "学生端密码", family=family)
        self.log = log
        self.v_dir = v_dir
        self.family = family
        self.v_conf = tk.StringVar(value=OSPATHS.core_conf_path(v_dir.get()))
        self.v_stu = tk.StringVar(value=self._derive("Student.exe"))
        self.v_cur = tk.StringVar(value="")
        self.v_new = tk.StringVar(value="")
        self._build()
        self.v_new.trace_add("write", lambda *_a: self._sync_button())

    def _build(self):
        body = self.body
        # 余宽给第 4 列（空列）吸收：若给输入框那列 weight，"确认修改" 会被推到最右边
        body.columnconfigure(3, weight=1)

        tk.Label(body, text="当前密码", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(self.family, 9), anchor="e").grid(
            row=0, column=0, sticky="e", padx=(10, 6), pady=5)
        # readonly：长得像输入框但改不了（用户要的就是这个），内容随「读取」自动刷新
        self.e_cur = ThemeEntry(body, textvariable=self.v_cur, width=30,
                                state="readonly", family=self.family,
                                hint_key="当前密码")
        self.e_cur.grid(row=0, column=1, sticky="w", pady=5)

        tk.Label(body, text="新密码", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(self.family, 9), anchor="e").grid(
            row=1, column=0, sticky="e", padx=(10, 6), pady=5)
        self.e_new = ThemeEntry(body, textvariable=self.v_new, show="*",
                                width=30, family=self.family,
                                hint_key="新密码")
        self.e_new.grid(row=1, column=1, sticky="w", pady=5)
        self.btn_apply = ThemeButton(body, "确认修改", self.apply_pw,
                                     variant="primary", state="disabled",
                                     family=self.family, padx=14, pady=4)
        self.btn_apply.grid(row=1, column=2, sticky="w", padx=(8, 0))
        # 回车等同于点「确认修改」，符合输入框的习惯
        self.e_new.bind("<Return>", lambda _e: self.apply_pw())

        tk.Label(body, fg=PAL.MUTED, bg=PAL.CARD, font=(self.family, 9),
                 justify="left", wraplength=1100, anchor="w", text=(
                     "该密码在学生端退出、卸载、修改受保护设置时都会要求输入；"
                     "写入后自动重算 /MD5/ 并留 core.conf.bak。"
                     "算法：Crypto++ Mash(200 轮) + DES-EDE2-CBC + HMAC-SHA1，"
                     "passphrase 取自 Student.exe。"
                 )).grid(row=2, column=0, columnspan=4, sticky="w",
                         padx=10, pady=(4, 8))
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
        """自动读一次明文密码填进只读框。

        silent=False 时把失败原因写进日志；页面自动刷新用默认值，免得目录还没选好就刷一排错误。
        """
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
        self.load(silent=False)      # 回读确认，用户能立刻看到改成了什么


__all__ = ["PasswordSection"]