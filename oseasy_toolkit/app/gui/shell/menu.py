# -*- coding: utf-8 -*-
"""菜单栏：文件（退出）/ 帮助（关于）。"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

from oseasy_toolkit.version import __version__


def build_menu(app):
    """在 app 上装菜单栏，返回 menubar。"""
    menubar = tk.Menu(app)
    m_file = tk.Menu(menubar, tearoff=False)
    m_file.add_command(label="退出", command=app.on_close)
    menubar.add_cascade(label="文件", menu=m_file)
    m_help = tk.Menu(menubar, tearoff=False)
    m_help.add_command(label="关于", command=lambda: show_about(app))
    menubar.add_cascade(label="帮助", menu=m_help)
    app.config(menu=menubar)
    return menubar


def show_about(app):
    messagebox.showinfo("关于", "OsEasy-ToolKit %s\n\n"
                        "9003 / 9030 / 8045 协议研究、补丁、抓包与分析工具集合。\n"
                        "仅用于自有或已获授权的资产。" % __version__, parent=app)


__all__ = ["build_menu", "show_about"]