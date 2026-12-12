# -*- coding: utf-8 -*-
"""「远程控制」页：SYSTEM Agent 的唯一入口（1.29.1 从 9030 子页拆出）。

为什么单独成页：Agent 已经不是一个「执行命令/浏览文件」的小功能了 —— 它有共享
反连通道、多目标编排、断线恢复，后续版本还要给工具箱**所有**功能提供「在远端
执行」的能力。挂在 9030 的子页签里既不好找，也让两条互不相干的链路互相拖累。

本页只做三件事：摆 AgentPanel、给它一个页级日志落点、与 9030 页共用授权勾选。
"""
from __future__ import annotations

import shlex
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.agent import AgentPanel
from oseasy_toolkit.app.gui.pages.shared import auth_var as shared_auth


class _PageLog(object):
    """AgentPanel 要的 log 接口（只用 .log(text, tag)）。

    AgentPanel 的关键事件除了进「会话日志」，还要在页面上留一份。拆页之后它不再
    天然拥有一块页面日志，所以这里转发给：9030 命令页日志（已建则共用）→ 当前
    目标的会话日志 → 丢弃。任何一步失败都不该影响主流程。
    """

    def __init__(self, tab):
        self.tab = tab

    def log(self, text, tag="info"):
        return self.tab._log(text, tag)

    def dump(self):
        return ""

    def clear(self):
        pass


class RemoteTab(ttk.Frame):
    """远程控制页：投放、连接、多目标工作区、断线恢复、一键连接全部。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.v_auth = shared_auth(app)      # 与 9030 命令页同一个「已获授权」
        self.agent_panel = AgentPanel(self, app, _PageLog(self),
                                      auth_var=self.v_auth,
                                      initial_host=self._initial_host())
        self.agent_panel.pack(fill="both", expand=True)
        self._build_runbox()

    # ------------------------------------------------------- 远端执行（1.30.0）
    def _build_runbox(self):
        """执行一条工具箱 CLI：跑在哪由**顶部全局执行方**决定。

        这是远端执行的第一版入口：页面上任何功能的 CLI 都能在这里直接跑，
        不用等它逐个接进按钮（页面接入按 ROADMAP 分批做）。
        """
        box = ttk.LabelFrame(self, text="执行工具箱 CLI（按顶部「执行方」）",
                             padding=4)
        box.pack(fill="x", pady=(6, 0))
        self.runbox = box
        line = ttk.Frame(box)
        line.pack(fill="x")
        self.v_argv = tk.StringVar(value="unlock --status --json")
        ttk.Label(line, text="main.py").pack(side="left")
        self.e_argv = ttk.Entry(line, textvariable=self.v_argv)
        self.e_argv.pack(side="left", fill="x", expand=True, padx=(4, 6))
        self.e_argv.bind("<Return>", lambda _e: self.run_cli())
        self.btn_run = ttk.Button(line, text="执行", width=6, command=self.run_cli)
        self.btn_run.pack(side="left")
        self.lbl_where = ttk.Label(line, text="", foreground="#666666")
        self.lbl_where.pack(side="left", padx=(8, 0))
        # 输出区默认收起：平时是空的一块黑框，占掉页面底部 100 多像素；
        # 执行时自动展开（1.40.0）
        self.v_out_open = tk.BooleanVar(value=False)
        self.btn_out = ttk.Checkbutton(box, text="查看输出",
                                       variable=self.v_out_open,
                                       command=self._toggle_out)
        self.btn_out.pack(anchor="w", pady=(4, 0))
        self.out = tk.Text(box, height=6, wrap="none", font=("Consolas", 9),
                           background="#0c0c0c", foreground="#d4d4d4",
                           insertbackground="#ffffff", bd=0)
        self.out.pack(fill="both", expand=True, pady=(4, 0))
        self.out.pack_forget()
        self._sync_where()

    def _toggle_out(self):
        if self.v_out_open.get():
            self.out.pack(fill="both", expand=True, pady=(4, 0))
            self.btn_out.configure(text="收起输出")
        else:
            self.out.pack_forget()
            self.btn_out.configure(text="查看输出")

    def _open_out(self):
        if not self.v_out_open.get():
            self.v_out_open.set(True)
            self._toggle_out()

    def _sync_where(self):
        ex = getattr(self.app, "executor", None)
        if ex is None:
            return
        try:
            self.lbl_where.config(text="→ " + ex.describe(),
                                  foreground="#b26a00" if ex.remote else "#666666")
        except tk.TclError:
            pass

    def run_cli(self):
        """把输入框里的参数交给执行方（本机或远端），结果写进下面的输出区。"""
        argv = shlex.split(self.v_argv.get() or "")
        if not argv:
            return
        nl = chr(10)          # 用 chr(10) 而不是转义：本文件曾被补丁脚本写坏过两次
        ex = self.app.executor
        self._sync_where()
        self.btn_run.configure(state="disabled")
        self._append("[%s] main.py %s" % (ex.describe(), " ".join(argv)) + nl)

        def done(res):
            self.btn_run.configure(state="normal")
            self._sync_where()
            head = "rc=%s · %s ms · %s" % (res.get("rc"), res.get("elapsed_ms"),
                                           res.get("where") or "")
            self._append(head + nl)
            out = (res.get("stdout") or "").strip()
            err = (res.get("stderr") or "").strip()
            if out:
                self._append(out + nl)
            if err:
                self._append("[stderr] " + err + nl)

        def failed(exc):
            self.btn_run.configure(state="normal")
            self._append("[失败] %s" % exc + nl)

        self.app.bg.submit(lambda: ex.run(argv), on_done=done, on_error=failed)

    def _append(self, text):
        try:
            self._open_out()          # 有输出就自动展开（等价于用户点「查看输出」）
            self.out.insert("end", text)
            self.out.see("end")
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ 依赖
    def _initial_host(self):
        """「目标」初值：9030 命令页里填过的第一个目标（没建过页就留空）。"""
        pane = self.app.built_page("mmpc")
        if pane is None:
            return ""
        try:
            return (pane._targets() or [""])[0]
        except Exception:                # noqa: BLE001 - 只是初值，取不到就算了
            return ""

    def _log(self, text, tag="info"):
        """页级日志落点：优先 9030 命令页日志（用户已习惯在那里翻），其次会话日志。"""
        pane = self.app.built_page("mmpc")
        logger = getattr(getattr(pane, "pane", None), "log", None)
        if logger is not None:
            try:
                logger.log(text, tag)
                return
            except Exception:            # noqa: BLE001
                pass
        view = getattr(self.agent_panel, "_view", None)
        if view is not None:
            try:
                view.alog(text, tag)
            except Exception:            # noqa: BLE001
                pass

    # ---------------------------------------------------------------- 生命周期
    def shutdown(self):
        """退出钩子：让 AgentPanel 收掉连接（发 BYE）与共享通道。"""
        self.agent_panel.shutdown()


__all__ = ["RemoteTab"]

