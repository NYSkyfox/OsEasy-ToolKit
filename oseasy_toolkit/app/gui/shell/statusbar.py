# -*- coding: utf-8 -*-
"""底部状态栏：主题/Python 版本提示 + 授权声明。"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk


def build_status(app):
    """在 app 底部装状态栏，返回状态文本变量。"""
    bar = ttk.Frame(app)
    bar.pack(fill="x", side="bottom")
    app.status = tk.StringVar(value="就绪 · 主题 %s · Python %s" % (
        app.theme_name, sys.version.split()[0]))
    ttk.Label(bar, textvariable=app.status, foreground="#666666").pack(
        side="left", padx=6)
    ttk.Label(bar, text="仅限自有/授权资产", foreground="#b26a00").pack(
        side="right", padx=6)
    return app.status


__all__ = ["build_status"]