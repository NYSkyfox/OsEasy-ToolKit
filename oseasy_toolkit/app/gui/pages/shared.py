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


__all__ = ["auth_var"]

