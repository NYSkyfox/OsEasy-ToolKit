# -*- coding: utf-8 -*-
"""底部状态栏：左边显示悬停说明，右边显示环境与授权声明。

两个变量分工：
  * app.status —— **事件消息**：动作做完/出错时由各处写入（「已保存日志」「内部错误…」）；
  * app.hint   —— **悬停说明**：鼠标停在控件上时由 shell/hints.py 写入，移开就清空。
显示时 hint 优先（临时性压过常驻消息），两者都空就显示「就绪 · 主题 · Python」。
这样悬停不会把刚发生的错误消息冲掉，移开鼠标后原消息还在。
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.config import app_info, ui


def build_status(app):
    """在 app 底部装状态栏，返回事件消息变量（app.status）。"""
    bar = ttk.Frame(app, padding=(0, 2))
    bar.pack(fill="x", side="bottom")
    bar.columnconfigure(0, weight=1)

    app.status = tk.StringVar(value=ui.STATUS_IDLE_TEXT)
    app.hint = tk.StringVar(value="")
    app.bar_text = tk.StringVar(value="")

    label = ttk.Label(bar, textvariable=app.bar_text, foreground=ui.COLOR_STRONG,
                      anchor="w")
    label.grid(row=0, column=0, sticky="we", padx=6)
    app.env_text = tk.StringVar(value=_env_text(app))
    env_label = ttk.Label(bar, textvariable=app.env_text,
                          foreground=ui.COLOR_MUTED)
    env_label.grid(row=0, column=1, padx=(0, 8))
    app.env_label = env_label
    ttk.Label(bar, text=app_info.USAGE_NOTICE, foreground=ui.COLOR_NOTICE).grid(
        row=0, column=2, padx=(0, 6))

    def refresh(*_args):
        """hint 优先；都空就回到常驻文案。"""
        hint = app.hint.get()
        app.bar_text.set(hint or app.status.get())

    app.status.trace_add("write", refresh)
    app.hint.trace_add("write", refresh)
    refresh()
    app.hint_label = label
    return app.status


def set_status(app, text):
    """写底部事件消息；控件已销毁时静默（退出流程里会冒 TclError）。

    抽出来是因为菜单、日志打包、各页都往同一条消息上写，别再各写一份 try/except。
    """
    var = getattr(app, "status", None)
    try:
        if var is not None:
            var.set(text)
    except tk.TclError:
        pass


def _env_text(app):
    return ui.STATUS_ENV_TEMPLATE.format(theme=getattr(app, "theme_name", "未知"),
                                         python=sys.version.split()[0])


def sync_theme(app):
    """主题切换后刷新底栏「主题 X · Python Y」文案。"""
    var = getattr(app, "env_text", None)
    if var is not None:
        try:
            var.set(_env_text(app))
        except tk.TclError:
            pass


__all__ = ["build_status", "set_status", "sync_theme"]
