# -*- coding: utf-8 -*-
"""全局提示框：把窗口拉到前台再问一句。

为什么单独一个模块：自动监听是在**后台**发现广播的，此时工具箱可能最小化、在别的页签、
甚至被别的窗口盖住。直接弹 messagebox 会跑到后面去，用户根本看不到。
这里统一做「deiconify + lift + 临时 topmost」，问完再撤掉置顶，避免长期压着别的窗口。
"""
from __future__ import annotations

from tkinter import messagebox


def ask_yes_no(app, title, text):
    """置顶询问，返回 True/False。app 不可用时退化成普通 messagebox。"""
    keep = None
    try:
        app.deiconify()
        app.lift()
        keep = app.attributes("-topmost")
        app.attributes("-topmost", True)
    except Exception:                 # noqa: BLE001 - 没有窗口系统也要能问
        keep = None
    try:
        return bool(messagebox.askyesno(title, text, parent=app))
    finally:
        if keep is not None:
            try:
                app.attributes("-topmost", keep)
            except Exception:         # noqa: BLE001
                pass


def ask_start_broadcast(app, info):
    """「检测到屏幕广播」的询问：现在启动接收并开画面吗？"""
    text = ("检测到屏幕广播：\n\n"
            "    组播  %(group)s:%(udp)s\n"
            "    来源  %(from)s\n"
            "    首包  %(bytes)d 字节\n\n"
            "现在启动接收并打开画面吗？\n"
            "点「是」= 立即启动；点「否」= 继续监听，下次广播再问。") % info
    return ask_yes_no(app, "检测到屏幕广播", text)
