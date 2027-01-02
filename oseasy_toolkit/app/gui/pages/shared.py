# -*- coding: utf-8 -*-
"""跨页共享的界面状态（当前只有一个：「已获授权」）。

为什么要有这一层：授权是**对操作者的姿态**，不是某一页的私事。9030 命令页与
远程控制页各画一个勾选框，但必须绑同一个变量 —— 否则会出现「在 9030 页勾了
授权、切到远程控制页又得勾一次」，而且两边状态可能相反，很容易误操作。

变量挂在 app 上（第一次用时创建），页面只借用，不持有所有权。
"""
from __future__ import annotations

import tkinter as tk


def auth_var(app):
    """取（必要时创建）全局授权变量；同一个 app 永远返回同一个对象。"""
    var = app.__dict__.get("auth_var")
    if var is None:
        var = tk.BooleanVar(master=app, value=False)
        app.auth_var = var
    return var


def online_views(app):
    """远程控制页里当前在线的目标视图（没建过远程控制页就返回空列表）。"""
    tab = app.built_page("remote") if hasattr(app, "built_page") else None
    panel = getattr(tab, "agent_panel", None) if tab is not None else None
    views = []
    for view in getattr(panel, "_targets", None) or []:
        if getattr(view, "online", False):
            views.append(view)
    return views


def view_label(view):
    """顶栏远端执行下拉与挂载页目标下拉共用的设备显示名。"""
    host = getattr(view, "host", "") or "?"
    ports = view.ports_text() if hasattr(view, "ports_text") else "-"
    return host + "（" + ports + "）"


__all__ = ["auth_var", "online_views", "view_label"]
