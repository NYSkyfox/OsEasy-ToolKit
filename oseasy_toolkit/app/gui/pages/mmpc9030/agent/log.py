# -*- coding: utf-8 -*-
"""Agent「会话日志」子页：投放/连接/传输/操作记录的统一落点。"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel


class LogPage(ttk.Frame):
    """会话日志子页：只追加的日志面板 + 清空按钮。"""

    def __init__(self, parent):
        ttk.Frame.__init__(self, parent, padding=4)
        self.panel = LogPanel(self, height=14)
        self.panel.pack(fill="both", expand=True)
        ttk.Button(self, text="清空",
                   command=self.panel.clear).pack(anchor="e", pady=(4, 0))

    def log(self, text, tag="info"):
        """追加一条日志（主线程调用）。"""
        self.panel.log(text, tag)

    def clear(self):
        self.panel.clear()


__all__ = ["LogPage"]