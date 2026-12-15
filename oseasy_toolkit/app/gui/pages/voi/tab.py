# -*- coding: utf-8 -*-
"""「VOI 还原模式」外层页：客户端目录 + 子页 Notebook + 共用日志。

这里只做容器：目录输入（带防抖）、四个子页的装配、日志面板。子页之间不互相引用，
需要共享的东西（目录变量、日志面板、app）全部由构造函数注入。

客户端目录默认用 `platform.win.voi_ctl.client_dir()` 猜（服务登记的路径优先），猜不到
就留空 —— 留空时各子页显示「未安装 VOI 客户端」，而不是到处报错。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel, labeled_entry
from oseasy_toolkit.app.gui.pages.voi.mode import ModePage
from oseasy_toolkit.app.gui.pages.voi.policy import PolicyPage
from oseasy_toolkit.app.gui.pages.voi.state import StatePage
from oseasy_toolkit.app.gui.pages.voi.tools import ToolsPage
from oseasy_toolkit.platform.win import voi_ctl


class VoiTab(ttk.Frame):
    """客户端目录 + Notebook（概览 / 还原模式 / 策略与补丁 / 组件与日志）。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self._closing = False
        self._reload_id = None
        self._build()

    # ---- 装配 ----
    def _build(self):
        self._build_dir()
        self._build_pages()
        self._build_log()
        # 双栏：左「子页」，右「日志」。子页内容只占左半屏，右侧原本是一大片空白，
        # 而日志被挤在底部只剩五行 —— 空间用反了。
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=1, minsize=300)
        self.rowconfigure(1, weight=1)
        self.refresh(silent=True)

    def _build_dir(self):
        top = ttk.LabelFrame(self, text="VOI 客户端目录", padding=4)
        top.grid(row=0, column=0, columnspan=2, sticky="we")
        self.v_dir = tk.StringVar(value=voi_ctl.client_dir())
        labeled_entry(top, "目录", self.v_dir, width=54, row=0)
        ttk.Button(top, text="浏览…", command=self._browse).grid(row=0, column=2, padx=4)
        ttk.Button(top, text="打开", command=self._open_dir).grid(row=0, column=3)
        ttk.Button(top, text="读取", command=self.refresh).grid(row=0, column=4, padx=4)
        self.lbl_state = ttk.Label(top, text="", foreground="#666666")
        self.lbl_state.grid(row=0, column=5, sticky="w", padx=(12, 0))
        self.v_dir.trace_add("write", lambda *_a: self._on_dir_changed())

    def _build_pages(self):
        self.nb = ttk.Notebook(self)
        self.nb.grid(row=1, column=0, sticky="nsew", pady=(4, 0), padx=(0, 6))
        self.state = StatePage(self.nb, self.app, self.v_dir, self)
        self.mode = ModePage(self.nb, self.app, self.v_dir, self)
        self.policy = PolicyPage(self.nb, self.app, self.v_dir, self)
        self.tools = ToolsPage(self.nb, self.app, self.v_dir, self)
        self.nb.add(self.state, text="概览")
        self.nb.add(self.mode, text="还原模式")
        self.nb.add(self.policy, text="策略与补丁")
        self.nb.add(self.tools, text="组件与日志")

    def _build_log(self):
        box = ttk.LabelFrame(self, text="日志", padding=4)
        box.grid(row=1, column=1, sticky="nsew", pady=(4, 0))
        self.panel = LogPanel(box, height=28)
        self.panel.pack(fill="both", expand=True)
        bar = ttk.Frame(box)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="清空", command=self.panel.clear).pack(side="right")

    # ---- 日志转发（子页只拿容器，不直接拿面板） ----
    def log(self, text, tag="info"):
        self.panel.log(text, tag)

    # ---- 目录 ----
    def base(self):
        return (self.v_dir.get() or "").strip()

    def _guess_dir(self):
        return voi_ctl.client_dir()

    def _browse(self):
        folder = filedialog.askdirectory()
        if folder:
            self.v_dir.set(folder)
            self.refresh()

    def _open_dir(self):
        folder = self.base()
        if not folder or not os.path.isdir(folder):
            self.log("目录不存在：%s" % (folder or "（空）"), "err")
            return
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:                      # noqa: BLE001 - 打开目录失败不算错误
            self.log("打开目录失败：%s" % exc, "warn")

    def _on_dir_changed(self):
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
        self._reload_id = self.after(400, self._debounced)

    def _debounced(self):
        self._reload_id = None
        if not self._closing:
            self.refresh(silent=True)

    # ---- 刷新 ----
    def refresh(self, silent=False):
        """读一遍状态并刷新四个子页；状态文字回填到目录行。"""
        base = self.base()
        text, color = self.state.load(base, silent=silent)
        self.lbl_state.config(text=text, foreground=color)
        self.mode.refresh(base)
        self.policy.refresh(base)
        self.tools.refresh(base)
        return text, color

    # ---- 重启客户端 ----
    def restart_client(self, allow_config=False):
        """重启 VOI 客户端：结束进程树 -> 尝试起服务 -> 不行就按登记命令行拉起。

        现场 `sc stop VoiClient` 返回 1061、`sc start` 可能返回 1058（服务被禁用），
        所以不走 SCM 的停止/启动回合；勾选 allow_config 时才允许把被禁用的服务改成手动启动。
        """
        from oseasy_toolkit.app.gui.common import notice
        from oseasy_toolkit.platform.win import voi_proc
        text = ("将结束全部 VoiClient.exe 进程（含子进程），然后重新启动客户端。\n\n"
                "这个服务 sc stop 会返回 1061、也可能被设为禁用（1058），"
                "所以按「结束进程树 → 尝试启动服务 → 不行就按登记路径拉起」执行。\n\n"
                "继续吗？")
        if not notice.ask_yes_no(self.app, "重启 VOI 客户端", text):
            return False
        base = self.base()
        self.log("正在重启 VOI 客户端…")

        def work():
            return voi_proc.restart_client(base=base, allow_config=allow_config)

        def done(result):
            for line in result.get("steps") or []:
                self.log("  %s" % line)
            if result.get("ok"):
                pids = "、".join(str(one) for one in (result.get("pids") or []))
                self.log("VOI 客户端已重启（PID %s）" % pids, "ok")
            else:
                self.log("重启 VOI 客户端失败：%s" % (result.get("error") or ""), "err")
            self.refresh()

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.log("重启异常：%s" % exc, "err"))
        return True

    def shutdown(self):
        self._closing = True
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
            self._reload_id = None
        for page in (self.state, self.mode, self.policy, self.tools):
            stop = getattr(page, "shutdown", None)
            if stop is not None:
                try:
                    stop()
                except Exception:                     # noqa: BLE001 - 收尾不该打断退出
                    pass


__all__ = ["VoiTab"]
