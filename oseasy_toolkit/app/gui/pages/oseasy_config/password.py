# -*- coding: utf-8 -*-
"""学生端密码：读 / 写 core.conf 的 `/Password/` 密文。

为什么叫「学生端密码」而不是「退出密码」：学生端在**退出、卸载、修改某些设置**等多个入口
都会要求输入这个密码，只叫「退出」把它的用途说窄了。

交互（2026-11-28 改版）：
  * 当前密码不再需要点按钮 —— 页面加载/换目录时自动读取，直接显示在只读框里；
  * 改密码不再弹对话框 —— 在「新密码」框里输入，「确认修改」按钮在输入为空时置灰；
  * 两行路径（core.conf / Student.exe）已移除：它们都由顶部「安装目录」推导，重复且容易改错。

密文格式：48 字节 = salt(8) ‖ encKeyCheck(8) ‖ encBody(32)，Crypto++
`Mash`(200 轮) + DES-EDE2-CBC + HMAC-SHA1；passphrase 从 Student.exe 里取。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.pages.patch.tools.files_io import read_bytes
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.patch import crypto


class PasswordSection(ttk.LabelFrame):
    """学生端密码：当前密码（只读）+ 新密码（可直接改）。"""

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
        # 余宽给第 4 列（空列）吸收：若给输入框那列 weight，"确认修改" 会被推到窗口最右边
        self.columnconfigure(3, weight=1)

        ttk.Label(self, text="当前密码").grid(row=0, column=0, sticky="e", padx=(0, 6), pady=3)
        # readonly：长得像输入框但改不了（用户要的就是这个），内容随「读取」自动刷新
        self.e_cur = ttk.Entry(self, textvariable=self.v_cur, state="readonly", width=28)
        self.e_cur.grid(row=0, column=1, sticky="w")

        ttk.Label(self, text="新密码").grid(row=1, column=0, sticky="e", padx=(0, 6), pady=3)
        self.e_new = ttk.Entry(self, textvariable=self.v_new, show="*", width=28)
        self.e_new.grid(row=1, column=1, sticky="w")
        self.btn_apply = ttk.Button(self, text="确认修改", command=self.apply_pw,
                                    state="disabled")
        self.btn_apply.grid(row=1, column=2, sticky="w", padx=(8, 0))
        # 回车等同于点「确认修改」，符合输入框的习惯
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

    def _pp(self):
        try:
            return crypto.passphrase(self.v_stu.get().strip() or None,
                                     self.v_conf.get().strip())
        except Exception as exc:
            self.log.log("passphrase 获取失败: %s" % exc, "err")
            return None, None

    # ---- 读（自动） ----------------------------------------------------
    def load(self, silent=True):
        """自动读一次明文密码填进只读框。

        silent=False 时把失败原因写进日志；页面自动刷新用默认值，免得目录还没选好就刷一排错误。
        """
        self.sync_paths()
        self.v_cur.set("")
        pp, _src = self._pp()
        if not pp:
            return
        try:
            raw = read_bytes(self.v_conf.get())
            blob = bytes.fromhex(crypto.conf_field(raw))
            self.v_cur.set(crypto.decrypt(blob, pp).decode("utf-8", "replace"))
        except Exception as exc:
            if not silent:
                self.log.log("读取密码失败: %s" % exc, "err")

    # ---- 写 ------------------------------------------------------------
    def _sync_button(self):
        """空输入时「确认修改」置灰。"""
        has = bool(self.v_new.get().strip())
        self.btn_apply.config(state="normal" if has else "disabled")

    def apply_pw(self):
        new = self.v_new.get()
        if not new.strip():
            return
        pp, _src = self._pp()
        if not pp:
            return
        try:
            blob = crypto.encrypt(new.encode("utf-8"), pp)
            sig = crypto.conf_write(self.v_conf.get(), blob, resign=True)
            self.log.log("已更新学生端密码（签名 %s）" % sig, "done")
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")
            return
        self.v_new.set("")
        self.load(silent=False)      # 回读确认，用户能立刻看到改成了什么


__all__ = ["PasswordSection"]
