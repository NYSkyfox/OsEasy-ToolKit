# -*- coding: utf-8 -*-
"""判断控件当前是否真正显示（兼容常驻页面栈的 tkraise 切换）。

页面改成常驻栈后，被遮挡的页签页面 `winfo_ismapped()` 仍为 1；需要判断
「当前是否真的显示」的地方（如自动截图轮询）改用本函数：先看地图状态，
再沿 master 链找页签容器设置的 `_oseasy_tab_active` 标记。
"""
from __future__ import annotations

import tkinter as tk


def is_shown(widget):
    try:
        if not widget.winfo_ismapped():
            return False
    except tk.TclError:
        return False
    node = widget
    for _ in range(60):
        if node is None:
            break
        flag = getattr(node, "_oseasy_tab_active", None)
        if flag is not None:
            return bool(flag)
        node = getattr(node, "master", None)
    return True


__all__ = ["is_shown"]
