# -*- coding: utf-8 -*-
"""「OsEasy 配置」外层页：安装目录 + 子页 Notebook + 共用日志。

这里**只做容器**：目录选择、两个子页的装配、日志面板、目录输入防抖。
具体内容各归其文件 ——

    core_config.py  配置子页（11 个键 + 学生端密码）
    service.py      服务子页（MMPC 服务状态/重启 + 结束学生端进程 + 本机角色）
    network.py      「网络」分组（自动检测 / 手动设置 互斥单选）
    form.py         其余分组（按 schema 字段表生成控件）
    password.py     学生端密码

目录与日志由本页持有并以构造参数注入子页，子页之间不互相引用。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel, labeled_entry
from oseasy_toolkit.app.gui.pages.oseasy_config.core_config import CoreConfigPage
from oseasy_toolkit.app.gui.pages.oseasy_config.service import ServicePage
from oseasy_toolkit.core import ospaths as OSPATHS


class OsConfigTab(ttk.Frame):
    """安装目录 + Notebook（配置 / 服务）+ 共用日志。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self._closing = False
        self._reload_id = None      # 目录输入防抖定时器
        self._build()

    def _build(self):
        self._build_dir()
        self._build_log()          # 先建日志：两个子页的操作结果都写进去
        self._build_pages()
        self.rowconfigure(1, weight=4)
        self.rowconfigure(2, weight=2)
        self.columnconfigure(0, weight=1)
        self.reload(silent=True)   # 首次装配还没选目录，读不到不报错

    # ---- 安装目录（两个子页共用） ---------------------------------------
    def _build_dir(self):
        top = ttk.LabelFrame(self, text="安装目录", padding=4)
        top.grid(row=0, column=0, sticky="we")
        self.v_dir = tk.StringVar(value=self._guess_dir())
        labeled_entry(top, "目录", self.v_dir, width=54, row=0)
        ttk.Button(top, text="浏览…", command=self._browse).grid(row=0, column=2, padx=4)
        ttk.Button(top, text="打开", command=self._open_dir).grid(row=0, column=3)
        ttk.Button(top, text="读取", command=self.reload).grid(row=0, column=4, padx=4)
        self.lbl_state = ttk.Label(top, text="", foreground="#666666")
        self.lbl_state.grid(row=0, column=5, sticky="w", padx=(12, 0))
        self.v_dir.trace_add("write", lambda *_a: self._on_dir_changed())

    def _guess_dir(self):
        found = OSPATHS.existing_install_dir()
        if found:
            return found
        if os.name == "nt":
            return OSPATHS.default_install_dir()
        return os.getcwd()

    def _browse(self):
        d = filedialog.askdirectory()
        if d:
            self.v_dir.set(d)
            self.reload()

    def _open_dir(self):
        d = self.v_dir.get()
        if not os.path.isdir(d):
            self.log.log("目录不存在: %s" % d, "err")
            return
        try:
            if os.name == "nt":
                os.startfile(d)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", d])
        except Exception as exc:
            self.log.log("打开目录失败: %s" % exc, "warn")

    def _on_dir_changed(self):
        """目录文字变化：防抖 400 ms 后自动读一次。

        防抖是必要的：StringVar 每敲一个字符就触发，直接 reload 会刷满日志；
        但完全不自动读又会让用户改完路径以为没生效。
        """
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
        self._reload_id = self.after(400, self._debounced_reload)

    def _debounced_reload(self):
        self._reload_id = None
        if not self._closing:
            self.reload(silent=True)

    # ---- 子页 ----------------------------------------------------------
    def _build_pages(self):
        self.nb = ttk.Notebook(self)
        self.nb.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.core = CoreConfigPage(self.nb, self.app, self.v_dir, self.log)
        self.service = ServicePage(self.nb, self.app, self.v_dir, self.log)
        self.nb.add(self.core, text="配置")
        self.nb.add(self.service, text="服务")

    # ---- 对外接口（按钮/外部脚本） ---------------------------------------
    def reload(self, silent=False):
        """读盘并刷新两个子页；状态文字回填到安装目录行。"""
        text, color = self.core.load(silent=silent)
        self.lbl_state.config(text=text, foreground=color)
        self.service.refresh()

    def save(self):
        """转发到配置子页保存；远端模式下改成把「改了哪些键」下发给 osconfig。"""
        ex = getattr(self.app, "executor", None)
        if ex is not None and ex.remote:
            argv = self.core.remote_argv()
            if not argv:
                self.log.log("没有改动（或校验未通过），远端未下发", "warn")
                return
            self.app.remote_ask("写 OsEasy 配置", " ".join(argv), self.log.log)
            return
        state = self.core.save()
        if state:
            self.lbl_state.config(text=state[0], foreground=state[1])
            self.service.refresh()

    # ---- 日志 ----------------------------------------------------------
    def _build_log(self):
        # 高度压到 5 行：配置页平时就一两条「已读取」，但子页（配置/服务/密码）
        # 都会往这里写、且可能来自后台线程，所以保持常驻可见，只压小高度（1.40.0）
        logf = ttk.LabelFrame(self, text="日志", padding=4)
        logf.grid(row=2, column=0, sticky="nsew", pady=(4, 0))
        self.log = LogPanel(logf, height=5)
        self.log.pack(fill="both", expand=True)
        bar = ttk.Frame(logf)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="清空", command=self.log.clear).pack(side="right")

    def shutdown(self):
        self._closing = True
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
            self._reload_id = None


__all__ = ["OsConfigTab"]
